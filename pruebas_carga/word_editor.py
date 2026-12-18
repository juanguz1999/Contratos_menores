"""Apertura y callback concurrentes con SQL _Test, documentos y motor sintéticos.

El servidor prepara DOCX reales. No carga el JavaScript de ONLYOFFICE ni usa
sus claves. --baseline reproduce el código del commit anterior a esta mejora.
"""
import argparse
import asyncio
import json
import os
from pathlib import Path
import subprocess
import time
from types import ModuleType
from threading import BoundedSemaphore
from unittest.mock import patch
from urllib.parse import urlsplit
import uuid

os.environ['APP_BASE_URL'] = 'https://testserver'
from editor_tdr import accounts, timed, summary, app, httpx, ROOT
from app.integrations.onlyoffice import Onlyoffice
from app.services import editor_word, plantillas_tecnicas as pt
from app.services.tdr import render_capacity

SOURCES: dict[str, bytes] = {}


class SyntheticEngine(Onlyoffice):
    def guardar(self, key):
        return False

    def puede_renovar(self, key):
        return True

    def descargar(self, url):
        return SOURCES[url]


def old_module(path, name):
    source = subprocess.check_output(['git', 'show', '808a9755:' + path], cwd=ROOT).decode('utf-8')
    module = ModuleType(name)
    module.__file__ = str(ROOT / path)
    exec(compile(source, module.__file__, 'exec'), module.__dict__)
    return module


async def prepare(clients):
    results = await asyncio.gather(*(timed(client, 'POST', '/documentos-tecnicos/guardar', data={
        'tipo': 'TDR', 'accion': 'guardar', 'clave': uuid.uuid4().hex,
        'denominacion': f'Apertura Word sintética {index}', 'objetivo': 'Evaluación sintética. ' * 50,
    }) for index, client in enumerate(clients)))
    references = []
    for _, response in results:
        if response is None or response.status_code != 303:
            raise RuntimeError('No se pudo preparar el borrador sintético.')
        references.append(int(response.headers['location'].split('/')[2]))
    return references


async def opens(clients, references, editions):
    stop = asyncio.Event()
    health = []

    async def probe():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
                                     base_url='https://testserver') as client:
            while not stop.is_set():
                sample, _ = await timed(client, 'GET', '/api/health')
                health.append(sample)
                await asyncio.sleep(.25)

    monitor = asyncio.create_task(probe())
    start = time.perf_counter()
    try:
        results = await asyncio.gather(*(timed(client, 'POST', f'/documentos-tecnicos/{tid}/word/abrir',
            data={'edicion': edition}) for client, tid, edition in zip(clients, references, editions)))
    finally:
        stop.set()
        await monitor
    samples = [item[0] for item in results]
    configs = [item[1].json() if item[1] is not None and item[1].status_code == 200 else None for item in results]
    report = {**summary(samples), 'lote_s': round(time.perf_counter() - start, 2), 'health': summary(health)}
    print('ABRIR', json.dumps(report), flush=True)
    return report, configs


async def downloads(clients, configs):
    paths = [urlsplit(config['config']['document']['url']) for config in configs]
    results = await asyncio.gather(*(timed(client, 'GET', path.path + '?' + path.query)
                                    for client, path in zip(clients, paths)))
    report = summary([item[0] for item in results])
    report['docx_validos'] = sum(response is not None and response.content.startswith(b'PK') for _, response in results)
    for index, (_, response) in enumerate(results):
        if response is None or response.status_code != 200:
            raise RuntimeError('No se pudo recuperar el DOCX sintético.')
        SOURCES[f'https://word.example.invalid/{index}.docx'] = response.content
    return report


async def callbacks(clients, configs, engine):
    requests = []
    for index, (client, config) in enumerate(zip(clients, configs)):
        path = urlsplit(config['config']['editorConfig']['callbackUrl'])
        body = {'key': config['key'], 'status': 6, 'url': f'https://word.example.invalid/{index}.docx'}
        requests.append(timed(client, 'POST', path.path + '?' + path.query, json=body,
                              headers={'Authorization': 'Bearer ' + engine.firmar(body)}))
    results = await asyncio.gather(*requests)
    report = summary([item[0] for item in results])
    report['confirmados'] = sum(response is not None and response.status_code == 200 and response.json() == {'error': 0}
                               for _, response in results)
    return report


async def run(cookies, engine):
    clients = [httpx.AsyncClient(transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
        base_url='https://testserver', headers={'Origin': 'https://testserver'},
        cookies={'contratos_menores_session': cookie}) for cookie in cookies]
    try:
        refs = await prepare(clients)
        first, configs = await opens(clients, refs, [1] * len(refs))
        if not all(configs):
            return {'primera': first, 'detenida': 'Aperturas incompletas'}
        warm, configs = await opens(clients, refs, [config['edicion'] for config in configs])
        files = await downloads(clients, configs)
        saved = await callbacks(clients, configs, engine)
        return {'primera': first, 'reapertura': warm, 'archivo': files, 'callback': saved}
    finally:
        await asyncio.gather(*(client.aclose() for client in clients))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--usuarios', type=int, default=25, choices=range(1, 26))
    parser.add_argument('--baseline', action='store_true')
    parser.add_argument('--plazas', type=int, choices=(1, 2), default=2)
    parser.add_argument('--salida')
    args = parser.parse_args()
    cookies = accounts(args.usuarios)
    engine = SyntheticEngine('https://word.example.invalid', 'https://word.example.invalid', uuid.uuid4().hex * 2)
    overrides = [patch.object(editor_word, 'motor', return_value=engine),
                 patch('app.integrations.graph_directory.perfil_de', return_value={}),
                 patch('app.integrations.graph_directory.jefe_de', return_value={}),
                 patch('app.areas.opciones', return_value=[]), patch('app.areas.area_usuario', return_value=''),
                 patch('app.services.documentos_tecnicos.procesar_avisos', return_value=None)]
    if not args.baseline:
        overrides.append(patch.object(render_capacity, '_slots', BoundedSemaphore(args.plazas)))
    if args.baseline:
        old_pt = old_module('app/services/plantillas_tecnicas.py', 'qa_old_pt')
        old_layout = old_module('app/services/tdr/template_layout.py', 'qa_old_layout')
        old_word = old_module('app/services/editor_word.py', 'qa_old_word')
        old_word.motor = lambda: engine
        old_word.corregir_copia = old_layout.corregir_copia
        overrides.extend([patch.object(pt, 'generar_docx', old_pt.generar_docx),
                          patch.object(editor_word, 'abrir', old_word.abrir)])
    try:
        for override in overrides:
            override.start()
        result = asyncio.run(run(cookies, engine))
        result.update(usuarios=args.usuarios, baseline=args.baseline, motor='sintetico', plazas=args.plazas)
        path = ROOT / 'tmp/word-capacidad'
        path.mkdir(parents=True, exist_ok=True)
        (path / (args.salida or ('antes.json' if args.baseline else 'despues.json'))).write_text(json.dumps(result, indent=2), encoding='utf-8')
        print(json.dumps(result, indent=2))
    finally:
        for override in reversed(overrides):
            override.stop()


if __name__ == '__main__':
    main()

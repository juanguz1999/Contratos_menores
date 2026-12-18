"""Carga ASGI del editor con SQL exclusivo _Test y 25 cuentas sintéticas.

No inicia tareas de fondo, no usa cookies ni claves de producción y no envía correos.
Las llamadas corporativas se sustituyen por respuestas sintéticas. La generación
de Word y PDF usa las plantillas y el conversor reales. No mide IIS ni la red.
"""
import argparse
import asyncio
from base64 import b64encode
from collections import Counter
import contextvars
import json
import logging
import math
import os
from pathlib import Path
import secrets
import sys
import tempfile
import time
from unittest.mock import patch
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
synthetic_key = secrets.token_urlsafe(48)
os.environ.update(APP_ENV='test', APP_SECRET_KEY=synthetic_key, ERP_ENABLED='false',
                  ENTRA_ENABLED='false', AUTO_MIGRAR='false', GROQ_ENABLED='false')
uploads = tempfile.TemporaryDirectory(prefix='cm_carga_tdr_')
os.environ['UPLOAD_DIR'] = uploads.name
from database_support import preparar
preparar()

import httpx
import itsdangerous
from sqlalchemy import event
from app.db import Session, engine
from app.main import app
from app.models import Usuario, UsuarioRol
from app.services.sesiones import emitir
from app.services import recursos_financieros as rf
from app.domain.recursos_financieros import CatalogoFinanciero, RecursoFinanciero

logging.disable(logging.CRITICAL)
queries = contextvars.ContextVar('load_queries', default=None)


@event.listens_for(engine, 'before_cursor_execute')
def count_queries(*_):
    bucket = queries.get()
    if bucket is not None:
        bucket.append(1)


def summary(samples):
    ordered = sorted(item['ms'] for item in samples)
    if not ordered:
        return {}
    return {'n': len(samples), 'p50_ms': round(ordered[math.ceil(len(ordered) * .5) - 1], 1),
            'p95_ms': round(ordered[math.ceil(len(ordered) * .95) - 1], 1),
            'max_ms': round(max(ordered), 1), 'status': dict(Counter(str(item['status']) for item in samples)),
            'sql_media': round(sum(item['sql'] for item in samples) / len(samples), 1)}


def accounts(number):
    cookies = []
    run = uuid.uuid4().hex[:12]
    for index in range(number):
        email = f'load-tdr-{run}-{index}@example.invalid'
        with Session() as db:
            user = Usuario(correo=email, nombre_completo='Carga sintética', activo=True)
            user.roles = [UsuarioRol(rol='USUARIO')]
            db.add(user)
            db.commit()
            sid = emitir(db, user, False)
        now = int(time.time())
        data = {'authenticated': True, '_sid': sid, '_started_at': now, '_last_seen': now,
                'user': {'name': 'Carga sintética', 'email': email, 'username': email,
                         'app_roles': ['users.cm'], 'object_id': '', 'tenant_id': ''}}
        cookies.append(itsdangerous.TimestampSigner(synthetic_key).sign(
            b64encode(json.dumps(data).encode())).decode())
    return cookies


async def timed(client, method, url, **kwargs):
    bucket = []
    token = queries.set(bucket)
    start = time.perf_counter()
    try:
        response = await client.request(method, url, **kwargs)
        result = {'ms': (time.perf_counter() - start) * 1000, 'status': response.status_code,
                  'sql': len(bucket), 'bytes': len(response.content)}
        if response.status_code >= 400:
            result['error'] = 'HTTP_' + str(response.status_code)
        return result, response
    except Exception as failure:
        return {'ms': (time.perf_counter() - start) * 1000, 'status': type(failure).__name__, 'sql': len(bucket)}, None
    finally:
        queries.reset(token)


async def heartbeat(stop, lag):
    while not stop.is_set():
        start = time.perf_counter()
        await asyncio.sleep(.05)
        lag.append(max(0, (time.perf_counter() - start - .05) * 1000))


async def burst(clients, method, url, data=None):
    print('INICIO', len(clients), method, url, flush=True)
    stop, lag = asyncio.Event(), []
    task = asyncio.create_task(heartbeat(stop, lag))
    await asyncio.sleep(0)
    results = await asyncio.gather(*(timed(client, method, url,
        **({'data': {**data, 'denominacion': f'Documento sintético {index} {uuid.uuid4().hex[:6]}',
                     'clave': uuid.uuid4().hex}} if data is not None else {})) for index, client in enumerate(clients)))
    stop.set()
    await task
    samples = [item[0] for item in results]
    print('FIN', url, json.dumps(summary(samples)), flush=True)
    return {**summary(samples), 'event_loop_max_ms': round(max(lag, default=0), 1),
            'samples': samples}, [item[1] for item in results]


async def scenario(cookies, count, rounds, pdf, files=True, pause=0):
    clients = [httpx.AsyncClient(transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
        base_url='https://testserver', cookies={'contratos_menores_session': value},
        headers={'Origin': 'https://testserver'}, timeout=120) for value in cookies[:count]]
    report = {'usuarios': count, 'aperturas': []}
    try:
        for _ in range(rounds):
            result, responses = await burst(clients, 'GET', '/tdr-eett/nuevo')
            result['editor_confirmado'] = sum(response is not None and 'documento-editor-config' in response.text for response in responses)
            report['aperturas'].append(result)
            if pause:
                await asyncio.sleep(pause)
        report['sesion'], _ = await burst(clients, 'GET', '/sesion/renovar')
        report['catalogo'], _ = await burst(clients, 'GET', '/tdr-eett/catalogos/recursos-financieros')
        data = {'tipo': 'TDR', 'accion': 'guardar', 'dias': '2', 'denominacion': 'Carga sintética',
                'finalidad_publica': 'Evaluación sintética de rendimiento. ' * 100,
                'objetivo': 'Comprobar el editor sin datos reales. ' * 100}
        report['guardar'], responses = await burst(clients, 'POST', '/documentos-tecnicos/guardar', data)
        report['guardar']['confirmados'] = sum(response is not None and response.status_code == 303 for response in responses)
        if files:
            report['word'], responses = await burst(clients, 'POST', '/tdr-eett/editor/descargar/word', data)
            report['word']['validos'] = sum(response is not None and response.content.startswith(b'PK') for response in responses)
        if pdf:
            report['pdf'], responses = await burst(clients, 'POST', '/tdr-eett/editor/descargar/pdf', data)
            report['pdf']['validos'] = sum(response is not None and response.content.startswith(b'%PDF') for response in responses)
        return report
    finally:
        await asyncio.gather(*(client.aclose() for client in clients))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--usuarios', nargs='+', type=int, default=[1, 20, 25])
    parser.add_argument('--rondas', type=int, default=3)
    parser.add_argument('--pdf', action='store_true')
    parser.add_argument('--sin-archivos', action='store_true')
    parser.add_argument('--pausa', type=float, default=0)
    parser.add_argument('--salida', default='tmp/rendimiento-tdr/servidor.json')
    args = parser.parse_args()
    if min(args.usuarios) < 1 or max(args.usuarios) > 25:
        raise ValueError('La prueba admite entre 1 y 25 cuentas sintéticas.')
    cookies = accounts(max(args.usuarios))
    row = RecursoFinanciero('C1', 'Centro QA', 'K1', 'Clasificador QA', 'F1', 'Fuente QA', 'A1', 'Cuenta QA', 'P1', 'Proyecto QA', 'X1', 'Etapa QA')
    patches = [patch('app.integrations.graph_directory.perfil_de', return_value={}),
               patch('app.integrations.graph_directory.jefe_de', return_value={}),
               patch('app.areas.opciones', return_value=[]),
               patch('app.areas.area_usuario', return_value=''),
               patch('app.services.documentos_tecnicos.procesar_avisos', return_value=None),
               patch.object(rf, 'catalogo', return_value=CatalogoFinanciero(2026, (row,)))]
    output = Path(args.salida)
    output.parent.mkdir(parents=True, exist_ok=True)
    reports = []
    try:
        for item in patches:
            item.start()
        for number in args.usuarios:
            report = asyncio.run(scenario(cookies, number, args.rondas, args.pdf, not args.sin_archivos, args.pausa))
            reports.append(report)
            output.write_text(json.dumps(reports, indent=2), encoding='utf-8')
            print(json.dumps({key: value for key, value in report.items() if key != 'aperturas'}, indent=2), flush=True)
            print('APERTURAS', json.dumps([{key: value for key, value in sample.items() if key != 'samples'} for sample in report['aperturas']]), flush=True)
    finally:
        for item in reversed(patches):
            item.stop()


if __name__ == '__main__':
    main()

"""Mide el editor compilado con plantillas reales y contenido sintético."""
import argparse
import json
import statistics
import sys
import time
from unittest.mock import patch
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from continuidad_browser import config, editor_html
from requerimientos_browser import ROOT, static_asset

sys.path.insert(0, str(ROOT))


def full_config(kind, manual=False):
    from app.services import plantillas_tecnicas as pt
    data = config(kind)
    data.update(datos={key: [] if key in pt.TABLAS else "" for key, *_ in pt.CAMPOS},
                secciones=pt.SECCIONES, etiquetas=pt.ETIQUETAS, tablas=list(pt.TABLAS),
                cortos=list(pt.CORTOS), numericos=list(pt.NUMERICOS),
                columnas={k: {f: pt.columnas(f, k) for f in pt.TABLAS} for k in pt.SECCIONES},
                vista_editor={k: pt.vista_editor_por_seccion(k) for k in pt.SECCIONES},
                tablas_fijas={k: pt.tablas_fijas_por_seccion(k) for k in pt.SECCIONES},
                marcadores={k: pt.campos_por_marcador(k) for k in pt.SECCIONES},
                tablas_numeradas={k: [f for f in pt.TABLAS if pt.tabla_numerada(f, k)] for k in pt.SECCIONES})
    data['datos'].update(tipo=kind, denominacion='Documento sintético', finalidad_publica='Finalidad sintética')
    if manual:
        data.update(tid=900, edicion=1, word_editado=True, observado=True,
                    campo_observado='finalidad_publica', observacion='Revise la finalidad sintética.')
    return data


def route_editor(page, data):
    with patch('continuidad_browser.config', return_value=data):
        html = editor_html(data['datos']['tipo'], 'rendimiento-sintetico')
    page.route('**/static/**', static_asset)
    page.route('**/__qa/editor', lambda route: route.fulfill(body=html, content_type='text/html'))
    now = int(time.time())
    page.route('**/sesion/renovar', lambda route: route.fulfill(json={
        'usuario': 7, 'inicio': now, 'ahora': now, 'absoluta': now + 28800, 'inactividad': now + 1800}))
    page.route('**/revision-ia', lambda route: route.fulfill(json={'estado': 'SIN_REVISION'}))


def mount(page, data):
    route_editor(page, data)
    start = time.perf_counter()
    page.goto('http://127.0.0.1:5177/__qa/editor', wait_until='networkidle')
    page.locator('.de-panel__head').wait_for(state='visible')
    return round((time.perf_counter() - start) * 1000, 1)


def measure(browser, kind):
    runs = []
    for _ in range(3):
        page = browser.new_page()
        elapsed = mount(page, full_config(kind))
        count = page.locator('.de-rich__content').count()
        start = time.perf_counter()
        page.get_by_role('button', name='Descripción y alcance').click()
        expect(page.locator('.de-panel__head h2')).to_have_text('Descripción y alcance')
        navigation = round((time.perf_counter() - start) * 1000, 1)
        runs.append({'carga_ms': elapsed, 'paso_ms': navigation, 'editores_montados': count})
        page.close()
    return {'tipo': kind, 'mediana_carga_ms': statistics.median(r['carga_ms'] for r in runs), 'muestras': runs}


def check_manual(browser):
    page = browser.new_page()
    mount(page, full_config('TDR', manual=True))
    page.get_by_role('button', name='Ir al campo observado').click()
    dialog = page.get_by_role('dialog', name='Volver al formulario', exact=True)
    expect(dialog).to_be_visible()
    dialog.get_by_role('button', name='Conservar Word editado', exact=True).click()
    expect(dialog).not_to_be_visible()
    page.get_by_role('button', name='Ir al campo observado').click()
    expect(dialog).to_be_visible()
    dialog.get_by_role('button', name='Editar desde el formulario', exact=True).click()
    field = page.locator('[data-field-key="finalidad_publica"] .de-rich__content')
    expect(field).to_be_focused()
    field.fill('Corrección sintética con un solo clic')
    expect(page.locator('[name="finalidad_publica"]')).to_have_value('[[p:a=left]]Corrección sintética con un solo clic')
    page.close()


def check_navigation(browser, kind):
    page = browser.new_page(viewport={'width': 390 if kind == 'EETT' else 1440, 'height': 1000})
    mount(page, full_config(kind))
    assert page.locator('.de-live-preview').count() == page.locator('.de-live-preview:visible').count()
    field = page.locator('[data-field-key="finalidad_publica"] .de-rich__content')
    field.click()
    expect(field).to_be_focused()
    original_editor = field.element_handle()
    field.fill('Contenido conservado al cambiar de paso')
    page.get_by_role('button', name='Descripción y alcance').click()
    expect(page.locator('[name="finalidad_publica"]')).to_have_value('[[p:a=left]]Contenido conservado al cambiar de paso')
    page.get_by_role('navigation', name='Pasos de elaboración').get_by_role('button').nth(4).click()
    page.get_by_role('button', name='Editar Finalidad pública', exact=True).click()
    expect(field).to_be_focused()
    expect(field).to_have_text('Contenido conservado al cambiar de paso')
    assert field.evaluate('(node, original) => node === original', original_editor)
    assert page.locator('.de-rich__content:visible').count() == 2
    page.close()


def check_busy(browser, failure=False):
    page = browser.new_page()
    mount(page, full_config('TDR'))
    requests = []

    page.route('**/sesion/renovar', lambda route: requests.append(route))
    page.route('**/documentos-tecnicos/guardar', lambda route: route.fulfill(
        body='<p>Guardado QA</p>', content_type='text/html; charset=utf-8'))
    page.get_by_role('button', name='Guardar borrador', exact=True).click()
    expect(page.get_by_role('dialog', name='Guardando borrador', exact=True)).to_be_visible()
    page.locator('.de-btn--save').evaluate('node => { node.click(); node.click(); }')
    page.keyboard.press('Escape')
    expect(page.get_by_role('dialog', name='Guardando borrador', exact=True)).to_be_visible()
    assert len(requests) == 1
    if not failure:
        expect(page.get_by_role('dialog', name='Guardando borrador', exact=True)).to_have_css('opacity', '1')
        page.screenshot(path=str(ROOT / 'tmp/editor-rendimiento/carga.png'), animations='disabled')
    requests[0].fulfill(status=401 if failure else 200, json={'usuario': 7})
    if failure:
        expect(page.locator('.de-alert')).to_contain_text('Su sesión venció')
        expect(page.get_by_role('dialog', name='Guardando borrador', exact=True)).not_to_be_visible()
        expect(page.get_by_role('button', name='Guardar borrador', exact=True)).to_be_enabled()
    else:
        expect(page.get_by_text('Guardado QA', exact=True)).to_be_visible()
    assert len(requests) == 1
    page.close()


def check_download(browser, manual=False):
    page = browser.new_page()
    mount(page, full_config('TDR', manual=manual))
    pending = []
    page.route('**/tdr-eett/editor/descargar/word', lambda route: pending.append(route))
    page.get_by_role('navigation', name='Pasos de elaboración').get_by_role('button').nth(4).click()
    page.get_by_role('button', name='Descargar documento Word editable').click()
    expect(page.get_by_role('dialog', name='Preparando descarga Word', exact=True)).to_be_visible()
    assert len(pending) == 1
    pending[0].fulfill(status=422, json={'detail': {'message': 'Revise la finalidad.', 'field': 'finalidad_publica'}})
    error = page.get_by_role('dialog', name='No se pudo descargar el Word', exact=True)
    expect(error).to_be_visible()
    error.get_by_role('button', name='Ir al campo', exact=True).click()
    if manual:
        dialog = page.get_by_role('dialog', name='Volver al formulario', exact=True)
        expect(dialog).to_be_visible()
        dialog.get_by_role('button', name='Editar desde el formulario', exact=True).click()
    expect(page.locator('[data-field-key="finalidad_publica"] .de-rich__content')).to_be_focused()
    page.close()


def live_measure(browser):
    page = browser.new_page()
    try:
        response = page.goto('https://cm.amsac.pe/tdr-eett/nuevo', wait_until='domcontentloaded', timeout=30000)
        timings = page.evaluate('''() => { const n=performance.getEntriesByType('navigation')[0];
            return {ttfb_ms:n.responseStart-n.requestStart, dom_ms:n.domContentLoadedEventEnd,
            autenticacion:!!document.querySelector('input[type="password"]')}; }''')
        return {'http': response.status, 'ruta': urlsplit(page.url).path,
                'editor_presente': page.locator('#documento-editor-vue').count() > 0, **timings}
    except Exception as error:
        return {'no_medido': type(error).__name__}
    finally:
        page.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--baseline', action='store_true')
    parser.add_argument('--live', action='store_true')
    parser.add_argument('--checks-only', action='store_true')
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        results = {'local': [] if args.checks_only else [measure(browser, kind) for kind in ('TDR', 'EETT')]}
        if args.live:
            results['produccion'] = live_measure(browser)
        output = ROOT / 'tmp/editor-rendimiento'
        output.mkdir(parents=True, exist_ok=True)
        if not args.checks_only:
            (output / ('antes.json' if args.baseline else 'despues.json')).write_text(json.dumps(results, indent=2), encoding='utf-8')
        print(json.dumps(results, indent=2))
        check_manual(browser)
        for kind in ('TDR', 'EETT'):
            check_navigation(browser, kind)
        check_busy(browser)
        check_busy(browser, failure=True)
        check_download(browser)
        check_download(browser, manual=True)
        print('OK: edición observada, foco al primer clic, datos entre pasos, guardado único, sesión vencida y descarga fallida.')
        browser.close()


if __name__ == '__main__':
    main()

"""Cada vista previa tiene su título y excluye los encabezados vecinos."""
import re
import sys
import time
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from continuidad_browser import config, editor_html
from requerimientos_browser import ROOT, static_asset

sys.path.insert(0, str(ROOT))
from app.services import plantillas_tecnicas as pt


def fixture(kind):
    sections = [section for section in pt.SECCIONES[kind]
                if section[0] in ['normas', 'seguros', 'accesorias', 'instalacion', 'garantia', 'muestras']]
    state = config(kind)
    state.update(datos={'tipo': kind, **{field: '' for section in sections for field in section[2]}},
                 secciones={kind: sections}, etiquetas=pt.ETIQUETAS,
                 vista_editor={kind: pt.vista_editor_por_seccion(kind)})
    with patch('continuidad_browser.config', return_value=state):
        return editor_html(kind, 'qa-preview-sections'), sections


def check(browser, kind, width, output):
    page = browser.new_page(viewport={'width': width, 'height': 1100})
    html, sections = fixture(kind)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.route('**/static/**', static_asset)
    page.route('**/__qa/sections', lambda route: route.fulfill(body=html, content_type='text/html'))
    now = int(time.time())
    page.route('**/sesion/renovar', lambda route: route.fulfill(json={
        'usuario': 7, 'inicio': now, 'ahora': now, 'absoluta': now + 28800, 'inactividad': now + 1800}))
    page.goto('http://127.0.0.1:5177/__qa/sections', wait_until='networkidle')
    page.get_by_role('button', name='Ver todo', exact=True).click()
    for theme in ['light', 'dark']:
        page.evaluate('theme => { document.documentElement.dataset.theme=theme; document.documentElement.dataset.effectiveTheme=theme; }', theme)
        for key, title, fields in sections:
            preview = page.locator(f'#sec-{key} .de-live-preview')
            expected = pt.ETIQUETAS[fields[0]] if len(fields) == 1 else re.sub(r'^[IVXLCDM]+\.\s*', '', title)
            expect(preview.get_by_role('heading', name=expected, exact=True)).to_be_visible()
            expect(preview.locator('.de-live-preview__title')).to_have_count(1)
            for other_key, _, other_fields in sections:
                if other_key != key:
                    expect(preview.locator('.de-live-preview__line--heading').filter(has_text=re.compile('^' + re.escape(pt.ETIQUETAS[other_fields[0]]) + '$', re.I))).to_have_count(0)
            expect(preview).not_to_contain_text('eliminar este numeral')
            preview.screenshot(path=str(output / f'{kind}-{width}-{key}-{theme}.png'))
        editor = page.locator('[data-field-key="normas_reglamentos"] .tiptap')
        editor.fill('Norma técnica de prueba ≥ 10')
        expect(page.locator('#sec-normas .de-formatted')).to_have_text('Norma técnica de prueba ≥ 10')
        expect(page.locator('#sec-normas .de-live-preview__title')).to_be_visible()
    assert not errors, errors
    page.close()


def main():
    output = ROOT / 'tmp/preview-sections'
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for kind, width in [('TDR', 1440), ('TDR', 390), ('EETT', 1440), ('EETT', 390)]:
            check(browser, kind, width, output)
            print(f'{kind} {width}px: section titles and boundaries OK in both themes')
        browser.close()


if __name__ == '__main__':
    main()

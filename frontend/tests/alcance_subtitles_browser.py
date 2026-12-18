"""Subtítulos extraídos de la plantilla real y presentados por Vue."""
import sys
import time
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from continuidad_browser import config, editor_html
from requerimientos_browser import ROOT, static_asset

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from app.services import plantillas_tecnicas as pt


def fixture():
    state = config('TDR')
    fields = next(section[2] for section in pt.SECCIONES['TDR'] if section[0] == 'alcance')
    state.update(datos={'tipo': 'TDR', **{field: [] if field in pt.TABLAS else '' for field in fields}},
                 secciones={'TDR': [['alcance', 'Alcance del servicio', fields]]},
                 etiquetas=pt.ETIQUETAS, tablas=list(pt.TABLAS),
                 tablas_numeradas={'TDR': ['descripcion_servicio_items']},
                 columnas={'TDR': {field: pt.columnas(field, 'TDR') for field in fields if field in pt.TABLAS}},
                 marcadores={'TDR': pt.campos_por_marcador('TDR')},
                 vista_editor={'TDR': pt.vista_editor_por_seccion('TDR')})
    with patch('continuidad_browser.config', return_value=state):
        return editor_html('TDR', 'qa-alcance-subtitles')


def check(browser, width, output):
    page = browser.new_page(viewport={'width': width, 'height': 1100})
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.route('**/static/**', static_asset)
    page.route('**/__qa/alcance', lambda route: route.fulfill(body=fixture(), content_type='text/html'))
    now = int(time.time())
    page.route('**/sesion/renovar', lambda route: route.fulfill(json={
        'usuario': 7, 'inicio': now, 'ahora': now, 'absoluta': now + 28800, 'inactividad': now + 1800}))
    page.goto('http://127.0.0.1:5177/__qa/alcance', wait_until='networkidle')
    page.locator('.de-steps button').nth(1).click()
    preview = page.locator('#sec-alcance .de-live-preview')
    for theme in ('light', 'dark'):
        page.evaluate('theme => { document.documentElement.dataset.theme=theme; document.documentElement.dataset.effectiveTheme=theme; }', theme)
        for title in ['Actividades', 'Plan de trabajo', 'Información disponible']:
            heading = preview.locator('.de-live-preview__line--heading').filter(has_text=title)
            expect(heading).to_have_text(title)
            expect(heading).to_be_visible()
            expect(heading).not_to_have_class('de-live-preview__line--disc')
            expect(heading).to_have_css('font-weight', '700')
        expect(preview).not_to_contain_text('eliminar este numeral')
        expect(preview.locator('.de-live-preview__line--disc')).to_have_count(0)
        preview.screenshot(path=str(output / f'alcance-{width}-{theme}.png'))
    for field in ['plan_trabajo', 'informacion_disponible']:
        page.locator(f'[data-field-key="{field}"] .tiptap').fill('Contenido de prueba')
    expect(preview.locator('.de-formatted').filter(has_text='Contenido de prueba')).to_have_count(2)
    assert not errors, errors
    page.close()


def main():
    output = ROOT / 'tmp/alcance-subtitles'
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for width in [1440, 390]:
            check(browser, width, output)
            print(f'{width}px: template subtitles and editable content OK in both themes')
        browser.close()


if __name__ == '__main__':
    main()

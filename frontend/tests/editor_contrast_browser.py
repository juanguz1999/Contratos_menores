"""Contraste mientras se escribe en TDR/EETT, sin usar documentos reales."""
import time
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from continuidad_browser import config, editor_html
from editor_header_browser import colors, contrast
from preview_titles_browser import rgb
from requerimientos_browser import ROOT, static_asset


def fixture(kind):
    state = config(kind)
    field = 'caracteristicas_condiciones' if kind == 'TDR' else 'objetivo'
    table = 'descripcion_servicio_items' if kind == 'TDR' else 'descripcion_bienes_items'
    duration = 'plazo_ejecucion_detalle' if kind == 'TDR' else 'plazo'
    scope = 'alcance' if kind == 'TDR' else 'bienes'
    state.update(datos={'tipo': kind, field: '', table: [], duration: ''},
        secciones={kind: [['generales', 'Datos generales', [duration]],
                         [scope, 'Características', [field, table]],
                         ['lugar', 'Lugar', ['lugar_ejecucion']],
                         ['pago', 'Pago', ['documentacion_pago']]]},
        etiquetas={field: 'Características', table: 'Descripción', duration: 'Plazo',
                   'lugar_ejecucion': 'Lugar de ejecución', 'documentacion_pago': 'Documentación de pago'},
        tablas=[table], numericos=[duration], tablas_numeradas={kind: [table]},
        columnas={kind: {table: ['Ítem', 'Cantidad', 'Descripción']}},
        vista_editor={kind: {scope: ['{{r ' + field + '}}'],
                             'lugar': ['Se ejecutará en {{r lugar_ejecucion}}.'],
                             'pago': ['{{r documentacion_pago}}']}})
    with patch('continuidad_browser.config', return_value=state):
        return editor_html(kind, 'qa-editor-contrast'), field, table, duration


def readable(text, surface):
    foreground, background = rgb(colors(text)[0]), rgb(colors(surface)[1])
    ratio = contrast(foreground, background)
    assert ratio >= 4.5, (foreground, background, ratio)


def typing_checks(page, field, table, duration):
    rich = page.locator(f'[data-field-key="{field}"] .tiptap')
    rich.fill('Conexión ≥ 10 Mbps, ± 2 %')
    preview = page.locator('.de-live-preview__entry:not(.de-live-preview__entry--list)')
    expect(preview.locator('.de-formatted')).to_have_text('Conexión ≥ 10 Mbps, ± 2 %')
    readable(rich, page.locator(f'[data-field-key="{field}"] .de-rich'))
    readable(preview.locator('.de-formatted'), preview)
    for key, selector in [('lugar_ejecucion', '.de-live-preview__inline'),
                           ('documentacion_pago', '.de-live-preview__entry--list')]:
        editor = page.locator(f'[data-field-key="{key}"] .tiptap')
        editor.fill('Contenido visible')
        highlight = page.locator(selector)
        expect(highlight).to_have_text('Contenido visible')
        readable(highlight.locator('.de-formatted'), highlight)
    cells = page.locator(f'[data-field-key="{table}"] .de-table-editor tbody input, [data-field-key="{table}"] .de-table-editor tbody textarea')
    for index in [0, 1]:
        cells.nth(index).fill('texto inválido')
        expect(cells.nth(index)).to_have_attribute('aria-invalid', 'true')
        readable(cells.nth(index), cells.nth(index))
    for error in page.locator('.de-field__error').all():
        readable(error, page.locator('.de-panel'))
    for index in [0, 1]:
        cells.nth(index).fill('1')
        expect(cells.nth(index)).to_have_attribute('aria-invalid', 'false')
        readable(cells.nth(index), cells.nth(index))
    number = page.locator(f'[name="{duration}"]')
    number.fill('texto inválido')
    expect(number).to_have_attribute('aria-invalid', 'true')
    readable(number, number)
    number.fill('365')
    expect(number).to_have_attribute('aria-invalid', 'false')
    readable(number, number)


def check(browser, kind, width, output):
    page = browser.new_page(viewport={'width': width, 'height': 1100})
    html, field, table, duration = fixture(kind)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.route('**/static/**', static_asset)
    page.route('**/__qa/contrast', lambda route: route.fulfill(body=html, content_type='text/html'))
    now = int(time.time())
    page.route('**/sesion/renovar', lambda route: route.fulfill(json={
        'usuario': 7, 'inicio': now, 'ahora': now, 'absoluta': now + 28800, 'inactividad': now + 1800}))
    page.goto('http://127.0.0.1:5177/__qa/contrast', wait_until='networkidle')
    page.get_by_role('button', name='Ver todo', exact=True).click()
    for theme in ['dark', 'light']:
        page.evaluate('theme => { document.documentElement.dataset.theme=theme; document.documentElement.dataset.effectiveTheme=theme; }', theme)
        typing_checks(page, field, table, duration)
        page.screenshot(path=str(output / f'{kind}-{width}-{theme}.png'), full_page=True)
    assert not errors, errors
    page.close()


def main():
    output = ROOT / 'tmp/editor-contrast'
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for kind, width in [('TDR', 1440), ('TDR', 390), ('EETT', 1440), ('EETT', 390)]:
            check(browser, kind, width, output)
            print(f'{kind} {width}px: readable preview, invalid fields and typed content in both themes')
        browser.close()


if __name__ == '__main__':
    main()

"""Edición, foco, eliminación y guardado de tablas con sus columnas reales."""
import re
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from continuidad_browser import config, editor_html
from entregables_texto_browser import DeliveryServer, pt
from editor_header_browser import colors, contrast
from preview_titles_browser import rgb
from requerimientos_browser import ROOT, static_asset


def fixture(kind, field):
    state = config(kind)
    section = next(section for section in pt.SECCIONES[kind] if field in section[2])
    duration = pt.campo_plazo_total(kind)
    columns = pt.columnas(field, kind)
    state.update(datos={'tipo': kind, field: [], duration: '365'},
                 secciones={kind: [['generales', 'Datos generales', [duration]], [section[0], section[1], [field]]]},
                 etiquetas=pt.ETIQUETAS, tablas=[field], numericos=[duration],
                 columnas={kind: {field: columns}},
                 tablas_numeradas={kind: [field] if pt.tabla_numerada(field, kind) else []},
                 vista_editor={kind: {section[0]: ['{{' + field + '}}']}})
    with patch('continuidad_browser.config', return_value=state):
        return editor_html(kind, 'qa-editable-table'), columns, section[0]


def fill(row, values):
    for column, value in enumerate(values):
        row.locator('input,textarea').nth(column).fill(value)


def row_values(field, kind, second=False):
    if field == 'entregables_descripcion':
        return ['2' if second else '1', '2' if kind == 'EETT' else 'Informe de revisión',
                'Detalle de prueba con conexión ≥ 10 Mbps.', 'Mensual, durante los 365 días del servicio.']
    if field == 'penalidades_otras':
        return ['2' if second else '1', 'Retraso de prueba', 'Fórmula de prueba', 'Verificación documentada']
    description = 'Servicio de conexión y mantenimiento.\nIncluye soporte técnico y configuración.'
    return (['2' if second else '1', 'QA-02' if second else 'QA-01'] if kind == 'EETT' else ['2' if second else '1']) + ['3.75' if second else '2.5', description]


def exercise(page, table, kind, field, columns, width):
    rows = table.locator('tbody tr')
    expect(rows).to_have_count(1)
    fill(rows.first, row_values(field, kind))
    expect(table.locator('.de-field__error')).to_have_count(0)
    count = table.locator('.de-table-editor__count')
    expect(count).to_have_text('1 fila')
    table.get_by_role('button', name='Añadir fila', exact=True).click()
    expect(rows).to_have_count(2)
    expect(rows.nth(1).locator('input,textarea').first).to_be_focused()
    fill(rows.nth(1), row_values(field, kind, True))
    expect(count).to_have_text('2 filas')
    table.get_by_role('button', name='Quitar fila 1', exact=True).click()
    expect(rows).to_have_count(1)
    assert rows.first.locator('input,textarea').evaluate_all('nodes=>nodes.map(node=>node.value)') == row_values(field, kind, True)
    expect(rows.first.locator('input,textarea').first).to_be_focused()
    first = rows.first.locator('input').first
    first.fill('inválido')
    expect(first).to_have_attribute('aria-invalid', 'true')
    error_id = first.get_attribute('aria-describedby')
    expect(page.locator(f'#{error_id}')).to_be_visible()
    first.fill('2')
    expect(first).to_have_attribute('aria-invalid', 'false')
    if width == 390:
        expect(rows.first).to_have_css('display', 'grid')
        for label in columns:
            expect(rows.first.locator('.de-table-editor__mobile-label').filter(has_text=re.compile('^' + re.escape(label) + '$'))).to_be_visible()
    elif field.startswith('descripcion_'):
        assert rows.first.locator('textarea').first.bounding_box()['width'] > first.bounding_box()['width'] * 2
    assert table.evaluate('node=>node.scrollWidth <= node.clientWidth')
    bounds = table.bounding_box()
    assert bounds['x'] >= 0 and bounds['x'] + bounds['width'] <= width, bounds
    for control in table.locator('input,textarea,button').all():
        bounds = control.bounding_box()
        assert bounds['x'] >= 0 and bounds['x'] + bounds['width'] <= width, bounds


def check(browser, kind, field, width, output):
    page = browser.new_page(viewport={'width': width, 'height': 1100})
    html, columns, section = fixture(kind, field)
    server, errors = DeliveryServer(), []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.route('**/static/**', static_asset)
    page.route('**/__qa/table', lambda route: route.fulfill(body=html, content_type='text/html'))
    page.route('**/sesion/renovar', server.heartbeat)
    page.route('**/documentos-tecnicos/guardar', server.save)
    page.goto('http://127.0.0.1:5177/__qa/table', wait_until='networkidle')
    page.get_by_role('button', name='Ver todo', exact=True).click()
    table = page.locator(f'[data-field-key="{field}"] .de-table-editor')
    exercise(page, table, kind, field, columns, width)
    for theme in ['dark', 'light']:
        page.evaluate('theme => { document.documentElement.dataset.theme=theme; document.documentElement.dataset.effectiveTheme=theme; }', theme)
        add_button = table.get_by_role('button', name='Añadir fila', exact=True)
        add_button.hover()
        foreground, background = map(rgb, colors(add_button))
        assert contrast(foreground, background) >= 4.5, (theme, foreground, background, contrast(foreground, background))
        page.mouse.move(0, 0)
        table.screenshot(path=str(output / f'{kind}-{field}-{width}-{theme}.png'))
    page.get_by_role('button', name='Guardar borrador', exact=True).click()
    expect(page.get_by_text('Guardado QA', exact=True)).to_be_visible()
    assert server.saved[field] == [row_values(field, kind, True)]
    assert not errors, errors
    page.close()


def main():
    output = ROOT / 'tmp/editable-tables'
    output.mkdir(parents=True, exist_ok=True)
    cases = [('TDR', 'descripcion_servicio_items'), ('EETT', 'descripcion_bienes_items'),
             ('TDR', 'entregables_descripcion'), ('EETT', 'entregables_descripcion'), ('TDR', 'penalidades_otras')]
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for kind, field in cases:
            for width in [1440, 390]:
                check(browser, kind, field, width, output)
                print(f'{kind} {field} {width}px: editing, focus, removal, layout and save OK')
        browser.close()


if __name__ == '__main__':
    main()

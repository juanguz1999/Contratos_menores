"""Comprueba presentación y controles de los hallazgos con datos sintéticos."""
import json
from types import SimpleNamespace

from jinja2 import Environment, FileSystemLoader
from playwright.sync_api import expect, sync_playwright

from requerimientos_browser import ROOT, static_asset


def fixture():
    env = Environment(loader=FileSystemLoader(str(ROOT / 'app/templates')), autoescape=True)
    env.globals['static_version'] = lambda name: 'qa'
    panel = env.get_template('_revision_integral_ia.html').render(
        tdr=SimpleNamespace(id=7, tipo_documento='TDR'), ia_disponible=True, puede_revisar_ia=True)
    styles = ['app.css', 'ui-refinada.css', 'mobile.css', 'documento_detalle.css', 'design-system.css']
    links = ''.join(f'<link rel="stylesheet" href="/static/{name}">' for name in styles)
    return (f'<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width,initial-scale=1">{links}<body><main style="margin:0;padding:24px">'
            f'{panel}</main></body></html>')


def data():
    return {'estado': 'COMPLETA', 'paginas': 15, 'total_bloques': 10,
        'resumen': 'Se encontraron condiciones que conviene precisar antes de contratar.',
        'evaluado_por': 'Revisor de prueba', 'hallazgos': [
            {'tipo': 'Inconsistencia de capacidad de datos' if i == 0 else f'Condición por precisar {i}',
             'pagina': i + 1, 'severidad': ['alta', 'media', 'baja'][i % 3],
             'evidencia': 'Se exige una capacidad de 1 TB, pero también se indica que el servicio es ilimitado.',
             'explicacion': 'Las dos condiciones no definen el mismo alcance del servicio.',
             'sugerencia': 'Precisar la capacidad contratada y las condiciones aplicables al superar el límite.'}
            for i in range(12)]}


def main():
    salida = ROOT / 'tmp/hallazgos-diseno'
    salida.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for width in (1440, 390):
            for theme in ('light', 'dark'):
                page = browser.new_page(viewport={'width': width, 'height': 1100}, reduced_motion='reduce')
                errors = []
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.add_init_script(f'document.addEventListener("DOMContentLoaded",()=>{{document.documentElement.dataset.theme="{theme}";document.documentElement.dataset.effectiveTheme="{theme}"}})')
                page.route('**/static/**', static_asset)
                page.route('**/tdr-eett/7/revision-ia', lambda route: route.fulfill(
                    body=json.dumps(data()), content_type='application/json'))
                page.route('**/__qa/hallazgos', lambda route: route.fulfill(body=fixture(), content_type='text/html'))
                page.goto('http://127.0.0.1:5177/__qa/hallazgos', wait_until='networkidle')
                expect(page.locator('.dt-ai-hallazgo')).to_have_count(10)
                expect(page.locator('.dt-ai-summary-top')).to_have_text('15 páginas revisadas')
                expect(page.locator('[data-priority=todos] strong')).to_have_text('12')
                expect(page.locator('[data-revision-estado]')).not_to_be_visible()
                expect(page.locator('#revision-integral-titulo')).to_have_text('Hallazgos de IA')
                expect(page.get_by_text('RESULTADO DEL ANÁLISIS', exact=True)).to_have_count(0)
                expect(page.locator('.dt-ai-summary-detail')).not_to_have_attribute('open', '')
                expect(page.locator('.dt-ai-cuerpo').first).to_be_visible()
                toggle = page.get_by_role('button', name='Ocultar hallazgos', exact=True)
                toggle.click()
                expect(page.locator('[data-revision-resultados]')).not_to_be_visible()
                expect(page.get_by_role('button', name='Revisar con IA', exact=True)).to_be_visible()
                toggle = page.get_by_role('button', name='Mostrar hallazgos', exact=True)
                expect(toggle).to_have_attribute('aria-expanded', 'false')
                toggle.click()
                expect(page.locator('[data-revision-resultados]')).to_be_visible()
                assert page.locator('.dt-ai-hallazgo').first.evaluate(
                    'e => getComputedStyle(e).borderLeftWidth === getComputedStyle(e).borderRightWidth')
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.screenshot(path=str(salida / f'{width}-{theme}.png'), full_page=True, animations='disabled')
                page.get_by_role('button', name='Media · 4', exact=True).click()
                expect(page.locator('.dt-ai-hallazgo')).to_have_count(4)
                page.get_by_role('button', name='Todos · 12', exact=True).click()
                page.get_by_role('button', name='Mostrar 10 más').click()
                expect(page.locator('.dt-ai-hallazgo')).to_have_count(12)
                page.get_by_role('searchbox', name='Buscar en los hallazgos').fill('capacidad de datos')
                expect(page.locator('.dt-ai-hallazgo')).to_have_count(1)
                assert not errors, errors
                page.close()
        browser.close()
    print('Hallazgos: diseño, filtros, búsqueda y paginación correctos en móvil y escritorio, ambos temas.')


if __name__ == '__main__':
    main()

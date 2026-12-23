"""Asignaci?n de expedientes: formularios, pesta?as y tama?os con datos ficticios."""
import json
import mimetypes
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]


def main():
    estado = dict(defaultAnalyst=dict(id=None, version=0, available=False), filters=dict(q="", estado="", analista_id=""),
        pagination=dict(total_pages=1, page=1, total_items=1, per_page=20), tdr=[],
        stats=dict(total=1, unassigned=1, assigned=0, activeAnalysts=1, avgLoad=0),
        analysts=[dict(id=2, name="Analista de ejemplo", email="qa@example.invalid")],
        workload=[dict(name="Analista de ejemplo", email="qa@example.invalid", count=0)],
        statuses=[], returnUrl="/admin/asignaciones", cases=[dict(id=1, code="EXP-202600001",
        requisition="202600001", status="En preparaci?n", statusClass="warning", analystId=None, closed=False)])
    estilos = ''.join(f'<link rel="stylesheet" href="/static/{f}">' for f in
        ['app.css', 'design-system.css', 'mobile.css', 'vue/asignaciones.css'])
    documento = '<meta charset="utf-8">' + estilos + '<div id="asignaciones-vue"></div><script>document.getElementById("asignaciones-vue").dataset.state=JSON.stringify(' + json.dumps(estado) + ')</script><script type="module" src="/static/vue/asignaciones.js"></script>'
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        for width in (1440, 390):
            page = browser.new_page(viewport=dict(width=width, height=1100))
            errors = []
            page.on('pageerror', lambda err: errors.append(str(err)))
            def route(req):
                path = urlsplit(req.request.url).path
                if path.startswith('/static/'):
                    file = ROOT / 'app' / path.lstrip('/')
                    req.fulfill(path=str(file), content_type=mimetypes.guess_type(str(file))[0] or 'application/octet-stream') if file.is_file() else req.abort()
                else:
                    req.fulfill(body=documento, content_type='text/html')
            page.route('**/*', route)
            page.goto('https://example.invalid/admin/asignaciones#asignacion-expedientes', wait_until='networkidle')
            preferencia = page.locator('.asig-default')
            assert preferencia.locator('form').get_attribute('action') == '/admin/asignaciones/analista-predeterminado'
            preferencia.locator('select').select_option('2')
            form = page.locator('.asig-expediente-form')
            assert form.get_attribute('action') == '/admin/expedientes/1/asignar'
            assert form.get_attribute('method') == 'post'
            assert form.locator('input[name="motivo"]').is_visible()
            assert form.locator('input[name="motivo"]').get_attribute('required') is None
            assert form.locator('details').count() == 0
            form.locator('select[name="analista_id"]').select_option('2')
            assert not page.locator('.asig-carga:not(.asig-default)').evaluate('e=>e.open')
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.locator('#tab-revision-tdr').click()
            assert page.locator('#revision-tdr').is_visible()
            assert page.locator('.asig-revision-vacia').is_visible()
            texto = page.locator('#revision-tdr').inner_text()
            assert 'AL D\u00cdA' in texto
            assert 'pendientes de asignaci\u00f3n' in texto
            assert 'aparecer\u00e1n aqu\u00ed.' in texto
            assert '?' not in texto
            assert '\u2192' in page.locator('.asig-pendiente-enlace button').inner_text()
            assert page.locator('.asig-revision-vacia').bounding_box()['height'] < 240
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.screenshot(path=str(ROOT/'tmp'/f'asignaciones-revision-{width}.png'), full_page=True)
            page.locator('.asig-pendiente-enlace button').click()
            assert form.is_visible()
            page.locator('#tab-asignacion-expedientes').click()
            assert form.is_visible()
            assert not errors, errors
            page.screenshot(path=str(ROOT/'tmp'/f'asignaciones-nuevo-{width}.png'), full_page=True)
            page.close()
        browser.close()
    print('Asignaciones: m?vil y escritorio, pesta?as, selecci?n y formulario conservados.')


if __name__ == '__main__':
    main()

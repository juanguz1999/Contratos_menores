"""Verifica asignación y selección inicial usando el frontend compilado."""
import html
import json

from jinja2 import Environment, FileSystemLoader
from playwright.sync_api import expect, sync_playwright

from requerimientos_browser import ROOT, static_asset


def admin_fixture(todos=False):
    entorno = Environment(loader=FileSystemLoader(str(ROOT / "app/templates")), autoescape=True)
    entorno.globals["static_version"] = lambda name: "qa"
    apartados = [{"value": "apartado_ssoma", "label": "Seguridad y salud ocupacional", "level": 1,
                  "ancestors": []},
                 {"value": "apartado_personal", "label": "Personal", "level": 1, "ancestors": []},
                 {"value": "apartado_perfil", "label": "Personal › Perfil", "level": 3,
                  "ancestors": ["apartado_personal"]}]
    roles = [{"rol": "SSOMA", "nombre": "SSOMA"}, {"rol": "CONTABILIDAD", "nombre": "Contabilidad"}]
    panel = {tipo: {"apartados": apartados, "asignaciones": {"SSOMA": [] if todos else ["apartado_ssoma"]},
                   "especialidades": roles if tipo == "TDR" else roles[:1]}
             for tipo in ("TDR", "EETT")}
    contenido = entorno.get_template("admin/_secciones_revision.html").render(
        secciones_revision=panel, especialidades_revision=[{"rol": "SSOMA", "nombre": "SSOMA"},
            {"rol": "CONTABILIDAD", "nombre": "Contabilidad"}])
    styles = ["app.css", "ui-refinada.css", "mobile.css", "design-system.css", "secciones_revision.css"]
    links = ''.join(f'<link rel="stylesheet" href="/static/{name}">' for name in styles)
    return (f'<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width, initial-scale=1">{links}<body>'
            f'<main style="margin:0;padding:24px">{contenido}</main></body></html>')


def revisor_fixture(todos=False):
    state = {"id": 1, "canReview": True, "manualWord": True, "reviewRole": "SSOMA",
             "version": 1, "edition": 1,
             "fields": [{"value": "apartado_ssoma", "label": "Seguridad y salud ocupacional"}]}
    if todos:
        state["manualWord"] = False
        state["fields"] = [{"value": "general", "label": "Documento en general"},
                           {"value": "apartado_ssoma", "label": "Seguridad y salud ocupacional"},
                           {"value": "apartado_perfil", "label": "Personal › Personal clave › Perfil"}]
    payload = html.escape(json.dumps(state), quote=True)
    styles = ['app.css', 'ui-refinada.css', 'mobile.css', 'documento_detalle.css',
              'vue/documento_detalle.css', 'design-system.css']
    links = ''.join(f'<link rel="stylesheet" href="/static/{name}">' for name in styles)
    return (f'<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width, initial-scale=1">{links}<body><main style="margin:0;padding:16px">'
            f'<div class="dv-documento"><div id="documento-acciones-vue" data-state="{payload}"></div></div>'
            '<script type="module" src="/static/vue/documento_detalle.js"></script></main></body></html>')


def comprobar_admin(page):
    page.goto("http://127.0.0.1:5177/__qa/secciones/admin")
    expect(page.locator('.sr-eyebrow')).to_have_text("Permisos de revisión")
    expect(page.locator('.sr-card-heading h3').first).to_have_text("Servicios y consultorías")
    form = page.locator('[data-secciones-revision]').first
    expect(form.locator('[name=rol] option')).to_have_count(3)
    expect(page.locator('[data-secciones-revision]').nth(1).locator('[name=rol] option')).to_have_count(2)
    expect(form.get_by_role("button")).to_be_disabled()
    form.locator('[name=rol]').select_option("SSOMA")
    expect(form.locator('[data-todos]')).not_to_be_checked()
    expect(form.locator('[value=apartado_ssoma]')).to_be_checked()
    expect(form.locator('[value=apartado_perfil]')).not_to_be_checked()
    expect(form.locator('[value=apartado_perfil]').locator('..').locator('.sr-item-label')).to_have_text("Perfil")
    search = form.get_by_role("searchbox")
    search.fill("perfil")
    expect(form.locator('[data-apartado]:visible')).to_have_count(2)
    search.fill("")
    form.locator('[value=apartado_perfil]').check()
    page.evaluate("""document.querySelector('[data-secciones-revision]').addEventListener('submit', e => {
        e.preventDefault(); window.qaData = Array.from(new FormData(e.target).entries());
    })""")
    form.get_by_role("button").click()
    data = page.evaluate("window.qaData")
    assert ["rol", "SSOMA"] in data and ["secciones", "apartado_perfil"] in data
    form.locator('[name=rol]').select_option("CONTABILIDAD")
    expect(form.locator('[data-todos]')).to_be_checked()
    expect(form.locator('[value=apartado_ssoma]')).to_be_disabled()
    form.locator('[data-todos]').uncheck()
    form.get_by_role("button").click()
    expect(form.locator('[data-secciones-estado]')).to_contain_text("Seleccione al menos un apartado")
    form.locator('[value=apartado_personal]').check()
    expect(form.locator('[value=apartado_perfil]')).to_be_disabled()
    expect(form.locator('[data-seleccion-cantidad]')).to_have_text("2 habilitados")
    expect(form.locator('.sr-included:visible')).to_have_count(1)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')


def comprobar_revisor(page):
    page.goto("http://127.0.0.1:5177/__qa/secciones/revisor")
    page.get_by_role("button", name="Hay algo que corregir").click()
    expect(page.get_by_role("combobox", name="Campo de la observación")).to_contain_text("Seguridad y salud ocupacional")
    expect(page.locator('select[name=campo]')).to_have_value("apartado_ssoma")
    expect(page.locator('[name=campo] option')).to_have_count(1)
    page.get_by_label("Detalle o corrección solicitada").fill("Actualizar la cláusula asignada")
    page.evaluate("""document.querySelector('[data-revision-documento]').addEventListener('submit', e => {
        e.preventDefault(); window.qaData = Object.fromEntries(new FormData(e.target, e.submitter));
    })""")
    page.get_by_role("button", name="Registrar observación", exact=True).click()
    assert page.evaluate("window.qaData.campo") == "apartado_ssoma"


def comprobar_guardado(page):
    page.goto("http://127.0.0.1:5177/__qa/secciones/admin?revision_tipo=TDR&revision_rol=SSOMA&todos=1")
    form = page.locator('[data-secciones-revision]').first
    expect(form.locator('[name=rol]')).to_have_value("SSOMA")
    expect(form.locator('[data-todos]')).to_be_checked()
    expect(form.locator('[data-todos-resumen]')).to_be_visible()
    expect(form.locator('[data-secciones-estado]')).to_have_text("Guardado: todo el documento.")
    page.reload()
    expect(form.locator('[name=rol]')).to_have_value("SSOMA")
    expect(form.locator('[data-secciones-estado]')).to_have_text("Guardado: todo el documento.")


def comprobar_selector_todo_documento(page):
    page.goto("http://127.0.0.1:5177/__qa/secciones/revisor?todos=1")
    page.get_by_role("button", name="Hay algo que corregir").click()
    selector = page.get_by_role("combobox", name="Campo de la observación")
    expect(selector).to_be_visible()
    selector.click()
    expect(page.get_by_role('option')).to_have_count(3)
    expect(page.locator('.da-level-3')).to_have_count(1)
    page.get_by_placeholder('Buscar título o subtítulo…').fill('Perfil')
    expect(page.get_by_role('option')).to_have_count(1)
    output = ROOT / 'tmp/secciones-revision'
    page.screenshot(path=str(output / f"selector-{page.viewport_size['width']}.png"), full_page=True)
    page.get_by_role('option', name='Perfil', exact=False).click()
    expect(page.locator('select[name=campo]')).to_have_value("apartado_perfil")
    page.get_by_label("Detalle o corrección solicitada").fill("Corregir el perfil solicitado")
    page.evaluate("""document.querySelector('[data-revision-documento]').addEventListener('submit', e => {
        e.preventDefault(); window.qaData = Object.fromEntries(new FormData(e.target, e.submitter));
    })""")
    page.get_by_role("button", name="Registrar observación", exact=True).click()
    assert page.evaluate("window.qaData.campo") == "apartado_perfil"


def main():
    output = ROOT / "tmp/secciones-revision"
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        for width in (1440, 390):
            page = browser.new_page(viewport={"width": width, "height": 1000})
            errores = []
            page.on("pageerror", lambda error: errores.append(str(error)))
            page.route("**/static/**", static_asset)
            page.route("**/__qa/secciones/*", lambda route: route.fulfill(content_type="text/html",
                body=admin_fixture("todos=1" in route.request.url)
                if "/admin" in route.request.url else revisor_fixture("todos=1" in route.request.url)))
            comprobar_admin(page)
            page.screenshot(path=str(output / f"administracion-{width}.png"), full_page=True)
            comprobar_revisor(page)
            comprobar_guardado(page)
            comprobar_selector_todo_documento(page)
            assert not errores, errores
            page.close()
        browser.close()
    print("Asignación por especialidad y observación autorizada: correctas en escritorio y móvil.")


if __name__ == "__main__":
    main()

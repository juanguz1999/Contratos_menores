"""Prueba local del editor Vue compilado; no utiliza cuentas ni documentos reales."""

import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs

from playwright.sync_api import expect, sync_playwright
from requerimientos_browser import ROOT, static_asset


def config(tipo):
    empty = {"TDR": {}, "EETT": {}}
    return {"autor_id": 7, "datos": {"tipo": tipo, "denominacion": "", "finalidad_publica": ""},
            "tid": None, "edicion": 0, "clave": "clave-de-idempotencia-sintetica",
            "secciones": {kind: [["generales", "Datos generales", ["denominacion"]],
                                   ["finalidad", "Finalidad pública", ["finalidad_publica"]]] for kind in empty},
            "etiquetas": {"denominacion": "Denominación", "finalidad_publica": "Finalidad pública"},
            "tablas": [], "cortos": ["denominacion"], "numericos": [], "columnas": empty,
            "areas": [], "jefes": [], "revision": {kind: {"dias": 2, "revisar_ssoma": False} for kind in empty},
            "clausulas": {"TDR": [], "EETT": []}, "firma_roles": [], "textos_fijos": empty,
            "vista_editor": empty, "tablas_fijas": empty, "marcadores": empty, "tablas_numeradas": empty,
            "completado_ia_habilitado": False, "ia_disponible": False}


def editor_html(tipo, key):
    data = config(tipo)
    data['clave'] = key
    payload = json.dumps(data, ensure_ascii=False)
    return f"""<!doctype html><html lang="es"><meta charset="utf-8">
      <meta name="viewport" content="width=device-width,initial-scale=1">
      <link rel="stylesheet" href="/static/app.css">
      <link rel="stylesheet" href="/static/editor_documentos_vue.css">
      <link rel="stylesheet" href="/static/vue/documento_editor.css">
      <link rel="stylesheet" href="/static/design-system.css">
      <body data-usuario="persona-sintetica"><main style="margin:0;padding:16px">
      <div id="documento-editor-vue"></div>
      <script type="application/json" id="documento-editor-config">{payload}</script></main>
      <script src="/static/session_activity.js"></script><script src="/static/ui.js"></script>
      <script type="module" src="/static/vue/documento_editor.js"></script></body></html>"""


class Server:
    def __init__(self):
        self.now = 1700000000
        self.start = self.now
        self.expired = False
        self.posts = []
        self.heartbeats = 0
        self.renders = 0

    def editor(self, route, tipo):
        self.renders += 1
        route.fulfill(body=editor_html(tipo, f"clave-sintetica-pagina-{self.renders}"), content_type="text/html")

    def heartbeat(self, route):
        self.heartbeats += 1
        state = {"usuario": 7, "inicio": self.start, "ahora": self.now,
                 "absoluta": self.start + 8 * 3600, "inactividad": self.now + 1800}
        route.fulfill(status=401 if self.expired else 200, json=state)

    def save(self, route):
        self.posts.append(parse_qs(route.request.post_data))
        route.fulfill(body="<p>Guardado QA</p>", content_type="text/html")


def write_and_work(page, server):
    title = page.locator('[name="denominacion"]')
    title.fill("Documento de prueba de continuidad")
    rich = page.locator('.tiptap[contenteditable="true"]').first
    rich.fill("Texto recuperable con formato")
    rich.press("Control+a"); rich.press("Control+b"); rich.press("ArrowRight")
    expected = page.locator('[name="finalidad_publica"]').input_value()
    assert "**" in expected, expected
    page.clock.fast_forward(500)
    for _ in range(4):
        server.now += 300
        page.clock.fast_forward(300000)
        previous = server.heartbeats
        title.press("End")
        page.wait_for_function("() => !document.querySelector('.amsac-sesion.vencida')")
        page.wait_for_timeout(50)
        assert server.heartbeats > previous, "La escritura no renovó la sesión"
    assert "/__qa/editor" in page.url
    assert not page.locator('.amsac-sesion.vencida').count()
    return expected


def expire_and_restore(page, server, expected, output, tipo):
    original_key = page.locator('[name="clave"]').input_value()
    server.expired = True
    page.get_by_role("button", name="Guardar borrador", exact=True).click()
    expect(page.locator('.de-alert')).to_contain_text("Su sesión venció")
    assert not server.posts, "No se debe abandonar el editor con la sesión vencida"
    assert page.locator('[name="finalidad_publica"]').input_value() == expected
    page.reload(wait_until="networkidle")
    page.get_by_role("button", name="Recuperar lo escrito").click()
    expect(page.locator('[name="denominacion"]')).to_have_value("Documento de prueba de continuidad")
    expect(page.locator('[name="finalidad_publica"]')).to_have_value(expected)
    expect(page.locator('[name="clave"]')).to_have_value(original_key)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.screenshot(path=str(output / f"recuperado-{tipo}.png"), full_page=True, animations="disabled")
    server.expired = False
    server.start = server.now
    page.get_by_role("button", name="Guardar borrador", exact=True).click()
    expect(page.get_by_text("Guardado QA", exact=True)).to_be_visible()
    assert server.posts[0]["finalidad_publica"] == [expected]
    assert server.posts[0]["tipo"] == [tipo]
    assert server.posts[0]["clave"] == [original_key]


def main():
    output = ROOT / "tmp/continuidad-editor"
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        for tipo, width in (("TDR", 390), ("EETT", 1400)):
            context = browser.new_context(viewport={"width": width, "height": 1100})
            page = context.new_page()
            server = Server()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("dialog", lambda dialog: dialog.accept())
            page.clock.install(time=datetime.fromtimestamp(server.now, timezone.utc))
            page.route("**/static/**", static_asset)
            page.route("**/__qa/editor", lambda route: server.editor(route, tipo))
            page.route("**/sesion/renovar", server.heartbeat)
            page.route("**/documentos-tecnicos/guardar", server.save)
            page.goto("http://127.0.0.1:5177/__qa/editor", wait_until="networkidle")
            page.locator('.de-app').wait_for()
            expected = write_and_work(page, server)
            expire_and_restore(page, server, expected, output, tipo)
            assert not errors, errors
            context.close()
            print(f"{tipo}: 20 minutos de actividad, vencimiento, recuperación enriquecida y reenvío correctos")
        browser.close()


if __name__ == "__main__":
    main()

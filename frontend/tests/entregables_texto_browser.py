"""Plazos descriptivos: editor compilado, envío real del formulario y servicio."""
import sys
import time
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qsl

from playwright.sync_api import expect, sync_playwright
from starlette.datastructures import FormData

from continuidad_browser import Server, config, editor_html
from requerimientos_browser import ROOT, static_asset

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from app.services import documentos_tecnicos as dt, plantillas_tecnicas as pt

CAMPO = "entregables_descripcion"
PLAZOS = ("Dentro de 15 días calendario de culminada la implementación.",
          "Mensual, durante los 365 días del servicio.")


def configuration(tipo):
    result = config(tipo)
    plazo = pt.campo_plazo_total(tipo)
    result.update(datos={"tipo": tipo, plazo: "365", CAMPO: []},
                  secciones={tipo: [["generales", "Datos generales", [plazo]],
                                    ["entregables", "Entregables", [CAMPO]]]},
                  etiquetas=pt.ETIQUETAS, tablas=[CAMPO], numericos=list(pt.NUMERICOS),
                  columnas={tipo: {CAMPO: pt.columnas(CAMPO, tipo)}},
                  tablas_numeradas={tipo: [CAMPO]},
                  marcadores={tipo: pt.campos_por_marcador(tipo)},
                  vista_editor={tipo: {"entregables": ["{{FILA_ENTREGABLE}}"]}})
    return result


class DeliveryServer(Server):
    def __init__(self):
        super().__init__()
        self.now = self.start = int(time.time())
        self.saved = None

    def save(self, route):
        self.saved = dt.recoger(FormData(parse_qsl(route.request.post_data, keep_blank_values=True)))
        route.fulfill(body="<p>Guardado QA</p>", content_type="text/html")


def comprobar(page, tipo, width, output):
    with patch("continuidad_browser.config", return_value=configuration(tipo)):
        html = editor_html(tipo, "clave-sintetica-entregables")
    server, errors = DeliveryServer(), []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("dialog", lambda dialog: dialog.accept())
    page.route("**/static/**", static_asset)
    page.route("**/sesion/renovar", server.heartbeat)
    page.route("**/documentos-tecnicos/guardar", server.save)
    page.route("**/__qa/entregables", lambda route: route.fulfill(body=html, content_type="text/html"))
    page.set_viewport_size({"width": width, "height": 1100})
    page.goto("http://127.0.0.1:5177/__qa/entregables", wait_until="networkidle")
    page.locator('.de-steps button').nth(2).click()
    section = page.locator('#sec-entregables')
    for index, plazo in enumerate(PLAZOS):
        if index:
            section.get_by_role('button', name="Añadir fila").click()
        row = section.locator('.de-table-wrap tbody tr').nth(index)
        values = [str(index + 1), "1" if tipo == "EETT" else "Informe de prueba", "Detalle del entregable", plazo]
        for column, value in enumerate(values):
            row.locator('input, textarea').nth(column).fill(value)
    expect(section.locator('.de-field__error')).to_have_count(0)
    for plazo in PLAZOS:
        expect(section.locator('.de-preview-table')).to_contain_text(plazo)
    section.screenshot(path=str(output / f"entregables-{tipo}-{width}.png"))
    page.get_by_role('button', name="Guardar borrador", exact=True).click()
    expect(page.get_by_text("Guardado QA", exact=True)).to_be_visible()
    assert [row[-1] for row in server.saved[CAMPO]] == list(PLAZOS)
    assert not errors, errors
    print(f"{tipo} {width}px: plazos de texto sin errores, vista previa y guardado por servicio correctos")


def main():
    output = ROOT / "tmp/entregables-texto"
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        for tipo, width in (("TDR", 1400), ("TDR", 390), ("EETT", 1400)):
            context = browser.new_context()
            comprobar(context.new_page(), tipo, width, output)
            context.close()
        browser.close()


if __name__ == "__main__":
    main()

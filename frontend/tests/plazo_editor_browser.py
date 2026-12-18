"""El plazo general aparece en el editor compilado sin llamar a la IA."""
import sys
import time
import re
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from continuidad_browser import config, editor_html
from requerimientos_browser import ROOT, static_asset

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from app.services import plantillas_tecnicas as pt


def datos_editor(tipo):
    datos = config(tipo)
    datos["datos"] = {"tipo": tipo, **{campo: "" for campo in pt.CLAVES_POR_TIPO[tipo]
                                      if campo not in pt.TABLAS}}
    datos["secciones"] = {tipo: [seccion for seccion in pt.SECCIONES[tipo]
                                 if seccion[0] in {"generales", "lugar"}]}
    datos.update(etiquetas=pt.ETIQUETAS, cortos=list(pt.CORTOS), numericos=list(pt.NUMERICOS),
                 vista_editor={tipo: pt.vista_editor_por_seccion(tipo)},
                 marcadores={tipo: pt.campos_por_marcador(tipo)})
    return datos


def comprobar_frases(page, tipo):
    lugar = page.locator('[data-field-key="lugar_ejecucion"] .tiptap')
    lugar.fill("Dirección LUGARQA")
    inicio = "inicio_plazo" if tipo == "TDR" else "plazo_entrega_detalle"
    page.locator(f'[data-field-key="{inicio}"] .tiptap').fill("el día siguiente de notificada la orden INICIOQA")
    if tipo == "TDR":
        page.locator('[data-field-key="plazo_minimo"] .tiptap').fill("según el plazo indicado")
    preview = page.locator('#sec-lugar .de-live-preview')
    expect(preview.locator('.de-live-preview__entry')).to_have_count(0)
    expect(preview.locator('.de-live-preview__inline').filter(has_text="LUGARQA")).to_be_visible()
    expect(preview.locator('.de-live-preview__inline').filter(has_text="INICIOQA")).to_be_visible()
    expect(preview).not_to_contain_text("[[p:")
    assert '[[p:a=left]]' in page.locator('[name="lugar_ejecucion"]').input_value()
    for alignment, action in (("justify", "Justificar"), ("right", "Alinear a la derecha")):
        lugar.locator('p').first.click()
        lugar.press('End')
        page.locator('[data-field-key="lugar_ejecucion"]').get_by_role('button', name=action, exact=True).click()
        expect(page.locator('[name="lugar_ejecucion"]')).to_have_value(re.compile(r'\[\[p:a=' + alignment))
        line = preview.locator('.de-live-preview__line').filter(has_text="LUGARQA")
        expect(line).to_have_css('text-align', alignment)
        expect(preview.locator('.de-live-preview__entry')).to_have_count(0)
    page.locator('[data-field-key="lugar_ejecucion"]').get_by_role('button', name="Alinear a la izquierda", exact=True).click()


def comprobar(page, tipo, width, output):
    data = datos_editor(tipo)
    with patch("continuidad_browser.config", return_value=data):
        html = editor_html(tipo, "clave-sintetica-plazo")
    errors, ai_calls = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("dialog", lambda dialog: dialog.accept())
    page.route("**/static/**", static_asset)
    now = int(time.time())
    page.route("**/sesion/renovar", lambda route: route.fulfill(json={
        "usuario": 7, "inicio": now, "ahora": now, "absoluta": now + 28800, "inactividad": now + 1800}))
    page.route("**/documentos-tecnicos/ia/completar", lambda route: ai_calls.append(route.request.url))
    page.route("**/__qa/plazo", lambda route: route.fulfill(body=html, content_type="text/html"))
    page.set_viewport_size({"width": width, "height": 1100})
    page.goto("http://127.0.0.1:5177/__qa/plazo", wait_until="networkidle")
    plazo = page.locator(f'[name="{pt.campo_plazo_total(tipo)}"]')
    plazo.fill("365")
    page.locator('.de-steps button').nth(2).click()
    preview = page.locator('#sec-lugar .de-live-preview')
    expect(preview.locator('mark[title*="Plazo"]')).to_have_text("365")
    expect(preview).not_to_contain_text("Dato por completar")
    comprobar_frases(page, tipo)
    page.screenshot(path=str(output / f"plazo-{tipo}-{width}.png"), full_page=True)
    page.locator('.de-steps button').first.click()
    plazo.fill("730")
    page.locator('.de-steps button').nth(2).click()
    expect(preview.locator('mark[title*="Plazo"]')).to_have_text("730")
    assert not ai_calls, ai_calls
    assert not errors, errors
    print(f"{tipo} {width}px: plazo 365 -> 730 actualizado sin IA; sin errores JavaScript")


def main():
    output = ROOT / "tmp/plazo-editor"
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

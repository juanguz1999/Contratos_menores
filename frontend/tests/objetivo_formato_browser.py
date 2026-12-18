"""Compara párrafos del objetivo en el editor y la vista previa reales."""
import json
import re
import time
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright
from continuidad_browser import config, editor_html
from requerimientos_browser import ROOT, static_asset

FIXTURE = json.loads((ROOT / "tests/fixtures/objetivo_formato.json").read_text(encoding="utf-8"))


def configuration(tipo):
    result = config(tipo)
    result.update(datos={"tipo": tipo, **FIXTURE},
                  secciones={tipo: [["objetivo", "Objetivo de la contratación", ["objetivo"]]]},
                  etiquetas={"objetivo": "Objetivo de la contratación"},
                  vista_editor={tipo: {"objetivo": ["{{r objetivo}}"]}})
    return result


def parrafos(locator):
    return locator.evaluate("""el => [...el.querySelectorAll('p,h3')].map(p => ({
        text: p.textContent, align: getComputedStyle(p).textAlign,
        height: p.getBoundingClientRect().height,
        bold: [...p.querySelectorAll('strong')].map(s => s.textContent)
    }))""")


def comprobar(page, tipo, width, theme, output):
    with patch("continuidad_browser.config", return_value=configuration(tipo)):
        html = editor_html(tipo, "clave-sintetica-objetivo")
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("dialog", lambda dialog: dialog.accept())
    page.route("**/static/**", static_asset)
    now = int(time.time())
    page.route("**/sesion/renovar", lambda route: route.fulfill(json={
        "usuario": 7, "inicio": now, "ahora": now, "absoluta": now + 28800, "inactividad": now + 1800}))
    page.route("**/__qa/objetivo", lambda route: route.fulfill(body=html, content_type="text/html"))
    page.set_viewport_size({"width": width, "height": 1100})
    page.goto("http://127.0.0.1:5177/__qa/objetivo", wait_until="networkidle")
    page.evaluate("theme=>{document.documentElement.dataset.theme=theme;document.documentElement.dataset.effectiveTheme=theme}", theme)
    editor = page.locator('[data-field-key="objetivo"] .tiptap')
    preview = page.locator('#sec-objetivo .de-formatted')
    expect(editor.locator('p')).to_have_count(7)
    expect(preview.locator('p')).to_have_count(7)
    for paragraphs in (parrafos(editor), parrafos(preview)):
        assert len(paragraphs) == 7
        assert paragraphs[2]['text'] == '' and paragraphs[2]['height'] > 0
        assert [p['align'] for p in paragraphs] == ['left'] + ['justify'] * 6
        assert paragraphs[0]['bold'] == ['2.1 OBJETIVO GENERAL']
        assert paragraphs[3]['bold'] == ['2.2 OBJETIVO ESPECIFICO']
    assert [p['text'] for p in parrafos(editor)] == [p['text'] for p in parrafos(preview)]
    expect(preview.locator('ul li')).to_have_count(2)
    # Una edición no debe eliminar el párrafo en blanco intermedio.
    editor.locator('p').nth(4).click()
    editor.press('End'); editor.press('!')
    expect(preview.locator('p').nth(4)).to_contain_text('!')
    saved = page.locator('[name="objetivo"]').input_value()
    plain = [re.sub(r'^\[\[p:[^]]+\]\]', '', line).strip() for line in saved.splitlines()]
    assert len(plain) == 7 and plain[2] == ''
    assert parrafos(preview)[2]['height'] > 0
    for locator in (editor, preview):
        rendered = parrafos(locator)
        # Tiptap añade un párrafo vacío de escritura al final de una lista.
        assert all(not p['text'] for p in rendered[7:])
        paragraphs = rendered[:7]
        assert paragraphs[0]['bold'] == ['2.1 OBJETIVO GENERAL']
        assert paragraphs[3]['bold'] == ['2.2 OBJETIVO ESPECIFICO']
        assert [p['align'] for i, p in enumerate(paragraphs) if i != 2] == ['left'] + ['justify'] * 5
    assert not errors, errors
    page.locator('#sec-objetivo').screenshot(path=str(output / f"objetivo-{tipo}-{width}-{theme}.png"))
    print(f"{tipo} {width}px {theme}: texto, separación, alineación, negritas y viñetas conservados")


def main():
    output = ROOT / "tmp/objetivo-formato"
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        for tipo, width, theme in (("TDR", 1700, "light"), ("TDR", 390, "light"),
                                   ("TDR", 1400, "dark"), ("EETT", 1400, "light")):
            context = browser.new_context()
            comprobar(context.new_page(), tipo, width, theme, output)
            context.close()
        browser.close()


if __name__ == "__main__":
    main()

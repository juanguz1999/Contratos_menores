from pathlib import Path

from playwright.sync_api import sync_playwright


def test_cabeceras_de_pestanas_comparten_estilo_del_resumen():
    css = (Path(__file__).resolve().parents[1] / "app/static/expediente_detalle.css").read_text(encoding="utf-8")
    for tab, heading in (
        ("aprobacion", ".exp-approval__header h2"),
        ("proveedores", ".exp-providers-intro h2"),
        ("ficha", ".exp-budget__head h2"),
        ("orden", ".exp-budget__head h2"),
        ("seleccion", "#seccion-seleccion > h3"),
        ("historial", ".exp-history-vue__heading h3"),
    ):
        assert f"#tab-{tab} {heading}" in css


def test_pestana_proveedores_sin_borde_vertical_de_tarjeta():
    root = Path(__file__).resolve().parents[1]
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page()
        page.set_content(
            '<div id="tab-proveedores"><article class="exp-participants__card">'
            'Proveedor de prueba</article></div>'
        )
        for name in ("app.css", "expediente_detalle.css", "vue/expediente_resumen.css"):
            page.add_style_tag(content=(root / "app/static" / name).read_text(encoding="utf-8"))
        assert page.locator("#tab-proveedores").evaluate(
            "element => getComputedStyle(element).borderLeftWidth"
        ) == "0px"
        assert page.locator(".exp-participants__card").evaluate(
            "element => getComputedStyle(element).borderLeftWidth"
        ) == "1px"
        browser.close()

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


def test_avisos_de_las_pestanas_tienen_borde_uniforme():
    root = Path(__file__).resolve().parents[1]
    ids = ("resumen", "aprobacion", "proveedores", "seleccion", "ficha", "orden")
    panels = "".join(
        f'<section id="tab-{tab}" class="tab-panel">'
        '<div class="alert-box warning">Aviso</div>'
        '<div class="notice success">Completado</div></section>'
        for tab in ids
    )
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        page = browser.new_page()
        page.set_content('<main><div id="expediente-cabecera-vue"></div>' + panels + '</main>')
        for name in ("app.css", "expediente_detalle.css", "design-system.css"):
            page.add_style_tag(content=(root / "app/static" / name).read_text(encoding="utf-8-sig"))
        for theme in ("light", "dark"):
            page.evaluate("(theme) => document.documentElement.dataset.effectiveTheme = theme", theme)
            assert page.locator(".tab-panel :is(.notice, .alert-box)").evaluate_all(
                """elements => elements.every(element => {
                    const style = getComputedStyle(element);
                    return style.borderLeftWidth === '1px' &&
                        style.borderLeftColor === style.borderRightColor;
                })"""
            )
        browser.close()


def test_historial_se_consulta_desde_resumen_y_no_ocupa_una_pestana():
    from html import unescape

    from jinja2 import Environment, FileSystemLoader

    templates = Path(__file__).resolve().parents[1] / "app/templates"
    env = Environment(loader=FileSystemLoader(templates))
    nav = unescape(env.get_template("_detalle_pestanas_nav.html").render(tab_inicial="resumen"))
    assert '"key": "historial"' not in nav
    assert nav.count('"key":') == 6
    detalle = (templates / "detalle.html").read_text(encoding="utf-8-sig")
    resumen = detalle.split('id="tab-resumen"', 1)[1].split('id="tab-aprobacion"', 1)[0]
    assert '<details id="tab-historial"' in resumen
    assert 'id="expediente-historial-vue"' in resumen

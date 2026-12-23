"""Evita que el aviso del siguiente firmante quede pegado a la revisión."""
from pathlib import Path
from playwright.sync_api import sync_playwright


def test_aviso_firma_conserva_separacion_del_bloque_siguiente():
    raiz = Path(__file__).resolve().parents[1]
    css = (raiz / "app/static/tdr_detalle_unificado.css").read_text(encoding="utf-8")
    with sync_playwright() as motor:
        navegador = motor.chromium.launch(channel="msedge", headless=True)
        for ancho in (1200, 390):
            pagina = navegador.new_page(viewport={"width": ancho, "height": 400})
            pagina.set_content('<style>' + css + '</style><div class="tdrd-firma-siguiente">'
                'Pendiente de firma</div><section id="revision">Revisión completada</section>')
            aviso = pagina.locator(".tdrd-firma-siguiente").bounding_box()
            revision = pagina.locator("#revision").bounding_box()
            assert revision["y"] - (aviso["y"] + aviso["height"]) >= 16
            pagina.close()
        navegador.close()

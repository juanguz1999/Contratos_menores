"""Comprueba la presentación con datos ficticios, sin validar ni enviar documentos."""
from pathlib import Path
from jinja2 import Environment, FileSystemLoader
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]


def contenido():
    entorno = Environment(loader=FileSystemLoader(ROOT / "app/templates"), autoescape=True)
    personas = [dict(numero=i, firmante=nombre, estado="Válido", fecha="22/12/2026 14:23",
        vigencia="15/03/2024 – 14/03/2028", cadena=["Certificado de ejemplo", "Entidad certificadora"],
        formato="PAdES", algoritmo="SHA-256", notas=[], errores=[], advertencias=[])
        for i, nombre in enumerate(["PERSONA DE EJEMPLO CON NOMBRE LARGO DEL ÁREA USUARIA", "RESPONSABLE DE JEFATURA DE EJEMPLO"], 1)]
    panel = entorno.get_template("_firma_panel.html").render(estado="VALIDA",
        firma=dict(resumen="2 de 2 firmas válidas. La integridad del documento se mantiene.",
            explicacion=None, firmas=personas, observaciones=["Todas las firmas son válidas."],
            fuente="FIRMA_PERU_WEB", fecha_validacion="22/12/2026 14:26"),
        hash_sha256="huella-de-ejemplo", doc_titulo=None, es_anexo=False, revalidar_url="/ejemplo")
    css = "\n".join((ROOT / "app/static" / f).read_text(encoding="utf-8") for f in
                    ["app.css", "tdr_detalle_unificado.css"])
    return '<meta charset="utf-8"><style>' + css + '</style><div class="tdrd-layout" style="padding:20px">' + panel + '</div>'


def main():
    with sync_playwright() as motor:
        navegador = motor.chromium.launch(channel="msedge", headless=True)
        for ancho in (1400, 390):
            pagina = navegador.new_page(viewport=dict(width=ancho, height=750))
            pagina.set_content(contenido())
            assert pagina.locator("details[open]").count() == 0
            pagina.locator(".firma-tecnico>summary").click()
            assert pagina.locator(".firma-lista-detalle>li").count() == 2
            assert pagina.locator(".firma-certificado[open]").count() == 0
            assert pagina.evaluate("document.documentElement.scrollWidth<=innerWidth")
            columnas = pagina.locator(".firma-lista-detalle").evaluate("e=>getComputedStyle(e).gridTemplateColumns.split(' ').length")
            assert columnas == (2 if ancho == 1400 else 1)
            pagina.locator(".firma-certificado>summary").first.click()
            assert pagina.locator(".firma-certificado[open]").count() == 1
            pagina.locator(".firma-certificado>summary").first.click()
            assert pagina.locator("form").get_attribute("method") == "post"
            pagina.screenshot(path=str(ROOT / "tmp" / f"firma-panel-ejecutivo-{ancho}.png"), full_page=True)
            pagina.close()
        navegador.close()
    print("Panel: nombres largos, escritorio y móvil, despliegues y formulario correctos.")


if __name__ == "__main__":
    main()

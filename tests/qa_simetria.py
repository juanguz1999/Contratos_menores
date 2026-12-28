"""Audita desbordes y alineación de las vistas principales con Edge.

Usa la transacción aislada de las pruebas de integración; no guarda datos.
Ejecutar: .venv/Scripts/python.exe -B tests/qa_simetria.py
"""
from __future__ import annotations

import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_humo import Humo, PANTALLAS  # noqa: E402
from app.routes.web import templates  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "app" / "static"


def main():
    fixture = Humo("test_pantallas_por_rol")
    fixture.setUp()
    try:
        ruta_elegida = next((arg.split("=", 1)[1] for arg in sys.argv if arg.startswith("--route=")), None)
        rol_prueba = "ANALISTA_COMPRAS" if ruta_elegida == "/firmas" else "ADMINISTRADOR"
        correo = next((arg.split("=", 1)[1] for arg in sys.argv if arg.startswith("--as-email=")), None) or fixture.correo_con_rol(rol_prueba)
        assert correo, "No hay una cuenta administradora de prueba"
        client = fixture.cliente(correo)
        pages = {}
        covered_templates = set()
        extra = ["/tdr-eett/nuevo", "/directorio-proveedores", "/directorio-proveedores/nuevo", "/mi-sello", "/presupuesto"]
        for table, column, patterns in (
            ("TdrFirmado", "TdrFirmadoId", ("/tdr-eett/{id}",)),
            ("Expediente", "ExpedienteId", ("/expedientes/{id}", "/expedientes/{id}/revision")),
        ):
            row = fixture.sql(f"SELECT TOP 1 {column} FROM cm.{table} ORDER BY {column} DESC").first()
            if row:
                extra.extend(pattern.format(id=row[0]) for pattern in patterns)
        structured = fixture.sql("SELECT TOP 1 TdrFirmadoId FROM cm.TdrFirmado WHERE DatosJson IS NOT NULL ORDER BY TdrFirmadoId DESC").first()
        if structured:
            extra.append(f"/documentos-tecnicos/{structured[0]}")
        routes = [ruta_elegida] if ruta_elegida else (["/auditoria"] if "--auditoria" in sys.argv else ([r for r in extra if r.startswith(("/tdr-eett/", "/expedientes/")) or (r.startswith("/documentos-tecnicos/") and r.rsplit("/", 1)[-1].isdigit())] if "--details" in sys.argv else PANTALLAS + extra))
        base_page_context = None
        for route in routes:
            response = client.get(route)
            if response.status_code == 200 and "text/html" in response.headers.get("content-type", ""):
                pages[route] = response.content
                if getattr(response, "template", None):
                    covered_templates.add(response.template.name)
                if route == "/":
                    base_page_context = response.context
        if ruta_elegida == "/tdr-eett":
            upload_response = client.get("/tdr-eett/subir")
            if upload_response.status_code == 200:
                pages["/tdr-eett/subir"] = upload_response.content
                covered_templates.add("tdr_eett.html")
        if structured and (not ruta_elegida or ruta_elegida == f"/documentos-tecnicos/{structured[0]}"):
            # First capture the PDF-detail state above. Then, within the same
            # reversible transaction, exercise the structured-detail state.
            fixture.sql("UPDATE cm.TdrFirmado SET DatosJson = :datos WHERE TdrFirmadoId = :tid",
                        datos='{"tipo":"TDR"}', tid=structured[0])
            structured_route = f"/documentos-tecnicos/{structured[0]}"
            response = client.get(structured_route)
            if response.status_code == 200:
                pages[structured_route] = response.content
                covered_templates.add("documento_tecnico_detalle.html")
        if base_page_context and not ruta_elegida:
            posterior_context = dict(base_page_context)
            posterior_context.update(tdr={"id": 1, "codigo": "TDR-QA-001", "anexos_confirmados": False,
                                           "proveedores_firmado": False, "proveedores_url_archivo": None,
                                           "informe_url_archivo": None}, referidos=[], modo="ninguno",
                                     max_pdf_mb=25, puede_firmar_proveedores=False)
            pages["/qa-tdr-documentos-posteriores"] = templates.env.get_template(
                "tdr_documentos_posteriores.html").render(**posterior_context).encode("utf-8")
            covered_templates.add("tdr_documentos_posteriores.html")
        login = fixture.cliente(None).get("/login")
        if login.status_code == 200:
            pages["/login"] = login.content
            covered_templates.add("login.html")
        # Public pages do not need a live invitation token to verify layout.
        public_context = dict(e={"codigo": "EXP-QA-001"}, req={}, proveedor={"correo": "qa@example.test"},
                              token="qa", codigo_minutos=10, correo="", flashes=[], concluido=False,
                              recepcion_cerrada=False, fecha_limite=None, contacto=None)
        for step in ("correo", "codigo"):
            pages[f"/qa-postor-{step}"] = templates.env.get_template("portal_postor.html").render(
                **dict(public_context, paso=step)).encode("utf-8")
        covered_templates.add("portal_postor.html")
        pages["/qa-postor-error"] = templates.env.get_template("portal_error.html").render(
            titulo="Enlace no disponible", mensaje="Consulte al analista responsable.", e=None,
            token=None, contacto=None).encode("utf-8")
        covered_templates.add("portal_error.html")
        pages["/qa-error"] = templates.env.get_template("error.html").render(
            title="Página no disponible", message="Intente nuevamente.", status_code=404,
            referencia=None, user=None).encode("utf-8")
        covered_templates.add("error.html")
        analyst = fixture.correo_con_rol("ANALISTA_COMPRAS")
        if analyst:
            analyst_tdr = fixture.cliente(analyst).get("/tdr-eett")
            if analyst_tdr.status_code == 200:
                pages["/qa-analista-tdr"] = analyst_tdr.content
                covered_templates.add("tdr_eett.html")

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def do_GET(self):
                route = self.path.split("?", 1)[0]
                if route in pages:
                    body, mime = pages[route], "text/html; charset=utf-8"
                elif route.startswith("/static/"):
                    file = (STATIC / route[len("/static/"):]).resolve()
                    if not file.is_relative_to(STATIC.resolve()) or not file.is_file():
                        self.send_error(404)
                        return
                    body = file.read_bytes()
                    mime = {".css": "text/css", ".js": "text/javascript", ".mjs": "text/javascript", ".svg": "image/svg+xml", ".png": "image/png", ".webp": "image/webp"}.get(file.suffix, "application/octet-stream")
                else:
                    body, mime = b"{}", "application/json"
                self.send_response(200)
                self.send_header("Content-Type", mime)
                self.end_headers()
                try:
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            issues = []
            style_fingerprints = {}
            with sync_playwright() as p:
                browser = p.chromium.launch(channel="msedge", headless=True)
                try:
                    widths = (1920, 2513) if "--wide" in sys.argv else ((390, 1440) if "--capture" in sys.argv or "--desktop" in sys.argv else ((390,) if "--auditoria" in sys.argv or "--a11y" in sys.argv or "--style" in sys.argv else (320, 360, 390, 768, 1024, 1440)))
                    for width in widths:
                        page = browser.new_page(viewport={"width": width, "height": 900}, device_scale_factor=1)
                        browser_errors = []
                        page.on("pageerror", lambda error: browser_errors.append(str(error)))
                        page.on("console", lambda message: browser_errors.append(message.text) if message.type == "error" else None)
                        page.route("https://**", lambda route: route.abort())
                        for route in pages:
                            cargada = False
                            for intento in range(3):
                                try:
                                    page.goto(f"http://127.0.0.1:{server.server_port}{route}", wait_until="domcontentloaded")
                                    cargada = True
                                    break
                                except Exception as error:
                                    if intento == 2:
                                        issues.append([route, width, "navegación", f"no cargó tras 3 intentos: {str(error)[:250]}"])
                                    time.sleep(.3)
                            if not cargada:
                                continue
                            page.wait_for_load_state("load")
                            page.wait_for_function("!document.documentElement.classList.contains('riel-animando')", timeout=3000)
                            page.wait_for_timeout(260)
                            if "--style" in sys.argv and route.startswith("/expedientes/") and route.rstrip("/").split("/")[-1].isdigit():
                                try:
                                    page.wait_for_function("""() => [
                                        '#expediente-tabs-vue .exp-tabs-vue',
                                        '#expediente-resumen-docs-vue .exp-docs-vue',
                                        '#expediente-resumen-info-vue .exp-info-vue',
                                        '#expediente-historial-vue .exp-history-vue',
                                        '#expediente-aprobacion-vue .exp-approval',
                                        '#expediente-ficha-vue .exp-budget',
                                        '#expediente-orden-vue .exp-order'
                                    ].every(selector => document.querySelector(selector))""", timeout=5000)
                                except Exception:
                                    pass  # La comprobación detallada de abajo informa qué componente falta.
                            print(f"{width}px {route}", flush=True)
                            if "--capture" in sys.argv:
                                capture_tab = next((arg.split("=", 1)[1] for arg in sys.argv if arg.startswith("--capture-tab=")), None)
                                if capture_tab and page.locator(f"#tabbtn-{capture_tab}").count():
                                    page.locator("#expediente-tabs-vue .exp-tabs-vue").wait_for(state="attached", timeout=5000)
                                    page.locator(f"#tabbtn-{capture_tab}").click()
                                    page.locator(f"#tab-{capture_tab}").wait_for(state="visible", timeout=5000)
                                capture_dir = ROOT / ".tmp-ui-audit"
                                capture_dir.mkdir(exist_ok=True)
                                filename = f"{width}-{route.strip('/').replace('/', '-').replace(':', '-') or 'inicio'}.png"
                                capture_section = next((arg.split("=", 1)[1] for arg in sys.argv if arg.startswith("--capture-section=")), None)
                                if capture_section and page.locator(capture_section).count():
                                    page.locator(capture_section).first.screenshot(path=str(capture_dir / filename))
                                else:
                                    page.screenshot(path=str(capture_dir / filename), full_page=False)
                                continue
                            if "--style" in sys.argv:
                                if route == "/login" and not page.locator("#login-vue a.btn-ms").count():
                                    issues.append([route, width, "vue", "Inicio de sesión no se montó correctamente", browser_errors[-3:]])
                                if route not in ("/login", "/qa-postor-correo", "/qa-postor-codigo", "/qa-postor-error", "/qa-error"):
                                    searches = page.evaluate("""() => [...document.querySelectorAll('[data-vue-global-search]')].map(root => ({mounted: !!root.querySelector('form.global-search input[type=search]'), fallbackHidden: getComputedStyle(root.nextElementSibling).display === 'none', height: root.getBoundingClientRect().height}))""")
                                    if any(not search["mounted"] or not search["fallbackHidden"] for search in searches):
                                        issues.append([route, width, "vue", "La búsqueda global no se montó correctamente", searches])
                                if route == "/configuracion":
                                    if not page.locator("#ig-vue-root .ig-service").count() == 4 or page.locator("#ig-jinja-fallback").is_visible():
                                        issues.append([route, width, "vue", "Integraciones no se montó correctamente"])
                                if route == "/":
                                    if not page.locator("#mt-vue-root .mt-main").count() or page.locator("#mt-jinja-fallback").is_visible():
                                        issues.append([route, width, "vue", "Mi trabajo no se montó correctamente", browser_errors[-3:]])
                                if route == "/notificaciones":
                                    if not page.locator("#ntf-vue-root .ntf-card").count() or page.locator("#ntf-jinja-fallback").is_visible():
                                        issues.append([route, width, "vue", "Avisos no se montó correctamente"])
                                if route == "/expedientes":
                                    if not page.locator("#exp-vue-root .exp-listado").count() or page.locator("#exp-jinja-fallback").count():
                                        issues.append([route, width, "vue", "Expedientes no se montó correctamente"])
                                if route == "/firmas":
                                    if not page.locator("#firmas-vue-root .firmas-view").count() or page.locator(".firmas-page").count():
                                        issues.append([route, width, "vue", "La bandeja de firmas no se montó completamente en Vue"])
                                    elif page.locator(".firmas-row").count():
                                        if page.locator(".firmas-frame").count():
                                            issues.append([route, width, "flujo", "El PDF se carga antes de elegir un documento"])
                                        page.locator(".firmas-open").first.click()
                                        if not page.locator(".firmas-dialog").is_visible() or not page.locator(".firmas-frame").count():
                                            issues.append([route, width, "flujo", "La revisión del documento no se abrió"])
                                        else:
                                            if page.locator(".firmas-doc-tabs button").count():
                                                issues.append([route, width, "flujo", "La firma muestra documentos adicionales"])
                                            page.get_by_role("button", name="Ampliar visor").click()
                                            if not page.locator(".firmas-pdf-reader.is-expanded").count():
                                                issues.append([route, width, "flujo", "El lector PDF no se amplió"])
                                            page.get_by_role("button", name="Cerrar visor").click()
                                        page.locator(".firmas-close").click()
                                if route.startswith("/expedientes/") and route.rstrip("/").split("/")[-1].isdigit():
                                    if not page.locator("#expediente-tabs-vue .exp-tabs-vue").count() or not page.locator("#expediente-resumen-docs-vue .exp-docs-vue").count() or not page.locator("#expediente-resumen-info-vue .exp-info-vue").count() or not page.locator("#expediente-historial-vue .exp-history-vue").count() or not page.locator("#expediente-aprobacion-vue .exp-approval").count() or not page.locator("#expediente-ficha-vue .exp-budget").count() or not page.locator("#expediente-orden-vue .exp-order").count():
                                        issues.append([route, width, "vue", "El detalle del expediente no montó las pestañas, documentos o historial"])
                                    else:
                                        for root_selector, mounted_selector in (
                                            ("#expediente-resumen-gestion-vue", ".exp-gestion"),
                                            ("#expediente-proveedor-registro-vue", ".exp-provider-register"),
                                            ("#expediente-recepcion-vue", ".exp-reception"),
                                            ("#expediente-seleccion-ia-vue", ".exp-selection-ai"),
                                            ("#expediente-comparacion-vue", ".exp-comparison__table"),
                                            ("#expediente-recomendacion-vue", ".exp-recommend"),
                                            ("#expediente-invitaciones-vue", ".exp-invitations"),
                                            ("#expediente-evaluacion-proveedores-vue", ".exp-provider-evaluations"),
                                        ):
                                            if page.locator(root_selector).count() and not page.locator(f"{root_selector} {mounted_selector}").count():
                                                issues.append([route, width, "vue", f"No se montó {root_selector}"])
                                        for root_selector, mounted_selector in (
                                            ("[data-provider-head-vue]", ".exp-provider-head"),
                                            ("[data-provider-quote-vue]", ".exp-provider-quote"),
                                            ("[data-provider-docs-vue]", ".exp-provider-docs"),
                                        ):
                                            if page.locator(root_selector).count() and page.locator(f"{root_selector} {mounted_selector}").count() != page.locator(root_selector).count():
                                                issues.append([route, width, "vue", f"No se montaron todos los componentes {root_selector}"])
                                        page.locator("#tabbtn-resumen").click()
                                        if not page.locator("#tab-resumen").is_visible() or not page.locator("#expediente-resumen-docs-vue .exp-docs-vue").is_visible():
                                            issues.append([route, width, "pestañas", "Resumen no se abrió correctamente"])
                                        page.locator("#tabbtn-resumen").click()
                                        page.locator("#tab-historial > summary").click()
                                        page.locator("#tabbtn-ficha").click()
                                        if not page.locator("#tab-ficha").is_visible() or not page.locator("#expediente-ficha-vue .exp-budget").is_visible():
                                            issues.append([route, width, "tabs", "Budget tab did not open correctly"])
                                        else:
                                            preview_button = page.locator("#tab-ficha .exp-budget__doc-row button").first
                                            if preview_button.count():
                                                preview_button.click()
                                                if not page.locator("#tab-ficha .exp-budget__preview iframe").count():
                                                    issues.append([route, width, "ficha", "No se abrió la vista previa del documento"])
                                                page.locator("#tab-ficha .exp-budget__preview button").click()
                                                if page.locator("#tab-ficha .exp-budget__preview").count():
                                                    issues.append([route, width, "ficha", "No se cerró la vista previa del documento"])
                                        page.locator("#tabbtn-orden").click()
                                        if not page.locator("#tab-orden").is_visible() or not page.locator("#expediente-orden-vue .exp-order").is_visible():
                                            issues.append([route, width, "tabs", "Order tab did not open correctly"])
                                        else:
                                            order_preview = page.locator("#tab-orden .exp-budget__doc-row button").first
                                            if order_preview.count():
                                                order_preview.click()
                                                if not page.locator("#tab-orden .exp-budget__preview iframe").count():
                                                    issues.append([route, width, "orden", "No se abrió la vista previa de la orden"])
                                                page.locator("#tab-orden .exp-budget__preview button").click()
                                                if page.locator("#tab-orden .exp-budget__preview").count():
                                                    issues.append([route, width, "orden", "No se cerró la vista previa de la orden"])
                                            waiting_link = page.locator("#tab-orden .exp-order__waiting a")
                                            if waiting_link.count():
                                                waiting_link.click()
                                                if not page.locator("#tab-ficha").is_visible():
                                                    issues.append([route, width, "orden", "El enlace al paso previo no abrió la ficha"])
                                        page.locator("#tabbtn-aprobacion").click()
                                        if not page.locator("#tab-aprobacion").is_visible() or not page.locator("#expediente-aprobacion-vue .exp-approval").is_visible():
                                            issues.append([route, width, "tabs", "Approval tab did not open correctly"])
                                        page.locator("#tabbtn-resumen").click()
                                        page.locator("#tab-historial > summary").click()
                                        if not page.locator("#tab-historial").is_visible() or not page.locator("#expediente-historial-vue .exp-history-vue").is_visible():
                                            issues.append([route, width, "pestañas", "Historial no se abrió correctamente"])
                                        else:
                                            history_text = page.locator("#tab-historial").inner_text()
                                            if "hábiles hábiles" in history_text:
                                                issues.append([route, width, "historial", "La duración hábil se muestra duplicada"])
                                            older_button = page.locator("#tab-historial .exp-history-vue__more")
                                            if older_button.count():
                                                before = page.locator("#tab-historial .exp-history-vue__timeline li").count()
                                                older_button.click()
                                                after = page.locator("#tab-historial .exp-history-vue__timeline li").count()
                                                if after <= before:
                                                    issues.append([route, width, "historial", "No se mostraron los registros anteriores"])
                                if route == "/mis-expedientes":
                                    if not page.locator("#mx-vue-root .mx-page").count() or page.locator("#mx-jinja-fallback").is_visible():
                                        issues.append([route, width, "vue", "Mis expedientes no se montó correctamente"])
                                if route == "/aprobaciones":
                                    if not page.locator("#ap-vue-root .ap-bandeja").count() or page.locator("#ap-vue-root").get_attribute("aria-busy") == "true":
                                        issues.append([route, width, "vue", "Por aprobar no se montó correctamente"])
                                if route == "/directorio-proveedores":
                                    if not page.locator("#dp-vue-root .dp-results").count() or page.locator("#dp-jinja-fallback").is_visible():
                                        issues.append([route, width, "vue", "Registro de proveedores no se montó correctamente", browser_errors[-3:]])
                                if route == "/admin/asignaciones":
                                    if not page.locator("#asignaciones-vue .asig-secciones [role=tab]").count() == 2:
                                        issues.append([route, width, "vue", "Asignaciones no se montó correctamente", browser_errors[-3:]])
                                if route == "/auditoria":
                                    if not page.locator("#auditoria-vue form[aria-label='Filtros de auditoría']").count():
                                        issues.append([route, width, "vue", "Auditoría no se montó correctamente", browser_errors[-3:]])
                                if route.startswith("/documentos-tecnicos/") and route.rsplit("/", 1)[-1].isdigit():
                                    roots = ("#documento-detalle-vue .dv-overview", "#documento-historial-vue .dv-secondary-vue")
                                    if any(not page.locator(selector).count() for selector in roots):
                                        issues.append([route, width, "vue", "El resumen o historial no se mont? en Vue", browser_errors[-3:]])
                                    if page.locator("#documento-final-files-vue").count():
                                        if page.locator("#documento-final-files-vue .dv-final-files__document").count() != 3:
                                            issues.append([route, width, "documento", "Deben verse el documento principal y las dos opciones adicionales"])
                                        elif not all(page.locator("#documento-final-files-vue").get_by_text(label, exact=False).count() for label in ("Formato de proveedores propuestos", "Informe de sustento")):
                                            issues.append([route, width, "documento", "No se identifican los dos documentos opcionales"])
                                        if page.locator("#documento-final-files-vue .dv-final-files__item.p-button").count():
                                            page.locator("#documento-final-files-vue .dv-final-files__item").first.click()
                                            if not page.locator("#documento-final-files-vue .dv-final-files__preview iframe").count():
                                                issues.append([route, width, "documento", "La previsualizaci?n no se abre"])
                                            page.locator("#documento-final-files-vue .dv-final-files__item").first.click()
                                    elif page.locator("#documento-consulta-vue").count():
                                        page.locator("#documento-consulta-vue .dv-consulta-vue__toggle").click()
                                        if not page.locator("#documento-consulta-vue .dv-data-vue").count():
                                            issues.append([route, width, "vue", "La consulta estructurada no se abri?"])
                                        else:
                                            page.locator("#documento-consulta-vue input[aria-label='Buscar dentro del documento']").fill("texto que no existe en el documento 82944")
                                            if not page.locator("#documento-consulta-vue .dv-data-vue-empty").count():
                                                issues.append([route, width, "busqueda", "La b?squeda no muestra su estado vac?o"])
                                    if page.locator("#documento-revision-vue").count() and not page.locator("#documento-revision-vue .dv-revision-vue").count():
                                        issues.append([route, width, "vue", "La revisi?n no se mont? en Vue"])
                                    if page.locator("#documento-firmas-vue").count() and not page.locator("#documento-firmas-vue #firma-tdr").count():
                                        issues.append([route, width, "vue", "Las firmas no se montaron en Vue"])
                                    history_toggle = page.locator("#documento-historial-vue .dv-secondary-vue__toggle")
                                    if history_toggle.count():
                                        history_toggle.click()
                                        if not page.locator("#documento-historial-vue .dv-secondary-disclosure__body").count():
                                            issues.append([route, width, "historial", "No se abren las herramientas y el historial"])
                                        history_toggle.click()
                                    else:
                                        issues.append([route, width, "historial", "No se mont? el control del historial", page.url, browser_errors[-3:]])
                                if route == "/tdr-eett":
                                    if not page.locator('a[href="/tdr-eett/subir"]').count():
                                        issues.append([route, width, "navegacion", "Falta el acceso a la vista de carga"])
                                    if not page.locator("#tdr-vue-root #documentos-tdr .tdr-overview").count() or not page.locator("#tdr-vue-root .dt-panel").count():
                                        issues.append([route, width, "vue", "La vista TDR/EETT no se montó correctamente", browser_errors[-3:]])
                                if route == "/tdr-eett/subir":
                                    if not page.locator("#tdr-vue-root #tdrf-form").count() or page.locator(".tdr-overview").count():
                                        issues.append([route, width, "vue", "La vista independiente de carga no se monto correctamente"])
                                    if page.locator("#tdr-vue-root #tdrf-form").count() and not page.locator("#tdr-vue-root #tdrf-enviar.p-button").count():
                                        issues.append([route, width, "primevue", "El formulario TDR/EETT no montó los controles PrimeVue", browser_errors[-3:]])
                                    if page.locator("#tdr-vue-root #tdrf-form").count():
                                        if not page.locator("#tdrf-form").is_visible():
                                            issues.append([route, width, "navegacion", "No se abre el formulario para subir un TDR/EETT"])
                                        else:
                                            page.locator("#tdrf-denominacion").fill("Documento de prueba")
                                            form_values = page.locator("#tdrf-form").evaluate("form => Object.fromEntries(new FormData(form).entries())")
                                            if form_values.get("denominacion") != "Documento de prueba" or "tipo_documento" not in form_values or "area_usuaria" not in form_values:
                                                issues.append([route, width, "formulario", "Los campos Vue no se envian en el formulario", form_values])
                                    if page.locator("#tdrf-q").count() and page.locator("#tdrf-f-tipo").count():
                                        if not page.locator(".p-select-label").count():
                                            issues.append([route, width, "filtros", "El filtro PrimeVue no muestra la seleccion"])

                                if route == "/tdr-eett/nuevo":
                                    rich_fields = ["finalidad_publica", "objetivo", "alcance_caracteristicas", "actividades", "plan_trabajo", "servicios_similares", "normas_reglamentos", "seguros", "prestaciones_accesorias", "lugar_ejecucion", "forma_pago", "documentacion_pago", "presentacion_documentos", "personal_clave_perfil", "equipamiento", "infraestructura", "modalidad_pago", "sistema_entrega", "obligaciones_contratista", "obligaciones_entidad", "medidas_control", "formula_reajuste"]
                                    if not page.locator("#documento-editor-vue .de-app").count():
                                        issues.append([route, width, "vue", "El editor Vue no se monto", browser_errors[-3:]])
                                    else:
                                        if "Cambios sin guardar" in page.locator('.de-actions > span').inner_text():
                                            issues.append([route, width, "estado", "El borrador aparece modificado antes de editar"])
                                        page.get_by_role("button", name="Ver todo").click()
                                        page.locator('#denominacion').fill('Servicio de prueba para vista en vivo')
                                        if not page.locator('.de-live-preview__paper mark').filter(has_text='Servicio de prueba para vista en vivo').count():
                                            issues.append([route, width, "vista del documento", "La vista no muestra dónde queda la denominación escrita"])
                                    for field_name in rich_fields:
                                        if not page.locator('input[name="' + field_name + '"]').count():
                                            issues.append([route, width, "texto enriquecido", "No se inicializo " + field_name])
                                    if not issues:
                                        page.locator("#actividades").evaluate("editor => { const body = editor.querySelector('.de-rich__body'); body.textContent = 'Actividad de prueba'; body.dispatchEvent(new Event('input', {bubbles: true})); }")
                                        page.wait_for_function("new FormData(document.querySelector('#documento-editor-vue form')).get('actividades') === 'Actividad de prueba'")
                                        saved_value = page.locator('#documento-editor-vue form').evaluate("form => new FormData(form).get('actividades')")
                                        if saved_value != "Actividad de prueba":
                                            issues.append([route, width, "texto enriquecido", "Actividades no se sincronizo con el formulario"])
                                        page.locator('.de-steps button').nth(4).click()
                                        form_values = page.locator('#documento-editor-vue form').evaluate("form => Object.fromEntries(new FormData(form).entries())")
                                        if form_values.get('actividades') != 'Actividad de prueba' or form_values.get('tipo') != 'TDR' or 'jefe_area_id' not in form_values:
                                            issues.append([route, width, "formulario", "Los datos de otros pasos se perdieron al revisar", form_values])
                                        page.locator('.de-type__choices button').nth(1).click()
                                        page.wait_for_function("new FormData(document.querySelector('#documento-editor-vue form')).get('tipo') === 'EETT'")
                                        goods_values = page.locator('#documento-editor-vue form').evaluate("form => Object.fromEntries(new FormData(form).entries())")
                                        if 'descripcion_bienes_items__0' not in goods_values or 'actividades' in goods_values:
                                            issues.append([route, width, "formulario", "El cambio a EETT no actualizó los campos", goods_values])
                                if route == "/directorio-proveedores/nuevo":
                                    if not page.locator("#pe-vue-root #proveedor-editor-vue").count() or page.locator("#pe-jinja-fallback").is_visible():
                                        issues.append([route, width, "vue", "Formulario de proveedor no se montó correctamente"])
                                if route == "/mi-sello":
                                    if not page.locator("#ms-vue-root .ms-sello-oficial").count() or page.locator("#ms-jinja-fallback").is_visible():
                                        issues.append([route, width, "vue", "Mi firma digital no se montó correctamente"])
                                if route == "/requerimientos":
                                    vue_filters = page.evaluate("""() => {
                                        const root = document.querySelector('#rq-vue-root');
                                        const fallback = document.querySelector('#rq-filtros');
                                        return !!root && getComputedStyle(root).display !== 'none'
                                            && !!root.querySelector('input[type=search]')
                                            && !!fallback && getComputedStyle(fallback).display === 'none';
                                    }""")
                                    if not vue_filters:
                                        issues.append([route, width, "vue", "El formulario PrimeVue no se montó correctamente"])
                                    else:
                                        page.locator('#rq-vue-root .rq-vue-toggle').click()
                                        if page.locator('#rq-vue-root .rq-vue-more .p-select').count() != 3:
                                            issues.append([route, width, "vue", "Faltan filtros secundarios"])
                                if route not in ("/login", "/qa-postor-correo", "/qa-postor-codigo", "/qa-postor-error", "/qa-error"):
                                    style_fingerprints[route] = page.evaluate("""() => {
                                        const h = document.querySelector('main > header h1');
                                        const card = document.querySelector('main .card');
                                        const btn = document.querySelector('main .btn:not(.sm):not(.btn-sm)');
                                        const feature = document.querySelector('main .ds-page-feature');
                                        return {heading: h && [getComputedStyle(h).fontSize, getComputedStyle(h).lineHeight,
                                            getComputedStyle(h).fontWeight], cardRadius: card && getComputedStyle(card).borderRadius,
                                            buttonRadius: btn && getComputedStyle(btn).borderRadius,
                                            feature: feature && [getComputedStyle(feature).borderRadius,
                                                getComputedStyle(feature).paddingTop,
                                                getComputedStyle(feature.querySelector('h2')).fontSize]};
                                    }""")
                                continue
                            if "--a11y" in sys.argv:
                                accessible = page.evaluate("""() => {
                                    const visible = e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden';
                                    const name = e => (e.getAttribute('aria-label') ||
                                        (e.getAttribute('aria-labelledby') || '').split(/\\s+/).map(id => document.getElementById(id)?.textContent || '').join(' ') ||
                                        e.textContent || e.getAttribute('title') || '').trim();
                                    const ids = [...document.querySelectorAll('[id]')].map(e => e.id).filter(Boolean);
                                    const duplicates = [...new Set(ids.filter((id,i) => ids.indexOf(id) !== i))];
                                    return {
                                        title: !!document.title.trim(),
                                        headings: [...document.querySelectorAll('main h1')].filter(visible).length,
                                        duplicates,
                                        unnamedButtons: [...document.querySelectorAll('button')].filter(e => visible(e) && !name(e)).slice(0,6).map(e => e.outerHTML.slice(0,120)),
                                        unnamedLinks: [...document.querySelectorAll('a[href]')].filter(e => visible(e) && !name(e) && !e.querySelector('img[alt]')).slice(0,6).map(e => e.outerHTML.slice(0,120)),
                                        unlabeledFields: [...document.querySelectorAll('input:not([type=hidden]), select, textarea')]
                                          .filter(e => visible(e) && !e.labels?.length && !e.getAttribute('aria-label') && !e.getAttribute('aria-labelledby'))
                                          .slice(0,6).map(e => e.outerHTML.slice(0,120)),
                                        imagesWithoutAlt: [...document.querySelectorAll('img:not([alt])')].filter(visible).slice(0,6).map(e => e.outerHTML.slice(0,120))
                                    };
                                }""")
                                for clave, valor in accessible.items():
                                    if (clave == "headings" and valor != 1) or (clave == "title" and not valor) or (clave not in ("headings", "title") and bool(valor)):
                                        issues.append([route, width, "a11y", clave, valor])
                                continue
                            for theme in ("light", "dark"):
                                page.evaluate("theme => document.documentElement.setAttribute('data-theme', theme)", theme)
                                result = page.evaluate("""() => {
                                    const w = document.documentElement.clientWidth;
                                    const sw = document.documentElement.scrollWidth;
                                    const main = document.querySelector('main');
                                    const cards = [...document.querySelectorAll('main .card, main .lt-filtros, main .usuarios-hero, main .usuarios-asignar, main .usuarios-listado')]
                                        .filter(e => { const r=e.getBoundingClientRect(); return r.width > 100 && r.height > 20 && getComputedStyle(e).display !== 'none' && (!e.closest('.dv-documento') || e.parentElement?.classList.contains('dv-documento')); })
                                        .map(e => ({name:e.className.toString().slice(0,50), left:e.getBoundingClientRect().left, right:e.getBoundingClientRect().right}));
                                    const bad = [...document.querySelectorAll('main input, main select, main button')]
                                        .filter(e => {
                                            if (e.closest('details:not([open])')) return false;
                                            const scrollArea = e.closest('.table-responsive, .dt-tabla, .dp-table-scroll');
                                            if (scrollArea && scrollArea.scrollWidth > scrollArea.clientWidth + 1 && scrollArea.getBoundingClientRect().right <= w + 2) return false;
                                            const r=e.getBoundingClientRect();
                                            return r.width > 0 && (r.left < -2 || r.right > w + 2);
                                        })
                                        .slice(0,4).map(e => e.outerHTML.slice(0,90));
                                    return {w,sw, main:main?.getBoundingClientRect().toJSON(), cards, bad};
                                }""")
                                if result["sw"] > result["w"] + 1:
                                    offenders = page.evaluate("""() => [...document.querySelectorAll('body *')]
                                        .filter(e => { const r=e.getBoundingClientRect(); return r.width>0 && r.right>innerWidth+2 && !e.closest('details:not([open])'); })
                                        .slice(0,8).map(e => [e.tagName, String(e.className).slice(0,65), Math.round(e.getBoundingClientRect().right)])""")
                                    issues.append([route, width, theme, "desborde", result["sw"] - result["w"], offenders])
                                if result["bad"]:
                                    issues.append([route, width, theme, "controles fuera de pantalla", result["bad"]])
                                if route == "/qa-analista-tdr":
                                    panel = page.evaluate("""() => {
                                        const root=document.querySelector('#documentos-tdr #bandeja');
                                        if (!root) return null;
                                        const head=root.querySelector('.dt-panel-heading');
                                        const bar=root.querySelector('.dt-toolbar');
                                        const list=root.querySelector('.dt-my-list');
                                        const pagination=root.querySelector('.dt-pagination');
                                        return {head:getComputedStyle(head).borderBottomWidth, bar:getComputedStyle(bar).borderBottomWidth,
                                          leftHead:head.getBoundingClientRect().left+parseFloat(getComputedStyle(head).paddingLeft),
                                          leftBar:bar.getBoundingClientRect().left+parseFloat(getComputedStyle(bar).paddingLeft),
                                          leftList:list && (list.getBoundingClientRect().left+parseFloat(getComputedStyle(list).paddingLeft)),
                                          emptyPagination:pagination && !pagination.querySelector('nav')};
                                    }""")
                                    if panel and (panel["head"] != "0px" or panel["bar"] != "0px" or panel["emptyPagination"] or
                                                  (panel["leftList"] is not None and max(panel["leftHead"], panel["leftBar"], panel["leftList"]) - min(panel["leftHead"], panel["leftBar"], panel["leftList"]) > 1)):
                                        issues.append([route, width, theme, "separadores o márgenes internos", panel])
                                cards = result["cards"]
                                if width >= 1024 and route != "/tdr-eett/nuevo" and len(cards) >= 2:
                                    lefts = [c["left"] for c in cards if c["right"] - c["left"] > width * .55]
                                    rights = [c["right"] for c in cards if c["right"] - c["left"] > width * .55]
                                    if lefts and (max(lefts) - min(lefts) > 5 or max(rights) - min(rights) > 5):
                                        issues.append([route, width, theme, "bordes desalineados", round(max(lefts)-min(lefts)), round(max(rights)-min(rights))])
                        page.close()
                finally:
                    browser.close()
            all_views = {str(p.relative_to(ROOT / "app" / "templates")).replace("\\", "/")
                         for p in (ROOT / "app" / "templates").rglob("*.html")
                         if not p.name.startswith("_") and p.name != "base.html"}
            if style_fingerprints:
                for key in ("heading", "cardRadius", "buttonRadius", "feature"):
                    values = {json.dumps(v[key]) for v in style_fingerprints.values() if v[key] is not None}
                    if len(values) > 1:
                        issues.append(["consistencia", key, {route: v[key] for route, v in style_fingerprints.items() if v[key] is not None}])
            print(json.dumps({"vistas": len(pages), "plantillas_sin_renderizar": sorted(all_views-covered_templates),
                              "anchos": len(widths), "temas": 2, "consistencia": style_fingerprints if "--style" in sys.argv else None,
                              "incidencias": issues}, ensure_ascii=False, indent=2))
            return 1 if issues else 0
        finally:
            server.shutdown()
            server.server_close()
    finally:
        fixture.tearDown()


if __name__ == "__main__":
    raise SystemExit(main())

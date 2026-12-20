"""Cobertura HTTP de vistas y variantes con datos sintéticos aislados."""
import json
import os
from pathlib import Path
from _qa_datos import BaseQA
from app import permissions
from app.main import app
from app.routes import documentos_tecnicos as rutas
from app.domain.recursos_financieros import CatalogoFinanciero, RecursoFinanciero
from app.services import recursos_financieros
from app.services import documentos_tecnicos as dt


class RevisionVistas(BaseQA):
    def setUp(self):
        super().setUp()
        row = RecursoFinanciero("C1", "Centro QA", "K1", "Clasificador QA",
                               "F1", "Fuente QA", "A1", "Cuenta QA")
        self.parchar(recursos_financieros, "catalogo", lambda: CatalogoFinanciero(2026, (row,)))
        self.resultados = []
        self.folder = Path(os.environ["CM_VIEWS_REPORT"]) if os.environ.get("CM_VIEWS_REPORT") else None
        if self.folder:
            self.folder.mkdir(parents=True, exist_ok=True)

    def comprobar(self, cliente, ruta, rol):
        response = cliente.get(ruta, follow_redirects=False)
        entry = {"rol": rol, "ruta": ruta, "http": response.status_code}
        if self.folder and "text/html" in response.headers.get("content-type", ""):
            filename = f"{self._testMethodName}-{len(self.resultados)}.html"
            (self.folder / filename).write_text(response.text, encoding="utf8")
            entry["html"] = filename
        self.resultados.append(entry)
        if self.folder:
            (self.folder / f"{self._testMethodName}.json").write_text(
                json.dumps(self.resultados, ensure_ascii=False, indent=2), encoding="utf8")
        self.assertLess(response.status_code, 500, ruta)

    def test_compilan_todas_las_plantillas(self):
        for name in rutas.templates.env.list_templates():
            with self.subTest(plantilla=name):
                rutas.templates.env.get_template(name)

    def test_rutas_get_estaticas_por_rol(self):
        paths = sorted(path for path, methods in app.openapi()["paths"].items()
                       if "get" in methods and "{" not in path
                       and not path.startswith(("/static", "/auth", "/docs", "/openapi"))
                       and not any(x in path for x in ("sincron", "export", "descarg", "revision-ia", "directorio", "/eventos")))
        for role in permissions.ROLE_LABELS:
            user = self.usuario(role)
            client = self.cliente(user.correo)
            for path in paths:
                with self.subTest(rol=role, ruta=path):
                    self.comprobar(client, path, role)

    def test_documentos_y_expedientes_en_sus_estados(self):
        admin = self.usuario(permissions.ADMIN)
        author = self.usuario(permissions.USUARIO)
        clients = [(self.cliente(u.correo), role) for u, role in
                   ((admin, permissions.ADMIN), (author, permissions.USUARIO))]
        for estado in ("BORRADOR", "OBSERVADO", "PENDIENTE_VERIFICACION", "PENDIENTE_FIRMA", "CONFORME"):
            for manual in (False, True):
                tdr = self.tdr(author, estado)
                datos = {"tipo": "TDR", "denominacion": "Servicio QA", "numero_cmn": "123"}
                if manual:
                    datos["_word_manual"] = {"archivo": "word-qa.docx"}
                tdr.datos_json = dt.serializar(datos)
                self.db.commit()
                for client, role in clients:
                    for suffix in ("", "/editar"):
                        with self.subTest(estado=estado, word=manual, rol=role, vista=suffix):
                            self.comprobar(client, f"/documentos-tecnicos/{tdr.id}{suffix}", role)
        estados = ("PENDIENTE_ENVIO_APROBACION", "PENDIENTE_APROBACION",
                   "PENDIENTE_REGISTRO_PROVEEDORES", "PENDIENTE_EVALUACION",
                   "PENDIENTE_CUADRO_COMPARATIVO", "PENDIENTE_VALIDACION_TECNICA",
                   "PENDIENTE_ORDEN", "ORDEN_EMITIDA", "ORDEN_NOTIFICADA", "CULMINADO", "CANCELADO")
        for estado in estados:
            expediente = self.expediente(author, estado, admin)
            for client, role in clients:
                with self.subTest(estado=estado, rol=role):
                    self.comprobar(client, f"/expedientes/{expediente.id}", role)

    def test_portales_publicos_y_documentos_pdf(self):
        from datetime import date, timedelta
        from types import SimpleNamespace as N
        admin = self.usuario(permissions.ADMIN)
        client = self.cliente(admin.correo)
        for estado in ("BORRADOR", "OBSERVADO", "PENDIENTE_VERIFICACION", "PENDIENTE_FIRMA", "CONFORME"):
            tdr = self.tdr(admin, estado)
            with self.subTest(estado=estado, formato="PDF"):
                self.comprobar(client, f"/tdr-eett/{tdr.id}", permissions.ADMIN)
        base = dict(e=N(codigo="EXP-QA", recepcion_cotizaciones_cerrada_en=None),
                    req={"objeto": "Servicio QA", "area": "Área QA", "moneda": "PEN"},
                    proveedor=N(razon_social="Proveedor QA"), token="token-sintetico",
                    contacto=None, codigo_minutos=10, correo="", correo_orden="qa@example.invalid",
                    flashes=[], concluido=False, recepcion_cerrada=False, fecha_limite=None,
                    p=N(moneda_cotizacion="PEN", monto_cotizado=None, estado="INVITADO"),
                    cotizacion=None, documentos=[], abierto=True, hoy=date.today(),
                    estado=N(clase="info", texto="Invitado"), cotizacion_tamano="",
                    orden_devuelta=None, tdr_disponible=False,
                    orden_para_firmar=N(numero_orden="OS-QA", fecha_limite_devolucion=date.today()+timedelta(days=1)))
        for nombre in ("portal_postor.html", "portal_orden.html"):
            for paso in ("correo", "codigo", "portal"):
                with self.subTest(plantilla=nombre, paso=paso):
                    html = rutas.templates.env.get_template(nombre).render(**base, paso=paso)
                    self.assertIn("<main", html)
                    if self.folder:
                        (self.folder / f"{nombre.removesuffix('.html')}-{paso}.html").write_text(html, encoding="utf8")
        html = rutas.templates.env.get_template("portal_error.html").render(
            **base, titulo="Enlace vencido", mensaje="Solicite una nueva invitación.")
        if self.folder:
            (self.folder / "portal-error.html").write_text(html, encoding="utf8")

    def test_cabecera_flujos_vue_y_destinos(self):
        admin = self.usuario(permissions.ADMIN)
        client = self.cliente(admin.correo)
        respuesta = client.get("/admin/flujos")
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('id="flujos-heading-vue"', respuesta.text)
        self.assertIn('/static/process_intro.css', respuesta.text)
        for destino in ("reglas-documentos", "ssoma-config-vue", "flujo-ficha",
                        "rutas-firma", "flujo-expediente"):
            self.assertIn(destino, respuesta.text)
        if self.folder:
            (self.folder / "flujos-cabecera.html").write_text(respuesta.text, encoding="utf8")

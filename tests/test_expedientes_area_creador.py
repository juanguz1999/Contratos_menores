"""Lectura por Department del creador, adicional a los permisos operativos."""

from io import BytesIO
import html
import json
from pathlib import Path
import re
from datetime import date

from openpyxl import load_workbook

from _qa_datos import BaseQA
from _base import PDF_MINIMO, settings
from app.integrations import graph_directory
from app.models import ConfiguracionAprobacionPaso, Documento, FichaPresupuestal, OrdenExpediente, Proveedor, RevisionAprobador
from app.routes.web import requerimientos
from app.services import expedientes_area


class LecturaAreaCreador(BaseQA):
    def setUp(self):
        super().setUp()
        self.creador = self.usuario("USUARIO")
        self.analista = self.usuario("ANALISTA_COMPRAS")
        self.lector = self.usuario("USUARIO")
        self.perfil = {"gerencia": "GAF", "departamento": "DTIC"}
        self.parchar(expedientes_area, "area_activa", lambda _: None)
        self.parchar(graph_directory, "perfil_de", lambda _: dict(self.perfil))
        self.propio = self._expediente("DTIC")
        self.ajeno = self._expediente("LEGAL")
        self.sin_origen = self._expediente(None)
        self.cl = self.cliente(self.lector.correo)

    def _expediente(self, area):
        expediente = self.expediente(self.creador, analista=self.analista)
        expediente.creador_gerencia = "GAF"
        expediente.creador_area = area
        self.db.commit()
        return expediente

    def _documento(self, expediente, tipo="TDR"):
        ruta = Path(settings.upload_dir) / f"qa_{expediente.id}_{tipo}.pdf"
        ruta.write_bytes(PDF_MINIMO)
        doc = Documento(expediente_id=expediente.id, tipo_documento=tipo,
                        nombre_archivo=ruta.name, url_archivo=str(ruta),
                        estado_documento="VIGENTE", cargado_por_id=self.creador.id)
        self.db.add(doc)
        self.db.commit()
        return doc

    def test_misma_area_entra_ve_listado_y_detalle_sin_necesitar_area_spring(self):
        pagina = self.cl.get("/expedientes?anio=todos")
        self.assertEqual(pagina.status_code, 200)
        self.assertIn(self.propio.codigo, pagina.text)
        self.assertNotIn(self.ajeno.codigo, pagina.text)
        self.assertNotIn(self.sin_origen.codigo, pagina.text)
        detalle = self.cl.get(f"/expedientes/{self.propio.id}")
        self.assertEqual(detalle.status_code, 200)
        self.assertFalse(detalle.context["can_manage"])
        self.assertEqual(self.cl.get(f"/expedientes/{self.propio.id}/revision").status_code, 403)

    def test_lee_pdf_pero_no_puede_cambiar_id_para_descargar_otro_expediente(self):
        documento = self._documento(self.propio)
        ajeno = self._documento(self.ajeno)
        respuesta = self.cl.get(f"/expedientes/{self.propio.id}/documentos/{documento.id}/archivo")
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.content, PDF_MINIMO)
        self.assertEqual(self.cl.get(
            f"/expedientes/{self.ajeno.id}/documentos/{ajeno.id}/archivo").status_code, 403)
        self.assertEqual(self.cl.get(
            f"/expedientes/{self.propio.id}/documentos/{ajeno.id}/archivo").status_code, 404)

    def test_exportacion_y_busqueda_solo_contienen_los_expedientes_visibles(self):
        respuesta = self.cl.get("/exportar/expedientes.xlsx?anio=todos")
        self.assertEqual(respuesta.status_code, 200)
        libro = load_workbook(BytesIO(respuesta.content), read_only=True)
        try:
            valores = {celda for fila in libro.active.values for celda in fila if isinstance(celda, str)}
        finally:
            libro.close()
        self.assertIn(self.propio.codigo, valores)
        self.assertNotIn(self.ajeno.codigo, valores)
        self.assertNotIn(self.sin_origen.codigo, valores)
        buscado = self.cl.get(f"/expedientes?q={self.ajeno.codigo}")
        self.assertEqual(buscado.status_code, 200)
        nodo = re.search(r'id="exp-vue-root"[^>]*data-state=([\'\"])(.*?)\1', buscado.text, re.S)
        self.assertIsNotNone(nodo)
        estado = json.loads(html.unescape(nodo.group(2)))
        self.assertEqual(estado["items"], [])
        self.assertEqual(estado["pagination"]["total_items"], 0)

    def test_misma_gerencia_no_da_acceso_a_otro_departamento_ni_al_origen_ausente(self):
        for expediente in (self.ajeno, self.sin_origen):
            with self.subTest(expediente=expediente.id):
                self.assertEqual(self.cl.get(f"/expedientes/{expediente.id}").status_code, 403)

    def test_area_no_se_infiere_por_coincidencia_parcial_o_parametros_del_cliente(self):
        for area in ("DTIC2", "Oficina DTIC", "", None):
            with self.subTest(area=area):
                self.perfil["departamento"] = area
                pagina = self.cl.get(f"/expedientes/{self.propio.id}?departamento=DTIC&area=DTIC")
                self.assertEqual(pagina.status_code, 403)

    def test_mayusculas_y_espacios_no_cambian_la_identidad_del_area(self):
        self.perfil["departamento"] = "  dtic  "
        self.assertEqual(self.cl.get(f"/expedientes/{self.propio.id}").status_code, 200)
        pagina = self.cl.get("/expedientes?anio=todos")
        self.assertEqual(pagina.status_code, 200)
        self.assertIn(self.propio.codigo, pagina.text)

    def test_cambio_de_area_del_lector_retira_la_lectura_anterior_sin_cambiar_el_origen(self):
        self.assertEqual(self.cl.get(f"/expedientes/{self.propio.id}").status_code, 200)
        self.perfil["departamento"] = "LEGAL"
        self.assertEqual(self.cl.get(f"/expedientes/{self.propio.id}").status_code, 403)
        self.assertEqual(self.cl.get(f"/expedientes/{self.ajeno.id}").status_code, 200)
        pagina = self.cl.get("/expedientes?anio=todos")
        self.assertNotIn(self.propio.codigo, pagina.text)
        self.db.refresh(self.propio)
        self.assertEqual(self.propio.creador_area, "DTIC")

    def test_persona_inactiva_no_obtiene_acceso_por_el_area(self):
        self.lector.activo = False
        self.db.commit()
        self.assertEqual(self.cl.get(f"/expedientes/{self.propio.id}").status_code, 403)
        self.assertEqual(self.cl.get("/expedientes?anio=todos").status_code, 403)

    def test_lector_no_gana_edicion_envio_ni_aprobacion(self):
        self.assertEqual(self.cl.get(f"/expedientes/{self.propio.id}").status_code, 200)
        self.assertEqual(self.cl.post(f"/expedientes/{self.propio.id}/enviar-aprobacion").status_code, 403)
        self.assertEqual(self.cl.post(f"/expedientes/{self.propio.id}/documentos/TDR",
                                     files={"file": self.pdf()}).status_code, 403)
        self.usuario("GERENTE_GENERAL")
        self.db.query(ConfiguracionAprobacionPaso).delete()
        self.db.add(ConfiguracionAprobacionPaso(orden=1, rol="GERENTE_GENERAL"))
        self.propio.estado = "PENDIENTE_APROBACION"
        self.db.commit()
        antes = self.db.query(RevisionAprobador).count()
        respuesta = self.cl.post(f"/expedientes/{self.propio.id}/decision-aprobacion", data={"decision": "APROBAR"})
        self.assertEqual(respuesta.status_code, 303)
        self.assertIn("No le corresponde decidir", self.ultimo_flash(self.cl))
        self.db.refresh(self.propio)
        self.assertEqual(self.propio.estado, "PENDIENTE_APROBACION")
        self.assertEqual(self.db.query(RevisionAprobador).count(), antes)

    def test_analista_de_la_misma_area_lee_pero_no_edita_lo_asignado_a_otro(self):
        colega = self.usuario("ANALISTA_COMPRAS")
        cliente = self.cliente(colega.correo)
        self.assertEqual(cliente.get(f"/expedientes/{self.propio.id}").status_code, 200)
        listado = cliente.get("/expedientes?anio=todos")
        self.assertEqual(listado.status_code, 200)
        self.assertIn(self.propio.codigo, listado.text)
        self.assertNotIn(self.ajeno.codigo, listado.text)
        exportado = cliente.get("/exportar/expedientes.xlsx?anio=todos")
        self.assertEqual(exportado.status_code, 200)
        libro = load_workbook(BytesIO(exportado.content), read_only=True)
        try:
            codigos = [fila[0] for fila in libro.active.iter_rows(min_row=6, values_only=True)]
            self.assertIn(self.propio.codigo, codigos)
            self.assertNotIn(self.ajeno.codigo, codigos)
            self.assertNotIn(self.sin_origen.codigo, codigos)
        finally:
            libro.close()
        self.assertEqual(cliente.post(f"/expedientes/{self.propio.id}/enviar-aprobacion").status_code, 403)
        self.assertEqual(cliente.post(f"/expedientes/{self.propio.id}/documentos/TDR",
                                     files={"file": self.pdf()}).status_code, 403)

    def test_fallo_directorio_no_abre_acceso_y_conserva_el_del_analista_responsable(self):
        self.parchar(graph_directory, "perfil_de", lambda _: None)
        self.assertEqual(self.cl.get(f"/expedientes/{self.propio.id}").status_code, 403)
        self.assertEqual(self.cl.get("/expedientes?anio=todos").status_code, 403)
        items = [{"compania": self.propio.compania_socio, "numero": self.propio.requisicion_numero}]
        requerimientos._marcar_expedientes_de_requerimientos(self.db, self.lector, items)
        self.assertFalse(items[0]["expediente_accesible"])
        cliente = self.cliente(self.analista.correo)
        self.assertEqual(cliente.get(f"/expedientes/{self.propio.id}").status_code, 200)

    def _ficha_y_orden(self):
        doc_ficha = self._documento(self.propio, "FICHA_PRESUPUESTAL")
        self._documento(self.propio, "ORDEN_DE_SERVICIO")
        self._documento(self.propio)
        proveedor = Proveedor(razon_social="Proveedor QA", numero_documento=f"QA{self.propio.id}")
        self.db.add(proveedor)
        self.db.flush()
        ficha = FichaPresupuestal(expediente_id=self.propio.id, fecha=date.today(), monto=100,
                                  documento_id=doc_ficha.id, enviada_por_id=self.analista.id)
        orden = OrdenExpediente(expediente_id=self.propio.id, proveedor_id=proveedor.id,
                                tipo_orden="ORDEN_DE_SERVICIO", numero_orden=f"QA{self.propio.id}",
                                fecha_emision=date.today(), monto=100, registrado_por_id=self.analista.id)
        self.db.add_all([ficha, orden])
        self.db.commit()
        return ficha, orden

    def test_lectura_incluye_pdf_de_ficha_orden_y_documentos_relacionados(self):
        ficha, orden = self._ficha_y_orden()
        rutas = (f"/firmas/fichas/{ficha.id}/pdf", f"/presupuesto/fichas/{ficha.id}/pdf",
                 f"/firmas/ordenes/{orden.id}/pdf", f"/firmas/ordenes/{orden.id}/documentos/tdr",
                 f"/firmas/expedientes/{self.propio.id}/documentos/ficha")
        for ruta in rutas:
            with self.subTest(ruta=ruta):
                respuesta = self.cl.get(ruta)
                self.assertEqual(respuesta.status_code, 200)
                self.assertEqual(respuesta.content, PDF_MINIMO)
        self.perfil["departamento"] = "OTRA"
        for ruta in rutas:
            with self.subTest(denegada=ruta):
                self.assertEqual(self.cl.get(ruta).status_code, 403)

    def test_analista_colega_puede_leer_ficha_sin_ganar_firma(self):
        ficha, orden = self._ficha_y_orden()
        colega = self.usuario("ANALISTA_COMPRAS")
        cliente = self.cliente(colega.correo)
        self.assertEqual(cliente.get(f"/presupuesto/fichas/{ficha.id}/pdf").status_code, 200)
        self.assertEqual(cliente.get(f"/firmas/ordenes/{orden.id}/pdf").status_code, 200)
        self.assertEqual(self.cl.post(f"/firmas/ordenes/{orden.id}/iniciar").status_code, 403)

    def test_vinculo_desde_requerimientos_usa_la_misma_regla_de_lectura(self):
        items = [{"compania": e.compania_socio, "numero": e.requisicion_numero}
                 for e in (self.propio, self.ajeno)]
        requerimientos._marcar_expedientes_de_requerimientos(self.db, self.lector, items)
        self.assertTrue(items[0]["expediente_accesible"])
        self.assertFalse(items[1]["expediente_accesible"])

    def test_sql_y_detalle_respetan_tildes_del_nombre_completo(self):
        logistica = self._expediente("LOGÍSTICA")
        self.perfil["departamento"] = " logística "
        self.assertEqual(self.cl.get(f"/expedientes/{logistica.id}").status_code, 200)
        pagina = self.cl.get("/expedientes?anio=todos")
        self.assertIn(logistica.codigo, pagina.text)
        self.perfil["departamento"] = "Logistica"
        self.assertEqual(self.cl.get(f"/expedientes/{logistica.id}").status_code, 403)
        self.assertNotIn(logistica.codigo, self.cl.get("/expedientes?anio=todos").text)

    def test_administrador_conserva_lectura_general_sin_depender_del_directorio(self):
        admin = self.usuario("ADMINISTRADOR")

        def no_consultar(_):
            raise AssertionError("El administrador no necesita pertenecer al área")

        self.parchar(graph_directory, "perfil_de", no_consultar)
        cliente = self.cliente(admin.correo)
        self.assertEqual(cliente.get(f"/expedientes/{self.sin_origen.id}").status_code, 200)
        listado = cliente.get("/expedientes?anio=todos")
        self.assertIn(self.ajeno.codigo, listado.text)
        items = [{"compania": self.ajeno.compania_socio, "numero": self.ajeno.requisicion_numero}]
        requerimientos._marcar_expedientes_de_requerimientos(self.db, admin, items)
        self.assertTrue(items[0]["expediente_accesible"])

"""La devolución exige que el analista explique la subsanación al reenviar."""

from _qa_datos import BaseQA
from pathlib import Path
import html
import json
import re

from app.config import cfg
from app.models import Documento, RevisionAprobador, TdrFirmado
from app.services import correccion_tdr_expediente as correccion_tdr


class SubsanacionExpedienteTest(BaseQA):
    def _devuelto_con_tdr(self):
        analista = self.usuario("ANALISTA_COMPRAS")
        area = self.usuario("USUARIO")
        aprobador = self.usuario("GERENTE_GENERAL")
        expediente = self.expediente(analista, "PENDIENTE_ENVIO_APROBACION", analista)
        tdr = self.tdr(area, "CONFORME", expediente_id=expediente.id)
        revision = RevisionAprobador(
            expediente_id=expediente.id, decision="DEVUELTO_CON_OBSERVACIONES",
            etapa="EXPEDIENTE", nivel=1, observaciones="Corregir proveedores",
            estado_expediente_anterior="PENDIENTE_APROBACION", aprobador_id=aprobador.id,
        )
        self.db.add(revision)
        self.db.commit()
        return analista, area, expediente, tdr, revision

    def test_solicitud_y_bloqueo_hasta_firmar(self):
        analista, area, expediente, original, _ = self._devuelto_con_tdr()
        cliente = self.cliente(analista.correo)
        respuesta = cliente.post(f"/expedientes/{expediente.id}/corregir-tdr")
        self.assertEqual(respuesta.status_code, 303)
        nuevo = correccion_tdr.pendiente(self.db, original)
        self.assertIsNotNone(nuevo)
        self.assertEqual(nuevo.cargado_por_id, area.id)
        self.assertEqual(nuevo.estado, "OBSERVADO")
        self.assertEqual(correccion_tdr.codigo_visible(self.db, nuevo), original.codigo)
        self.assertEqual(correccion_tdr.version_visible(self.db, nuevo), original.version)
        vista_pdf = self.cliente(area.correo).get(f"/tdr-eett/{nuevo.id}")
        self.assertEqual(vista_pdf.status_code, 200)
        self.assertIn("Corregir proveedores", vista_pdf.text)
        self.assertEqual(original.estado, "CONFORME")
        self.assertEqual(original.expediente_id, expediente.id)
        listado = self.cliente(area.correo).get("/tdr-eett")
        self.assertEqual(listado.status_code, 200)
        estado = json.loads(html.unescape(re.search(r"data-state='([^']+)'", listado.text).group(1)))
        self.assertEqual(len(estado["lists"]["mis"]), 1)
        self.assertEqual(estado["lists"]["mis"][0]["originLabel"], "Corrección en curso")
        self.assertEqual(estado["lists"]["mis"][0]["id"], nuevo.id)
        bandeja = self.cliente(analista.correo).get("/tdr-eett")
        self.assertEqual(bandeja.status_code, 200)
        estado = json.loads(html.unescape(re.search(r"data-state='([^']+)'", bandeja.text).group(1)))
        self.assertEqual(sum(item["code"] == original.codigo for item in estado["lists"]["bandeja"]), 1)
        repetido = cliente.post(f"/expedientes/{expediente.id}/corregir-tdr")
        self.assertEqual(repetido.status_code, 303)
        self.assertEqual(correccion_tdr.pendiente(self.db, original).id, nuevo.id)
        bloqueado = cliente.post(
            f"/expedientes/{expediente.id}/enviar-aprobacion",
            data={"respuesta_observacion": "Ya quedó atendido"},
        )
        self.assertEqual(bloqueado.status_code, 303)
        self.assertIn("termine su revisión y firma", self.ultimo_flash(cliente))

    def test_version_firmada_sustituye_documentos_sin_borrar_anteriores(self):
        analista, area, expediente, original, revision = self._devuelto_con_tdr()
        carpeta = Path(cfg().upload_dir)
        carpeta.mkdir(parents=True, exist_ok=True)
        pdf_anterior = carpeta / f"anterior_{original.id}.pdf"
        pdf_nuevo = carpeta / f"nuevo_{original.id}.pdf"
        anexo_nuevo = carpeta / f"proveedores_{original.id}.pdf"
        pdf_anterior.write_bytes(b"%PDF-1.4 anterior")
        pdf_nuevo.write_bytes(b"%PDF-1.4 nuevo firmado")
        anexo_nuevo.write_bytes(b"%PDF-1.4 proveedores nuevos")
        original.url_archivo = str(pdf_anterior)
        previo = Documento(
            expediente_id=expediente.id, tipo_documento="TDR", nombre_archivo="anterior.pdf",
            url_archivo=str(pdf_anterior), estado_documento="VIGENTE", cargado_por_id=area.id,
        )
        self.db.add(previo)
        self.db.commit()
        nuevo = correccion_tdr.crear(self.db, original, analista, revision.id, revision.observaciones)
        nuevo.version = 1
        self.assertEqual(correccion_tdr.version_visible(self.db, nuevo), original.version + 1)
        nuevo.estado = "CONFORME"
        nuevo.url_archivo = str(pdf_nuevo)
        nuevo.proveedores_url_archivo = str(anexo_nuevo)
        self.db.flush()
        aplicado = correccion_tdr.aplicar_si_corresponde(self.db, nuevo, area)
        self.db.commit()
        self.assertEqual(aplicado.id, expediente.id)
        self.assertIsNone(original.expediente_id)
        self.assertEqual(original.estado, "SUSTITUIDO")
        self.assertEqual(nuevo.expediente_id, expediente.id)
        self.db.refresh(previo)
        self.assertEqual(previo.estado_documento, "HISTORICO")
        vigente = self.db.query(Documento).filter_by(
            expediente_id=expediente.id, tipo_documento="TDR", estado_documento="VIGENTE"
        ).one()
        self.assertEqual(Path(vigente.url_archivo).read_bytes(), pdf_nuevo.read_bytes())

    def test_correccion_firmada_sin_anexos_opcionales_se_aplica(self):
        analista, area, expediente, original, revision = self._devuelto_con_tdr()
        carpeta = Path(cfg().upload_dir)
        carpeta.mkdir(parents=True, exist_ok=True)
        pdf_nuevo = carpeta / f"correccion_sin_anexos_{original.id}.pdf"
        pdf_nuevo.write_bytes(b"%PDF-1.4 correccion firmada")
        anterior = Documento(
            expediente_id=expediente.id, tipo_documento="PROVEEDORES_PROPUESTOS",
            nombre_archivo="proveedores anteriores.pdf", url_archivo=str(pdf_nuevo),
            estado_documento="VIGENTE", cargado_por_id=area.id,
        )
        self.db.add(anterior)
        self.db.commit()

        nuevo = correccion_tdr.crear(self.db, original, analista, revision.id, revision.observaciones)
        nuevo.estado = "CONFORME"
        nuevo.url_archivo = str(pdf_nuevo)
        nuevo.proveedores_url_archivo = None
        nuevo.informe_url_archivo = None
        self.db.flush()

        aplicado = correccion_tdr.aplicar_si_corresponde(self.db, nuevo, area)
        self.db.commit()
        self.assertEqual(aplicado.id, expediente.id)
        self.db.refresh(anterior)
        self.assertEqual(anterior.estado_documento, "HISTORICO")
        self.assertEqual(self.db.query(Documento).filter_by(
            expediente_id=expediente.id, tipo_documento="TDR", estado_documento="VIGENTE",
        ).count(), 1)
        self.assertEqual(self.db.query(Documento).filter_by(
            expediente_id=expediente.id, tipo_documento="PROVEEDORES_PROPUESTOS", estado_documento="VIGENTE",
        ).count(), 0)

    def test_correccion_elaborada_abre_editor_del_area(self):
        analista, area, expediente, original, revision = self._devuelto_con_tdr()
        original.datos_json = '{"tipo":"TDR","denominacion":"Servicio de prueba"}'
        nuevo = correccion_tdr.crear(self.db, original, analista, revision.id, revision.observaciones)
        self.db.commit()
        vista = self.cliente(area.correo).get(f"/documentos-tecnicos/{nuevo.id}/editar")
        self.assertEqual(vista.status_code, 200)
        self.assertIn("Servicio de prueba", vista.text)

    def test_reenvio_devuelto_exige_respuesta(self):
        analista = self.usuario("ANALISTA_COMPRAS")
        aprobador = self.usuario("GERENTE_GENERAL")
        expediente = self.expediente(analista, "PENDIENTE_ENVIO_APROBACION", analista)
        self.db.add(RevisionAprobador(
            expediente_id=expediente.id,
            decision="DEVUELTO_CON_OBSERVACIONES",
            etapa="EXPEDIENTE",
            nivel=1,
            observaciones="Aclarar el sustento",
            estado_expediente_anterior="PENDIENTE_APROBACION",
            aprobador_id=aprobador.id,
        ))
        self.db.commit()

        cliente = self.cliente(analista.correo)
        respuesta = cliente.post(
            f"/expedientes/{expediente.id}/enviar-aprobacion",
            data={"respuesta_observacion": "   "},
        )
        self.assertEqual(respuesta.status_code, 303)
        self.assertIn("Explique qué subsanó", self.ultimo_flash(cliente))
        self.db.refresh(expediente)
        self.assertEqual(expediente.estado, "PENDIENTE_ENVIO_APROBACION")

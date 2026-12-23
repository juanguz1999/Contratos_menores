"""Las especialidades del TDR revisan independientemente en la misma ronda."""

from pathlib import Path
import json

import fitz

from _qa_datos import BaseQA
from app.models import TdrRevisionPaso, TdrFirmadoRevision
from app.services import documentos_tecnicos as dt, flujos


def test_reordenar_especialidades_no_reinicia_revision_paralela():
    actual = [("ANALISTA_COMPRAS", 2), ("CONTABILIDAD", 3)]
    assert flujos.misma_revision_paralela(actual, list(reversed(actual)))
    assert not flujos.misma_revision_paralela(actual, [("ANALISTA_COMPRAS", 4), ("CONTABILIDAD", 3)])
    assert not flujos.misma_revision_paralela(actual, [("ANALISTA_COMPRAS", 2)])


class RevisionParalela(BaseQA):
    def setUp(self):
        super().setUp()
        self.autor = self.usuario("USUARIO", "Elaborador")
        self.revisores = [
            self.usuario(rol, rol) for rol in
            ("ANALISTA_COMPRAS", "CONTABILIDAD", "PRESUPUESTO", "SSOMA")
        ]
        self.tdr = self.tdr(self.autor)
        ruta = Path(self.carpeta_subidas) / "revision-paralela.pdf"
        with fitz.open() as pdf:
            pdf.new_page()
            pdf.save(ruta)
        self.sql("UPDATE cm.TdrFirmado SET UrlArchivo=:ruta WHERE TdrFirmadoId=:id",
                 ruta=str(ruta), id=self.tdr.id)
        for orden, revisor in enumerate(self.revisores, 1):
            self.db.add(TdrRevisionPaso(tdr_id=self.tdr.id, version=1,
                orden=orden, rol=revisor.roles[-1].rol, dias=2, estado="PENDIENTE"))
        self.db.commit()

    def test_apoyo_ia_se_oculta_al_revisor_que_ya_observo(self):
        cliente = self.cliente(self.revisores[0].correo)
        url = f"/tdr-eett/{self.tdr.id}"
        antes = cliente.get(url)
        self.assertEqual(antes.status_code, 200)
        self.assertIn('class="revision-ia-inline"', antes.text)
        self.assertNotIn('class="revision-ia-disclosure"', antes.text)
        self.assertIn("Revisar con IA", antes.text)
        respuesta = cliente.post(url + "/verificar", data={"decision": "OBSERVADO",
            "campo": "general", "observacion": "Precisar las condiciones del servicio"})
        self.assertEqual(respuesta.status_code, 303)
        despues = cliente.get(url)
        self.assertEqual(despues.status_code, 200)
        self.assertNotIn('id="revision-integral-ia"', despues.text)
        pendiente = self.cliente(self.revisores[1].correo).get(url)
        self.assertIn('id="revision-integral-ia"', pendiente.text)

    def test_aviso_muestra_contabilidad_pendiente_y_no_analista_fuera_del_flujo(self):
        pasos = dt.pasos_vigentes(self.tdr)
        for paso in pasos:
            if paso.rol not in ("SSOMA", "CONTABILIDAD"):
                paso.estado = "CONFORME"
        ssoma = next(p for p in pasos if p.rol == "SSOMA")
        ssoma.estado, ssoma.observacion = "OBSERVADO", "Precisar seguridad"
        self.db.commit()
        pagina = self.cliente(self.autor.correo).get(f"/tdr-eett/{self.tdr.id}")
        self.assertEqual(pagina.status_code, 200)
        self.assertIn("Revisión pendiente: Contabilidad.", pagina.text)
        self.assertIn("Ya hay observaciones.", pagina.text)
        self.assertNotIn("Le corresponde al analista de compras.", pagina.text)
        self.assertIn("se devolverá al elaborador", pagina.text)

    def test_pdf_usa_tarjetas_compartidas_con_observacion_y_pendientes(self):
        import html
        import re
        paso = next(p for p in dt.pasos_vigentes(self.tdr) if p.rol == "SSOMA")
        paso.estado, paso.observacion, paso.campo = "OBSERVADO", "Precisar seguridad", "general"
        self.db.commit()
        pagina = self.cliente(self.autor.correo).get(f"/tdr-eett/{self.tdr.id}")
        self.assertEqual(pagina.status_code, 200)
        estado = json.loads(html.unescape(re.search(
            r"id=\"documento-revision-vue\" data-state='([^']+)'", pagina.text)[1]))
        ssoma = next(p for p in estado["steps"] if p["role"] == "SSOMA")
        self.assertEqual(ssoma["status"], "OBSERVADO")
        self.assertEqual(ssoma["observation"], "Precisar seguridad")
        self.assertTrue(any(p["current"] for p in estado["steps"]))
        self.assertFalse(estado["canEdit"])
        self.assertNotIn('class="tdrd-secuencia aprob-timeline"', pagina.text)

    def test_detalle_omite_seccion_datos_documento(self):
        pagina = self.cliente(self.autor.correo).get(f"/tdr-eett/{self.tdr.id}")
        self.assertEqual(pagina.status_code, 200)
        self.assertNotIn("Datos del documento", pagina.text)
        self.assertNotIn('tdrd-datos-grid', pagina.text)
        self.assertIn('id="documento-revision-vue"', pagina.text)

    def test_resumen_no_repite_titulo_y_usa_creador_compacto(self):
        pagina = self.cliente(self.autor.correo).get(f"/tdr-eett/{self.tdr.id}")
        self.assertEqual(pagina.status_code, 200)
        self.assertNotIn('class="exp-title"', pagina.text)
        self.assertIn('id="tdr-creador-vue" data-compact="true"', pagina.text)
        self.assertIn('aria-label="Resumen del documento"', pagina.text)

    def test_respuesta_se_integra_solo_en_especialidad_que_observo_version_anterior(self):
        from app.services.revision_tdr_vista import para_pdf
        ssoma = next(p for p in dt.pasos_vigentes(self.tdr) if p.rol == "SSOMA")
        ssoma.estado, ssoma.observacion, ssoma.campo = "OBSERVADO", "Precisar seguridad ocupacional", "general"
        ssoma.usuario_id = self.revisores[-1].id
        self.tdr.version = 2
        self.tdr.revisiones.append(TdrFirmadoRevision(version=2, accion="NUEVA_VERSION",
            comentario="Respuesta del área: Se actualizó la cláusula.\nPDF sin firmar (se firma en el aplicativo cuando esté validado).",
            usuario_id=self.autor.id))
        for orden, rol in enumerate(("SSOMA", "CONTABILIDAD"), 1):
            self.tdr.revision_pasos.append(TdrRevisionPaso(version=2, orden=orden,
                rol=rol, dias=2, estado="PENDIENTE"))
        self.db.commit()
        vista = para_pdf(self.db, self.tdr)
        por_rol = {p.role: p for p in vista.steps}
        atencion = por_rol["SSOMA"].attention
        self.assertEqual(atencion.version, 1)
        self.assertEqual(atencion.observation, "Precisar seguridad ocupacional")
        self.assertEqual(atencion.response, "Se actualizó la cláusula.")
        self.assertEqual(atencion.author, self.autor.nombre_completo)
        self.assertIsNone(por_rol["CONTABILIDAD"].attention)
        self.assertFalse(atencion.general)
        pagina = self.cliente(self.revisores[-1].correo).get(f"/tdr-eett/{self.tdr.id}")
        self.assertEqual(pagina.status_code, 200)
        self.assertNotIn('class="tdrd-respuesta u-mt-10"', pagina.text)

    def test_respuesta_general_no_se_presenta_como_respuesta_individual(self):
        from app.services.revision_tdr_vista import atenciones_anteriores
        for paso in dt.pasos_vigentes(self.tdr):
            paso.estado, paso.observacion = "OBSERVADO", "Revisar condiciones"
        self.tdr.version = 2
        self.tdr.revisiones.append(TdrFirmadoRevision(version=2, accion="NUEVA_VERSION",
            comentario="Respuesta del área: Se atendieron las observaciones.", usuario_id=self.autor.id))
        self.db.commit()
        atenciones = atenciones_anteriores(self.tdr)
        self.assertTrue(all(a.general for a in atenciones.values()))
        self.tdr.version = 3
        self.assertEqual(atenciones_anteriores(self.tdr), {})

    def test_eliminar_datos_conserva_observaciones(self):
        self.tdr.estado = "OBSERVADO"
        self.tdr.observacion_verificacion = "Observacion que debe conservarse"
        paso = dt.pasos_vigentes(self.tdr)[0]
        paso.estado = "OBSERVADO"
        paso.observacion = "Observacion que debe conservarse"
        self.db.commit()
        pagina = self.cliente(self.autor.correo).get(f"/tdr-eett/{self.tdr.id}")
        self.assertEqual(pagina.status_code, 200)
        self.assertNotIn("Datos del documento", pagina.text)
        self.assertIn("Observacion que debe conservarse", pagina.text)
        self.assertIn('tdrd-hist-card', pagina.text)

    def test_contabilidad_aprueba_y_observacion_ssoma_solo_aparece_en_su_tarjeta(self):
        for paso in dt.pasos_vigentes(self.tdr):
            if paso.rol not in ("SSOMA", "CONTABILIDAD"):
                paso.estado = "CONFORME"
        ssoma = next(p for p in dt.pasos_vigentes(self.tdr) if p.rol == "SSOMA")
        ssoma.estado, ssoma.observacion, ssoma.campo = "OBSERVADO", "Corregir seguridad ocupacional", "general"
        self.db.commit()
        contabilidad = self.revisores[1]
        cliente = self.cliente(contabilidad.correo)
        cliente.post(f"/tdr-eett/{self.tdr.id}/verificar", data={"decision": "CONFORME"})
        self.db.expire_all()
        self.assertEqual(self.tdr.estado, "OBSERVADO")
        pagina = cliente.get(f"/tdr-eett/{self.tdr.id}")
        self.assertEqual(pagina.status_code, 200)
        self.assertNotIn("Observación del analista:", pagina.text)
        self.assertNotIn('class="tdrd-obs-cita"', pagina.text)
        import html
        import re
        estado = json.loads(html.unescape(re.search(
            r"id=\"documento-revision-vue\" data-state='([^']+)'", pagina.text)[1]))
        por_rol = {p["role"]: p for p in estado["steps"]}
        self.assertEqual(por_rol["SSOMA"]["observation"], "Corregir seguridad ocupacional")
        self.assertEqual(por_rol["CONTABILIDAD"]["status"], "CONFORME")
        self.assertIsNone(por_rol["CONTABILIDAD"]["observation"])

    def test_apoyo_ia_no_aparece_tras_devolver_documento_al_elaborador(self):
        for revisor in self.revisores:
            cliente = self.cliente(revisor.correo)
            cliente.post(f"/tdr-eett/{self.tdr.id}/verificar", data={"decision": "OBSERVADO",
                "campo": "general", "observacion": "Precisar las condiciones del servicio"})
        self.db.expire_all()
        self.assertEqual(self.tdr.estado, "OBSERVADO")
        detalle = self.cliente(self.revisores[0].correo).get(f"/tdr-eett/{self.tdr.id}")
        self.assertNotIn('id="revision-integral-ia"', detalle.text)

    def test_todas_pueden_revisar_en_cualquier_orden_y_ultima_pasa_a_firma(self):
        for revisor in reversed(self.revisores):
            self.assertTrue(dt.puede_revisar(self.tdr, revisor))
        for revisor in reversed(self.revisores):
            respuesta = self.cliente(revisor.correo).post(
                f"/tdr-eett/{self.tdr.id}/verificar", data={"decision": "CONFORME"}
            )
            self.assertEqual(respuesta.status_code, 303)
            estado = self.leer_tdr(self.tdr.id)["Estado"]
            self.assertEqual(estado, "PENDIENTE_FIRMA" if revisor is self.revisores[0]
                             else "PENDIENTE_VERIFICACION")
        self.db.expire_all()
        self.assertEqual([p.estado for p in dt.pasos_vigentes(self.tdr)], ["CONFORME"] * 4)

    def test_word_editado_admite_observacion_en_pdf_y_rechaza_campo_anterior(self):
        self.tdr.datos_json = dt.serializar({"tipo": "TDR", "numero_cmn": "123",
                                            "_word_manual": {"archivo": "word_qa.docx"}})
        self.db.commit()
        cliente = self.cliente(self.revisores[0].correo)
        ruta = f"/documentos-tecnicos/{self.tdr.id}"
        import html
        import re
        detalle = cliente.get(ruta)
        self.assertEqual(detalle.status_code, 200)
        consulta = json.loads(html.unescape(re.search(
            r"id=\"documento-consulta-vue\" data-state='([^']+)'", detalle.text)[1]))
        self.assertTrue(consulta["manualWord"])
        self.assertEqual(consulta["dataState"]["values"], {})
        datos = {"version": self.tdr.version, "edicion": self.tdr.edicion, "decision": "OBSERVADO",
                 "observacion": "Página 1, corrija el CMN 1234.", "campo": "denominacion"}
        self.assertEqual(cliente.post(ruta + "/revisar", data=datos).status_code, 409)
        datos["campo"] = "general"
        self.assertEqual(cliente.post(ruta + "/revisar", data=datos).status_code, 303)

    def test_solo_el_rol_pendiente_puede_decidir(self):
        ajeno = self.usuario("GERENTE", "Sin rol de revisión")
        self.assertFalse(dt.puede_revisar(self.tdr, ajeno))
        self.assertFalse(dt.puede_revisar(self.tdr, self.autor))
        respuesta = self.cliente(ajeno.correo).post(
            f"/tdr-eett/{self.tdr.id}/verificar", data={"decision": "CONFORME"}
        )
        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual([p.estado for p in dt.pasos_vigentes(self.tdr)], ["PENDIENTE"] * 4)

    def test_editor_acepta_revisiones_fuera_del_orden_mostrado(self):
        self.sql("UPDATE cm.TdrFirmado SET DatosJson=:datos WHERE TdrFirmadoId=:id",
            datos=json.dumps({"tipo": "TDR", "denominacion": self.tdr.denominacion}), id=self.tdr.id)
        edicion_inicial = self.sql("SELECT Edicion FROM cm.TdrFirmado WHERE TdrFirmadoId=:id",
                                   id=self.tdr.id).scalar()
        for revisor in reversed(self.revisores):
            respuesta = self.cliente(revisor.correo).post(
                f"/documentos-tecnicos/{self.tdr.id}/revisar",
                data={"edicion": edicion_inicial, "version": 1, "decision": "CONFORME"},
            )
            self.assertEqual(respuesta.status_code, 303)
            self.assertEqual(self.leer_tdr(self.tdr.id)["Estado"],
                "PENDIENTE_FIRMA" if revisor is self.revisores[0] else "PENDIENTE_VERIFICACION")

    def _decidir(self, revisor, decision, texto="", estructurado=False, version=1):
        datos = {"decision": decision, "observacion": texto}
        if estructurado:
            datos.update(edicion=1, version=version, campo="general")
        ruta = f"/documentos-tecnicos/{self.tdr.id}/revisar" if estructurado else f"/tdr-eett/{self.tdr.id}/verificar"
        return self.cliente(revisor.correo).post(ruta, data=datos)

    def _ronda_con_observaciones(self, estructurado=False, tipo="TDR"):
        self.tdr.tipo_documento = tipo
        if estructurado:
            self.tdr.datos_json = dt.serializar({"tipo": tipo, "denominacion": "Prueba paralela", "respuesta": "Anterior"})
        self.db.commit()
        decisiones = [("OBSERVADO", "Precisar las actividades"), ("CONFORME", ""),
                      ("OBSERVADO", "Corregir la forma de pago"), ("CONFORME", "")]
        for indice, (decision, texto) in enumerate(decisiones):
            respuesta = self._decidir(self.revisores[indice], decision, texto, estructurado)
            self.assertEqual(respuesta.status_code, 303)
            self.db.expire_all()
            self.assertEqual(self.tdr.estado, "OBSERVADO" if indice == 3 else "PENDIENTE_VERIFICACION")
            avisos = self.sql("SELECT COUNT(*) FROM cm.TdrAviso WHERE TdrFirmadoId=:id AND Clave LIKE :clave",
                id=self.tdr.id, clave="%:observado").scalar()
            self.assertEqual(avisos, 1 if indice == 3 else 0)
            if indice < 3:
                self.assertTrue(dt.puede_revisar(self.tdr, self.revisores[indice + 1]))
                self.assertFalse(dt.puede_revisar(self.tdr, self.revisores[indice]))
                if estructurado:
                    from app.routes.documentos_tecnicos import puede_editar
                    self.assertFalse(puede_editar(self.tdr, self.autor))
        self.assertEqual([p.estado for p in dt.pasos_vigentes(self.tdr)],
            ["OBSERVADO", "CONFORME", "OBSERVADO", "CONFORME"])
        self.assertIn("Precisar las actividades", self.tdr.observacion_verificacion)
        self.assertIn("Corregir la forma de pago", self.tdr.observacion_verificacion)
        self.assertEqual(self.tdr.verificado_por_id, self.revisores[2].id)
        antes = [(p.estado, p.observacion) for p in dt.pasos_vigentes(self.tdr)]
        self._decidir(self.revisores[0], "CONFORME", estructurado=estructurado)
        self.db.expire_all()
        self.assertEqual(antes, [(p.estado, p.observacion) for p in dt.pasos_vigentes(self.tdr)])
        if estructurado:
            pagina = self.cliente(self.autor.correo).get(f"/documentos-tecnicos/{self.tdr.id}")
            self.assertEqual(pagina.status_code, 200)
            self.assertIn("Precisar las actividades", pagina.text)
            self.assertIn("Corregir la forma de pago", pagina.text)
            self.assertEqual(dt.cargar(self.tdr.datos_json)["respuesta"], "")

    def test_pdf_espera_todas_y_reune_observaciones_aunque_la_ultima_sea_conforme(self):
        self._ronda_con_observaciones()

    def test_editor_espera_todas_y_reune_observaciones_aunque_la_ultima_sea_conforme(self):
        self._ronda_con_observaciones(estructurado=True)

    def test_eett_subida_espera_todas_las_especialidades(self):
        self._ronda_con_observaciones(tipo="EETT")

    def test_eett_elaborada_espera_todas_las_especialidades(self):
        self._ronda_con_observaciones(estructurado=True, tipo="EETT")

    def test_no_repite_observacion_ni_reemplaza_la_decision_de_otra_persona_del_rol(self):
        otro = self.usuario("ANALISTA_COMPRAS", "Otro revisor")
        self._decidir(self.revisores[0], "OBSERVADO", "Corregir alcance")
        self._decidir(self.revisores[0], "OBSERVADO", "Segunda decisión")
        self._decidir(otro, "CONFORME")
        self.db.expire_all()
        pasos = dt.pasos_vigentes(self.tdr)
        self.assertEqual(pasos[0].estado, "OBSERVADO")
        self.assertEqual(pasos[0].observacion, "Corregir alcance")
        self.assertEqual([p.estado for p in pasos[1:]], ["PENDIENTE"] * 3)

    def test_usuario_con_dos_roles_no_decide_dos_veces_tras_observar(self):
        from app.models import UsuarioRol
        self.revisores[0].roles.append(UsuarioRol(rol="CONTABILIDAD"))
        self.db.commit()
        self._decidir(self.revisores[0], "OBSERVADO", "Corregir alcance")
        self.db.expire_all()
        self.assertFalse(dt.puede_revisar(self.tdr, self.revisores[0]))
        self.assertTrue(dt.puede_revisar(self.tdr, self.revisores[1]))

    def test_version_anterior_no_modifica_una_ronda_pendiente(self):
        self.tdr.datos_json = dt.serializar({"tipo": "TDR", "denominacion": "Prueba"})
        self.db.commit()
        respuesta = self._decidir(self.revisores[0], "OBSERVADO", "No pertenece a esta versión", True, version=0)
        self.assertEqual(respuesta.status_code, 409)
        self.db.expire_all()
        self.assertEqual([p.estado for p in dt.pasos_vigentes(self.tdr)], ["PENDIENTE"] * 4)

    def test_pdf_historico_sin_pasos_espera_a_todas_las_personas(self):
        segundo = self.usuario("ANALISTA_COMPRAS", "Segundo analista histórico")
        for paso in list(self.tdr.revision_pasos):
            self.db.delete(paso)
        self.db.commit()
        self.db.expire(self.tdr, ["revision_pasos"])
        self.flujo_tdr(self.revisores[0], segundo)
        self.db.commit()
        self._decidir(self.revisores[0], "OBSERVADO", "Precisar objeto")
        self.db.expire_all()
        self.assertEqual(self.tdr.estado, "PENDIENTE_VERIFICACION")
        self.assertTrue(flujos.le_toca_verificar(self.tdr, segundo, flujos.pasos(self.db, "TDR")))
        self.assertFalse(flujos.le_toca_verificar(self.tdr, self.revisores[0], flujos.pasos(self.db, "TDR")))
        self._decidir(segundo, "OBSERVADO", "Precisar plazo")
        self.db.expire_all()
        self.assertEqual(self.tdr.estado, "OBSERVADO")
        self.assertIn("Precisar objeto", self.tdr.observacion_verificacion)
        self.assertIn("Precisar plazo", self.tdr.observacion_verificacion)

    def test_relee_decisiones_despues_de_reservar_aunque_la_sesion_tenga_datos_antiguos(self):
        from app.db import Session
        from app.models import TdrFirmado
        from app.services import revision_tdr
        with Session() as db:
            anterior = db.get(TdrFirmado, self.tdr.id)
            self.assertEqual([p.estado for p in dt.pasos_vigentes(anterior)], ["PENDIENTE"] * 4)
            self._decidir(self.revisores[0], "OBSERVADO", "No perder esta observación")
            resultado = revision_tdr.registrar(db, anterior, db.get(type(self.revisores[1]), self.revisores[1].id),
                revision_tdr.DecisionRevision(1, "CONFORME"))
            db.commit()
            self.assertEqual(resultado.estado, "PENDIENTE_VERIFICACION")
            self.assertEqual([p.estado for p in dt.pasos_vigentes(anterior)],
                ["OBSERVADO", "CONFORME", "PENDIENTE", "PENDIENTE"])

    def test_cambio_de_ruta_conserva_las_observaciones_y_no_pasa_a_firma(self):
        self._decidir(self.revisores[0], "OBSERVADO", "Conservar observación")
        self._decidir(self.revisores[1], "CONFORME")
        self.db.expire_all()
        actor = self.usuario("ADMINISTRADOR", "Administrador de prueba")
        ruta = [{"rol": "ANALISTA_COMPRAS", "dias": 3}, {"rol": "CONTABILIDAD", "dias": 3}]
        dt.actualizar_ruta_en_revision(self.db, "TDR", ruta, actor.id)
        self.db.commit()
        self.db.expire_all()
        self.assertEqual(self.tdr.estado, "OBSERVADO")
        self.assertEqual([p.estado for p in dt.pasos_vigentes(self.tdr)], ["OBSERVADO", "CONFORME"])
        self.assertEqual(self.tdr.observacion_verificacion, "Conservar observación")

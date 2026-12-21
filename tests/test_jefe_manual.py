"""Designación administrativa: permisos, estados, concurrencia y conservación."""
from _qa_datos import BaseQA
from app.models import Auditoria, FirmaOrden, TdrAviso
from app.services import documentos_tecnicos as dt, jefe_manual


class DesignacionJefe(BaseQA):
    def setUp(self):
        super().setUp()
        self.autor = self.usuario("USUARIO")
        self.admin = self.usuario("ADMINISTRADOR")
        self.jefe = self.usuario("USUARIO")
        self.nuevo = self.usuario("USUARIO")
        self.t = self.tdr(self.autor, jefe_area_id=self.jefe.id)
        self.client = self.cliente(self.admin.correo)

    def datos(self, **extra):
        datos = dict(jefe_id=str(self.nuevo.id), edicion=str(self.t.edicion),
                     anterior_id=str(self.t.jefe_area_id), motivo="Reemplazo temporal por vacaciones")
        datos.update(extra)
        return datos

    def enviar(self, datos=None, client=None):
        return (client or self.client).post(f"/tdr-eett/{self.t.id}/jefe-admin",
                                          data=datos or self.datos())

    def test_admin_cambia_fuera_del_departamento_con_auditoria_y_cola(self):
        from app.domain.departamentos_entra import DepartamentoEntra
        from app.integrations import departamentos_entra
        self.parchar(departamentos_entra, "departamento_de", lambda *a: DepartamentoEntra("no_disponible"))
        respuesta = self.enviar()
        self.assertEqual(respuesta.status_code, 303)
        self.db.expire_all()
        self.assertEqual(self.t.jefe_area_id, self.nuevo.id)
        self.assertEqual(self.db.query(Auditoria).filter_by(evento="TDR_JEFE_DESIGNADO_ADMIN").count(), 1)
        self.assertEqual(self.db.query(TdrAviso).filter_by(tdr_id=self.t.id).count(), 2)
        self.assertEqual(self.correos, [])

    def test_usuario_y_autor_no_pueden_usar_excepcion(self):
        for usuario in (self.autor, self.nuevo):
            respuesta = self.enviar(client=self.cliente(usuario.correo))
            self.assertEqual(respuesta.status_code, 403)
        self.db.expire_all()
        self.assertEqual(self.t.jefe_area_id, self.jefe.id)

    def test_motivo_obligatorio_e_inactivos_y_autofirma_rechazados(self):
        self.nuevo.activo = False
        self.db.commit()
        for datos in (self.datos(motivo=""), self.datos(jefe_id=str(self.autor.id)), self.datos()):
            self.assertEqual(self.enviar(datos).status_code, 422, repr(datos))
        self.db.expire_all()
        self.assertEqual(self.t.jefe_area_id, self.jefe.id)

    def test_pagina_obsoleta_no_sobrescribe_otra_designacion(self):
        anterior = self.datos()
        self.assertEqual(self.enviar(anterior).status_code, 303)
        self.assertEqual(self.enviar(anterior).status_code, 409)
        self.assertEqual(self.db.query(Auditoria).filter_by(evento="TDR_JEFE_DESIGNADO_ADMIN").count(), 1)

    def test_no_modifica_firma_realizada(self):
        self.t.estado = "PENDIENTE_FIRMA"
        self.db.add(FirmaOrden(tdr_id=self.t.id, paso=2, rol="JEFE_AREA", estado="FIRMADA"))
        self.db.commit()
        self.assertEqual(self.enviar().status_code, 409)
        self.db.expire_all()
        self.assertEqual(self.t.jefe_area_id, self.jefe.id)

    def test_conforme_bloqueado(self):
        self.t.estado = "CONFORME"
        self.db.commit()
        self.assertEqual(self.enviar().status_code, 409)

    def test_invalida_enlace_del_jefe_anterior(self):
        self.t.estado = "PENDIENTE_FIRMA"
        paso = FirmaOrden(tdr_id=self.t.id, paso=2, rol="JEFE_AREA", estado="PENDIENTE",
                          token_hash="a" * 64, token_usuario_id=self.jefe.id)
        self.db.add(paso)
        self.db.commit()
        self.assertEqual(self.enviar().status_code, 303)
        self.db.refresh(paso)
        self.assertIsNone(paso.token_hash)
        self.assertIsNone(paso.token_usuario_id)

    def test_formulario_conserva_designacion_al_guardar_borrador(self):
        from app.domain.departamentos_entra import DepartamentoEntra
        from app.integrations import departamentos_entra
        self.t.estado = "BORRADOR"
        self.t.datos_json = dt.serializar(dt.recoger({"tipo": "TDR", "denominacion": "Servicio QA"}))
        self.db.commit()
        self.assertEqual(self.enviar().status_code, 303)
        self.db.refresh(self.t)
        self.assertEqual(dt.cargar(self.t.datos_json)["jefe_area_id"], self.nuevo.id)
        self.parchar(departamentos_entra, "departamento_de", lambda *a: DepartamentoEntra("no_disponible"))
        autor = self.cliente(self.autor.correo)
        pagina = autor.get(f"/documentos-tecnicos/{self.t.id}/editar")
        self.assertEqual(pagina.status_code, 200)
        self.assertIn(self.nuevo.id, [p["id"] for p in pagina.context["editor_vue_config"]["jefes"]])
        respuesta = autor.post("/documentos-tecnicos/guardar", data={
            "accion": "guardar", "tid": self.t.id, "edicion": self.t.edicion,
            "tipo": "TDR", "denominacion": "Servicio QA", "jefe_area_id": self.nuevo.id,
        })
        self.assertEqual(respuesta.status_code, 303)
        self.db.refresh(self.t)
        self.assertEqual(dt.cargar(self.t.datos_json)["_jefe_designado_admin"], self.nuevo.id)

    def test_panel_solo_administrador_autorizado_y_sin_elaborador(self):
        panel = jefe_manual.panel(self.db, self.admin, self.t, True)
        self.assertIsNotNone(panel)
        self.assertNotIn(self.autor.id, [p.id for p in panel.opciones])
        self.assertIsNone(jefe_manual.panel(self.db, self.admin, self.t, False))
        self.assertIsNone(jefe_manual.panel(self.db, self.autor, self.t, True))

    def test_panel_vue_visible_solo_para_administrador(self):
        pagina = self.client.get(f"/tdr-eett/{self.t.id}")
        self.assertEqual(pagina.status_code, 200)
        self.assertIsNotNone(pagina.context["jefe_manual_panel"])
        self.assertIn('id="documento-jefe-admin-vue"', pagina.text)
        self.assertFalse(pagina.context["puede_cambiar_jefe"])
        normal = self.cliente(self.autor.correo).get(f"/tdr-eett/{self.t.id}")
        self.assertIsNone(normal.context["jefe_manual_panel"])
        self.assertNotIn('id="documento-jefe-admin-vue"', normal.text)

    def test_marcador_enviado_por_usuario_no_otorga_excepcion(self):
        from app.domain.departamentos_entra import DepartamentoEntra
        from app.integrations import departamentos_entra
        self.parchar(departamentos_entra, "departamento_de", lambda *a: DepartamentoEntra("sin_departamento"))
        respuesta = self.cliente(self.autor.correo).post("/documentos-tecnicos/guardar", data={
            "accion": "guardar", "tipo": "TDR", "denominacion": "Servicio QA",
            "clave": "designacion-falsa-000001", "jefe_area_id": self.nuevo.id,
            "_jefe_designado_admin": self.nuevo.id,
        })
        self.assertEqual(respuesta.status_code, 422)

    def test_error_de_confirmacion_revierte_designacion_y_avisos(self):
        from unittest.mock import patch
        from sqlalchemy.exc import SQLAlchemyError
        with patch.object(self.db, "commit", side_effect=SQLAlchemyError("Fallo QA")):
            with self.assertRaises(jefe_manual.ErrorDesignacion) as error:
                jefe_manual.cambiar(self.db, self.admin, self.t.id, self.nuevo.id,
                                    self.t.edicion, self.jefe.id, "Reemplazo temporal por vacaciones")
        self.assertEqual(error.exception.status, 503)
        self.db.refresh(self.t)
        self.assertEqual(self.t.jefe_area_id, self.jefe.id)
        self.assertEqual(self.db.query(TdrAviso).filter_by(tdr_id=self.t.id).count(), 0)

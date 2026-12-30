"""Elección SSOMA por versión, configuración y entrega durable sin destinatarios adicionales."""
from datetime import date, timedelta
import html
import json
import re
import secrets
from unittest.mock import AsyncMock, patch

from sqlalchemy import select, update

from _qa_datos import BaseQA
from app.models import (Auditoria, ConfiguracionAvisoSSOMA, Notificacion, OrdenExpediente,
    ParticipanteExpediente, Proveedor, TdrAviso, TdrRevisionPaso)
from app.routes.web import orden as web_orden
from app.repositories import avisos_ssoma as repo
from app.services import avisos_ssoma as avisos, correo_avisos, documentos_tecnicos as dt, revision_tdr


class AvisosSSOMA(BaseQA):
    def setUp(self):
        super().setUp()
        self.admin = self.usuario("ADMINISTRADOR")
        self.autor = self.usuario("USUARIO")
        self.ssoma = self.usuario("SSOMA")
        self.compras = self.usuario("ANALISTA_COMPRAS")
        self.documento = self.tdr(self.autor)
        self.documento.revision_pasos = [TdrRevisionPaso(version=1, ruta_version=1,
            orden=i, rol=rol, dias=2, estado="PENDIENTE")
            for i, rol in enumerate(("ANALISTA_COMPRAS", "SSOMA"), 1)]
        self.db.execute(update(ConfiguracionAvisoSSOMA).values(habilitado=True, version=0))
        self.db.commit()

    def decidir(self, usuario=None, recibir=True, decision="CONFORME"):
        resultado = revision_tdr.registrar(self.db, self.documento, usuario or self.ssoma,
            revision_tdr.DecisionRevision(1, decision, "Precisar alcance", "general", recibir))
        self.db.commit()
        return resultado

    def orden(self):
        exp = self.expediente(self.autor, "ORDEN_NOTIFICADA", self.compras)
        self.documento.expediente_id = exp.id
        proveedor = Proveedor(razon_social="Proveedor sintético", numero_documento=secrets.token_hex(9))
        self.db.add(proveedor)
        self.db.flush()
        orden = OrdenExpediente(expediente_id=exp.id, proveedor_id=proveedor.id,
            tipo_orden="ORDEN_DE_SERVICIO", numero_orden="OS-QA", monto=100,
            fecha_emision=date.today(), registrado_por_id=self.compras.id)
        self.db.add(orden)
        self.db.commit()
        return exp, orden

    def aviso(self):
        return self.db.scalar(select(TdrAviso).where(TdrAviso.clave.like("ssoma:os:%")))

    def preparar_envio(self):
        self.decidir()
        exp, orden = self.orden()
        self.documento.estado = "CONFORME"
        exp.estado = "ORDEN_EMITIDA"
        self.db.add(ParticipanteExpediente(expediente_id=exp.id, proveedor_id=orden.proveedor_id,
            registrado_por_id=self.compras.id))
        self.db.commit()
        self.parchar(web_orden.firma_orden_service, "firmas_completas", lambda *args: True)
        self.parchar(web_orden, "get_requirement_header", lambda *args: {})
        return exp

    def cambiar(self, habilitado, version=0, usuario=None):
        return self.cliente((usuario or self.admin).correo).post(
            "/admin/flujos/notificaciones-ssoma", json={"habilitado": habilitado, "version": version})

    def test_solo_ssoma_en_su_turno_y_tdr_ve_la_opcion_sin_consultas_para_otros(self):
        with patch.object(repo, "configuracion", wraps=repo.configuracion) as leer:
            for usuario in (self.autor, self.compras, self.admin):
                self.assertFalse(avisos.mostrar_opcion(self.db, self.documento, usuario))
            leer.assert_not_called()
            self.assertTrue(avisos.mostrar_opcion(self.db, self.documento, self.ssoma))
            leer.assert_called_once()
        self.documento.tipo_documento = "EETT"
        self.assertFalse(avisos.mostrar_opcion(self.db, self.documento, self.ssoma))

    def test_admin_configura_persiste_audita_y_rechaza_cambios_desactualizados(self):
        self.assertEqual(self.cambiar(False).json(), {"habilitado": False, "version": 1})
        self.assertEqual(self.cambiar(True).status_code, 409)
        with self.nueva_sesion() as otra:
            self.assertFalse(avisos.configuracion(otra).habilitado)
        self.assertFalse(avisos.mostrar_opcion(self.db, self.documento, self.ssoma))
        evento = self.db.scalar(select(Auditoria).where(Auditoria.evento == "CONFIGURACION_AVISO_SSOMA",
            Auditoria.usuario_id == self.admin.id))
        self.assertIsNotNone(evento)
        self.assertEqual(self.cambiar(True, 1).json(), {"habilitado": True, "version": 2})
        pagina = self.cliente(self.admin.correo).get("/admin/flujos")
        self.assertEqual(pagina.status_code, 200)
        self.assertIn('id="ssoma-config-vue"', pagina.text)

    def test_configuracion_exige_admin_y_booleano_real(self):
        for usuario in (self.autor, self.compras, self.ssoma):
            self.assertEqual(self.cambiar(False, usuario=usuario).status_code, 403)
        ruta = "/admin/flujos/notificaciones-ssoma"
        self.assertIn(self.cliente(None).post(ruta, json={"habilitado": False, "version": 0}).status_code, (401, 303))
        cliente = self.cliente(self.admin.correo)
        cliente.headers["Accept"] = "application/json"
        for payload in ({"habilitado": "false", "version": 0}, {"habilitado": False, "version": -1},
                        {"habilitado": False, "version": True}):
            self.assertEqual(cliente.post(ruta, json=payload).status_code, 422)
        self.assertTrue(avisos.configuracion(self.db).habilitado)

    def test_fallo_de_commit_no_cambia_configuracion(self):
        with patch.object(self.db, "commit", side_effect=RuntimeError("Fallo simulado")):
            with self.assertRaises(RuntimeError):
                avisos.cambiar(self.db, False, 0, self.admin.id)
        self.assertTrue(avisos.configuracion(self.db).habilitado)
        self.assertEqual(avisos.configuracion(self.db).version, 0)

    def test_check_se_guarda_con_revisor_version_y_ruta_y_no_puede_repetirse(self):
        self.decidir()
        eleccion = repo.solicitud(self.db, self.documento)
        self.assertEqual((eleccion.usuario_id, eleccion.version, eleccion.ruta_version, eleccion.recibir),
                         (self.ssoma.id, 1, 1, True))
        with self.assertRaises(dt.ErrorDocumento):
            self.decidir(recibir=False)
        self.db.rollback()
        self.assertTrue(repo.solicitud(self.db, self.documento).recibir)
        self.assertFalse(avisos.mostrar_opcion(self.db, self.documento, self.ssoma))

    def test_otros_roles_observacion_y_configuracion_apagada_no_pueden_forzar_check(self):
        for usuario, decision in ((self.compras, "CONFORME"), (self.ssoma, "OBSERVADO")):
            with self.assertRaises(dt.ErrorDocumento):
                self.decidir(usuario, decision=decision)
            self.db.rollback()
            self.assertIsNone(repo.solicitud(self.db, self.documento))
            self.assertTrue(all(p.estado == "PENDIENTE" for p in dt.pasos_vigentes(self.documento)))
        avisos.cambiar(self.db, False, 0, self.admin.id)
        with self.assertRaises(dt.ErrorDocumento):
            self.decidir()
        self.db.rollback()
        self.decidir(recibir=False)
        self.assertFalse(repo.solicitud(self.db, self.documento).recibir)

    def test_ambos_formularios_registran_eleccion_y_no_aceptan_otro_rol(self):
        for estructurado in (False, True):
            with self.subTest(estructurado=estructurado):
                self.documento = self.tdr(self.autor)
                self.documento.revision_pasos = [TdrRevisionPaso(version=1, ruta_version=1,
                    orden=i, rol=rol, dias=2, estado="PENDIENTE")
                    for i, rol in enumerate(("ANALISTA_COMPRAS", "SSOMA"), 1)]
                if estructurado:
                    self.documento.datos_json = dt.serializar({"tipo": "TDR", "denominacion": "Prueba"})
                self.db.commit()
                ruta = (f"/documentos-tecnicos/{self.documento.id}/revisar" if estructurado
                        else f"/tdr-eett/{self.documento.id}/verificar")
                datos = {"decision": "CONFORME", "edicion": self.documento.edicion,
                         "version": 1, "notificar_orden_ssoma": "1"}
                self.cliente(self.compras.correo).post(ruta, data=datos)
                self.db.expire_all()
                self.assertIsNone(repo.solicitud(self.db, self.documento))
                respuesta = self.cliente(self.ssoma.correo).post(ruta, data=datos)
                self.assertEqual(respuesta.status_code, 303)
                self.db.expire_all()
                self.assertTrue(repo.solicitud(self.db, self.documento).recibir)

    def test_ambas_vistas_entregan_configuracion_solo_al_revisor_ssoma(self):
        for estructurado in (False, True):
            if estructurado:
                self.documento.datos_json = dt.serializar({"tipo": "TDR", "denominacion": "Prueba"})
                self.db.commit()
            ruta = (f"/documentos-tecnicos/{self.documento.id}" if estructurado
                    else f"/tdr-eett/{self.documento.id}")
            for usuario in (self.ssoma, self.compras):
                pagina = self.cliente(usuario.correo).get(ruta)
                self.assertEqual(pagina.status_code, 200)
                estado = re.search(r'''id="documento-acciones-vue"\s+data-state='([^']+)' ''',
                    pagina.text + " ", re.X)
                self.assertIsNotNone(estado)
                datos = json.loads(html.unescape(estado[1]))
                self.assertEqual(datos["ssomaNotificationOption"], usuario == self.ssoma)

    def test_orden_encola_una_vez_solo_para_quien_opto_y_no_envia_correo_en_peticion(self):
        otro = self.usuario("SSOMA")
        self.decidir()
        exp, orden = self.orden()
        with patch.object(correo_avisos, "enviar") as enviar:
            self.assertTrue(avisos.encolar_orden(self.db, exp, orden))
            self.db.commit()
            self.assertFalse(avisos.encolar_orden(self.db, exp, orden))
            enviar.assert_not_called()
        self.assertEqual(dt.cargar(self.aviso().destinatarios)["usuario_ids"], [self.ssoma.id])
        avisos_campana = list(self.db.scalars(select(Notificacion).where(Notificacion.url == f"/expedientes/{exp.id}#seccion-orden")))
        self.assertEqual([n.usuario_id for n in avisos_campana], [self.ssoma.id])
        self.assertEqual(self.notificaciones_de(otro.id), [])

    def test_sin_check_no_avisa_aunque_analista_o_json_historico_indiquen_copia(self):
        self.decidir(recibir=False)
        exp, orden = self.orden()
        exp.copia_ssoma = True
        self.documento.datos_json = dt.serializar({"copia_ssoma": True})
        self.db.commit()
        self.assertFalse(avisos.encolar_orden(self.db, exp, orden))
        self.assertIsNone(self.aviso())
        respuesta = self.cliente(self.compras.correo).post(f"/expedientes/{exp.id}/cerrar",
            data={"configurar_copia_ssoma": "1", "copia_ssoma": "1"})
        self.assertEqual(respuesta.status_code, 422)
        self.assertFalse(self.correos)

    def test_no_aplica_a_compras_eett_ni_otras_versiones(self):
        self.decidir()
        exp, orden = self.orden()
        orden.tipo_orden = "ORDEN_DE_COMPRA"
        self.assertFalse(avisos.encolar_orden(self.db, exp, orden))
        orden.tipo_orden = "ORDEN_DE_SERVICIO"
        self.documento.tipo_documento = "EETT"
        self.assertFalse(avisos.encolar_orden(self.db, exp, orden))
        self.documento.tipo_documento = "TDR"
        self.documento.version = 2
        self.assertFalse(avisos.encolar_orden(self.db, exp, orden))

    def test_ruta_reconfigurada_preserva_eleccion_si_conserva_conformidad_ssoma(self):
        self.decidir()
        dt.actualizar_ruta_en_revision(self.db, "TDR", [
            {"rol": "SSOMA", "dias": 2}, {"rol": "ANALISTA_COMPRAS", "dias": 2}], self.admin.id)
        self.db.commit()
        eleccion = repo.solicitud(self.db, self.documento)
        self.assertEqual((eleccion.ruta_version, eleccion.usuario_id, eleccion.recibir), (2, self.ssoma.id, True))
        dt.actualizar_ruta_en_revision(self.db, "TDR", [{"rol": "ANALISTA_COMPRAS", "dias": 2}], self.admin.id)
        self.db.commit()
        self.assertIsNone(repo.solicitud(self.db, self.documento))

    def test_procesador_entrega_solo_al_solicitante_y_no_duplica_campana(self):
        self.decidir()
        exp, orden = self.orden()
        avisos.encolar_orden(self.db, exp, orden)
        self.db.commit()
        with patch.object(correo_avisos, "enviar", return_value=True) as enviar:
            dt.procesar_avisos()
            dt.procesar_avisos()
            enviar.assert_called_once()
            self.assertEqual(enviar.call_args.args[0], [self.ssoma.correo])
            self.assertFalse(enviar.call_args.kwargs["crear_notificacion"])
        self.db.expire_all()
        self.assertEqual(self.aviso().estado, "ENVIADO")

    def test_envio_de_orden_encola_ssoma_al_confirmar_al_proveedor(self):
        exp = self.preparar_envio()
        with patch.object(correo_avisos, "enviar") as enviar:
            respuesta = self.cliente(self.compras.correo).post(f"/expedientes/{exp.id}/cerrar", data={
                "correo_proveedor": "proveedor@example.invalid",
                "fecha_limite_devolucion": (date.today() + timedelta(days=7)).isoformat()})
            self.assertEqual(respuesta.status_code, 303)
            enviar.assert_not_called()
        self.db.expire_all()
        self.assertEqual(exp.estado, "ORDEN_NOTIFICADA")
        self.assertEqual(self.aviso().estado, "PENDIENTE")
        self.assertEqual([c["para"] for c in self.correos], [["proveedor@example.invalid"]])

    def test_envio_de_orden_copia_analista_y_destinatario_configurado(self):
        exp = self.preparar_envio()
        with patch.object(web_orden.graph_mail, "send_mail", new_callable=AsyncMock,
                          return_value=True) as enviar:
            respuesta = self.cliente(self.compras.correo).post(f"/expedientes/{exp.id}/cerrar", data={
                "correo_proveedor": "proveedor@example.invalid",
                "fecha_limite_devolucion": (date.today() + timedelta(days=7)).isoformat(),
                "copiar_analista": "si", "correos_copia": "otra@example.invalid; proveedor@example.invalid",
            })
        self.assertEqual(respuesta.status_code, 303)
        self.assertEqual(enviar.call_args_list[0].kwargs["copias"],
                         [self.compras.correo.lower(), "otra@example.invalid"])

    def test_copias_invalidas_no_envian_la_orden(self):
        exp = self.preparar_envio()
        with patch.object(web_orden.graph_mail, "send_mail", new_callable=AsyncMock,
                          return_value=True) as enviar:
            respuesta = self.cliente(self.compras.correo).post(f"/expedientes/{exp.id}/cerrar", data={
                "correo_proveedor": "proveedor@example.invalid",
                "fecha_limite_devolucion": (date.today() + timedelta(days=7)).isoformat(),
                "correos_copia": "direccion-invalida",
            })
        self.assertEqual(respuesta.status_code, 303)
        enviar.assert_not_called()
        self.db.refresh(exp)
        self.assertEqual(exp.estado, "ORDEN_EMITIDA")

    def test_reenvio_permite_desactivar_copia_al_analista(self):
        exp = self.preparar_envio()
        datos = {"correo_proveedor": "proveedor@example.invalid",
                 "fecha_limite_devolucion": (date.today() + timedelta(days=7)).isoformat()}
        self.cliente(self.compras.correo).post(f"/expedientes/{exp.id}/cerrar", data=datos)
        with patch.object(web_orden.graph_mail, "send_mail", new_callable=AsyncMock,
                          return_value=True) as enviar:
            respuesta = self.cliente(self.compras.correo).post(
                f"/expedientes/{exp.id}/orden/reenviar",
                data={**datos, "copiar_analista": "no", "correos_copia": "supervisor@example.invalid"},
            )
        self.assertEqual(respuesta.status_code, 303)
        self.assertEqual(enviar.call_args.kwargs["copias"], ["supervisor@example.invalid"])

    def test_proveedor_sin_notificar_no_crea_aviso_ssoma(self):
        exp = self.preparar_envio()
        with patch.object(web_orden.graph_mail, "send_mail", new_callable=AsyncMock, return_value=False):
            respuesta = self.cliente(self.compras.correo).post(f"/expedientes/{exp.id}/cerrar", data={
                "correo_proveedor": "proveedor@example.invalid",
                "fecha_limite_devolucion": (date.today() + timedelta(days=7)).isoformat()})
            self.assertEqual(respuesta.status_code, 303)
        self.db.expire_all()
        self.assertEqual(exp.estado, "ORDEN_EMITIDA")
        self.assertIsNone(self.aviso())

    def test_fallo_entrega_se_reintenta_sin_duplicar_eleccion_o_campana(self):
        self.decidir()
        exp, orden = self.orden()
        avisos.encolar_orden(self.db, exp, orden)
        self.db.commit()
        with patch.object(correo_avisos, "enviar", return_value=False):
            dt.procesar_avisos()
        self.db.expire_all()
        aviso = self.aviso()
        self.assertEqual((aviso.estado, aviso.intentos), ("PENDIENTE", 1))
        aviso.proximo = dt.ahora() - timedelta(seconds=1)
        self.db.commit()
        with patch.object(correo_avisos, "enviar", return_value=True) as enviar:
            dt.procesar_avisos()
            enviar.assert_called_once()
        self.db.expire_all()
        self.assertEqual(self.aviso().estado, "ENVIADO")
        self.assertEqual(len(self.notificaciones_de(self.ssoma.id)), 1)

    def test_procesador_omite_aviso_si_admin_lo_apaga_antes_de_entregar(self):
        self.decidir()
        exp, orden = self.orden()
        avisos.encolar_orden(self.db, exp, orden)
        self.db.commit()
        avisos.cambiar(self.db, False, 0, self.admin.id)
        with patch.object(correo_avisos, "enviar") as enviar:
            dt.procesar_avisos()
            enviar.assert_not_called()
        self.db.expire_all()
        self.assertEqual(self.aviso().estado, "OMITIDO")

    def test_revalida_rol_cuenta_activa_y_vinculo_al_expediente_al_entregar(self):
        self.decidir()
        exp, orden = self.orden()
        avisos.encolar_orden(self.db, exp, orden)
        self.db.commit()
        aviso = self.aviso()
        self.assertTrue(avisos.autorizar_aviso(self.db, aviso))
        self.ssoma.activo = False
        self.db.flush()
        self.assertFalse(avisos.autorizar_aviso(self.db, aviso))
        self.ssoma.activo = True
        exp.estado = "ORDEN_EMITIDA"
        self.db.flush()
        self.assertFalse(avisos.autorizar_aviso(self.db, aviso))
        exp.estado = "ORDEN_NOTIFICADA"
        rol = next(r for r in self.ssoma.roles if r.rol == "SSOMA")
        self.ssoma.roles.remove(rol)
        self.db.flush()
        self.assertFalse(avisos.autorizar_aviso(self.db, aviso))


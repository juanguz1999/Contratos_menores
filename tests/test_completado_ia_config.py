"""El administrador controla solo el completado; UI y servidor respetan el ajuste."""

import json
import re
from unittest.mock import AsyncMock, patch

from sqlalchemy import select, update

from _qa_datos import BaseQA
from app.config import cfg
from app.models import Auditoria, ConfiguracionCompletadoIA
from app.routes.web import bandejas
from app.services import completado_ia_config as config, editor_documentos_ia as ia
from app.services.tdr import generator
from test_tdr import formulario


class CompletadoIAConfig(BaseQA):
    def setUp(self):
        super().setUp()
        self.admin = self.usuario("ADMINISTRADOR")
        self.autor = self.usuario("USUARIO")
        self.db.execute(update(ConfiguracionCompletadoIA).where(
            ConfiguracionCompletadoIA.id == 1,
        ).values(habilitado=True, version=0))
        self.db.commit()
        self.parchar(bandejas, "test_erp_connection", lambda: {"status": "success"})

    def cambiar(self, cliente, habilitado, version=0):
        return cliente.post("/configuracion/completado-ia", json={
            "habilitado": habilitado, "version": version,
        })

    def test_admin_deshabilita_y_habilita_con_persistencia_y_auditoria(self):
        cliente = self.cliente(self.admin.correo)
        apagado = self.cambiar(cliente, False)
        self.assertEqual(apagado.status_code, 200)
        self.assertEqual(apagado.json(), {"habilitado": False, "version": 1})
        with self.nueva_sesion() as otra_instancia:
            self.assertFalse(config.estado(otra_instancia).habilitado)
        pagina = cliente.get("/configuracion")
        self.assertEqual(pagina.status_code, 200)
        self.assertIn('"aiCompletionEnabled": false', pagina.text)
        encendido = self.cambiar(cliente, True, 1)
        self.assertEqual(encendido.json(), {"habilitado": True, "version": 2})
        eventos = list(self.db.scalars(select(Auditoria).where(
            Auditoria.usuario_id == self.admin.id,
            Auditoria.evento == "CONFIGURACION_COMPLETADO_IA",
        ).order_by(Auditoria.id)))
        self.assertEqual(len(eventos), 2)
        self.assertEqual(json.loads(eventos[0].detalle), {"anterior": True, "habilitado": False})
        self.assertEqual(json.loads(eventos[1].detalle), {"anterior": False, "habilitado": True})

    def test_solo_admin_puede_cambiar_configuracion(self):
        for rol in ("USUARIO", "ANALISTA_COMPRAS", "PRESUPUESTO"):
            with self.subTest(rol=rol):
                persona = self.usuario(rol)
                self.assertEqual(self.cambiar(self.cliente(persona.correo), False).status_code, 403)
        self.assertIn(self.cambiar(self.cliente(None), False).status_code, (401, 303))
        self.assertTrue(config.estado(self.db).habilitado)

    def test_datos_invalidos_no_modifican_configuracion(self):
        cliente = self.cliente(self.admin.correo)
        cliente.headers["Accept"] = "application/json"
        for payload in ({"habilitado": "false", "version": 0}, {"habilitado": 0, "version": 0},
                        {"habilitado": False}, {"habilitado": False, "version": -1},
                        {"habilitado": False, "version": "0"},
                        {"habilitado": False, "version": 0, "groq_enabled": False}):
            with self.subTest(payload=payload):
                respuesta = cliente.post("/configuracion/completado-ia", json=payload)
                self.assertEqual(respuesta.status_code, 422)
        self.assertTrue(config.estado(self.db).habilitado)

    def test_configuracion_desactualizada_no_sobrescribe_ultimo_cambio(self):
        cliente = self.cliente(self.admin.correo)
        self.assertEqual(self.cambiar(cliente, False).status_code, 200)
        respuesta = self.cambiar(cliente, True, 0)
        self.assertEqual(respuesta.status_code, 409)
        self.assertFalse(config.estado(self.db).habilitado)
        self.assertEqual(config.estado(self.db).version, 1)

    def test_apagado_bloquea_tdr_y_eett_sin_llamar_ia_y_conserva_revision(self):
        config.cambiar(self.db, False, 0, self.admin.id)
        self.parchar(cfg(), "groq_enabled", True)
        cliente = self.cliente(self.autor.correo)
        with patch.object(ia, "completar", new_callable=AsyncMock) as proveedor:
            for tipo in ("TDR", "EETT"):
                respuesta = cliente.post("/documentos-tecnicos/ia/completar", json={"tipo": tipo})
                self.assertEqual(respuesta.status_code, 403)
                self.assertIn("deshabilitado", respuesta.json()["detail"])
                self.assertEqual(respuesta.headers["Cache-Control"], "no-store")
            proveedor.assert_not_awaited()
        pagina = cliente.get("/tdr-eett/nuevo")
        self.assertEqual(pagina.status_code, 200)
        datos = json.loads(re.search(
            r'<script type="application/json" id="documento-editor-config">(.*?)</script>',
            pagina.text, re.S,
        ).group(1))
        self.assertFalse(datos["completado_ia_habilitado"])
        self.assertTrue(datos["ia_disponible"])
        self.assertTrue(cfg().groq_enabled)

    def test_encendido_permite_completar_tdr_y_eett(self):
        cliente = self.cliente(self.autor.correo)
        with patch.object(ia, "completar", new_callable=AsyncMock,
                          return_value={"campos": {}, "pendientes": []}) as proveedor:
            for tipo in ("TDR", "EETT"):
                respuesta = cliente.post("/documentos-tecnicos/ia/completar", json={"tipo": tipo})
                self.assertEqual(respuesta.status_code, 200)
            self.assertEqual(proveedor.await_count, 2)

    def test_error_en_auditoria_revierte_el_interruptor(self):
        with patch.object(self.db, "commit", side_effect=RuntimeError("Fallo simulado")):
            with self.assertRaises(RuntimeError):
                config.cambiar(self.db, False, 0, self.admin.id)
        self.assertTrue(config.estado(self.db).habilitado)
        self.assertEqual(config.estado(self.db).version, 0)

    def test_formulario_anterior_no_permite_eludir_el_bloqueo(self):
        config.cambiar(self.db, False, 0, self.admin.id)
        cliente = self.cliente(self.autor.correo)
        with patch.object(generator, "generar_tdr_o_eett_con_resumen", new_callable=AsyncMock) as generar:
            for tipo in ("servicios", "bienes"):
                respuesta = cliente.post("/tdr/generar", data=formulario(tipo_documento=tipo, usar_ia="on"))
                self.assertEqual(respuesta.status_code, 403)
                self.assertIn("deshabilitado", respuesta.json()["detail"])
            generar.assert_not_awaited()
        pagina = cliente.get("/tdr")
        self.assertEqual(pagina.status_code, 200)
        self.assertNotIn('id="usarIA"', pagina.text)
        self.assertNotIn('id="sec-ia"', pagina.text)
        self.assertNotIn('id="contexto"', pagina.text)
        self.assertNotIn("El administrador ha deshabilitado", pagina.text)

    def test_formulario_anterior_muestra_completado_cuando_esta_habilitado(self):
        pagina = self.cliente(self.autor.correo).get("/tdr")
        self.assertEqual(pagina.status_code, 200)
        self.assertIn('id="usarIA" checked', pagina.text)
        self.assertIn('id="sec-ia"', pagina.text)

    def test_apagado_conserva_la_generacion_manual(self):
        config.cambiar(self.db, False, 0, self.admin.id)
        resumen = generator.ResumenGeneracion(usar_ia=False)
        cliente = self.cliente(self.autor.correo)
        with patch.object(generator, "generar_tdr_o_eett_con_resumen", new_callable=AsyncMock,
                          return_value=(b"Word de prueba", "documento.docx", resumen)) as generar:
            for tipo in ("servicios", "bienes"):
                respuesta = cliente.post("/tdr/generar", data=formulario(tipo_documento=tipo))
                self.assertEqual(respuesta.status_code, 200)
                self.assertEqual(respuesta.headers["X-TDR-Usa-IA"], "0")
            self.assertEqual(generar.await_count, 2)

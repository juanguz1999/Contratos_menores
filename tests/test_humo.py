"""Pruebas de humo: todas las pantallas cargan para cada rol y nada queda guardado."""

import unittest
import json
import re
import html

from _qa_datos import BaseQA

PANTALLAS = [
    "/", "/requerimientos", "/expedientes", "/mis-expedientes", "/aprobaciones",
    "/tdr", "/tdr-eett", "/firmas", "/cmn", "/admin/usuarios", "/admin/asignaciones",
    "/admin/flujos", "/auditoria", "/configuracion", "/ayuda", "/notificaciones",
]
ROLES = ["ADMINISTRADOR", "ANALISTA_COMPRAS", "GERENTE_GENERAL", "USUARIO", "GERENTE_GENERAL"]


class Humo(BaseQA):
    def test_evaluacion_proveedores_vue_serializa_requisitos(self):
        from app.routes.web import templates
        from app.template_filters import FILTROS

        admin = self.usuario("ADMINISTRADOR")
        expediente = self.expediente(admin)
        from app.models import Proveedor, ParticipanteExpediente
        import secrets
        proveedor = Proveedor(razon_social="Proveedor QA", numero_documento=secrets.token_hex(8))
        self.db.add(proveedor)
        self.db.flush()
        self.db.add(ParticipanteExpediente(expediente_id=expediente.id,
                    proveedor_id=proveedor.id, registrado_por_id=admin.id))
        self.db.commit()
        page = self.cliente(admin.correo).get(f"/expedientes/{expediente.id}")
        self.assertEqual(page.status_code, 200)
        context = dict(page.context)
        context.update(puede_seleccionar_proveedor=True, cotizacion_habilitada=True,
                       seleccion=None, can_manage=True, proveedores_abiertos=True,
                       tipo_documento="TDR")
        context["e"]["estado"] = "PENDIENTE_EVALUACION"
        context["e"]["requirement"]["tipo_documento_tecnico"] = "TDR"
        templates.env.filters.update(FILTROS)
        rendered = templates.env.get_template("detalle.html").render(**context)
        match = re.search(r'id="expediente-evaluacion-proveedores-vue" data-state="([^"]+)"', rendered)
        self.assertIsNotNone(match)
        state = json.loads(html.unescape(match.group(1)))
        self.assertEqual(len(state["providers"]), len(context["candidates"]))
        self.assertTrue(all("evaluateUrl" in provider and "criteria" in provider for provider in state["providers"]))

    def test_editor_vue_guarda_y_recupera_texto(self):
        correo = self.correo_con_rol("ADMINISTRADOR")
        cl = self.cliente(correo)
        pagina = cl.get("/tdr-eett/nuevo")
        self.assertEqual(pagina.status_code, 200)
        match = re.search(r'<script type="application/json" id="documento-editor-config">(.*?)</script>', pagina.text, re.S)
        self.assertIsNotNone(match)
        config = json.loads(match.group(1))
        guardado = cl.post("/documentos-tecnicos/guardar", data={
            "accion": "guardar", "tipo": "TDR", "clave": config["clave"],
            "paso_ui": "objeto", "denominacion": "Servicio de prueba del editor Vue",
            "finalidad_publica": "**Atención institucional**", "actividades": "- Actividad de prueba",
        }, follow_redirects=False)
        self.assertEqual(guardado.status_code, 303)
        self.assertIn("/editar#paso-objeto", guardado.headers["location"])
        editado = cl.get(guardado.headers["location"].split("#")[0])
        self.assertEqual(editado.status_code, 200)
        match = re.search(r'<script type="application/json" id="documento-editor-config">(.*?)</script>', editado.text, re.S)
        self.assertIsNotNone(match)
        datos = json.loads(match.group(1))["datos"]
        self.assertEqual(datos["finalidad_publica"], "**Atención institucional**")
        self.assertEqual(datos["actividades"], "- Actividad de prueba")

    def test_rutas_de_creacion_tdr_unificadas(self):
        correo = self.correo_con_rol("ADMINISTRADOR")
        cl = self.cliente(correo)
        listado = cl.get("/tdr-eett")
        self.assertEqual(listado.status_code, 200)
        self.assertIn('id="tdr-vue-root"', listado.text)
        carga = cl.get("/tdr-eett/subir")
        self.assertEqual(carga.status_code, 200)
        self.assertIn('"uploadOnly": true', carga.text)
        editor = cl.get("/tdr-eett/nuevo")
        self.assertEqual(editor.status_code, 200)
        self.assertIn('id="documento-editor-vue"', editor.text)
        anterior = cl.get("/documentos-tecnicos/nuevo", follow_redirects=False)
        self.assertEqual(anterior.status_code, 308)
        self.assertEqual(anterior.headers["location"], "/tdr-eett/nuevo")

    def test_usuario_normal_no_registra_empresas(self):
        correo = self.sql(
            "SELECT TOP 1 u.Correo FROM cm.Usuario u JOIN cm.UsuarioRol r ON r.UsuarioId=u.UsuarioId "
            "WHERE u.Activo=1 AND r.Rol='USUARIO' AND NOT EXISTS "
            "(SELECT 1 FROM cm.UsuarioRol x WHERE x.UsuarioId=u.UsuarioId "
            "AND x.Rol IN ('ADMINISTRADOR','ANALISTA_COMPRAS')) ORDER BY u.UsuarioId"
        ).scalar()
        self.assertIsNotNone(correo)
        cl = self.cliente(correo)
        directorio = cl.get("/directorio-proveedores")
        self.assertEqual(directorio.status_code, 200)
        self.assertNotIn('href="/directorio-proveedores/nuevo"', directorio.text)
        self.assertEqual(cl.get("/directorio-proveedores/nuevo").status_code, 403)
        self.assertEqual(cl.post("/directorio-proveedores/guardar", data={
            "razon_social": "Empresa de prueba", "numero_documento": "12345678",
            "domicilio_legal": "Lima",
        }).status_code, 403)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM cm.Proveedor WHERE NumeroDocumento='12345678'").scalar(), 0)

    def test_pantallas_por_rol(self):
        for rol in ROLES:
            correo = self.correo_con_rol(rol)
            if not correo:
                continue
            cl = self.cliente(correo)
            for ruta in PANTALLAS:
                with self.subTest(rol=rol, ruta=ruta):
                    r = cl.get(ruta)
                    # 200, o 303/403 cuando el rol no tiene acceso: nunca 500.
                    self.assertIn(r.status_code, (200, 303, 403), r.text[:400])

    def test_sin_sesion_redirige(self):
        r = self.cliente(None).get("/expedientes")
        self.assertEqual(r.status_code, 303)

    def test_transaccion_se_deshace(self):
        antes = self.sql("SELECT COUNT(*) FROM cm.Auditoria").scalar()
        self.sql("INSERT INTO cm.Auditoria (UsuarioCorreo, Evento, Entidad, Detalle, Resultado) "
                 "VALUES ('prueba', 'PRUEBA', 'PRUEBA', 'prueba', 'EXITOSO')")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM cm.Auditoria").scalar(), antes + 1)


if __name__ == "__main__":
    unittest.main()

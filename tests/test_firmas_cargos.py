"""
Rotación de personal: firmantes por cargo de Microsoft 365
(app/services/cargos_firma.py) y sincronización diaria
(app/services/sincronizacion_entra.py). Microsoft 365 se simula.
"""

from __future__ import annotations

import secrets
import unittest
import uuid

from sqlalchemy import select

from _qa_datos import BaseQA

from app import permissions
from app.models import Auditoria, Notificacion, Usuario, UsuarioRol
from app.services import cargos_firma, sincronizacion_entra

CARGO_JEFE = "Jefe del Departamento de Administración y Logística"


def cuenta(correo: str, cargo: str = "", activa: bool = True, nombre: str = "Persona M365") -> dict:
    return {"id": str(uuid.uuid4()), "nombre": nombre, "correo": correo, "upn": correo,
            "cargo": cargo, "activa": activa}


class Coincidencia(unittest.TestCase):
    def test_sin_tildes_mayusculas_ni_encargo(self):
        self.assertTrue(cargos_firma.coincide("Jefe del Departamento de Administracion y Logistica", CARGO_JEFE))
        self.assertTrue(cargos_firma.coincide("JEFE DEL DEPARTAMENTO DE ADMINISTRACIÓN Y LOGÍSTICA (e)", CARGO_JEFE))
        self.assertTrue(cargos_firma.coincide("Gerente de Operaciones (e) - Jefe de OPMC", "Jefe de OPMC"))

    def test_no_confunde_cargos_parecidos(self):
        self.assertFalse(cargos_firma.coincide("Gerente Legal", "Gerente de Administración y Finanzas"))
        self.assertFalse(cargos_firma.coincide("Asistente del Jefe del Departamento de Administración y Logística",
                                               CARGO_JEFE))
        self.assertFalse(cargos_firma.coincide("", CARGO_JEFE))
        self.assertFalse(cargos_firma.coincide("Jefe de OPMC", ""))


class CargosFirma(BaseQA):
    def setUp(self) -> None:
        super().setUp()
        self.admin = self.usuario(permissions.ADMIN)
        self.firmante = self.usuario(permissions.JEFE_LOGISTICA)

    def test_la_configuracion_por_cargo_ya_no_se_muestra_ni_modifica(self):
        cliente = self.cliente(self.admin.correo)
        pagina = cliente.get("/admin/usuarios")
        self.assertNotIn('id="firmantes-cargos"', pagina.text)
        respuesta = cliente.post("/admin/flujos/cargo/jefe_logistica", data={"cargo": CARGO_JEFE})
        self.assertEqual(respuesta.status_code, 410)
        self.assertIn(permissions.JEFE_LOGISTICA, set(self.db.scalars(
            select(UsuarioRol.rol).where(UsuarioRol.usuario_id == self.firmante.id)).all()))


class Sincronizacion(BaseQA):
    def setUp(self) -> None:
        super().setUp()
        self.admin = self.usuario(permissions.ADMIN)
        sufijo = secrets.token_hex(4)
        self.se_fue = Usuario(correo=f"se.fue.{sufijo}@amsac.pe", nombre_completo="Se Fue", activo=True)
        self.se_fue.roles = [UsuarioRol(rol=permissions.ANALISTA)]
        self.sigue = Usuario(correo=f"sigue.{sufijo}@amsac.pe", nombre_completo="Sigue", activo=True)
        self.sigue.roles = [UsuarioRol(rol=permissions.USUARIO)]
        self.db.add_all([self.se_fue, self.sigue])
        self.db.commit()
        self.parchar(cargos_firma, "directorio", lambda forzar=False: [
            cuenta(self.se_fue.correo, activa=False), cuenta(self.sigue.correo),
        ])

    def test_desactiva_a_quien_dejo_la_empresa_y_avisa(self):
        expediente = self.expediente(self.admin, estado="PENDIENTE_EVALUACION", analista=self.se_fue)
        resumen = sincronizacion_entra.sincronizar(self.db, autor="prueba")
        self.db.refresh(self.se_fue)
        self.db.refresh(self.sigue)
        self.assertFalse(self.se_fue.activo)
        self.assertTrue(self.sigue.activo)
        self.assertIn(self.se_fue.correo, resumen["desactivados"])
        self.assertTrue(any(expediente.codigo in p for p in resumen["pendientes"]))
        aviso = self.db.scalar(select(Notificacion).where(
            Notificacion.usuario_id == self.admin.id, Notificacion.titulo == "Cambios de personal desde Microsoft 365"))
        self.assertIsNotNone(aviso)
        self.assertTrue(sincronizacion_entra.ya_corrio_hoy(self.db, __import__("datetime").date.today()))

    def test_sincronizacion_no_asigna_roles_por_cargo(self):
        self.parchar(cargos_firma, "aplicar", lambda *args, **kwargs: self.fail("No debe asignar roles por cargo"))
        sincronizacion_entra.sincronizar(self.db, autor="prueba")
        roles = set(self.db.scalars(select(UsuarioRol.rol).where(
            UsuarioRol.usuario_id == self.sigue.id)).all())
        self.assertEqual(roles, {permissions.USUARIO})

    def test_sin_respuesta_no_cambia_nada(self):
        self.parchar(cargos_firma, "directorio", lambda forzar=False: None)
        resumen = sincronizacion_entra.sincronizar(self.db, autor="prueba")
        self.assertIn("error", resumen)
        self.db.refresh(self.se_fue)
        self.assertTrue(self.se_fue.activo)

    def test_tdr_pasa_al_jefe_actual(self):
        from app.integrations import graph_directory

        area = self.usuario(permissions.USUARIO)
        jefe_anterior = self.usuario(permissions.USUARIO, activo=False)
        jefe_nuevo = self.usuario(permissions.USUARIO)
        tdr = self.tdr(area, jefe_area_id=jefe_anterior.id)
        self.parchar(graph_directory, "jefe_de", lambda correo: {
            "id": None, "nombre": "Jefe Nuevo", "correo": jefe_nuevo.correo, "upn": jefe_nuevo.correo,
        })
        resumen = sincronizacion_entra.sincronizar(self.db, autor="prueba")
        self.db.refresh(tdr)
        self.assertEqual(tdr.jefe_area_id, jefe_nuevo.id)
        self.assertTrue(any(tdr.codigo in r for r in resumen["tdr_reasignados"]))

    def test_boton_sincronizar(self):
        cl = self.cliente(self.admin.correo)
        r = cl.post("/admin/flujos/sincronizar")
        self.assertEqual(r.headers["location"], "/admin/usuarios#personas-con-roles")
        self.assertIn("Sincronizado con Microsoft 365", self.ultimo_flash(cl))
        self.assertIn(self.se_fue.correo, self.ultimo_flash(cl))


if __name__ == "__main__":
    unittest.main()

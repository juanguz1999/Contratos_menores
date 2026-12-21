"""La actividad permite redactar sin el corte administrativo de quince minutos."""

from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from _qa_datos import BaseQA
from app.models import SesionUsuario
from app.services import sesiones
from test_sesion_segura import cliente, sesion


def test_administrador_activo_continua_despues_de_quince_minutos():
    with patch("app.middleware_session.time.time", return_value=10000):
        respuesta = cliente(sesion(inicio=8500, actividad=9999, admin=True)).get("/")
        assert respuesta.json() == {"autenticado": True}


class ContinuidadSesion(BaseQA):
    def test_administrador_y_usuario_tienen_la_misma_jornada_acotada(self):
        usuario = self.usuario("ADMINISTRADOR")
        ahora = sesiones._ahora().replace(microsecond=0)
        with patch.object(sesiones, "cfg", return_value=SimpleNamespace(session_max_age_seconds=28800)), \
             patch.object(sesiones, "_ahora", return_value=ahora):
            for admin in (True, False):
                with self.subTest(administrador=admin):
                    sid = sesiones.emitir(self.db, usuario, admin)
                    registro = self.db.get(SesionUsuario, sesiones._hash(sid))
                    self.assertEqual(registro.expira, ahora + timedelta(hours=8))

    def test_renovacion_devuelve_plazos_del_servidor_sin_exponer_credenciales(self):
        usuario = self.usuario("USUARIO")
        with patch.object(sesiones, "cfg", return_value=SimpleNamespace(session_max_age_seconds=28800, session_keep_signed_in=False)):
            cl = self.cliente(usuario.correo)
            cookie = self.sesion_de(cl)
            respuesta = cl.get("/sesion/renovar", headers={"Accept": "application/json"})
        self.assertEqual(respuesta.status_code, 200)
        estado = respuesta.json()
        self.assertEqual(estado["inicio"], cookie["_started_at"])
        self.assertEqual(estado["inactividad"] - estado["ahora"], 1800)
        self.assertGreater(estado["absoluta"], estado["ahora"])
        self.assertEqual(estado["usuario"], usuario.id)
        self.assertNotIn(cookie["_sid"], respuesta.text)
        self.assertIn("no-store", respuesta.headers["cache-control"])

    def test_renovar_no_amplia_el_limite_absoluto(self):
        with patch.object(sesiones, "cfg", return_value=SimpleNamespace(session_max_age_seconds=28800, session_keep_signed_in=False)):
            cl = self.cliente(self.usuario("USUARIO").correo)
            una = cl.get("/sesion/renovar").json()
            otra = cl.get("/sesion/renovar").json()
        self.assertEqual(una["absoluta"], otra["absoluta"])

    def test_sesion_revocada_no_puede_simular_renovacion_exitosa(self):
        cl = self.cliente(self.usuario("USUARIO").correo)
        sesiones.revocar(self.db, self.sesion_de(cl)["_sid"])
        self.assertEqual(cl.get("/sesion/renovar", headers={"Accept": "application/json"}).status_code, 401)

    def test_persona_inactiva_no_renueva(self):
        usuario = self.usuario("USUARIO")
        cl = self.cliente(usuario.correo)
        usuario.activo = False
        self.db.commit()
        self.assertIn(cl.get("/sesion/renovar", headers={"Accept": "application/json"}).status_code, (401, 403))

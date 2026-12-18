from datetime import timedelta

from _qa_datos import BaseQA
from app.services import sesiones
from app.models import SesionUsuario


class SesionesRevocables(BaseQA):
    def test_logout_invalida_cookie_anterior_en_servidor(self):
        usuario = self.usuario("USUARIO")
        cliente = self.cliente(usuario.correo)
        sid = self.sesion_de(cliente)["_sid"]
        cookie_anterior = cliente.cookies.get("contratos_menores_session")
        self.assertTrue(sesiones.vigente(self.db, sid, usuario.id))
        cliente.get("/auth/logout")
        self.assertFalse(sesiones.vigente(self.db, sid, usuario.id))
        cliente.cookies.set("contratos_menores_session", cookie_anterior, domain="testserver.local")
        self.assertEqual(cliente.get("/tdr-eett", headers={"Accept": "application/json"}).status_code, 401)

    def test_sesion_de_otro_usuario_o_vencida_no_autoriza(self):
        uno, otro = self.usuario("USUARIO"), self.usuario("USUARIO")
        sid = sesiones.emitir(self.db, uno, False)
        self.assertFalse(sesiones.vigente(self.db, sid, otro.id))
        registro = self.db.get(SesionUsuario, sesiones._hash(sid))
        self.assertNotEqual(registro.token_hash, sid)
        registro.expira = sesiones._ahora() - timedelta(seconds=1)
        self.db.commit()
        self.assertFalse(sesiones.vigente(self.db, sid, uno.id))

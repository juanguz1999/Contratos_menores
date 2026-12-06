"""Límites mínimos de seguridad y cierre que deben sobrevivir a refactors.

No usa la base real ni servicios externos.
"""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fastapi import HTTPException
from starlette.requests import Request

from app import permissions
from app.routes import portal
from app.routes.web import orden as orden_web
from app.services.pdf import save_pdf_bytes


def solicitud(path: str = "/") -> Request:
    return Request({
        "type": "http", "method": "GET", "path": path,
        "headers": [], "query_string": b"", "session": {},
    })


class LimitesCriticos(unittest.TestCase):
    def test_login_obligatorio_sin_sesion(self):
        db = Mock()
        with self.assertRaises(HTTPException) as error:
            permissions.require_login(solicitud(), db)
        self.assertEqual(error.exception.status_code, 401)
        db.scalar.assert_not_called()

    def test_rol_insuficiente_no_autoriza_accion(self):
        usuario = SimpleNamespace(id=7)
        with (patch.object(permissions, "require_login", return_value=usuario),
              patch.object(permissions, "get_role_codes", return_value={permissions.USUARIO})):
            with self.assertRaises(HTTPException) as error:
                permissions.require_roles(solicitud(), Mock(), permissions.ANALISTA)
        self.assertEqual(error.exception.status_code, 403)

    def test_token_portal_desconocido_no_descarga_orden(self):
        request = solicitud("/orden-proveedor/invalido/pdf")
        with patch.object(portal, "_participacion", return_value=None), \
             patch.object(portal, "_enlace_invalido", return_value="rechazado"):
            resultado = portal.descargar_orden_para_firma("invalido", request, Mock())
        self.assertEqual(resultado, "rechazado")

    def test_pdf_falso_se_rechaza_antes_de_escribir(self):
        with self.assertRaisesRegex(ValueError, "PDF"):
            save_pdf_bytes(b"contenido que no es PDF", "EXP-PRUEBA", "ORDEN")

    def test_no_culmina_sin_pdf_devuelto_por_ganador(self):
        usuario = SimpleNamespace(id=7)
        expediente = SimpleNamespace(
            id=21, estado="ORDEN_NOTIFICADA", analista_responsable_id=7,
        )
        db = Mock()
        db.get.return_value = expediente
        db.scalar.side_effect = [SimpleNamespace(proveedor_id=9), None]
        with patch.object(orden_web.permissions, "require_roles", return_value=usuario), \
             patch.object(orden_web, "flash"):
            respuesta = orden_web.confirmar_culminacion(21, solicitud(), db)
        self.assertEqual(respuesta.status_code, 303)
        self.assertEqual(expediente.estado, "ORDEN_NOTIFICADA")
        db.commit.assert_not_called()


if __name__ == "__main__":
    unittest.main()

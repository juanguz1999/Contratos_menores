"""Permanencia sin cortes de jornada, con revocación persistente intacta."""
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch
import base64
import json

from itsdangerous import TimestampSigner
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient
from app.middleware_session import SessionMiddleware

from _qa_datos import BaseQA
from app.domain import politica_sesion
from app.models import SesionUsuario
from app.services import sesiones
from test_sesion_segura import cliente, sesion


def test_middleware_persistente_no_cierra_por_inactividad_o_jornada():
    with patch('app.middleware_session.time.time', return_value=10000):
        client = cliente(sesion(inicio=1, actividad=2), persistent=True)
    with patch('app.middleware_session.time.time', return_value=10000 + 2 * 86400):
        response = client.get('/')
        assert response.json() == {'autenticado': True}
        assert f'Max-Age={politica_sesion.COOKIE_PERSISTENTE}' in response.headers['set-cookie']
        assert 'httponly' in response.headers['set-cookie'].lower()
        assert 'samesite=lax' in response.headers['set-cookie'].lower()


def test_permanencia_no_acepta_fechas_futuras_o_sesion_sin_fechas():
    with patch('app.middleware_session.time.time', return_value=10000):
        assert cliente(sesion(inicio=11000), persistent=True).get('/').json() == {'autenticado': False}
        assert cliente({'user': {'app_roles': ['users.cm']}}, persistent=True).get('/').json() == {'autenticado': False}


def test_estado_temporal_de_login_no_adquiere_permanencia():
    async def state(request):
        return JSONResponse({'state': bool(request.session.get('auth_state'))})
    app = Starlette(routes=[Route('/', state)])
    app.add_middleware(SessionMiddleware, secret_key='test-transient-key', max_age=300, persistent=True)
    with patch('app.middleware_session.time.time', return_value=1000):
        cookie = TimestampSigner('test-transient-key').sign(base64.b64encode(json.dumps({'auth_state': 'fake-state'}).encode())).decode()
    cl = TestClient(app)
    cl.cookies.set('session', cookie)
    with patch('app.middleware_session.time.time', return_value=2000):
        assert cl.get('/').json() == {'state': False}


class SesionPermanente(BaseQA):
    def test_nueva_sesion_devuelve_permanencia_sin_exponer_identificador(self):
        usuario = self.usuario('USUARIO')
        cl = self.cliente(usuario.correo)
        cookie = self.sesion_de(cl)
        response = cl.get('/sesion/renovar')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['persistente'])
        self.assertEqual(response.json()['absoluta'] - response.json()['ahora'], politica_sesion.COOKIE_PERSISTENTE)
        self.assertEqual(response.json()['inactividad'], response.json()['absoluta'])
        self.assertNotIn(cookie['_sid'], response.text)
        self.assertEqual(self.db.get(SesionUsuario, sesiones._hash(cookie['_sid'])).expira, sesiones.SIN_CADUCIDAD)

    def test_sesion_anterior_valida_se_prolonga_solo_al_renovar(self):
        usuario = self.usuario('USUARIO')
        finite = SimpleNamespace(session_max_age_seconds=28800, session_keep_signed_in=False)
        with patch.object(sesiones, 'cfg', return_value=finite):
            cl = self.cliente(usuario.correo)
        cookie = self.sesion_de(cl)
        registro = self.db.get(SesionUsuario, sesiones._hash(cookie['_sid']))
        anterior = registro.expira
        self.assertTrue(sesiones.vigente(self.db, cookie['_sid'], usuario.id))
        self.assertEqual(registro.expira, anterior)
        self.assertTrue(cl.get('/sesion/renovar').json()['persistente'])
        self.db.refresh(registro)
        self.assertEqual(registro.expira, sesiones.SIN_CADUCIDAD)

    def test_permanencia_no_resucita_sesiones_vencidas_ni_revocadas(self):
        for caso in ('vencida', 'revocada'):
            with self.subTest(caso=caso):
                usuario = self.usuario('USUARIO')
                cl = self.cliente(usuario.correo)
                registro = self.db.get(SesionUsuario, sesiones._hash(self.sesion_de(cl)['_sid']))
                if caso == 'vencida':
                    registro.expira = sesiones._ahora() - timedelta(seconds=1)
                else:
                    registro.revocada = True
                self.db.commit()
                self.assertEqual(cl.get('/sesion/renovar', headers={'Accept': 'application/json'}).status_code, 401)

    def test_usuario_distinto_o_inactivo_no_usa_sesion_permanente(self):
        usuario = self.usuario('USUARIO')
        cl = self.cliente(usuario.correo)
        token = self.sesion_de(cl)['_sid']
        self.assertFalse(sesiones.vigente(self.db, token, usuario.id + 999))
        usuario.activo = False
        self.db.commit()
        self.assertEqual(cl.get('/sesion/renovar').status_code, 403)

    def test_desactivar_permanencia_no_autoriza_tokens_permanentes(self):
        usuario = self.usuario('USUARIO')
        cl = self.cliente(usuario.correo)
        token = self.sesion_de(cl)['_sid']
        with patch.object(sesiones, 'cfg', return_value=SimpleNamespace(session_max_age_seconds=28800, session_keep_signed_in=False)):
            self.assertFalse(sesiones.vigente(self.db, token, usuario.id))

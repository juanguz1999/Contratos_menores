import base64
import json
from unittest.mock import patch

from itsdangerous import TimestampSigner
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from app.middleware_session import SessionMiddleware


def cliente(sesion, **opciones):
    async def estado(request):
        return JSONResponse({"autenticado": bool(request.session.get("user"))})
    app = Starlette(routes=[Route("/", estado)])
    app.add_middleware(SessionMiddleware, secret_key="clave-solo-prueba", **opciones)
    client = TestClient(app)
    cookie = TimestampSigner("clave-solo-prueba").sign(base64.b64encode(json.dumps(sesion).encode())).decode()
    client.cookies.set("session", cookie)
    return client


def sesion(inicio=9990, actividad=9999, admin=False):
    return {"user": {"app_roles": ["admin.cm"] if admin else ["users.cm"]},
            "_started_at": inicio, "_last_seen": actividad}


def test_cero_no_significa_sesion_eterna():
    with patch("app.middleware_session.time.time", return_value=40000):
        cl = cliente(sesion(inicio=1, actividad=39999), max_age=0)
        assert cl.get("/").json() == {"autenticado": False}


def test_actividad_no_extiende_vencimiento_absoluto():
    with patch("app.middleware_session.time.time", return_value=10000):
        cl = cliente(sesion(inicio=100, actividad=9999), max_age=3600)
        assert cl.get("/").json() == {"autenticado": False}


def test_inactividad_expira_y_actividad_reciente_conserva_sesion():
    with patch("app.middleware_session.time.time", return_value=10000):
        assert cliente(sesion(actividad=8000)).get("/").json() == {"autenticado": False}
        assert cliente(sesion()).get("/").json() == {"autenticado": True}


def test_administrador_conserva_limite_absoluto_de_jornada():
    with patch("app.middleware_session.time.time", return_value=10000):
        assert cliente(sesion(inicio=9000, admin=True)).get("/").json() == {"autenticado": True}
    with patch("app.middleware_session.time.time", return_value=40000):
        assert cliente(sesion(inicio=1, actividad=39999, admin=True)).get("/").json() == {"autenticado": False}


def test_cookie_anterior_sin_fechas_requiere_nuevo_login():
    assert cliente({"user": {"app_roles": ["admin.cm"]}}).get("/").json() == {"autenticado": False}


def test_middleware_permite_arranque_y_apagado_asgi():
    app = Starlette()
    app.add_middleware(SessionMiddleware, secret_key="clave-solo-prueba")
    with TestClient(app) as cl:
        assert cl.get("/").status_code == 404


def test_produccion_rechaza_clave_ausente_y_url_sin_https():
    import pytest
    from app.config import Settings
    with pytest.raises(ValueError):
        Settings(_env_file=None, app_env="production", app_secret_key="", app_base_url="https://example.invalid")
    with pytest.raises(ValueError):
        Settings(_env_file=None, app_env="production", app_secret_key="x" * 40, app_base_url="http://example.invalid")

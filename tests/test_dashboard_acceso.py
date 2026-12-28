from pathlib import Path
from types import SimpleNamespace

from fastapi import HTTPException

from app import permissions
from app.routes.web import inicio


def _usuario(*roles):
    return SimpleNamespace(activo=True, roles=[SimpleNamespace(rol=rol) for rol in roles])


def test_dashboard_requiere_permiso_individual(monkeypatch):
    request = SimpleNamespace()
    monkeypatch.setattr(inicio.permissions, "require_login", lambda *_: _usuario(permissions.ANALISTA))
    try:
        inicio.panel_expedientes(request, SimpleNamespace())
    except HTTPException as error:
        assert error.status_code == 403
    else:
        raise AssertionError("Un analista sin permiso pudo abrir el dashboard")


def test_permiso_dashboard_aparece_en_catalogo_y_administra_acceso():
    assert permissions.DASHBOARD in permissions.ACCESS_ROLES
    assert permissions.DASHBOARD in permissions.EXPEDIENTE_VIEW_ROLES
    assert permissions.DASHBOARD in permissions.BROAD_VIEW_ROLES
    assert permissions.puede_ver_dashboard(_usuario(permissions.DASHBOARD))
    assert not permissions.puede_ver_dashboard(_usuario(permissions.ANALISTA))
    template = Path(__file__).resolve().parents[1] / "app/templates/admin/usuarios.html"
    source = template.read_text(encoding="utf-8")
    assert 'id="acceso-dashboard"' in source
    assert "Dashboard institucional" in source
    assert 'name="roles" value="{{ role }}"' in source


def test_menu_dashboard_solo_con_permiso():
    base = Path(__file__).resolve().parents[1] / "app/templates"
    source = (base / "base.html").read_text(encoding="utf-8")
    assert "nav_dashboard_institucional | default(false)" in source
    assert 'href="/dashboard"' in source

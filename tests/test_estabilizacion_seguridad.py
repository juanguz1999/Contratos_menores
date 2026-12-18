"""Regresiones de seguridad sin base de datos ni servicios corporativos."""
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from fastapi import HTTPException
from openpyxl import load_workbook
from starlette.requests import Request

from app import permissions
from app.routes.exportar import construir_libro
from app.services import docx_pdf


@pytest.mark.parametrize("texto", ["=1+1", "+1+1", "-1+1", "@SUM(A1)", "\t=1+1"])
def test_exportacion_guarda_texto_sin_convertirlo_en_formula(texto):
    raw, cantidad = construir_libro("Prueba", [("Dato", 30, "texto")], [[texto]],
                                   SimpleNamespace(nombre_completo="QA", correo=""), "")
    celda = load_workbook(BytesIO(raw)).active["A6"]
    assert cantidad == 1
    assert celda.value == texto
    assert celda.data_type == "s"


def test_cookie_antigua_no_reasigna_administrador_revocado():
    usuario = SimpleNamespace(id=1, activo=True, roles=[])
    request = Request({"type": "http", "headers": [], "session": {
        "user": {"email": "qa@example.invalid", "app_roles": ["admin.cm"]},
    }})
    db = Mock()
    db.scalar.return_value = usuario
    with patch("app.services.sesiones.vigente", return_value=True), pytest.raises(HTTPException) as error:
        permissions.require_admin(request, db)
    assert error.value.status_code == 403
    assert usuario.roles == []
    db.commit.assert_not_called()


def test_conversion_rechaza_saturacion_sin_escribir_archivos():
    plazas = Mock()
    plazas.acquire.return_value = False
    with patch.object(docx_pdf, "_PLAZAS", plazas), patch.object(docx_pdf.tempfile, "TemporaryDirectory") as tmp:
        with pytest.raises(docx_pdf.ErrorConversionDocumento, match="ocupado"):
            docx_pdf._convertir.__wrapped__(b"docx", "no-se-ejecuta", 15, 0)
    plazas.acquire.assert_called_once_with(timeout=2)
    plazas.release.assert_not_called()
    tmp.assert_not_called()


def test_cookie_de_identidad_anterior_no_accede_a_cuenta_reasignada():
    request = Request({"type": "http", "headers": [], "session": {
        "user": {"email": "qa@example.invalid", "object_id": "identidad-anterior"},
    }})
    db = Mock()
    db.scalar.return_value = SimpleNamespace(activo=True, entra_object_id="identidad-nueva")
    with pytest.raises(HTTPException) as error:
        permissions.require_login(request, db)
    assert error.value.status_code == 401
    assert request.session == {}

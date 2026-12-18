"""Configuración de notificaciones: autorización, validación y respuesta JSON."""
from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, StrictBool, StrictInt
from sqlalchemy.orm import Session

from app import permissions
from app.db import get_db
from app.services import avisos_ssoma

router = APIRouter(prefix="/admin/flujos/notificaciones-ssoma", tags=["Administración"])


class CambioAvisoSSOMA(BaseModel):
    habilitado: StrictBool
    version: StrictInt = Field(ge=0)


@router.post("")
def configurar(entrada: CambioAvisoSSOMA, request: Request, db: Session = Depends(get_db)):
    actor = permissions.require_admin(request, db)
    try:
        return asdict(avisos_ssoma.cambiar(db, entrada.habilitado, entrada.version, actor.id))
    except avisos_ssoma.ConfiguracionDesactualizada as error:
        raise HTTPException(409, str(error)) from error

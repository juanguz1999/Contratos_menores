"""Rutas de configuración de cada evento de correo."""
from dataclasses import asdict
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Path, Request
from pydantic import BaseModel, Field, StrictBool, StrictInt
from sqlalchemy.orm import Session
from app import permissions
from app.db import get_db
from app.domain.tipos_correo import ConfiguracionTipoCorreo
from app.services import configuracion_correos as comun, tipos_correo as servicio

router = APIRouter(prefix="/admin/correos/tipos")


class CambioTipoCorreo(BaseModel):
    html: str = Field(min_length=100, max_length=100000)
    asunto: str = Field(min_length=1, max_length=500)
    hereda: StrictBool
    habilitado: StrictBool
    version: StrictInt = Field(ge=0, le=2**31-2)
    motivo: str = Field(min_length=10, max_length=500)


class VistaPreviaTipo(BaseModel):
    html: str = Field(min_length=100, max_length=100000)
    asunto: str = Field(min_length=1, max_length=500)
    tipo: str = "info"


@router.get("/{codigo}")
def pagina(codigo: str, request: Request, db: Session = Depends(get_db)):
    permissions.require_admin(request, db)
    try:
        return asdict(servicio.pantalla(db, codigo))
    except ValueError as error:
        raise HTTPException(404, str(error)) from error


@router.post("/{codigo}")
def guardar(codigo: str, entrada: CambioTipoCorreo, request: Request, db: Session = Depends(get_db)):
    actor = permissions.require_admin(request, db)
    datos = ConfiguracionTipoCorreo(codigo, entrada.habilitado, "" if entrada.hereda else entrada.html,
                                   entrada.asunto, entrada.version)
    try:
        return asdict(servicio.guardar(db, actor, datos, entrada.motivo))
    except comun.ConflictoCorreo as error:
        raise HTTPException(409, str(error)) from error
    except comun.GuardadoNoConfirmado as error:
        raise HTTPException(503, str(error)) from error
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@router.post("/{codigo}/previsualizar")
def previsualizar(codigo: str, entrada: VistaPreviaTipo, request: Request, db: Session = Depends(get_db)):
    permissions.require_admin(request, db)
    try:
        asunto, html = servicio.previsualizar(codigo, entrada.html, entrada.asunto, entrada.tipo)
        return {"asunto": asunto, "html": html}
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@router.get("/{codigo}/versiones/{numero}")
def version(codigo: str, numero: Annotated[int, Path(ge=1, le=2**31-1)], request: Request,
            db: Session = Depends(get_db)):
    permissions.require_admin(request, db)
    try:
        return asdict(servicio.version(db, codigo, numero))
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    except ValueError as error:
        raise HTTPException(404, str(error)) from error

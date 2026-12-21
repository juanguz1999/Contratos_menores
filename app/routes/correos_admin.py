"""Administración de correos: entrada, permisos y respuestas."""
from dataclasses import asdict
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Path, Request
from pydantic import BaseModel, Field, StrictBool, StrictInt
from sqlalchemy.orm import Session
from app import permissions
from app.db import get_db
from app.routes.web.comun import ctx, templates
from app.services import configuracion_correos as servicio

router = APIRouter(prefix="/admin/correos", tags=["Administración"])


class VistaPrevia(BaseModel):
    html: str = Field(min_length=100, max_length=100000)
    tipo: str = "info"


class CambioCorreo(BaseModel):
    html: str = Field(min_length=100, max_length=100000)
    habilitado: StrictBool
    version: StrictInt = Field(ge=0, le=2**31-2)
    motivo: str = Field(min_length=10, max_length=500)


@router.get("")
def pagina(request: Request, db: Session = Depends(get_db)):
    permissions.require_admin(request, db)
    return templates.TemplateResponse("correos_admin.html", ctx(request, "admin_correos",
        estado=asdict(servicio.pantalla(db))))


@router.post("/previsualizar")
def previsualizar(entrada: VistaPrevia, request: Request, db: Session = Depends(get_db)):
    permissions.require_admin(request, db)
    try:
        return {"html": servicio.previsualizar(entrada.html, entrada.tipo)}
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@router.get("/configuracion")
def configuracion(request: Request, db: Session = Depends(get_db)):
    permissions.require_admin(request, db)
    return asdict(servicio.pantalla(db))


@router.get("/versiones/{numero}")
def version(numero: Annotated[int, Path(ge=1, le=2**31-1)], request: Request, db: Session = Depends(get_db)):
    permissions.require_admin(request, db)
    try:
        return asdict(servicio.version(db, numero))
    except LookupError as error:
        raise HTTPException(404, str(error)) from error


@router.post("")
def guardar(entrada: CambioCorreo, request: Request, db: Session = Depends(get_db)):
    actor = permissions.require_admin(request, db)
    try:
        return asdict(servicio.guardar(db, actor, entrada.html, entrada.habilitado, entrada.version, entrada.motivo))
    except servicio.ConflictoCorreo as error:
        raise HTTPException(409, str(error)) from error
    except servicio.GuardadoNoConfirmado as error:
        raise HTTPException(503, str(error)) from error
    except ValueError as error:
        raise HTTPException(422, str(error)) from error

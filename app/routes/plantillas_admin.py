"""Administración de plantillas: permisos, entrada y respuestas HTTP."""
from dataclasses import asdict
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Path
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import permissions
from app.db import get_db
from app.domain.plantillas_admin import ConflictoPlantilla
from app.routes.web.comun import ctx, templates
from app.services import plantillas_admin as service

router = APIRouter(prefix='/admin/plantillas', tags=['Administración'])
Tipo = Literal['TDR', 'EETT']
Identificador = Annotated[str, Path(pattern=r'^[a-f0-9]{32}$')]


class ActivarPlantilla(BaseModel):
    esperada: str = Field(pattern=r'^[a-f0-9]{64}$')
    motivo: str = Field(min_length=10, max_length=500)


def ejecutar(db: Session, function, *args):
    try:
        return function(*args)
    except ConflictoPlantilla as error:
        db.rollback()
        raise HTTPException(409, str(error)) from None
    except LookupError as error:
        raise HTTPException(404, str(error)) from None
    except ValueError as error:
        db.rollback()
        raise HTTPException(422, str(error)) from None


@router.get('')
def pagina(request: Request, db: Session = Depends(get_db)):
    actor = permissions.require_admin(request, db)
    state = ejecutar(db, service.pantalla, actor)
    return templates.TemplateResponse('plantillas_admin.html', ctx(request, 'admin_plantillas',
        estado=[asdict(item) for item in state]))


@router.get('/estado')
def estado(request: Request, db: Session = Depends(get_db)):
    actor = permissions.require_admin(request, db)
    return [asdict(item) for item in ejecutar(db, service.pantalla, actor)]


@router.post('/{tipo}/versiones')
async def cargar(tipo: Tipo, request: Request, db: Session = Depends(get_db)):
    actor = permissions.require_admin(request, db)
    async with request.form(max_files=1, max_fields=1) as form:
        archivo = form.get('archivo')
        if not hasattr(archivo, 'read') or not isinstance(form.get('motivo'), str):
            raise HTTPException(422, 'Adjunte el DOCX e indique el motivo de la actualización.')
        raw = await archivo.read(25 * 1024 * 1024 + 1)
        result = await run_in_threadpool(ejecutar, db, service.cargar, db, actor, tipo, raw,
                                        archivo.filename or '', form['motivo'])
    return asdict(result)


@router.get('/{tipo}/vigente')
def vigente(tipo: Tipo, request: Request, db: Session = Depends(get_db)):
    actor = permissions.require_admin(request, db)
    path = ejecutar(db, service.vigente, actor, tipo)
    return FileResponse(path, media_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                        filename=f'plantilla-vigente-{tipo}.docx', headers={'Cache-Control': 'no-store'})


@router.get('/{tipo}/versiones/{identificador}/{extension}')
def descargar(tipo: Tipo, identificador: Identificador, extension: Literal['docx', 'pdf'],
              request: Request, db: Session = Depends(get_db)):
    actor = permissions.require_admin(request, db)
    path = ejecutar(db, service.descargar, actor, tipo, identificador, extension)
    media = 'application/pdf' if extension == 'pdf' else 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    return FileResponse(path, media_type=media, filename=f'plantilla-{tipo}.{extension}',
                        content_disposition_type='inline' if extension == 'pdf' else 'attachment',
                        headers={'Cache-Control': 'no-store'})


@router.post('/{tipo}/versiones/{identificador}/activar')
def activar(tipo: Tipo, identificador: Identificador, entrada: ActivarPlantilla,
            request: Request, db: Session = Depends(get_db)):
    actor = permissions.require_admin(request, db)
    ejecutar(db, service.activar, db, actor, tipo, identificador, entrada.esperada, entrada.motivo)
    return [asdict(item) for item in service.pantalla(actor)]

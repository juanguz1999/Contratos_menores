"""Acción de eliminación de borradores desde el listado documental."""
from dataclasses import asdict

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from sqlalchemy.orm import Session

from app import permissions
from app.db import get_db
from app.domain.borradores import ErrorBorrador
from app.services import borradores

router = APIRouter()


@router.post('/documentos-tecnicos/{tid}/eliminar-borrador')
def eliminar(tid: int, request: Request, edicion: int = Form(..., ge=0), db: Session = Depends(get_db)):
    actor = permissions.require_login(request, db)
    try:
        resultado = borradores.eliminar(db, tid, actor, edicion)
    except ErrorBorrador as error:
        db.rollback()
        raise HTTPException(error.status, str(error)) from None
    return asdict(resultado)

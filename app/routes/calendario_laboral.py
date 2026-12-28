"""Administración del calendario: autorización, validación y presentación."""
from datetime import date

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app import permissions
from app.db import get_db
from app.domain.calendario_laboral import DiaNoLaborable
from app.domain.calendario_laboral import LIMA
from app.flash import flash
from app.services import calendario_laboral as servicio
from app.routes.web import templates

router = APIRouter(prefix="/calendario-laboral")


@router.get("")
def mostrar(request: Request, anio: int | None = None, db: Session = Depends(get_db)):
    actor = permissions.require_admin(request, db)
    from app.routes.admin import _context
    try:
        from datetime import datetime
        calendario = servicio.vista(db, anio if anio is not None else datetime.now(LIMA).year)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    return templates.TemplateResponse("admin/calendario_laboral.html",
        _context(request, actor, "admin_flujos", calendario=calendario))


@router.post("")
def guardar(request: Request, fecha: date = Form(...), motivo: str = Form(...),
            fuente: str = Form(...), activo: bool = Form(True), version: int = Form(0),
            db: Session = Depends(get_db)):
    actor = permissions.require_admin(request, db)
    try:
        servicio.guardar(db, actor, DiaNoLaborable(fecha, motivo.strip(), fuente.strip()), activo, version)
    except ValueError as error:
        raise HTTPException(409, str(error)) from error
    flash(request, "Calendario actualizado. Se aplicará a los próximos cálculos; las fechas notificadas se conservan.", "success")
    return RedirectResponse(f"/admin/calendario-laboral?anio={fecha.year}", status_code=303)

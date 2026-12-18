"""Acceso al editor DOCX y callbacks autenticados del servidor documental."""
from fastapi import APIRouter, Depends, HTTPException, Request
import json
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app import permissions
from app.db import get_db
from app.domain.word_editable import ErrorWord
from app.services import editor_word as service

router = APIRouter()


def ejecutar(db, action, *args):
    try:
        return action(db, *args)
    except ErrorWord as error:
        db.rollback()
        raise HTTPException(error.status, str(error)) from None


@router.post("/documentos-tecnicos/{tid}/word/abrir")
async def abrir(tid: int, request: Request, db: Session = Depends(get_db)):
    user = permissions.require_login(request, db)
    async with request.form(max_fields=2, max_files=0) as form:
        try:
            edition = int(form.get("edicion") or 0)
        except ValueError:
            raise HTTPException(422, "Edición no válida.") from None
    from fastapi.concurrency import run_in_threadpool
    return await run_in_threadpool(ejecutar, db, service.abrir, tid, user, edition)


@router.get("/documentos-tecnicos/{tid}/word/estado")
def estado(tid: int, request: Request, db: Session = Depends(get_db)):
    return ejecutar(db, service.estado, tid, permissions.require_login(request, db))


@router.post("/documentos-tecnicos/{tid}/word/guardar")
def guardar(tid: int, request: Request, db: Session = Depends(get_db)):
    return ejecutar(db, service.solicitar_guardado, tid, permissions.require_login(request, db))


@router.get("/word-editor/archivo")
def archivo(token: str, db: Session = Depends(get_db)):
    content = ejecutar(db, service.archivo, token)
    return Response(content, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Cache-Control": "no-store", "Content-Disposition": 'attachment; filename="documento.docx"'})


@router.post("/word-editor/callback")
async def callback(token: str, request: Request, db: Session = Depends(get_db)):
    from fastapi.concurrency import run_in_threadpool
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > 64 * 1024:
            raise HTTPException(413, "Callback demasiado grande.")
    try:
        body = json.loads(raw)
        if not isinstance(body, dict):
            raise ValueError()
    except ValueError:
        raise HTTPException(422, "Callback no válido.") from None
    await run_in_threadpool(ejecutar, db, service.callback, token, body, request.headers.get("authorization", ""))
    return {"error": 0}

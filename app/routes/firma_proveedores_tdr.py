"""Firma digital del anexo de proveedores por el elaborador del TDR/EETT."""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import secrets
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path

import fitz
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, PlainTextResponse, Response, FileResponse
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import permissions
from app.config import cfg
from app.db import get_db
from app.models import Auditoria, Expediente, TdrFirmado, TdrFirmadoRevision, Usuario
from app.services import documentos_tecnicos as dt, firma_orden as fo
from app.services.pdf import save_pdf_bytes

router = APIRouter()
logger = logging.getLogger(__name__)


def validar_autor_proveedores(tdr: TdrFirmado, resultado: dict) -> None:
    """El certificado debe ser el mismo titular que firmó primero el TDR."""
    analisis = json.loads(tdr.firma_analisis or "{}")
    firmas = analisis.get("firmas") or []
    if not firmas:
        raise fo.FirmaError("No se pudo identificar la firma del elaborador en el TDR/EETT.")

    def normalizar(valor: str) -> str:
        texto = unicodedata.normalize("NFKD", str(valor or ""))
        return " ".join("".join(c for c in texto if not unicodedata.combining(c)).casefold().split())

    titular_tdr = normalizar(firmas[0].get("firmante"))
    titular_anexo = normalizar((resultado.get("firma_nueva") or {}).get("firmante") or resultado.get("firmante"))
    if not titular_tdr or not titular_anexo or titular_tdr != titular_anexo:
        raise fo.FirmaError("El certificado debe corresponder a quien firmó primero el TDR/EETT como elaborador.")


def _pendiente(tdr: TdrFirmado, usuario: Usuario) -> bool:
    return bool(tdr.estado == "CONFORME" and tdr.proveedores_url_archivo and not tdr.proveedores_firmado
                and tdr.cargado_por_id == usuario.id and not tdr.expediente_id)


def _token(db: Session, token: str) -> TdrFirmado:
    if not token or len(token) > 200:
        raise fo.FirmaError("Enlace de firma no válido.")
    tdr = db.scalar(select(TdrFirmado).where(TdrFirmado.proveedores_firma_token_hash == hashlib.sha256(token.encode()).hexdigest()))
    if not tdr or not tdr.proveedores_firma_token_expira or tdr.proveedores_firma_token_expira < datetime.now() or tdr.proveedores_firmado or not tdr.proveedores_url_archivo:
        raise fo.FirmaError("El enlace de firma venció o ya se usó.")
    return tdr


@router.post("/firmas/proveedores/{tid}/iniciar")
def iniciar(tid: int, request: Request, metodo: str = "firmaperu", razon_firma: str = "", db: Session = Depends(get_db)):
    usuario = permissions.require_login(request, db)
    tdr = db.get(TdrFirmado, tid)
    if not tdr or not _pendiente(tdr, usuario):
        return JSONResponse({"error": "Este documento no está pendiente de su firma."}, status_code=403)
    if metodo != "firmaperu" or not fo.firma_disponible():
        return JSONResponse({"error": "Firma Perú no está configurada."}, status_code=503)
    codigo = next((c for c, texto in fo.RAZONES_FIRMA.items() if texto == razon_firma), "autor")
    token = f"fp{codigo}_" + secrets.token_urlsafe(32)
    tdr.proveedores_firma_token_hash = hashlib.sha256(token.encode()).hexdigest()
    tdr.proveedores_firma_token_expira = datetime.now() + timedelta(minutes=max(1, cfg().firmaperu_firma_minutos))
    tdr.proveedores_firma_usuario_id = usuario.id
    db.commit()
    param = {"param_url": f"{fo.url_base()}/firmaperu/proveedores/param", "param_token": token, "document_extension": "pdf"}
    return {"metodo": "firmaperu", "puerto": cfg().firmaperu_firma_puerto,
            "param": base64.b64encode(json.dumps(param).encode()).decode(),
            "paso": 1, "estado_url": f"/firmas/proveedores/{tid}/estado"}


@router.get("/firmas/proveedores/{tid}/estado")
def estado(tid: int, request: Request, db: Session = Depends(get_db)):
    usuario = permissions.require_login(request, db)
    tdr = db.get(TdrFirmado, tid)
    if not tdr or tdr.cargado_por_id != usuario.id:
        raise HTTPException(404)
    return JSONResponse({"firmada": bool(tdr.proveedores_firmado)}, headers={"Cache-Control": "no-store"})


@router.post("/firmaperu/proveedores/param")
def parametros(param_token: str = Form(""), db: Session = Depends(get_db)):
    try:
        tdr = _token(db, param_token)
        raw = Path(tdr.proveedores_url_archivo).read_bytes()
        with fitz.open(stream=raw, filetype="pdf") as pdf:
            pagina = pdf[-1]
            marcas = pagina.search_for("Firma Digital") or pagina.search_for("Firma digital")
            x = int((marcas[-1].x0 + marcas[-1].x1) / 2 - 75) if marcas else 40
            y = int(pagina.rect.height - marcas[-1].y0 + 8) if marcas else 50
            total = len(pdf)
        cargo = fo.cargo_sello(db, tdr.cargado_por_id, 1, es_tdr=True)
        motivo = fo.RAZONES_FIRMA.get(next((c for c in fo.RAZONES_FIRMA if param_token.startswith(f"fp{c}_")), ""), "Soy autor del documento")
        datos = {"signatureFormat": "PAdES", "signatureLevel": (cfg().firmaperu_firma_nivel or "B").upper(),
            "signaturePackaging": "enveloped", "documentToSign": f"{fo.url_base()}/firmaperu/proveedores/documento/{param_token}",
            "certificateFilter": ".*", "webTsa": cfg().firmaperu_firma_tsa_url or "", "userTsa": cfg().firmaperu_firma_tsa_usuario or "",
            "passwordTsa": cfg().firmaperu_firma_tsa_clave or "", "theme": "claro", "visiblePosition": True,
            "contactInfo": f"proveedores-tdr-{tdr.id}", "signatureReason": motivo, "bachtOperation": False,
            "oneByOne": True, "signatureStyle": 1, "imageToStamp": f"{fo.url_base()}/firmaperu/proveedores/sello/{param_token}.png",
            "stampTextSize": 14, "stampWordWrap": 37, "role": cargo or "", "stampPage": total,
            "positionx": max(0, x), "positiony": max(0, y),
            "uploadDocumentSigned": f"{fo.url_base()}/firmaperu/proveedores/subir/{param_token}",
            "certificationSignature": False, "token": fo.token_firmaperu()}
        return PlainTextResponse(base64.b64encode(json.dumps(datos).encode()).decode())
    except (fo.FirmaError, OSError, ValueError) as error:
        return PlainTextResponse(str(error), status_code=400)


@router.get("/firmaperu/proveedores/documento/{token}")
def documento(token: str, db: Session = Depends(get_db)):
    try:
        tdr = _token(db, token)
        return Response(Path(tdr.proveedores_url_archivo).read_bytes(), media_type="application/pdf")
    except (fo.FirmaError, OSError) as error:
        return PlainTextResponse(str(error), status_code=404)


@router.get("/firmaperu/proveedores/sello/{token}.png")
def sello(token: str, db: Session = Depends(get_db)):
    try:
        tdr = _token(db, token)
        imagen = fo.imagen_sello(db, tdr.cargado_por_id)
        return FileResponse(imagen, media_type="image/png")
    except fo.FirmaError as error:
        return PlainTextResponse(str(error), status_code=404)


@router.post("/firmaperu/proveedores/subir/{token}")
async def subir(token: str, request: Request, signed_file: UploadFile = File(...), db: Session = Depends(get_db)):
    try:
        tdr = _token(db, token)
        usuario = db.get(Usuario, tdr.proveedores_firma_usuario_id)
        if not usuario or not _pendiente(tdr, usuario):
            raise fo.FirmaError("El documento ya no admite esta firma.")
        anterior = Path(tdr.proveedores_url_archivo).read_bytes()
        firmado = await signed_file.read()
        if len(firmado) > cfg().max_pdf_mb * 1024 * 1024:
            raise fo.FirmaError("El PDF firmado supera el tamaño permitido.")
        resultado = await run_in_threadpool(fo.validar_firmado, anterior, firmado)
        validar_autor_proveedores(tdr, resultado)
        esperado = tdr.proveedores_hash_sha256
        if hashlib.sha256(anterior).hexdigest() != esperado:
            raise fo.FirmaError("El documento de proveedores cambió. Actualice la página.")
        ruta, huella, _ = save_pdf_bytes(firmado, tdr.codigo, f"proveedores_v{tdr.version}_firmado", fecha_tdr=tdr.fecha_creacion)
        tomado = db.execute(update(TdrFirmado).where(TdrFirmado.id == tdr.id,
            TdrFirmado.proveedores_firma_token_hash == hashlib.sha256(token.encode()).hexdigest(),
            TdrFirmado.proveedores_hash_sha256 == esperado, TdrFirmado.proveedores_firmado == False)
            .values(proveedores_url_archivo=str(ruta), proveedores_hash_sha256=huella,
                proveedores_nombre_archivo=f"{tdr.codigo}_v{tdr.version}_referidos_firmado.pdf",
                proveedores_firmado=True, anexos_confirmados=True,
                proveedores_firma_token_hash=None, proveedores_firma_token_expira=None)
            .execution_options(synchronize_session=False)).rowcount
        if tomado != 1:
            raise fo.FirmaError("El documento cambió mientras se firmaba. Actualice la página.")
        db.refresh(tdr)
        if tdr.datos_json:
            datos = dt.cargar(tdr.datos_json)
            datos["_proveedores_url"] = str(ruta)
            datos["documento_proveedores"] = {"nombre": tdr.proveedores_nombre_archivo,
                "sha256": huella, "origen": "firmado"}
            tdr.datos_json = dt.serializar(datos)
            if tdr.expediente_id:
                expediente = db.get(Expediente, tdr.expediente_id)
                if expediente:
                    expediente.datos_tecnicos_json = tdr.datos_json
        db.add(TdrFirmadoRevision(tdr_id=tdr.id, version=tdr.version, accion="ANEXO_PROVEEDORES_FIRMADO",
            comentario=f"Documento de proveedores firmado digitalmente por {usuario.nombre_completo or usuario.correo}.",
            nombre_archivo=tdr.proveedores_nombre_archivo, url_archivo=str(ruta), hash_sha256=huella, usuario_id=usuario.id))
        dt.encolar_aviso(db, tdr, "anexos-confirmados", "El área usuaria firmó la propuesta de proveedores; puede vincular el TDR/EETT a un requerimiento", rol=permissions.ANALISTA)
        db.add(Auditoria(usuario_id=usuario.id, usuario_correo=usuario.correo, expediente_id=tdr.expediente_id,
            evento="TDR_PROVEEDORES_FIRMADO", entidad="TDR_FIRMADO", entidad_id=str(tdr.id),
            detalle=f"{tdr.codigo}: propuesta de proveedores firmada.", direccion_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"), resultado="EXITOSO"))
        db.commit()
        return PlainTextResponse("OK")
    except (fo.FirmaError, OSError, ValueError) as error:
        db.rollback()
        logger.warning("Firma de proveedores del TDR %s rechazada: %s", tdr.id if 'tdr' in locals() else '?', error)
        return PlainTextResponse(str(error), status_code=400)

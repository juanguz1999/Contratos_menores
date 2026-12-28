"""Firma digital de la orden de servicio y de la ficha presupuestal.

- /firmas: bandeja «Por firmar» (órdenes y fichas cuyo paso de firma le
  toca al usuario: analista, Jefe de Logística, Gerente o Presupuesto).
- /firmas/ordenes/{oid}/iniciar, /firmas/fichas/{fid}/iniciar y
  /firmas/tdr/{tid}/iniciar: el navegador pide los datos para firmar con
  Firma Perú o ReFirma. El TDR validado lo firman el área
  usuaria y su jefe (sin rol de firma: lo decide `fo.puede_firmar`).
- /firmaperu/orden/... y /refirma/orden/...: lo que consume el firmador desde
  la PC del usuario, sin sesión, autenticado con el token de un solo uso
  (sirve para los dos documentos: el token identifica el paso).
- /mi-sello: imagen y cargo del sello de cada firmante.
Ver app/services/firma_orden.py.
"""

from __future__ import annotations

import logging
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import permissions
from app.config import cfg
from app.db import get_db
from app.flash import flash
from app.models import (
    Auditoria, Documento, Expediente, FichaPresupuestal, FirmaOrden, HistorialEstado, OrdenExpediente,
    SeleccionProveedor, SelloFirma, TdrFirmado, TdrFirmadoRevision, Usuario, UsuarioRol,
)
from app.routes.web import _correo_aviso_html, _enviar_aviso_registrado, ctx, templates
from app.routes.web.comun import _cabeceras_erp
from app.services import firma_orden as fo
from app.services import bandeja_firmas_tdr
from app.services.cierre_ficha import marcar_lista_para_orden
from app.services.ficha_presupuestal import ficha_desde_spring, motivo_ficha_no_respaldada
from app.services.formato_requerimiento import LOGO
from app.services.pdf import save_pdf_bytes
from app.template_filters import fecha, fecha_hora, moneda

router = APIRouter()
logger = logging.getLogger(__name__)
settings = cfg()

ROLES_FIRMA = (permissions.ANALISTA, permissions.JEFE_LOGISTICA, permissions.GERENTE, permissions.PRESUPUESTO)
ROLES_VER = ROLES_FIRMA + (permissions.ADMIN, permissions.GERENTE_GENERAL)
ROLES_LECTURA = tuple(sorted(set(ROLES_VER) | permissions.EXPEDIENTE_VIEW_ROLES))
ETIQUETAS_TIPO = {"ORDEN_DE_SERVICIO": "Orden de servicio", "ORDEN_DE_COMPRA": "Orden de compra"}


def _orden(db: Session, oid: int) -> OrdenExpediente:
    orden = db.scalar(
        select(OrdenExpediente)
        .options(selectinload(OrdenExpediente.expediente), selectinload(OrdenExpediente.proveedor))
        .where(OrdenExpediente.id == oid)
    )
    if orden is None:
        raise HTTPException(status_code=404, detail="Orden no encontrada.")
    return orden


def _ficha(db: Session, fid: int) -> FichaPresupuestal:
    ficha = db.scalar(
        select(FichaPresupuestal).options(selectinload(FichaPresupuestal.expediente))
        .where(FichaPresupuestal.id == fid)
    )
    if ficha is None:
        raise HTTPException(status_code=404, detail="Ficha no encontrada.")
    return ficha


def _puede_ver(usuario: Usuario, expediente: Expediente) -> bool:
    from app.services import expedientes_area
    if not usuario.activo:
        return False
    if expedientes_area.puede_ver(usuario, expediente):
        return True
    roles = permissions.get_role_codes(usuario)
    if roles & {permissions.JEFE_LOGISTICA, permissions.GERENTE, permissions.PRESUPUESTO}:
        return True
    if permissions.restricted_to_own_expedientes(usuario):
        return expediente.analista_responsable_id == usuario.id
    return bool(roles & set(ROLES_VER))


def _destino(usuario: Usuario, paso: FirmaOrden) -> str:
    """Adónde volver tras firmar: el expediente (analista), la bandeja de
    Presupuesto (ficha, paso de Presupuesto), el TDR o «Por firmar»."""
    if paso.es_tdr:
        return f"/tdr-eett/{paso.tdr_id}#firma-tdr"
    expediente = fo.expediente_de(paso)
    if expediente.analista_responsable_id == usuario.id and paso.rol == permissions.ANALISTA:
        return f"/expedientes/{expediente.id}#{'seccion-firma-ficha' if paso.es_ficha else 'seccion-firma-orden'}"
    if paso.es_ficha and paso.rol == permissions.PRESUPUESTO:
        return "/presupuesto"
    return "/firmas"


def _pdf_inline(ruta: str, nombre: str) -> FileResponse:
    return FileResponse(
        ruta, media_type="application/pdf",
        headers={"Content-Disposition": f"inline; filename=\"documento.pdf\"; filename*=UTF-8''{quote(nombre)}"},
    )


# ------------------------------------------------------------------
# Bandeja «Por firmar»
# ------------------------------------------------------------------
@router.get("/firmas", response_class=HTMLResponse)
def bandeja(request: Request, db: Session = Depends(get_db)):
    if not isinstance(request.session.get("user"), dict):
        return RedirectResponse(url="/login", status_code=303)
    usuario = permissions.require_login(request, db)
    pendientes_tdr = bandeja_firmas_tdr.pendientes(db, usuario)
    if not pendientes_tdr and not permissions.get_role_codes(usuario).intersection(ROLES_FIRMA):
        raise HTTPException(403, "No tiene documentos pendientes de firma en esta bandeja.")
    filas = db.scalars(
        select(FirmaOrden)
        .options(selectinload(FirmaOrden.orden).selectinload(OrdenExpediente.expediente),
                 selectinload(FirmaOrden.orden).selectinload(OrdenExpediente.proveedor),
                 selectinload(FirmaOrden.ficha).selectinload(FichaPresupuestal.expediente),
                 selectinload(FirmaOrden.usuario))
        .where(FirmaOrden.tdr_id.is_(None))  # los TDR se firman desde su detalle
        .order_by(FirmaOrden.id.desc())
    ).all()
    por_documento: dict[tuple[str, int], list[FirmaOrden]] = {}
    for f in sorted(filas, key=lambda x: x.paso):
        clave = ("ficha", f.ficha_id) if f.es_ficha else ("orden", f.orden_id)
        por_documento.setdefault(clave, []).append(f)
    por_firmar, firmadas = [], []
    for (tipo, _), lista in sorted(por_documento.items(), key=lambda kv: -max(f.id for f in kv[1])):
        actual = fo.paso_actual(lista)
        expediente = fo.expediente_de(lista[0])
        item = {"tipo": tipo, "orden": lista[0].orden, "ficha": lista[0].ficha, "expediente": expediente,
                "pasos": lista, "actual": actual, "etiquetas": fo.etiquetas(tipo == "ficha")}
        if fo.puede_firmar(usuario, expediente, actual):
            if tipo == "ficha":
                try:
                    spring = ficha_desde_spring(expediente.requisicion_numero, expediente.compania_socio)
                    seleccion = db.scalar(select(SeleccionProveedor).where(SeleccionProveedor.expediente_id == expediente.id))
                    motivo = motivo_ficha_no_respaldada(item["ficha"], seleccion, spring)
                except Exception:
                    logger.exception("No se pudo validar en SPRING la ficha %s para la bandeja", item["ficha"].id)
                    motivo = "No se pudo verificar la ficha en SPRING."
                if motivo:
                    continue
            por_firmar.append(item)
        elif any(f.usuario_id == usuario.id for f in lista):
            firmadas.append(item)
    firmadas = firmadas[:50]
    expedientes_firma = {item["expediente"].id: item["expediente"] for item in por_firmar + firmadas}
    cabeceras_erp = _cabeceras_erp(list(expedientes_firma.values())) or {}
    def vista_item(item):
        tipo = item["tipo"]
        ficha, orden, expediente = item["ficha"], item["orden"], item["expediente"]
        documento = ficha if tipo == "ficha" else orden
        erp = cabeceras_erp.get((str(expediente.compania_socio or "").strip(),
                                 str(expediente.requisicion_numero or "").strip()), {})
        titulo = "Ficha presupuestal" if tipo == "ficha" else ETIQUETAS_TIPO.get(orden.tipo_orden, "Orden")
        principal = f"/firmas/fichas/{ficha.id}/pdf" if tipo == "ficha" else f"/firmas/ordenes/{orden.id}/pdf"
        pasos = [{"number": paso.paso, "role": item["etiquetas"].get(paso.paso, "Firmante"),
                  "status": paso.estado, "current": bool(item["actual"] and paso.id == item["actual"].id),
                  "person": (paso.usuario.nombre_completo or paso.usuario.correo) if paso.usuario else "",
                  "date": fecha_hora(paso.fecha_firma) if paso.fecha_firma else ""}
                 for paso in item["pasos"]]
        return {"key": f"{tipo}-{documento.id}", "type": tipo, "title": titulo,
                "code": expediente.codigo, "expedientUrl": f"/expedientes/{expediente.id}",
                "object": erp.get("objeto") or f"Requerimiento {expediente.requisicion_numero}",
                "area": erp.get("area") or "",
                "amount": moneda(documento.monto, documento.moneda or "PEN"),
                "supplier": orden.proveedor.razon_social if tipo == "orden" and orden.proveedor else "",
                "date": fecha_hora(ficha.fecha_envio) if tipo == "ficha" else fecha(orden.fecha_emision),
                "role": item["etiquetas"].get(item["actual"].paso, "Firmante") if item["actual"] else "",
                "signUrl": f"/firmas/fichas/{ficha.id}/iniciar" if tipo == "ficha" else f"/firmas/ordenes/{orden.id}/iniciar",
                "document": {"label": titulo, "url": principal}, "steps": pasos}
    vue_state = {"pending": [vista_item(item) for item in por_firmar],
                 "pendingTdr": [asdict(item) for item in pendientes_tdr],
                 "signed": [vista_item(item) for item in firmadas],
                 "methods": fo.metodos_disponibles()}
    return templates.TemplateResponse(
        "firmas.html",
        ctx(request, "firmas", por_firmar=por_firmar, firmadas=firmadas, etiquetas_tipo=ETIQUETAS_TIPO,
            firma_metodos=vue_state["methods"], refirma_script=settings.refirma_script_url,
            vue_state=vue_state),
    )


@router.get("/firmas/ordenes/{oid}/documentos/{tipo}")
def ver_documento_orden(oid: int, tipo: str, request: Request, db: Session = Depends(get_db)):
    usuario = permissions.require_roles(request, db, *ROLES_LECTURA)
    orden = _orden(db, oid)
    return _documento_relacionado(db, usuario, orden.expediente, tipo)


@router.get("/firmas/expedientes/{eid}/documentos/{tipo}")
def ver_documento_expediente(eid: int, tipo: str, request: Request, db: Session = Depends(get_db)):
    usuario = permissions.require_roles(request, db, *ROLES_LECTURA)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    return _documento_relacionado(db, usuario, expediente, tipo)


def _documento_relacionado(db: Session, usuario: Usuario, expediente: Expediente, tipo: str) -> FileResponse:
    if not _puede_ver(usuario, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    if tipo not in fo.DOCUMENTOS_RELACIONADOS:
        raise HTTPException(status_code=404, detail="Tipo de documento no válido.")
    encontrado = fo.documento_relacionado(db, expediente.id, tipo)
    if encontrado is None:
        nombre_tipo = "de la ficha presupuestal" if tipo == "ficha" else "del TDR/EETT"
        raise HTTPException(status_code=404, detail=f"No se encontró el PDF {nombre_tipo}.")
    return _pdf_inline(*encontrado)


@router.get("/firmas/ordenes/{oid}/pdf")
def ver_pdf(oid: int, request: Request, db: Session = Depends(get_db)):
    usuario = permissions.require_roles(request, db, *ROLES_LECTURA)
    orden = _orden(db, oid)
    if not _puede_ver(usuario, orden.expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a esta orden.")
    documento = fo.documento_actual(db, orden)
    if documento is None or not Path(documento.url_archivo).exists():
        raise HTTPException(status_code=404, detail="No se encontró el PDF de la orden.")
    return _pdf_inline(documento.url_archivo, documento.nombre_archivo)


@router.get("/firmas/fichas/{fid}/pdf")
def ver_pdf_ficha(fid: int, request: Request, db: Session = Depends(get_db)):
    """PDF vigente de la ficha (con las firmas que lleve)."""
    usuario = permissions.require_roles(request, db, *ROLES_LECTURA)
    ficha = _ficha(db, fid)
    if not _puede_ver(usuario, ficha.expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a esta ficha.")
    documento = fo.documento_actual_ficha(db, ficha)
    if documento is None or not Path(documento.url_archivo).exists():
        raise HTTPException(status_code=404, detail="No se encontró el PDF de la ficha.")
    return _pdf_inline(documento.url_archivo, documento.nombre_archivo)


# ------------------------------------------------------------------
# Iniciar la firma (sesión del usuario)
# ------------------------------------------------------------------
@router.post("/firmas/ordenes/{oid}/iniciar")
def iniciar_orden(oid: int, request: Request, metodo: str = "firmaperu", razon_firma: str = "", db: Session = Depends(get_db)):
    usuario = permissions.require_roles(request, db, *ROLES_FIRMA)
    orden = _orden(db, oid)
    return _iniciar(db, usuario, fo.paso_actual(fo.pasos(db, orden.id)), orden.expediente, metodo, _ip(request), razon_firma)


@router.post("/firmas/fichas/{fid}/iniciar")
def iniciar_ficha(fid: int, request: Request, metodo: str = "firmaperu", razon_firma: str = "", db: Session = Depends(get_db)):
    usuario = permissions.require_roles(request, db, *ROLES_FIRMA)
    ficha = _ficha(db, fid)
    try:
        spring = ficha_desde_spring(ficha.expediente.requisicion_numero, ficha.expediente.compania_socio)
        seleccion = db.scalar(select(SeleccionProveedor).where(SeleccionProveedor.expediente_id == ficha.expediente_id))
        motivo = motivo_ficha_no_respaldada(ficha, seleccion, spring)
    except Exception:
        logger.exception("No se pudo validar en SPRING la ficha %s", fid)
        motivo = "No se pudo verificar la ficha en SPRING. Intente más tarde."
    if motivo:
        return JSONResponse({"error": motivo}, status_code=409)
    return _iniciar(db, usuario, fo.paso_actual(fo.pasos_ficha(db, ficha.id)), ficha.expediente, metodo, _ip(request), razon_firma)


@router.post("/firmas/tdr/{tid}/iniciar")
def iniciar_tdr(tid: int, request: Request, metodo: str = "firmaperu", razon_firma: str = "", db: Session = Depends(get_db)):
    """Firma del TDR/EETT validado: quien lo cargó y luego el jefe del área."""
    usuario = permissions.require_login(request, db)
    tdr = db.get(TdrFirmado, tid)
    if tdr is None:
        raise HTTPException(status_code=404, detail="TDR/EETT no encontrado.")
    actual = fo.paso_actual(fo.pasos_tdr(db, tdr.id))
    if actual is not None and tdr.estado != fo.ESTADO_TDR_EN_FIRMA:
        return JSONResponse({"error": "El documento ya no está en firma."}, status_code=409)
    if actual is not None and actual.rol == fo.FIRMA_JEFE_AREA and tdr.jefe_area_id is None:
        return JSONResponse({"error": "Falta indicar el jefe del área que firma después."}, status_code=409)
    return _iniciar(db, usuario, actual, None, metodo, _ip(request), razon_firma)


@router.get("/firmas/estado/{paso_id}")
def estado_firma(paso_id: int, request: Request, db: Session = Depends(get_db)):
    """Confirma al firmante si el PDF firmado ya se registró en el servidor."""
    usuario = permissions.require_login(request, db)
    paso = db.get(FirmaOrden, paso_id)
    if paso is None or paso.token_usuario_id != usuario.id:
        raise HTTPException(status_code=404)
    return JSONResponse({"firmada": paso.estado == "FIRMADA" and paso.usuario_id == usuario.id},
                        headers={"Cache-Control": "no-store"})


def _ip(request: Request) -> Optional[str]:
    """IP de la PC sin puerto: detrás de IIS, X-Forwarded-For llega como
    «IP:puerto» y el puerto de firma registra la IP sola."""
    host = request.client.host if request.client else None
    if host and host.startswith("["):  # [IPv6]:puerto
        return host[1:].split("]")[0]
    if host and host.count(":") == 1:  # IPv4:puerto
        return host.split(":")[0]
    return host


def _iniciar(db: Session, usuario: Usuario, actual: Optional[FirmaOrden], expediente: Optional[Expediente], metodo: str,
             ip: Optional[str] = None, razon_firma: str = ""):
    """Prepara la firma del paso que le toca al usuario: con Firma Perú
    devuelve el `param` de startSignature; con ReFirma, los argumentos que
    pide el evento getArguments."""
    if actual is None:
        return JSONResponse({"error": "El documento ya tiene todas sus firmas."}, status_code=409)
    if not fo.puede_firmar(usuario, expediente, actual):
        if actual.es_ficha and actual.ficha and actual.ficha.estado != "PENDIENTE":
            return JSONResponse({"error": "La ficha ya no está en firma (fue observada o decidida)."}, status_code=409)
        if fo.firmo_otro_paso(usuario, actual):
            return JSONResponse({"error": "Usted ya firmó otro paso de este documento: cada paso lo firma una "
                                          f"persona distinta. Ahora le toca a: {fo.etiqueta(actual)}."}, status_code=403)
        return JSONResponse({"error": f"Ahora le toca firmar a: {fo.etiqueta(actual)}."}, status_code=403)
    metodo = (metodo or "").strip().lower()
    if metodo == "prueba":
        return JSONResponse({"error": "La firma de prueba ya no está disponible."}, status_code=404)
    if metodo not in fo.metodos_disponibles():
        nombre = "ReFirma (clientId/clientSecret de RENIEC)" if metodo == "refirma" else "Firma Perú (fwAuthorization.json)"
        return JSONResponse(
            {"error": f"Falta configurar la credencial de {nombre}. Avise al administrador."}, status_code=503,
        )
    token = fo.emitir_token(actual, usuario, razon_firma if metodo == "firmaperu" else "",
                           fo.nombre_sello(db, usuario) if metodo == "firmaperu" else "")
    if metodo == "refirma":
        try:
            _, raw = _pdf_actual(db, actual)
        except fo.FirmaError as error:
            db.rollback()
            return JSONResponse({"error": str(error)}, status_code=404)
        cargo = fo.cargo_sello(db, usuario.id, actual.paso, actual.es_ficha, actual.es_tdr)
        argumentos = fo.argumentos_refirma(actual, token, raw, cargo)
        db.commit()
        return {"metodo": "refirma", "argumentos": argumentos, "paso": actual.paso,
                "estado_url": f"/firmas/estado/{actual.id}"}
    db.commit()
    return {"metodo": "firmaperu", "puerto": settings.firmaperu_firma_puerto,
            "param": fo.param_inicio(token), "paso": actual.paso,
            "estado_url": f"/firmas/estado/{actual.id}"}


# ------------------------------------------------------------------
# Servicios que consume el firmador (sin sesión, con token)
# ------------------------------------------------------------------
def _pdf_actual(db: Session, paso: FirmaOrden) -> tuple[Optional[Documento], bytes]:
    """(Documento, contenido) del PDF vigente; en el TDR, (None, contenido)."""
    if paso.es_tdr:
        ruta = Path(paso.tdr.url_archivo) if paso.tdr and paso.tdr.url_archivo else None
        if ruta is None or not ruta.exists():
            raise fo.FirmaError(f"No se encontró el PDF del {fo.nombre_documento(paso)}.")
        return None, ruta.read_bytes()
    documento = fo.documento_de(db, paso)
    if documento is None or not Path(documento.url_archivo).exists():
        raise fo.FirmaError(f"No se encontró el PDF de la {fo.nombre_documento(paso)}.")
    return documento, Path(documento.url_archivo).read_bytes()


@router.post("/firmaperu/orden/param")
def param(param_token: str = Form(""), db: Session = Depends(get_db)):
    try:
        paso = fo.paso_por_token(db, param_token)
        _, raw = _pdf_actual(db, paso)
        import fitz

        with fitz.open(stream=raw, filetype="pdf") as pdf:
            paginas = len(pdf)
        cargo = fo.cargo_sello(db, paso.token_usuario_id, paso.paso, paso.es_ficha, paso.es_tdr)
        return PlainTextResponse(fo.parametros_firma(paso, param_token, paginas, cargo))
    except fo.FirmaError as error:
        logger.warning("Firma Perú (param): %s", error)
        return PlainTextResponse(str(error), status_code=400)


@router.get("/firmaperu/orden/documento/{token}")
@router.get("/refirma/orden/documento/{token}")
def documento(token: str, db: Session = Depends(get_db)):
    try:
        paso = fo.paso_por_token(db, token)
        if paso.es_ficha:
            ficha = paso.ficha
            try:
                spring = ficha_desde_spring(ficha.expediente.requisicion_numero, ficha.expediente.compania_socio)
                seleccion = db.scalar(select(SeleccionProveedor).where(SeleccionProveedor.expediente_id == ficha.expediente_id))
                motivo = motivo_ficha_no_respaldada(ficha, seleccion, spring)
            except Exception:
                logger.exception("No se pudo validar en SPRING la firma de la ficha %s", ficha.id)
                motivo = "No se pudo verificar la ficha en SPRING. Intente más tarde."
            if motivo:
                raise fo.FirmaError(motivo)
        _, raw = _pdf_actual(db, paso)
    except fo.FirmaError as error:
        return PlainTextResponse(str(error), status_code=404)
    return Response(raw, media_type="application/pdf")


@router.get("/firmaperu/orden/sello.png")
def sello():
    if not LOGO.exists():
        raise HTTPException(status_code=404)
    return FileResponse(str(LOGO), media_type="image/png")


@router.get("/firmaperu/orden/sello/{token}.png")
def sello_firmante(token: str, db: Session = Depends(get_db)):
    """Imagen del sello de quien está firmando (o el logo de AMSAC)."""
    try:
        paso = fo.paso_por_token(db, token)
    except fo.FirmaError:
        raise HTTPException(status_code=404) from None
    imagen = fo.imagen_sello(db, paso.token_usuario_id)
    if not imagen.exists():
        raise HTTPException(status_code=404)
    return FileResponse(str(imagen), media_type="image/png", headers={"Cache-Control": "no-store"})


@router.post("/firmaperu/orden/subir/{token}")
@router.post("/refirma/orden/subir/{token}")
async def subir(token: str, request: Request, signed_file: UploadFile = File(...), db: Session = Depends(get_db)):
    try:
        paso = fo.paso_por_token(db, token)
        if paso.es_ficha:
            ficha = paso.ficha
            try:
                spring = await run_in_threadpool(
                    ficha_desde_spring, ficha.expediente.requisicion_numero, ficha.expediente.compania_socio,
                )
                seleccion = db.scalar(select(SeleccionProveedor).where(SeleccionProveedor.expediente_id == ficha.expediente_id))
                motivo = motivo_ficha_no_respaldada(ficha, seleccion, spring)
            except Exception:
                logger.exception("No se pudo validar en SPRING la firma de la ficha %s", ficha.id)
                motivo = "No se pudo verificar la ficha en SPRING. Intente más tarde."
            if motivo:
                raise fo.FirmaError(motivo)
        firmante_usuario = db.get(Usuario, paso.token_usuario_id) if paso.token_usuario_id else None
        if not fo.puede_firmar(firmante_usuario, fo.expediente_de(paso), paso):
            raise fo.FirmaError("El usuario que inició la firma ya no puede firmar este paso.")
        anterior_doc, anterior = _pdf_actual(db, paso)
        firmado = await signed_file.read()
        if len(firmado) > settings.max_pdf_mb * 1024 * 1024:
            raise fo.FirmaError("El PDF firmado supera el tamaño permitido.")
        resultado = await run_in_threadpool(fo.validar_firmado, anterior, firmado)
    except fo.FirmaError as error:
        logger.warning("Firma digital (subida, token ...%s): %s", token[-6:], error)
        return PlainTextResponse(str(error), status_code=400)

    try:
        await _registrar_firma(db, request, paso, firmante_usuario, anterior_doc, firmado, resultado)
    except fo.FirmaError as error:
        return PlainTextResponse(str(error), status_code=400)
    return PlainTextResponse("OK")


# ------------------------------------------------------------------
# Registro de la firma y avisos
# ------------------------------------------------------------------
async def _registrar_firma(
    db: Session, request: Request, paso: FirmaOrden, firmante_usuario: Usuario,
    anterior_doc: Optional[Documento], firmado: bytes, resultado: dict,
) -> None:
    """Reserva el token y revierte la transacción completa si falla el registro."""
    try:
        fo.consumir_token(db, paso)
        await _registrar_firma_impl(db, request, paso, firmante_usuario, anterior_doc, firmado, resultado)
    except Exception:
        db.rollback()
        raise


async def _registrar_firma_impl(
    db: Session, request: Request, paso: FirmaOrden, firmante_usuario: Usuario,
    anterior_doc: Optional[Documento], firmado: bytes, resultado: dict,
) -> None:
    """Guarda el PDF ya validado como nueva versión del documento, cierra el
    paso, deja constancia y avisa a quien firma después. La firma de
    Presupuesto en la ficha es su aprobación."""
    if paso.es_tdr:
        await _registrar_firma_tdr(db, request, paso, firmante_usuario, firmado, resultado)
        return
    expediente = fo.expediente_de(paso)
    total = len(fo.pasos_del_documento(db, paso))
    if paso.es_ficha:
        tipo_doc = "FICHA_PRESUPUESTAL"
        nombre = f"Ficha presupuestal {expediente.codigo} (firmada {paso.paso} de {total}).pdf"
        titulo = f"Ficha presupuestal del expediente {expediente.codigo}"
        entidad, entidad_id = "FICHA_PRESUPUESTAL", str(paso.ficha_id)
    else:
        orden = paso.orden
        tipo_doc = orden.tipo_orden
        etiqueta_orden = ETIQUETAS_TIPO.get(orden.tipo_orden, "Orden")
        nombre = f"{etiqueta_orden} {orden.numero_orden} (firmada {paso.paso} de {total}).pdf"
        titulo = f"{etiqueta_orden} N.° {orden.numero_orden}"
        entidad, entidad_id = "ORDEN_EXPEDIENTE", str(orden.id)
    ruta, huella, _ = save_pdf_bytes(firmado, expediente.codigo, tipo_doc, fecha_expediente=expediente.fecha_creacion)
    nuevo = Documento(
        expediente_id=expediente.id,
        proveedor_id=anterior_doc.proveedor_id,
        tipo_documento=tipo_doc,
        nombre_archivo=nombre,
        url_archivo=str(ruta),
        hash_sha256=huella,
        mime_type="application/pdf",
        tamano_bytes=Path(ruta).stat().st_size,
        estado_documento="VIGENTE",
        cargado_por_id=firmante_usuario.id,
    )
    db.add(nuevo)
    db.flush()
    paso.estado = "FIRMADA"
    paso.usuario_id = firmante_usuario.id
    paso.fecha_firma = datetime.now()
    paso.firmante = (resultado.get("firmante") or "")[:300] or None
    paso.documento_id = nuevo.id
    paso.token_hash = None
    paso.token_expira = None
    if paso.es_ficha:
        paso.ficha.documento_id = nuevo.id  # «Ver ficha» muestra la versión firmada
    texto = (f"{titulo} firmada digitalmente por "
             f"{firmante_usuario.nombre_completo or firmante_usuario.correo} "
             f"({fo.etiqueta(paso)}; certificado: {paso.firmante or 'sin nombre'}).")
    db.add(HistorialEstado(expediente_id=expediente.id, estado_anterior=expediente.estado,
                           estado_nuevo=expediente.estado, comentario=texto, usuario_id=firmante_usuario.id))
    evento = "FICHA_FIRMADA" if paso.es_ficha else "ORDEN_FIRMADA"
    db.add(Auditoria(
        usuario_id=firmante_usuario.id, usuario_correo=firmante_usuario.correo, expediente_id=expediente.id,
        evento=evento, entidad=entidad, entidad_id=entidad_id,
        detalle=f"{texto} Documento {anterior_doc.id} -> {nuevo.id}.",
        direccion_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"), resultado="EXITOSO",
    ))
    firmas_completas = bool(
        paso.es_ficha and paso.ficha.fecha_revision
        and fo.paso_actual(fo.pasos_del_documento(db, paso)) is None
    )
    if firmas_completas:
        marcar_lista_para_orden(
            db, paso.ficha, firmante_usuario,
            request.client.host if request.client else None,
            request.headers.get("user-agent"),
        )
    db.commit()

    try:
        if firmas_completas:
            from app.routes.presupuesto import avisar_firmas_completas_ficha

            await avisar_firmas_completas_ficha(db, request, paso.ficha, firmante_usuario)
        elif paso.es_ficha and fo.paso_actual(fo.pasos_del_documento(db, paso)) is None:
            presupuesto = db.scalars(
                select(Usuario).join(UsuarioRol, UsuarioRol.usuario_id == Usuario.id)
                .where(UsuarioRol.rol == permissions.PRESUPUESTO, Usuario.activo == True)
            ).unique().all()
            titulo = "Ficha presupuestal lista para revisión"
            url = f"{settings.app_base_url.rstrip('/')}/presupuesto#ficha-{paso.ficha.id}"
            cuerpo = _correo_aviso_html(
                titulo,
                [f"La ficha del expediente <b>{expediente.codigo}</b> completó su ruta de firmas.",
                 "Revísela y registre su aprobación u observación."],
                "Revisar ficha", url, tipo="info", etiqueta="Presupuesto",
            tipo_correo="ficha_revision")
            await _enviar_aviso_registrado(
                db, request, firmante_usuario, expediente.id,
                [p.correo for p in presupuesto if p.correo],
                f"[Contratos Menores] {titulo} — {expediente.codigo}", cuerpo,
                "Aviso de revisión presupuestal",
            )
        else:
            await _avisar_siguiente(db, request, firmante_usuario, paso)
    except Exception:  # la firma ya quedó registrada: el aviso no la revierte
        logger.exception("Tras registrar la firma del paso %s", paso.id)


async def _registrar_firma_tdr(
    db: Session, request: Request, paso: FirmaOrden, firmante_usuario: Usuario,
    firmado: bytes, resultado: dict,
) -> None:
    """Firma del TDR/EETT validado: el PDF firmado pasa a ser el vigente y
    queda en el historial (FIRMADO). Con la última firma (jefe del área) el
    TDR queda CONFORME y termina el proceso."""
    import json

    from app.routes import tdr_firmado as rutas_tdr
    from app.services import firma_digital

    tdr = paso.tdr
    total = len(fo.pasos_tdr(db, tdr.id))
    from app.services import correccion_tdr_expediente
    codigo_publico = correccion_tdr_expediente.codigo_visible(db, tdr)
    version_publica = correccion_tdr_expediente.version_visible(db, tdr)
    ruta, huella, _ = save_pdf_bytes(firmado, tdr.codigo, f"v{tdr.version}_firma{paso.paso}", fecha_tdr=tdr.fecha_creacion)
    nombre = f"{codigo_publico} v{version_publica} (firmado {paso.paso} de {total}).pdf"
    tdr.url_archivo = str(ruta)
    tdr.hash_sha256 = huella
    tdr.tamano_bytes = Path(ruta).stat().st_size
    tdr.nombre_archivo = nombre
    analisis = await run_in_threadpool(firma_digital.validar_pdf, firmado, nombre)
    tdr.firma_estado = analisis["estado"]
    tdr.firma_analisis = json.dumps(analisis, ensure_ascii=False)
    paso.estado = "FIRMADA"
    paso.usuario_id = firmante_usuario.id
    paso.fecha_firma = datetime.now()
    paso.firmante = (resultado.get("firmante") or "")[:300] or None
    paso.token_hash = None
    paso.token_expira = None
    db.flush()
    completo = fo.paso_actual(fo.pasos_tdr(db, tdr.id)) is None
    if completo:
        tdr.estado = "CONFORME"
        from app.services import correccion_tdr_expediente
        correccion_tdr_expediente.aplicar_si_corresponde(db, tdr, firmante_usuario)
        if not tdr.correccion_de_id and not tdr.anexos_confirmados:
            from app.services import documentos_tecnicos as dt
            dt.encolar_aviso(
                db, tdr, "documentos-opcionales-pendientes",
                "TDR/EETT firmado: confirme los documentos opcionales",
                usuario_id=tdr.cargado_por_id,
                cuerpo_html=(
                    "<p>El TDR/EETT ya tiene todas sus firmas.</p>"
                    "<p>Como elaborador, registre los proveedores propuestos o el documento adicional si corresponde. "
                    "Si no presentará documentos, confirme igualmente esta etapa. "
                    "Después se avisará al analista de compras.</p>"
                ),
                url=f"/tdr-eett/{tdr.id}/documentos-posteriores",
            )
    texto = (f"{fo.nombre_documento(paso)} {tdr.codigo} v{tdr.version} firmado digitalmente por "
             f"{firmante_usuario.nombre_completo or firmante_usuario.correo} "
             f"({fo.etiqueta(paso)}, firma {paso.paso} de {total}; certificado: {paso.firmante or 'sin nombre'}).")
    db.add(TdrFirmadoRevision(
        tdr_id=tdr.id, version=tdr.version, accion="FIRMADO",
        comentario=texto + (" Con todas las firmas, el documento quedó CONFORME." if completo else ""),
        nombre_archivo=nombre, url_archivo=str(ruta), hash_sha256=huella, usuario_id=firmante_usuario.id,
    ))
    db.add(Auditoria(
        usuario_id=firmante_usuario.id, usuario_correo=firmante_usuario.correo, expediente_id=tdr.expediente_id,
        evento="TDR_FIRMADO_FIRMA", entidad="TDR_FIRMADO", entidad_id=str(tdr.id),
        detalle=texto, direccion_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"), resultado="EXITOSO",
    ))
    db.commit()
    try:
        await run_in_threadpool(rutas_tdr.avisar_firma_tdr, db, tdr)
    except Exception:  # la firma ya quedó registrada: el aviso no la revierte
        logger.exception("Tras registrar la firma del TDR %s", tdr.id)


async def _avisar_siguiente(db: Session, request: Request, usuario: Usuario, paso: FirmaOrden) -> None:
    """Correo a quien le toca firmar ahora o, con todas las firmas de la
    orden, al analista (la ficha completa la avisa registrar_decision_ficha)."""
    lista = fo.pasos_del_documento(db, paso)
    actual = fo.paso_actual(lista)
    expediente = fo.expediente_de(paso)
    documento = (f"la ficha presupuestal del expediente <b>{expediente.codigo}</b>" if paso.es_ficha
                 else f"la orden N.° <b>{paso.orden.numero_orden}</b> del expediente <b>{expediente.codigo}</b>")
    if actual is None:
        analista = db.get(Usuario, expediente.analista_responsable_id) if expediente.analista_responsable_id else None
        destinatarios = [analista.correo] if analista and analista.correo else []
        titulo, parrafos, boton, url = (
            "La orden de servicio ya tiene todas sus firmas",
            [f"{documento[0].upper()}{documento[1:]} ya fue firmada por el analista, el Jefe del Departamento de Administración y Logística y el Gerente de Administración y Finanzas.",
             "Ya puede notificar al proveedor y cerrar el expediente."],
            "Ver expediente", f"{settings.app_base_url}/expedientes/{expediente.id}#seccion-cierre",
        )
    else:
        personas = db.scalars(
            select(Usuario).join(UsuarioRol, UsuarioRol.usuario_id == Usuario.id)
            .where(UsuarioRol.rol == actual.rol, Usuario.activo == True)  # noqa: E712
        ).unique().all()
        # Quien ya firmó otro paso del documento no puede firmar este.
        ya_firmaron = {f.usuario_id for f in fo.pasos_del_documento(db, actual) if f.estado == "FIRMADA"}
        destinatarios = [p.correo for p in personas if p.correo and p.id not in ya_firmaron]
        presupuesto = paso.es_ficha and actual.rol == permissions.PRESUPUESTO
        titulo, parrafos, boton, url = (
            "Tiene una ficha presupuestal por firmar y aprobar" if presupuesto
            else f"Tiene una {fo.nombre_documento(paso)} por firmar",
            [f"{documento[0].upper()}{documento[1:]} espera su firma digital como {fo.etiqueta(actual)}."]
            + (["Al firmarla, la ficha queda aprobada y el analista puede registrar la orden."] if presupuesto else []),
            "Ir a Fichas presupuestales" if presupuesto else "Ir a Por firmar",
            f"{settings.app_base_url}/{'presupuesto' if presupuesto else 'firmas'}",
        )
    cuerpo = _correo_aviso_html(titulo, parrafos, boton, url, tipo="info", etiqueta="Firma digital", tipo_correo="orden_firmada" if actual is None else ("ficha_firma" if paso.es_ficha else "orden_firma"))
    await _enviar_aviso_registrado(
        db, request, usuario, expediente.id, destinatarios,
        f"[Contratos Menores] {titulo} — {expediente.codigo}", cuerpo, "Aviso de firma digital",
    )


# ------------------------------------------------------------------
# Mi firma digital (sello)
# ------------------------------------------------------------------
def _cargo_por_defecto(usuario: Usuario) -> str:
    """Cargo del sello según el rol con el que suele firmar el usuario."""
    roles = permissions.get_role_codes(usuario)
    if permissions.GERENTE in roles:
        return fo.ROL_SELLO[3]
    if permissions.JEFE_LOGISTICA in roles:
        return fo.ROL_SELLO[2]
    if permissions.PRESUPUESTO in roles and permissions.ANALISTA not in roles:
        return fo.ROL_SELLO_FICHA[3]
    if permissions.ANALISTA in roles:
        return fo.ROL_SELLO[1]
    return "Colaborador"


@router.get("/mi-sello", response_class=HTMLResponse)
def mi_sello(request: Request, db: Session = Depends(get_db)):
    if not isinstance(request.session.get("user"), dict):
        return RedirectResponse(url="/login", status_code=303)
    usuario = permissions.require_login(request, db)
    sello = fo.sello_de(db, usuario.id)
    defecto = _cargo_por_defecto(usuario)
    from app.services import cargos_firma
    cargo_entra = cargos_firma.cargo_de_usuario(usuario) or ""
    nombre_entra = usuario.nombre_completo or ""
    nombre_actual = fo.nombre_sello(db, usuario)
    cargo_actual = fo.cargo_sello(db, usuario.id, 1) or cargo_entra or defecto
    return templates.TemplateResponse(
        "mi_sello.html",
        ctx(request, "mi_sello", sello=sello, usuario_sello=usuario,
            tiene_imagen=bool(sello and sello.imagen_ruta and Path(sello.imagen_ruta).exists()),
            cargo_actual=cargo_actual,
            cargo_defecto=defecto, cargo_entra=cargo_entra,
            vue_state={"hasImage": bool(sello and sello.imagen_ruta and Path(sello.imagen_ruta).exists()),
                       "name": nombre_actual, "role": cargo_actual,
                       "entraName": nombre_entra, "entraRole": cargo_entra or defecto}),
    )


@router.get("/mi-sello/imagen")
def mi_sello_imagen(request: Request, db: Session = Depends(get_db)):
    usuario = permissions.require_login(request, db)
    imagen = fo.imagen_sello(db, usuario.id)
    if not imagen.exists():
        raise HTTPException(status_code=404)
    return FileResponse(str(imagen), media_type="image/png", headers={"Cache-Control": "no-store"})


@router.get("/mi-sello/estampa.png")
def mi_sello_estampa(request: Request, motivo: str = "Soy autor del documento",
                     nombre: str = "", cargo: str = "",
                     db: Session = Depends(get_db)):
    """Vista previa con los datos editados o guardados del sello."""
    from app.services.estampa_firma import generar_estampa

    usuario = permissions.require_login(request, db)
    nombre = " ".join((nombre or fo.nombre_sello(db, usuario)).split())[:150]
    if not nombre:
        raise HTTPException(status_code=422, detail="La cuenta no tiene nombre para la firma.")
    cargo = " ".join((cargo or fo.cargo_sello(db, usuario.id, 1)).split())[:150]
    imagen = fo.imagen_sello(db, usuario.id)
    return Response(generar_estampa(imagen, nombre, cargo, motivo[:100]),
                    media_type="image/png", headers={"Cache-Control": "no-store"})


@router.post("/mi-sello")
async def guardar_mi_sello(
    request: Request, nombre: str = Form(""), cargo: str = Form(""), quitar_imagen: str = Form(""),
    imagen: Optional[UploadFile] = File(None), db: Session = Depends(get_db),
):
    usuario = permissions.require_login(request, db)
    nombre = " ".join(nombre.split())
    cargo = " ".join(cargo.split())
    if not 3 <= len(nombre) <= 150 or len(cargo) > 150:
        flash(request, "Revise el nombre (3 a 150 caracteres) y el cargo (máximo 150).", "error")
        return RedirectResponse("/mi-sello", status_code=303)
    sello = fo.sello_de(db, usuario.id) or SelloFirma(usuario_id=usuario.id)
    anterior = sello.imagen_ruta
    try:
        if imagen is not None and imagen.filename:
            ruta = await run_in_threadpool(fo.guardar_imagen_sello, usuario.id, await imagen.read())
            sello.imagen_ruta = str(ruta)
        elif quitar_imagen:
            sello.imagen_ruta = None
    except fo.FirmaError as error:
        flash(request, f"No se guardó la imagen: {error}", "error")
        return RedirectResponse("/mi-sello", status_code=303)
    from app.services import cargos_firma
    cargo_entra = cargos_firma.cargo_de_usuario(usuario) or ""
    sello.nombre = nombre if nombre != (usuario.nombre_completo or "").strip() else None
    sello.cargo = cargo if cargo and cargo != cargo_entra else None
    sello.fecha_modificacion = datetime.now()
    db.add(sello)
    db.add(Auditoria(
        usuario_id=usuario.id, usuario_correo=usuario.correo, evento="SELLO_FIRMA_ACTUALIZADO",
        entidad="SELLO_FIRMA", entidad_id=str(usuario.id),
        detalle=f"Sello de firma actualizado (nombre: {nombre}; cargo: {cargo or cargo_entra}; "
                f"imagen: {'propia' if sello.imagen_ruta else 'logo de AMSAC'}).",
        direccion_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"), resultado="EXITOSO",
    ))
    db.commit()
    if anterior and anterior != sello.imagen_ruta:
        Path(anterior).unlink(missing_ok=True)
    flash(request, "Sello de firma guardado. Se usará en sus próximas firmas.")
    return RedirectResponse("/mi-sello", status_code=303)

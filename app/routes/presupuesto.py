"""Ficha presupuestal (ficha de autorización - contratación).

Flujo: el analista selecciona al proveedor -> el expediente queda en
PENDIENTE_FICHA_PRESUPUESTAL -> el analista revisa la ficha (fecha, plazo,
calendario de compromisos) y la envía a Presupuesto -> una persona con rol
PRESUPUESTO la aprueba (el expediente pasa a PENDIENTE_ORDEN) u observa (el
analista la corrige y la reenvía).

Rutas del analista: /expedientes/{eid}/ficha (enviar) y .../vista-previa.
Rutas de Presupuesto: /presupuesto (bandeja), /presupuesto/fichas/{id}/pdf,
.../aprobar y .../observar.
"""

from __future__ import annotations

import html
import json
import logging
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import permissions
from app.config import cfg
from app.db import get_db
from app.flash import flash
from app.integrations.erp import get_formato_requerimiento, get_numero_proceso, get_requirement_detail
from app.models import (
    Auditoria, Documento, Expediente, FichaPresupuestal, HistorialEstado,
    ParticipanteExpediente, SeleccionProveedor, Usuario, UsuarioRol,
)
from app.services.ficha_presupuestal import (
    calendario_desde_json, calendario_sugerido, cadena_desde_cotizacion, construir_ficha_pdf, ficha_desde_spring,
    importe_calendario, motivo_ficha_no_respaldada, total_calendario,
)
from app.services import firma_orden as firma_service
from app.services import flujos
from app.services.pdf import save_pdf_bytes
from app.routes.web import (
    _cargar_seleccion, _correo_aviso_html, _enviar_aviso_registrado, _flash_resultado_correo,
    _get_or_create_user, _rechazar_formulario, ctx, templates,
)

router = APIRouter()
logger = logging.getLogger(__name__)
settings = cfg()

ESTADO_FICHA = "PENDIENTE_FICHA_PRESUPUESTAL"


# ------------------------------------------------------------------
# Datos de la ficha
# ------------------------------------------------------------------
async def datos_ficha(
    db: Session,
    expediente: Expediente,
    seleccion: SeleccionProveedor,
    *,
    fecha: date,
    plazo_dias: Optional[int],
    observaciones: Optional[str],
    calendario: dict[str, list[float]],
    elaborado_por: Optional[str],
    aprobacion: Optional[dict[str, Any]] = None,
    borrador: bool = False,
    spring: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Reúne lo que va en la ficha, de Spring/SAFNET como la imprime el ERP:
    descripción, N° de proceso y cadena presupuestal del requerimiento y, si
    Logística ya asignó la cotización en Spring (`spring`, de
    ficha_desde_spring), proveedor, importe, moneda, fecha, periodo,
    observaciones, calendario y elaborado por. Sin cotización en Spring se
    usan la selección del aplicativo y lo que indicó el analista. Si el ERP
    no responde, esos datos quedan en blanco."""
    proveedor = seleccion.participante.proveedor
    monto = float(seleccion.monto_seleccionado or 0)
    razon_social, ruc, moneda = proveedor.razon_social, proveedor.numero_documento, seleccion.moneda or "PEN"
    if spring:
        monto = float(spring["monto"])
        razon_social = spring.get("proveedor_nombre") or razon_social
        ruc = spring.get("proveedor_ruc") or ruc
        moneda = spring.get("moneda") or moneda
        fecha = spring.get("fecha") or fecha
        plazo_dias = spring.get("plazo_dias") or plazo_dias
        observaciones = spring.get("observaciones")
        calendario = spring.get("calendario") or calendario
        elaborado_por = spring.get("elaborado_por") or elaborado_por
    cabecera: dict[str, Any] = {}
    formato: dict[str, Any] = {}
    proceso: Optional[str] = (spring or {}).get("numero_proceso")
    for nombre, funcion in (("cabecera", get_requirement_detail), ("formato", get_formato_requerimiento),
                            ("proceso", get_numero_proceso)):
        if nombre == "proceso" and proceso:
            continue
        try:
            valor = await run_in_threadpool(funcion, expediente.requisicion_numero, expediente.compania_socio)
        except Exception:
            logger.warning("Ficha: sin %s del ERP para %s", nombre, expediente.requisicion_numero, exc_info=True)
            continue
        if nombre == "cabecera":
            cabecera = valor or {}
        elif nombre == "formato":
            formato = valor or {}
        else:
            proceso = valor

    # Cadena presupuestal como la imprime el ERP: una fila por línea del
    # requerimiento (la 1001, continuación de la 1 para el año siguiente, se
    # suma a la 1), con el centro de costo de Spring y el importe ajustado en
    # proporción al monto seleccionado.
    if spring and spring.get("lineas"):
        cadena = cadena_desde_cotizacion(formato.get("items") or [], spring["lineas"])
        if not cadena or abs(sum(fila["importe"] for fila in cadena) - monto) > 0.02:
            raise ValueError("La cadena presupuestal de SPRING no coincide con la cotización asignada.")
    else:
        cadena = []
    lineas: dict[Any, dict[str, Any]] = {}
    for it in (formato.get("items") or []):
        if not it:
            continue
        clave = it.get("secuencia_ref") or it.get("item")
        if clave in lineas:
            lineas[clave]["total"] = float(lineas[clave].get("total") or 0) + float(it.get("total") or 0)
            continue
        lineas[clave] = {
            **it,
            "centro_costo": it.get("centro_costo_erp") or it.get("centro_costo"),
            "centro_costo_nombre": it.get("centro_costo_erp_nombre") or it.get("centro_costo_nombre"),
        }
    items = list(lineas.values())
    total_items = sum(float(it.get("total") or 0) for it in items)
    if not cadena:
        for it in items:
            parte = (float(it.get("total") or 0) / total_items) if total_items else 1 / max(len(items), 1)
            cadena.append({**it, "importe": round(monto * parte, 2)})
        if cadena:
            cadena[-1]["importe"] = round(monto - sum(c["importe"] for c in cadena[:-1]), 2)

    return {
        "es_servicio": (cabecera.get("clasificacion") or "SER") == "SER"
        or (formato.get("tipo") or "").lower().startswith("serv"),
        "fecha": fecha,
        "proveedor": {"razon_social": razon_social, "ruc": ruc},
        "monto": monto,
        "moneda": moneda,
        "descripcion": formato.get("detalle_contratacion") or cabecera.get("objeto"),
        "plazo_dias": plazo_dias,
        "observaciones": observaciones,
        "numero_proceso": proceso,
        "numero_requerimiento": expediente.requisicion_numero,
        "cadena": cadena,
        "calendario": calendario,
        "elaborado_por": elaborado_por,
        "aprobacion": aprobacion,
        "borrador": borrador,
    }


def _ficha(db: Session, eid: int) -> Optional[FichaPresupuestal]:
    return db.scalar(select(FichaPresupuestal).where(FichaPresupuestal.expediente_id == eid))


def _calendario_de_formulario(form: Any) -> dict[str, list[float]]:
    """Campos cal_<año>_<mes 1..12> -> {"año": [12 montos]}."""
    calendario: dict[str, list[float]] = {}
    for clave, valor in form.multi_items():
        if not clave.startswith("cal_"):
            continue
        try:
            _, anio, mes = clave.split("_")
            mes_i = int(mes)
            monto = float(str(valor).replace(",", "").strip() or 0)
        except ValueError:
            raise ValueError("Los montos del calendario deben ser números (ej. 10500.00).")
        if not (1 <= mes_i <= 12) or not anio.isdigit() or monto < 0:
            raise ValueError("Revise el calendario: hay un mes o un monto no válido.")
        calendario.setdefault(anio, [0.0] * 12)[mes_i - 1] = round(monto, 2)
    return dict(sorted((a, f) for a, f in calendario.items() if any(f)))


def _usuarios_presupuesto(db: Session) -> list[Usuario]:
    return db.scalars(
        select(Usuario)
        .join(UsuarioRol, UsuarioRol.usuario_id == Usuario.id)
        .where(UsuarioRol.rol == permissions.PRESUPUESTO, Usuario.activo == True)  # noqa: E712
    ).unique().all()


def _analista_del_expediente(request: Request, db: Session, eid: int) -> tuple[Usuario, Expediente]:
    current_user = permissions.require_roles(request, db, permissions.ANALISTA)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if expediente.analista_responsable_id != current_user.id:
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    return current_user, expediente


# ------------------------------------------------------------------
# Analista: vista previa y envío
# ------------------------------------------------------------------
@router.get("/expedientes/{eid}/ficha/vista-previa")
async def preview_ficha(
    eid: int, request: Request, fecha: str = "", plazo_dias: str = "",
    observaciones: str = "", calendario: str = "", db: Session = Depends(get_db),
):
    current_user = permissions.require_roles(request, db, *permissions.EXPEDIENTE_VIEW_ROLES)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if (permissions.restricted_to_own_expedientes(current_user)
            and expediente.analista_responsable_id != current_user.id):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    seleccion = _cargar_seleccion(db, eid)
    if seleccion is None:
        raise HTTPException(status_code=404, detail="Aún no se seleccionó al proveedor.")
    try:
        fecha_valor = datetime.strptime(fecha.strip(), "%Y-%m-%d").date()
    except ValueError:
        fecha_valor = date.today()
    plazo = int(plazo_dias) if plazo_dias.strip().isdigit() else None
    try:
        spring = await run_in_threadpool(ficha_desde_spring, expediente.requisicion_numero, expediente.compania_socio)
    except Exception:
        logger.warning("Ficha: sin datos de Spring para %s", expediente.requisicion_numero, exc_info=True)
        spring = None
    if not spring:
        raise HTTPException(status_code=409, detail="SPRING aún no tiene una cotización asignada a este requerimiento.")
    cal = spring["calendario"]
    datos = await datos_ficha(
        db, expediente, seleccion, fecha=fecha_valor, plazo_dias=plazo,
        observaciones=observaciones.strip() or None, calendario=cal,
        elaborado_por=current_user.nombre_completo or current_user.correo, borrador=True, spring=spring,
    )
    pdf = await run_in_threadpool(construir_ficha_pdf, datos)
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="ficha-{expediente.codigo}.pdf"'})


def _guardar_pdf_ficha(db: Session, expediente: Expediente, seleccion: SeleccionProveedor,
                       pdf: bytes, usuario: Usuario, sufijo: str = "") -> Documento:
    ruta, huella, _ = save_pdf_bytes(pdf, expediente.codigo, "FICHA_PRESUPUESTAL")
    documento = Documento(
        expediente_id=expediente.id,
        proveedor_id=seleccion.participante.proveedor_id,
        tipo_documento="FICHA_PRESUPUESTAL",
        nombre_archivo=f"Ficha presupuestal {expediente.codigo}{sufijo}.pdf",
        url_archivo=str(ruta),
        hash_sha256=huella,
        mime_type="application/pdf",
        tamano_bytes=Path(ruta).stat().st_size,
        estado_documento="VIGENTE",
        cargado_por_id=usuario.id,
    )
    db.add(documento)
    db.flush()
    return documento


@router.post("/expedientes/{eid}/ficha")
async def send_ficha(eid: int, request: Request, db: Session = Depends(get_db)):
    """El analista envía (o reenvía, si fue observada) la ficha a Presupuesto."""
    current_user, expediente = _analista_del_expediente(request, db, eid)
    form = await request.form()
    valores = {k: str(v) for k, v in form.items()}

    def rechazar(mensaje: str, campo: str) -> RedirectResponse:
        return _rechazar_formulario(request, eid, "seccion-ficha", mensaje, "ficha", valores, campo)

    if expediente.estado != ESTADO_FICHA:
        flash(request, "La ficha presupuestal se envía tras seleccionar al proveedor y antes de la orden.", "warning")
        return RedirectResponse(f"/expedientes/{eid}#seccion-ficha", status_code=303)
    ficha = _ficha(db, eid)
    if ficha is not None and ficha.estado in ("REVISION", "PENDIENTE"):
        pasos = firma_service.pasos_ficha(db, ficha.id)
        if not pasos or any(paso.estado != "PENDIENTE" for paso in pasos):
            flash(request, "Esta ficha ya está en revisión o inició su firma. No se puede reemplazar desde aquí.", "warning")
            return RedirectResponse(f"/expedientes/{eid}#seccion-ficha", status_code=303)
    seleccion = _cargar_seleccion(db, eid)
    if seleccion is None:
        return _rechazar_formulario(request, eid, "seccion-ficha", "No se encontró la selección del proveedor.")

    # Con cotización asignada en Spring, la ficha sale tal cual de Spring
    # (fecha, periodo, observaciones, calendario, importe): lo que venga del
    # formulario no se usa.
    try:
        spring = await run_in_threadpool(ficha_desde_spring, expediente.requisicion_numero, expediente.compania_socio)
    except Exception:
        logger.exception("Ficha: no se pudo consultar Spring para %s", expediente.requisicion_numero)
        return _rechazar_formulario(request, eid, "seccion-ficha",
                                    "No se pudo consultar el ERP Spring para armar la ficha. Vuelva a intentarlo.",
                                    "ficha", valores)
    if spring:
        if ficha is not None and ficha.estado in ("REVISION", "PENDIENTE"):
            motivo = motivo_ficha_no_respaldada(ficha, seleccion, spring)
            if not motivo:
                flash(request, "La ficha vigente ya coincide con SPRING y está en trámite.", "warning")
                return RedirectResponse(f"/expedientes/{eid}#seccion-ficha", status_code=303)
        fecha = spring.get("fecha") or date.today()
        plazo = spring.get("plazo_dias")
        observaciones = spring.get("observaciones")
        calendario = spring["calendario"]
        monto = float(spring["monto"])
    else:
        return rechazar("SPRING aún no tiene una cotización asignada a este requerimiento. Solicite que se asigne allí antes de generar la ficha.", "spring")

    try:
        datos = await datos_ficha(
            db, expediente, seleccion, fecha=fecha, plazo_dias=plazo, observaciones=observaciones,
            calendario=calendario, elaborado_por=current_user.nombre_completo or current_user.correo,
            spring=spring,
        )
        pdf = await run_in_threadpool(construir_ficha_pdf, datos)
    except Exception:
        logger.exception("No se pudo generar la ficha presupuestal de %s", expediente.codigo)
        return _rechazar_formulario(request, eid, "seccion-ficha",
                                    "No se pudo generar la ficha. Vuelva a intentarlo.", "ficha", valores)

    user = _get_or_create_user(db, request)
    reenvio = ficha is not None
    documento = _guardar_pdf_ficha(db, expediente, seleccion, pdf, user)
    if ficha is None:
        ficha = FichaPresupuestal(expediente_id=expediente.id, enviada_por_id=user.id,
                                  fecha=fecha, monto=monto)
        db.add(ficha)
    ficha.fecha = fecha
    ficha.plazo_dias = plazo
    ficha.monto = monto
    ficha.moneda = (spring or {}).get("moneda") or seleccion.moneda
    ficha.observaciones = observaciones
    ficha.calendario_json = json.dumps(calendario)
    ficha.estado = "REVISION"
    ficha.documento_id = documento.id
    ficha.enviada_por_id = user.id
    ficha.fecha_envio = datetime.now()
    ficha.revisada_por_id = None
    ficha.fecha_revision = None
    ficha.observacion_revision = None
    db.flush()
    # La revisión presupuestal precede a cualquier firma.
    for paso in firma_service.pasos_ficha(db, ficha.id):
        db.delete(paso)
    db.add(HistorialEstado(
        expediente_id=expediente.id, estado_anterior=expediente.estado, estado_nuevo=expediente.estado,
        comentario=("Ficha presupuestal corregida y reenviada a revisión de Presupuesto." if reenvio else
                    "Ficha presupuestal enviada a revisión de Presupuesto."),
        usuario_id=user.id,
    ))
    db.add(Auditoria(
        usuario_id=user.id, usuario_correo=user.correo, expediente_id=expediente.id,
        evento="FICHA_PRESUPUESTAL_ENVIADA", entidad="FICHA_PRESUPUESTAL", entidad_id=str(expediente.id),
        detalle=f"Ficha por {monto:,.2f} ({plazo} días) enviada a Presupuesto.",
        direccion_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"), resultado="EXITOSO",
    ))
    db.commit()

    rol_revisor = flujos.rol_revision_ficha(db)
    nombre_revisor = permissions.role_label(rol_revisor)
    destinatarios = db.scalars(select(Usuario).join(UsuarioRol, UsuarioRol.usuario_id == Usuario.id)
        .where(UsuarioRol.rol == rol_revisor, Usuario.activo == True)).unique().all()
    if destinatarios:
        url = f"{settings.app_base_url.rstrip('/')}/presupuesto#ficha-{ficha.id}"
        cuerpo = _correo_aviso_html("Ficha presupuestal por revisar",
            [f"El analista envió la ficha del expediente <b>{html.escape(expediente.codigo)}</b>.",
             "Revise el PDF y registre su conformidad u observación antes de iniciar las firmas."],
            "Revisar ficha", url, tipo="info", etiqueta=nombre_revisor)
        try:
            await _enviar_aviso_registrado(db, request, user, expediente.id,
                [persona.correo for persona in destinatarios if persona.correo],
                f"[Contratos Menores] Ficha por revisar — {expediente.codigo}", cuerpo,
                "Aviso de revisión presupuestal")
        except Exception:
            logger.exception("No se pudo avisar al revisor de la ficha %s", ficha.id)
    flash(request, "Ficha enviada a revisión. La ruta de firmas comenzará cuando el revisor dé su conformidad.")
    return RedirectResponse(f"/expedientes/{eid}#seccion-ficha", status_code=303)


# ------------------------------------------------------------------
# Presupuesto: bandeja, PDF y decisión
# ------------------------------------------------------------------
def _ficha_con_datos(db: Session, fid: int) -> FichaPresupuestal:
    ficha = db.scalar(
        select(FichaPresupuestal)
        .options(selectinload(FichaPresupuestal.expediente), selectinload(FichaPresupuestal.enviada_por),
                 selectinload(FichaPresupuestal.documento))
        .where(FichaPresupuestal.id == fid)
    )
    if ficha is None:
        raise HTTPException(status_code=404, detail="Ficha no encontrada.")
    return ficha


@router.get("/presupuesto", response_class=HTMLResponse)
def bandeja(request: Request, db: Session = Depends(get_db)):
    if not isinstance(request.session.get("user"), dict):
        return RedirectResponse(url="/login", status_code=303)
    permissions.require_roles(request, db, flujos.rol_revision_ficha(db), permissions.ADMIN)
    fichas = db.scalars(
        select(FichaPresupuestal)
        .options(selectinload(FichaPresupuestal.expediente), selectinload(FichaPresupuestal.enviada_por),
                 selectinload(FichaPresupuestal.revisada_por))
        .order_by(FichaPresupuestal.fecha_envio.desc())
    ).all()
    seleccionados: dict[int, str] = {}
    ids = [f.expediente_id for f in fichas]
    if ids:
        for sel in db.scalars(
            select(SeleccionProveedor)
            .options(selectinload(SeleccionProveedor.participante).selectinload(ParticipanteExpediente.proveedor))
            .where(SeleccionProveedor.expediente_id.in_(ids))
        ).all():
            seleccionados[sel.expediente_id] = sel.participante.proveedor.razon_social
    pendientes = [f for f in fichas if f.estado == "REVISION" or
                  (f.estado == "PENDIENTE" and (pasos := firma_service.pasos_ficha(db, f.id))
                   and all(p.estado == "FIRMADA" for p in pasos))]
    revisadas = [f for f in fichas if f.estado in ("APROBADA", "OBSERVADA")
                 and f.fecha_revision is not None][:50]
    # Firma digital: avance de cada ficha y si ya le toca a Presupuesto.
    usuario = permissions.resolve_session_user(request, db)
    firmas: dict[int, dict[str, Any]] = {}
    for f in pendientes:
        pasos = firma_service.pasos_ficha(db, f.id)
        actual = firma_service.paso_actual(pasos)
        firmas[f.id] = {"pasos": pasos, "actual": actual,
                        "listo_para_presupuesto": bool(pasos and all(p.estado == "FIRMADA" for p in pasos)
                                                       and pasos[-1].rol != permissions.PRESUPUESTO),
                        "puede_firmar": firma_service.puede_firmar(usuario, f.expediente, actual)}
    return templates.TemplateResponse(
        "presupuesto.html",
        ctx(request, "presupuesto", pendientes=pendientes, revisadas=revisadas,
            proveedores=seleccionados, calendario_desde_json=calendario_desde_json,
            firmas=firmas, etiquetas_ficha=firma_service.ETIQUETA_PASO_FICHA,
            etiqueta_firma=firma_service.etiqueta,
            firma_metodos=firma_service.metodos_disponibles(), refirma_script=settings.refirma_script_url),
    )


@router.get("/presupuesto/fichas/{fid}/pdf")
def ficha_pdf(fid: int, request: Request, descargar: int = 0, db: Session = Depends(get_db)):
    current_user = permissions.require_roles(
        request, db, flujos.rol_revision_ficha(db), permissions.ADMIN, permissions.ANALISTA,
        permissions.GERENTE_GENERAL,
    )
    ficha = _ficha_con_datos(db, fid)
    if (permissions.restricted_to_own_expedientes(current_user)
            and flujos.rol_revision_ficha(db) not in permissions.get_role_codes(current_user)
            and ficha.expediente.analista_responsable_id != current_user.id):
        raise HTTPException(status_code=403, detail="No tiene acceso a esta ficha.")
    if ficha.documento is None or not Path(ficha.documento.url_archivo).exists():
        raise HTTPException(status_code=404, detail="No se encontró el PDF de la ficha.")
    nombre = ficha.documento.nombre_archivo
    disposicion = "attachment" if descargar else "inline"
    return FileResponse(
        ficha.documento.url_archivo, media_type="application/pdf",
        headers={"Content-Disposition": f"{disposicion}; filename=\"ficha.pdf\"; filename*=UTF-8''{quote(nombre)}"},
    )


async def _decidir(fid: int, request: Request, db: Session, aprobar: bool) -> RedirectResponse:
    current_user = permissions.require_roles(request, db, flujos.rol_revision_ficha(db))
    form = await request.form()
    motivo = str(form.get("observacion") or "").strip()
    ficha = _ficha_con_datos(db, fid)
    expediente = ficha.expediente
    if ficha.estado not in ("REVISION", "PENDIENTE") or expediente.estado != ESTADO_FICHA:
        flash(request, "Esta ficha ya fue revisada o el expediente cambió de etapa.", "warning")
        return RedirectResponse("/presupuesto", status_code=303)
    if aprobar:
        try:
            spring_actual = await run_in_threadpool(
                ficha_desde_spring, expediente.requisicion_numero, expediente.compania_socio,
            )
            seleccion_actual = _cargar_seleccion(db, expediente.id)
            motivo_spring = motivo_ficha_no_respaldada(ficha, seleccion_actual, spring_actual)
        except Exception:
            logger.exception("No se pudo validar en SPRING la ficha %s", fid)
            motivo_spring = "No se pudo verificar la ficha en SPRING. Intente más tarde."
        if motivo_spring:
            flash(request, motivo_spring, "warning")
            return RedirectResponse(f"/presupuesto#ficha-{fid}", status_code=303)
    if not aprobar and not motivo:
        flash(request, "Escriba la observación para el analista (qué debe corregir).", "error")
        return RedirectResponse(f"/presupuesto#ficha-{fid}", status_code=303)
    if len(motivo) > 1000:
        flash(request, "La observación admite hasta 1000 caracteres.", "error")
        return RedirectResponse(f"/presupuesto#ficha-{fid}", status_code=303)

    pasos_firma = firma_service.pasos_ficha(db, ficha.id)
    if ficha.estado == "PENDIENTE" and (not pasos_firma or any(p.estado != "FIRMADA" for p in pasos_firma)):
        flash(request, "Esta ficha todavía está en firma.", "warning")
        return RedirectResponse(f"/presupuesto#ficha-{fid}", status_code=303)

    user = _get_or_create_user(db, request)
    ahora = datetime.now()
    seleccion = _cargar_seleccion(db, expediente.id)
    if aprobar and ficha.estado == "REVISION" and seleccion is None:
        flash(request, "No se encontró al proveedor seleccionado para preparar la ficha.", "error")
        return RedirectResponse(f"/presupuesto#ficha-{fid}", status_code=303)
    if aprobar and seleccion is not None and ficha.estado == "REVISION":
        # La ficha aprobada lleva marcada la confirmación de disponibilidad.
        try:
            try:
                spring = await run_in_threadpool(
                    ficha_desde_spring, expediente.requisicion_numero, expediente.compania_socio,
                )
            except Exception:
                logger.warning("Ficha: sin datos de Spring para %s", expediente.requisicion_numero, exc_info=True)
                spring = None
            datos = await datos_ficha(
                db, expediente, seleccion, spring=spring, fecha=ficha.fecha, plazo_dias=ficha.plazo_dias,
                observaciones=ficha.observaciones, calendario=calendario_desde_json(ficha.calendario_json),
                elaborado_por=(ficha.enviada_por.nombre_completo or ficha.enviada_por.correo),
                aprobacion={"aprobado": True, "fecha": ahora.date(), "ejercicio": ahora.year},
            )
            pdf = await run_in_threadpool(construir_ficha_pdf, datos)
            ficha.documento_id = _guardar_pdf_ficha(db, expediente, seleccion, pdf, user, " (aprobada)").id
        except Exception:
            logger.exception("No se pudo regenerar la ficha aprobada de %s", expediente.codigo)
            flash(request, "No se pudo preparar la ficha para firma. Intente nuevamente.", "error")
            return RedirectResponse(f"/presupuesto#ficha-{fid}", status_code=303)

    if aprobar and ficha.estado == "REVISION":
        ficha.estado = "PENDIENTE"
        ficha.revisada_por_id = user.id
        ficha.fecha_revision = ahora
        firma_service.crear_pasos_ficha(db, ficha)
        db.add(HistorialEstado(expediente_id=expediente.id,
            estado_anterior=expediente.estado, estado_nuevo=expediente.estado,
            comentario=f"{permissions.role_label(flujos.rol_revision_ficha(db))} dio conformidad a la ficha; comienza la ruta de firmas configurada.",
            usuario_id=user.id))
        db.add(Auditoria(usuario_id=user.id, usuario_correo=user.correo, expediente_id=expediente.id,
            evento="FICHA_PRESUPUESTAL_CONFORME", entidad="FICHA_PRESUPUESTAL", entidad_id=str(ficha.id),
            detalle="Conformidad presupuestal previa a firma.",
            direccion_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"), resultado="EXITOSO"))
        db.commit()
        analista = expediente.analista_responsable
        if analista and analista.correo:
            url = f"{settings.app_base_url.rstrip('/')}/expedientes/{expediente.id}#tab-ficha"
            cuerpo = _correo_aviso_html("Ficha conforme: lista para firmar",
                [f"{html.escape(permissions.role_label(flujos.rol_revision_ficha(db)))} dio conformidad a la ficha del expediente <b>{html.escape(expediente.codigo)}</b>.",
                 "La ruta de firmas configurada ya comenzó."],
                "Ver ficha", url, tipo="success", etiqueta=permissions.role_label(flujos.rol_revision_ficha(db)), contacto=user)
            try:
                await _enviar_aviso_registrado(db, request, user, expediente.id, [analista.correo],
                    f"[Contratos Menores] Ficha lista para firmar — {expediente.codigo}", cuerpo,
                    "Aviso de conformidad presupuestal")
            except Exception:
                logger.exception("No se pudo avisar al analista sobre la ficha %s", ficha.id)
        flash(request, "Conformidad registrada. La ficha pasó a la ruta de firmas.")
        return RedirectResponse(f"/expedientes/{expediente.id}#tab-ficha", status_code=303)

    enviado = await registrar_decision_ficha(db, request, ficha, user, aprobar, motivo)
    flash(request, f"Ficha de {expediente.codigo} {'aprobada' if aprobar else 'observada'}.")
    analista = expediente.analista_responsable
    if enviado is not None and analista is not None:
        _flash_resultado_correo(request, (enviado, analista.nombre_completo or analista.correo), "el analista")
    return RedirectResponse("/presupuesto", status_code=303)


async def registrar_decision_ficha(
    db: Session, request: Request, ficha: FichaPresupuestal, user: Usuario, aprobar: bool,
    motivo: str = "", por_firma: bool = False,
) -> Optional[bool]:
    """Aprueba u observa la ficha: estado de la ficha y del expediente,
    historial, auditoría y correo al analista. La usan los botones de
    Presupuesto y la firma digital de Presupuesto (`por_firma`), que es su
    aprobación. Devuelve el resultado del correo (None si no había a quién)."""
    expediente = ficha.expediente
    ahora = datetime.now()
    ficha.estado = "APROBADA" if aprobar else "OBSERVADA"
    ficha.revisada_por_id = user.id
    ficha.fecha_revision = ahora
    ficha.observacion_revision = motivo or None
    estado_anterior = expediente.estado
    if aprobar:
        expediente.estado = "PENDIENTE_ORDEN"
        expediente.modificado_por_id = user.id
        expediente.fecha_modificacion = ahora
    comentario = (
        ("Presupuesto aprobó la ficha presupuestal firmándola digitalmente: queda pendiente registrar la orden."
         if por_firma else "Presupuesto aprobó la ficha presupuestal: queda pendiente registrar la orden.")
        if aprobar else f"Presupuesto observó la ficha presupuestal: {motivo}"
    )
    db.add(HistorialEstado(
        expediente_id=expediente.id, estado_anterior=estado_anterior, estado_nuevo=expediente.estado,
        comentario=comentario, usuario_id=user.id,
    ))
    db.add(Auditoria(
        usuario_id=user.id, usuario_correo=user.correo, expediente_id=expediente.id,
        evento="FICHA_PRESUPUESTAL_APROBADA" if aprobar else "FICHA_PRESUPUESTAL_OBSERVADA",
        entidad="FICHA_PRESUPUESTAL", entidad_id=str(ficha.id),
        detalle=motivo or ("Aprobada con firma digital." if por_firma else "Aprobada."),
        direccion_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"), resultado="EXITOSO",
    ))
    db.commit()

    try:
        analista = expediente.analista_responsable
        if analista is None or not analista.correo:
            return None
        url = f"{settings.app_base_url.rstrip('/')}/expedientes/{expediente.id}#seccion-ficha"
        parrafos = (
            [f"Presupuesto aprobó la ficha presupuestal del expediente <b>{html.escape(expediente.codigo)}</b>"
             + (" con su firma digital." if por_firma else "."), "Ya puede registrar la orden."]
            if aprobar else
            [f"Presupuesto observó la ficha presupuestal del expediente <b>{html.escape(expediente.codigo)}</b>:",
             f"<i>{html.escape(motivo)}</i>", "Corríjala y vuelva a enviarla."]
        )
        cuerpo = _correo_aviso_html(
            "Ficha presupuestal aprobada" if aprobar else "Ficha presupuestal observada", parrafos,
            "Ver expediente", url, tipo="success" if aprobar else "warning", etiqueta="Presupuesto",
            contacto=user,
        )
        return await _enviar_aviso_registrado(
            db, request, user, expediente.id, [analista.correo],
            f"Ficha presupuestal {'aprobada' if aprobar else 'observada'} · {expediente.codigo} · AMSAC",
            cuerpo, "Aviso de revisión de ficha presupuestal al analista",
        )
    except Exception:
        logger.exception("La ficha %s quedó decidida, pero falló el aviso", ficha.id)
        return False


async def finalizar_firmas_ficha(db: Session, request: Request, ficha: FichaPresupuestal,
                                 firmante: Usuario) -> None:
    """Cierra la ficha cuando todos firmaron después de la conformidad presupuestal."""
    expediente = ficha.expediente
    anterior = expediente.estado
    ficha.estado = "APROBADA"
    expediente.estado = "PENDIENTE_ORDEN"
    expediente.modificado_por_id = firmante.id
    expediente.fecha_modificacion = datetime.now()
    db.add(HistorialEstado(expediente_id=expediente.id, estado_anterior=anterior,
        estado_nuevo=expediente.estado,
        comentario="Ficha presupuestal conforme por Presupuesto y con todas sus firmas; puede registrarse la orden.",
        usuario_id=firmante.id))
    db.add(Auditoria(usuario_id=firmante.id, usuario_correo=firmante.correo,
        expediente_id=expediente.id, evento="FICHA_PRESUPUESTAL_FIRMAS_COMPLETAS",
        entidad="FICHA_PRESUPUESTAL", entidad_id=str(ficha.id),
        detalle="Ruta de firmas completa tras conformidad presupuestal.",
        direccion_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"), resultado="EXITOSO"))
    db.commit()
    analista = expediente.analista_responsable
    if analista and analista.correo:
        url = f"{settings.app_base_url.rstrip('/')}/expedientes/{expediente.id}#tab-orden"
        cuerpo = _correo_aviso_html("Ficha lista para la orden",
            [f"La ficha del expediente <b>{html.escape(expediente.codigo)}</b> recibió conformidad de Presupuesto y completó todas sus firmas.",
             "Ya puede registrar la orden."], "Ver expediente", url, tipo="success", etiqueta="Ficha presupuestal")
        try:
            await _enviar_aviso_registrado(db, request, firmante, expediente.id,
                [analista.correo], f"[Contratos Menores] Ficha lista — {expediente.codigo}",
                cuerpo, "Aviso de ficha lista para orden")
        except Exception:
            logger.exception("No se pudo avisar sobre las firmas completas de la ficha %s", ficha.id)



@router.post("/presupuesto/fichas/{fid}/aprobar")
async def approve_ficha(fid: int, request: Request, db: Session = Depends(get_db)):
    return await _decidir(fid, request, db, aprobar=True)


@router.post("/presupuesto/fichas/{fid}/observar")
async def observe_ficha(fid: int, request: Request, db: Session = Depends(get_db)):
    return await _decidir(fid, request, db, aprobar=False)

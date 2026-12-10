"""Orden de compra/servicio y cierre del expediente."""

import asyncio
import html
import secrets
from email.utils import parseaddr
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional

from fastapi import Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import select, or_
from sqlalchemy.orm import Session, selectinload

from app import permissions
from app.db import get_db
from app.flash import flash
from app.integrations.erp import (
    clean_text,
    map_currency,
    get_detalle_orden_servicio,
    get_formato_requerimiento,
    get_ordenes_de_requisicion,
    get_requirement_detail,
    get_requirement_header,
)
from app.integrations.json_pe import get_ruc_data
from app.integrations import graph_mail
from app.models import (
    Auditoria,
    Documento,
    Expediente,
    HistorialEstado,
    OrdenExpediente,
    ParticipanteExpediente,
    SeleccionProveedor,
    Usuario,
    UsuarioRol,
)
from app.services import save_pdf
from app.services import firma_orden as firma_orden_service
from app.services.orden_pdf import TITULOS as TITULOS_ORDEN_PDF, construir_orden_pdf
from app.services.pdf import save_pdf_bytes
from app.routes.web.comun import (
    _etiqueta_documento,
    _get_or_create_user,
    logger,
    _mensaje_error_tecnico,
    router,
    settings,
    _TIPOS_DOC_FEMENINO,
)
from app.routes.web.expediente import (
    _siguiente_numero_orden,
)
from app.routes.web.postulantes import (
    _mensaje_pdf_rechazado,
    _monto_valido,
    _rechazar_formulario,
    _TIPOS_ORDEN,
)
from app.routes.web.evaluacion import (
    _correo_aviso_html,
)
from app.routes.web.cotizaciones import (
    _enviar_aviso_registrado,
)
from app.routes.web.revision import (
    _flash_resultado_correo,
)


async def _datos_orden_pdf(
    db: Session,
    expediente: Expediente,
    seleccion: SeleccionProveedor,
    *,
    tipo_orden: str,
    numero: str,
    fecha: Optional[date],
    monto: float,
    moneda: Optional[str],
    plazo: Optional[str],
    elaborado_por: Optional[str],
    borrador: bool,
    spring_order: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Reúne lo que va en el PDF de la orden: datos del proveedor (dirección
    por su RUC), del requerimiento en el ERP (concepto, solicitante,
    finalidad, líneas y afectación presupuestal) y los de la orden. Si el
    ERP o la consulta de RUC no responden, esos datos quedan en blanco."""
    proveedor = seleccion.participante.proveedor

    if spring_order:
        cab = spring_order["cabecera"]
        lineas_spring = spring_order["lineas"]
        try:
            requerimiento = await run_in_threadpool(
                get_requirement_detail, expediente.requisicion_numero, expediente.compania_socio,
            ) or {}
            formato_requerimiento = await run_in_threadpool(
                get_formato_requerimiento, expediente.requisicion_numero, expediente.compania_socio,
            ) or {}
        except Exception:
            logger.warning("Sin datos complementarios del requerimiento para %s", expediente.codigo, exc_info=True)
            requerimiento, formato_requerimiento = {}, {}
        subtotal_spring = sum(float(ln.get("MontoTotal") or 0) for ln in lineas_spring)
        monto_spring = float(cab.get("Monto") or 0)
        items = [{
            "codigo": ln.get("Commodity"), "cantidad": float(ln.get("Cantidad") or 0),
            "unidad": "SER", "descripcion": clean_text(ln.get("Descripcion")),
            "precio_unitario": 0,
            "total": round(float(ln.get("MontoTotal") or 0) * monto_spring / subtotal_spring, 2)
            if subtotal_spring else 0,
        } for ln in lineas_spring]
        if items:
            items[-1]["total"] = round(monto_spring - sum(item["total"] for item in items[:-1]), 2)
            for item in items:
                item["precio_unitario"] = item["total"] / (item["cantidad"] or 1)
        primero = lineas_spring[0] if lineas_spring else {}
        return {
            "tipo_orden": "ORDEN_DE_SERVICIO", "numero": clean_text(cab.get("Numero")),
            "fecha": cab.get("Fecha"), "numero_solicitud": expediente.requisicion_numero,
            "proveedor": {
                "razon_social": clean_text(cab.get("ProveedorNombre")) or proveedor.razon_social,
                "ruc": clean_text(cab.get("ProveedorRuc")),
                "direccion": " - ".join(filter(None, [
                    clean_text(cab.get("ProveedorDireccion")),
                    clean_text(cab.get("ProveedorDistrito")),
                    clean_text(cab.get("ProveedorProvincia")),
                    clean_text(cab.get("ProveedorDepartamento")),
                ])),
                "telefono": clean_text(cab.get("ProveedorTelefono")),
                "correo": clean_text(cab.get("ProveedorCorreo")),
            },
            "concepto": clean_text(cab.get("Descripcion")),
            "solicitado_por": requerimiento.get("preparada_por_nombre"),
            "finalidad": formato_requerimiento.get("finalidad_publica") or clean_text(cab.get("Justificacion")),
            "items": items, "monto": monto_spring,
            "moneda": map_currency(cab.get("Moneda"))["code"],
            "plazo": f'{cab.get("Plazo")} días calendario' if cab.get("Plazo") else None,
            "forma_pago": "ABONO EN CUENTA - CCI" if clean_text(cab.get("FormaPago")) == "AB" else clean_text(cab.get("FormaPago")),
            "proceso_ref": clean_text(cab.get("NumeroProceso")),
            "notas": clean_text(cab.get("Notas")),
            "spring_source": True,
            "afectacion": {
                "cuenta": clean_text(primero.get("CuentaContable")),
                "centro_costo": clean_text(primero.get("CentroCosto")),
                "proyecto": clean_text(primero.get("Proyecto")),
                "total": float(cab.get("Monto") or 0),
            },
            "afectaciones": [{
                "fuente": clean_text(ln.get("ReferenciaFiscal03")),
                "cuenta": clean_text(ln.get("CuentaContable")),
                "centro_costo": clean_text(ln.get("CentroCosto")),
                "proyecto": clean_text(ln.get("Proyecto")),
                "clasificador": clean_text(ln.get("ReferenciaFiscal02")),
                "monto": float(ln.get("MontoTotal") or 0),
            } for ln in lineas_spring],
            "elaborado_por": clean_text(cab.get("PreparadaPorNombre")), "borrador": borrador,
        }

    datos_proveedor = {
        "razon_social": proveedor.razon_social,
        "ruc": proveedor.numero_documento,
        "direccion": None,
        "telefono": proveedor.telefono,
        "correo": proveedor.correo,
    }
    try:
        ruc = await asyncio.wait_for(get_ruc_data(proveedor.numero_documento), timeout=8)
        if ruc:
            datos_proveedor["direccion"] = ruc.get("direccion")
    except Exception:
        logger.info("Sin dirección del RUC %s para la orden", proveedor.numero_documento)

    cabecera: dict[str, Any] = {}
    formato: dict[str, Any] = {}
    try:
        cabecera = await run_in_threadpool(
            get_requirement_detail, expediente.requisicion_numero, expediente.compania_socio
        ) or {}
    except Exception:
        logger.warning("Orden PDF: sin cabecera del ERP para %s", expediente.requisicion_numero, exc_info=True)
    try:
        formato = await run_in_threadpool(
            get_formato_requerimiento, expediente.requisicion_numero, expediente.compania_socio
        ) or {}
    except Exception:
        logger.warning("Orden PDF: sin formato de requerimiento para %s", expediente.requisicion_numero, exc_info=True)

    # Líneas de la requisición; sus precios (estimados) se ajustan en
    # proporción para que sumen el monto de la orden.
    lineas = [ln for ln in (cabecera.get("detalles") or []) if ln]
    total_estimado = sum(float(ln.get("precio_total") or 0) for ln in lineas)
    items: list[dict[str, Any]] = []
    for i, ln in enumerate(lineas):
        cantidad = float(ln.get("cantidad") or 1) or 1
        if len(lineas) == 1 or not total_estimado:
            total = monto if len(lineas) == 1 else None
        else:
            total = round(monto * float(ln.get("precio_total") or 0) / total_estimado, 2)
        items.append({
            "codigo": ln.get("commodity"),
            "cantidad": cantidad,
            "unidad": ln.get("unidad"),
            "descripcion": ln.get("descripcion"),
            "total": total,
            "precio_unitario": (total / cantidad) if total is not None else None,
        })
    if len(items) > 1 and total_estimado:
        # El redondeo se ajusta en la última línea.
        ultimo = items[-1]
        ultimo["total"] = round(monto - sum(it["total"] for it in items[:-1]), 2)
        ultimo["precio_unitario"] = ultimo["total"] / (ultimo["cantidad"] or 1)
    if not items:
        concepto = formato.get("detalle_contratacion") or cabecera.get("objeto") or ""
        items = [{"codigo": "", "cantidad": 1, "unidad": "SER" if tipo_orden == "ORDEN_DE_SERVICIO" else "UND",
                  "descripcion": concepto, "precio_unitario": monto, "total": monto}]

    item_formato = (formato.get("items") or [{}])[0]
    afectacion = {
        "fuente": item_formato.get("fuente"),
        "cuenta": item_formato.get("cuenta"),
        "centro_costo": (lineas[0].get("centro_costo") if lineas else None) or item_formato.get("centro_costo"),
        "proyecto": item_formato.get("proyecto"),
        "clasificador": item_formato.get("clasificador"),
        "total": monto,
    }

    return {
        "tipo_orden": tipo_orden,
        "numero": numero,
        "fecha": fecha,
        "numero_solicitud": expediente.requisicion_numero,
        "proveedor": datos_proveedor,
        "concepto": formato.get("detalle_contratacion") or cabecera.get("objeto"),
        "solicitado_por": cabecera.get("preparada_por_nombre"),
        "finalidad": formato.get("finalidad_publica") or cabecera.get("justificacion"),
        "items": items,
        "monto": monto,
        "moneda": moneda or "PEN",
        "plazo": plazo,
        "proceso_ref": expediente.codigo,
        "documento_tecnico": cabecera.get("tipo_documento_tecnico"),
        "afectacion": afectacion,
        "elaborado_por": elaborado_por,
        "borrador": borrador,
    }


def _cargar_seleccion(db: Session, eid: int) -> Optional[SeleccionProveedor]:
    return db.scalar(
        select(SeleccionProveedor)
        .options(
            selectinload(SeleccionProveedor.participante).selectinload(
                ParticipanteExpediente.proveedor
            )
        )
        .where(SeleccionProveedor.expediente_id == eid)
    )


@router.get("/expedientes/{eid}/orden/vista-previa")
async def preview_order_pdf(
    eid: int,
    request: Request,
    tipo_orden: str = "ORDEN_DE_SERVICIO",
    numero_orden: str = "",
    fecha_emision: str = "",
    monto: str = "",
    moneda: str = "PEN",
    plazo: str = "",
    db: Session = Depends(get_db),
):
    """PDF de la orden con los datos que el analista tiene en el formulario,
    antes de registrarla (marcado como vista previa)."""
    current_user = permissions.require_roles(request, db, permissions.ANALISTA)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if expediente.analista_responsable_id != current_user.id:
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    seleccion = _cargar_seleccion(db, eid)
    if seleccion is None:
        raise HTTPException(status_code=404, detail="Aún no se seleccionó al proveedor.")
    tipo = tipo_orden.strip().upper()
    if tipo not in TITULOS_ORDEN_PDF:
        raise HTTPException(status_code=400, detail="La vista previa solo está disponible para órdenes de servicio o de compra.")
    try:
        fecha = datetime.strptime(fecha_emision.strip(), "%Y-%m-%d").date()
    except ValueError:
        fecha = date.today()
    monto_valor = _monto_valido(monto) or float(seleccion.monto_seleccionado or 0)
    spring_order = None
    if tipo == "ORDEN_DE_SERVICIO":
        ordenes = await run_in_threadpool(get_ordenes_de_requisicion, expediente.requisicion_numero, expediente.compania_socio)
        aprobada = next((o for o in ordenes if o["tipo"] == "ORDEN_DE_SERVICIO" and o["estado"] == "AP"
                         and o["proveedor_ruc"] == (seleccion.participante.proveedor.numero_documento or "").strip()), None)
        if not aprobada:
            raise HTTPException(status_code=409, detail="La orden de servicio aún no está aprobada en SPRING.")
        spring_order = await run_in_threadpool(get_detalle_orden_servicio, aprobada["numero"], expediente.compania_socio[:6])
        if not spring_order or not spring_order["lineas"]:
            raise HTTPException(status_code=409, detail="SPRING no devolvió las líneas de la orden de servicio.")
    datos = await _datos_orden_pdf(
        db, expediente, seleccion,
        tipo_orden=tipo,
        numero=numero_orden.strip() or _siguiente_numero_orden(db, tipo, fecha.year),
        fecha=fecha, monto=monto_valor, moneda=(moneda or "PEN").strip().upper(),
        plazo=plazo.strip() or None,
        elaborado_por=current_user.nombre_completo or current_user.correo,
        borrador=True,
        spring_order=spring_order,
    )
    pdf = await run_in_threadpool(construir_orden_pdf, datos)
    return Response(
        pdf, media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="vista-previa-{expediente.codigo}.pdf"'},
    )


@router.post("/expedientes/{eid}/orden")
async def register_order(
    eid: int,
    request: Request,
    tipo_orden: str = Form(...),
    numero_orden: str = Form(""),
    fecha_emision: str = Form(""),
    monto: str = Form(""),
    moneda: str = Form(""),
    plazo: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
):
    """El analista registra la Orden de Compra, Orden de Servicio o Contrato
    que formaliza la adjudicación, una vez seleccionado el proveedor.

    En las órdenes de servicio y de compra, si no se adjunta un PDF el
    sistema lo genera con el formato de AMSAC (orden_pdf), y si no se indica
    el número se asigna el correlativo AAAA-NNNN. El contrato sí requiere
    adjuntar su PDF."""
    current_user = permissions.require_roles(request, db, permissions.ANALISTA)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if expediente.analista_responsable_id != current_user.id:
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    if expediente.estado == "PENDIENTE_FICHA_PRESUPUESTAL":
        flash(
            request,
            "La orden se registra cuando Presupuesto aprueba la ficha presupuestal: "
            "el expediente no está pendiente de orden todavía.",
            "warning",
        )
        return RedirectResponse(f"/expedientes/{eid}#seccion-ficha", status_code=303)
    if expediente.estado != "PENDIENTE_ORDEN":
        flash(
            request,
            "La orden se registra con el proveedor ya seleccionado y una sola vez: "
            "el expediente no está pendiente de orden.",
            "warning",
        )
        return RedirectResponse(f"/expedientes/{eid}#seccion-orden", status_code=303)

    # Ante un dato inválido se vuelve al formulario con lo escrito; el PDF
    # no se puede conservar y se pide adjuntarlo de nuevo.
    valores_previos = {
        "tipo_orden": tipo_orden, "numero_orden": numero_orden,
        "fecha_emision": fecha_emision, "moneda": moneda, "monto": monto,
        "plazo": plazo,
    }
    hay_archivo = file is not None and bool(file.filename)
    aviso_pdf = " Vuelva a adjuntar el PDF de la orden." if hay_archivo else ""

    def rechazar(mensaje: str, campo: str) -> RedirectResponse:
        return _rechazar_formulario(
            request, eid, "seccion-orden", mensaje + aviso_pdf,
            "orden", valores_previos, campo,
        )

    tipo_orden = tipo_orden.strip().upper()
    if tipo_orden not in _TIPOS_ORDEN:
        return rechazar("Seleccione el tipo: orden de compra, orden de servicio o contrato.", "tipo_orden")

    genera_pdf = tipo_orden in TITULOS_ORDEN_PDF
    numero_orden = numero_orden.strip()
    if not numero_orden and not genera_pdf:
        return rechazar("Indique el número del contrato.", "numero_orden")
    if len(numero_orden) > 50:
        return rechazar("El número de la orden admite hasta 50 caracteres.", "numero_orden")

    try:
        fecha_emision_valor = datetime.strptime(fecha_emision.strip(), "%Y-%m-%d").date()
    except ValueError:
        return rechazar("Indique la fecha de emisión de la orden.", "fecha_emision")
    if fecha_emision_valor > date.today():
        return rechazar("La fecha de emisión no puede ser posterior a hoy.", "fecha_emision")

    monto_valor = _monto_valido(monto)
    if monto_valor is None:
        return rechazar(
            "El monto debe ser un número mayor a cero, sin separador de miles y "
            "con hasta 2 decimales (ej. 1500.50).",
            "monto",
        )

    plazo = (plazo or "").strip() or None
    if plazo and len(plazo) > 150:
        return rechazar("El plazo admite hasta 150 caracteres.", "plazo")

    if not hay_archivo and not genera_pdf:
        return _rechazar_formulario(
            request, eid, "seccion-orden", "Adjunte el PDF del contrato.",
            "orden", valores_previos, "archivo",
        )
    if hay_archivo and not file.filename.lower().endswith(".pdf"):
        return _rechazar_formulario(
            request, eid, "seccion-orden",
            "Solo se permiten archivos PDF. Vuelva a adjuntar la orden en formato PDF.",
            "orden", valores_previos, "archivo",
        )

    seleccion = db.scalar(
        select(SeleccionProveedor)
        .options(
            selectinload(SeleccionProveedor.participante).selectinload(
                ParticipanteExpediente.proveedor
            )
        )
        .where(SeleccionProveedor.expediente_id == eid)
    )
    if seleccion is None:
        return _rechazar_formulario(
            request, eid, "seccion-orden",
            "No se encontró la selección del proveedor para este expediente; "
            "comuníquese con el administrador.",
        )
    proveedor = seleccion.participante.proveedor

    spring_order = None
    if tipo_orden == "ORDEN_DE_SERVICIO":
        try:
            ordenes_spring = await run_in_threadpool(
                get_ordenes_de_requisicion, expediente.requisicion_numero, expediente.compania_socio,
            )
        except Exception:
            logger.exception("No se pudo verificar en SPRING la orden de %s", expediente.codigo)
            return rechazar("No se pudo verificar la orden de servicio en SPRING. Intente nuevamente.", "spring")
        os_spring = next((item for item in ordenes_spring
            if item.get("tipo") == "ORDEN_DE_SERVICIO"
            and item.get("proveedor_ruc") == (proveedor.numero_documento or "").strip()), None)
        if os_spring is None or os_spring.get("estado") != "AP":
            return rechazar("Elabore y apruebe la orden de servicio del proveedor seleccionado en SPRING antes de continuar.", "spring")
        try:
            spring_order = await run_in_threadpool(get_detalle_orden_servicio, os_spring["numero"], expediente.compania_socio[:6])
        except Exception:
            logger.exception("No se pudo leer el detalle de la orden %s", os_spring["numero"])
            return rechazar("No se pudo leer la orden aprobada en SPRING. Intente nuevamente.", "spring")
        if not spring_order or not spring_order["lineas"]:
            return rechazar("La orden aprobada en SPRING no tiene líneas de detalle.", "spring")
        cab_spring = spring_order["cabecera"]
        numero_orden = clean_text(cab_spring.get("Numero"))
        fecha_spring = cab_spring.get("Fecha")
        fecha_emision_valor = fecha_spring.date() if hasattr(fecha_spring, "date") else fecha_spring
        monto_valor = float(cab_spring.get("Monto") or 0)
        moneda = map_currency(cab_spring.get("Moneda"))["code"]
        plazo = f'{cab_spring.get("Plazo")} días calendario' if cab_spring.get("Plazo") else None
        hay_archivo = False

    moneda =(moneda or "").strip().upper()[:10] or None
    etiqueta_orden = _etiqueta_documento(tipo_orden)
    terminacion = "a" if tipo_orden in _TIPOS_DOC_FEMENINO else "o"

    user = _get_or_create_user(db, request)
    if not numero_orden:
        numero_orden = _siguiente_numero_orden(db, tipo_orden, fecha_emision_valor.year)

    # Sin archivo adjunto, el PDF de la orden lo genera el sistema.
    pdf_generado: Optional[bytes] = None
    if not hay_archivo:
        try:
            datos_pdf = await _datos_orden_pdf(
                db, expediente, seleccion,
                tipo_orden=tipo_orden, numero=numero_orden, fecha=fecha_emision_valor,
                monto=monto_valor, moneda=moneda or "PEN", plazo=plazo,
                elaborado_por=user.nombre_completo or user.correo, borrador=False,
                spring_order=spring_order,
            )
            pdf_generado = await run_in_threadpool(construir_orden_pdf, datos_pdf)
        except Exception:
            logger.exception("No se pudo generar el PDF de la orden de %s", expediente.codigo)
            return _rechazar_formulario(
                request, eid, "seccion-orden",
                "No se pudo generar el PDF de la orden. Vuelva a intentarlo o adjunte el PDF.",
                "orden", valores_previos, "archivo",
            )

    try:
        if pdf_generado is not None:
            file_path, file_hash, _pages = save_pdf_bytes(pdf_generado, expediente.codigo, tipo_orden, fecha_expediente=expediente.fecha_creacion)
            nombre_archivo = f"{etiqueta_orden} {numero_orden}.pdf"
            mime = "application/pdf"
        else:
            file_path, file_hash, _pages = save_pdf(file, expediente.codigo, tipo_orden, fecha_expediente=expediente.fecha_creacion)
            nombre_archivo = file.filename
            mime = file.content_type or "application/pdf"
        saved_path = Path(file_path)
        file_size = saved_path.stat().st_size if saved_path.exists() else None

        documento = Documento(
            expediente_id=expediente.id,
            proveedor_id=proveedor.id,
            tipo_documento=tipo_orden,
            nombre_archivo=nombre_archivo,
            url_archivo=str(file_path),
            hash_sha256=file_hash,
            mime_type=mime,
            tamano_bytes=file_size,
            estado_documento="VIGENTE",
            cargado_por_id=user.id,
        )
        db.add(documento)

        orden = OrdenExpediente(
            expediente_id=expediente.id,
            proveedor_id=proveedor.id,
            tipo_orden=tipo_orden,
            numero_orden=numero_orden,
            fecha_emision=fecha_emision_valor,
            monto=monto_valor,
            moneda=moneda,
            plazo=plazo,
            registrado_por_id=user.id,
        )
        db.add(orden)
        db.flush()
        # Orden de servicio: firma digital del analista, el Jefe de Logística
        # y el Gerente (Firma Perú) antes de notificarla.
        firma_orden_service.crear_pasos(db, orden)

        estado_anterior = expediente.estado
        expediente.estado = "ORDEN_EMITIDA"
        expediente.modificado_por_id = user.id
        expediente.fecha_modificacion = datetime.now()

        db.add(HistorialEstado(
            expediente_id=expediente.id,
            estado_anterior=estado_anterior,
            estado_nuevo=expediente.estado,
            comentario=f"{etiqueta_orden} N.° {numero_orden} registrad{terminacion}.",
            usuario_id=user.id,
        ))
        db.add(Auditoria(
            usuario_id=user.id,
            usuario_correo=user.correo,
            expediente_id=expediente.id,
            evento="ORDEN_REGISTRADA",
            entidad="ORDEN_EXPEDIENTE",
            entidad_id=str(orden.id),
            detalle=(
                f"{etiqueta_orden} N.° {numero_orden} — {moneda or ''} {monto_valor:,.2f} "
                f"— proveedor {proveedor.razon_social}."
            ),
            direccion_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            resultado="EXITOSO",
        ))
        db.commit()
    except ValueError as error:
        db.rollback()
        return _rechazar_formulario(
            request, eid, "seccion-orden", _mensaje_pdf_rechazado(error, tipo_orden),
            "orden", valores_previos, "archivo",
        )
    except HTTPException:
        db.rollback()
        raise
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=_mensaje_error_tecnico("No fue posible registrar la orden.", error),
        ) from error

    if firma_orden_service.requiere_firma(orden):
        flash(
            request,
            f"{etiqueta_orden} N.° {numero_orden} registrad{terminacion} correctamente. "
            "Ahora debe firmarla digitalmente usted, luego el Jefe del Departamento de Administración y Logística y el Gerente de Administración y Finanzas; "
            "con las tres firmas podrá notificar y cerrar el expediente.",
        )
        return RedirectResponse(f"/expedientes/{eid}#seccion-firma-orden", status_code=303)
    flash(
        request,
        f"{etiqueta_orden} N.° {numero_orden} registrad{terminacion} "
        "correctamente. El siguiente paso es notificar y cerrar el expediente.",
    )
    return RedirectResponse(f"/expedientes/{eid}#seccion-cierre", status_code=303)


@router.post("/expedientes/{eid}/confirmar-culminacion")
def confirmar_culminacion(eid: int, request: Request, db: Session = Depends(get_db)):
    """El analista cierra el expediente después de revisar la orden devuelta."""
    current_user = permissions.require_roles(request, db, permissions.ANALISTA)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if expediente.analista_responsable_id != current_user.id:
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    if expediente.estado != "ORDEN_NOTIFICADA":
        flash(request, "La orden debe estar enviada al proveedor y pendiente de culminación.", "warning")
        return RedirectResponse(f"/expedientes/{eid}#seccion-cierre", status_code=303)
    orden = db.scalar(select(OrdenExpediente).where(OrdenExpediente.expediente_id == eid))
    if orden is None:
        raise HTTPException(status_code=409, detail="No se encontró la orden del expediente.")
    documento = db.scalar(select(Documento).where(
        Documento.expediente_id == eid,
        Documento.proveedor_id == orden.proveedor_id,
        Documento.tipo_documento == "ORDEN_FIRMADA_PROVEEDOR",
        Documento.estado_documento == "VIGENTE",
    ).order_by(Documento.id.desc()))
    if documento is None or not documento.url_archivo or not Path(documento.url_archivo).is_file():
        flash(request, "Todavía no se ha recibido la orden firmada por el proveedor.", "warning")
        return RedirectResponse(f"/expedientes/{eid}#seccion-cierre", status_code=303)
    expediente.estado = "CULMINADO"
    expediente.fecha_cierre = datetime.now()
    expediente.modificado_por_id = current_user.id
    expediente.fecha_modificacion = datetime.now()
    db.add(HistorialEstado(
        expediente_id=eid, estado_anterior="ORDEN_NOTIFICADA", estado_nuevo="CULMINADO",
        comentario="Analista revisó la orden devuelta por el proveedor y confirmó la culminación.",
        usuario_id=current_user.id,
    ))
    db.add(Auditoria(
        usuario_id=current_user.id, usuario_correo=current_user.correo, expediente_id=eid,
        evento="EXPEDIENTE_CULMINADO", entidad="EXPEDIENTE", entidad_id=str(eid),
        detalle=f"Culminación confirmada tras revisar el documento {documento.id} devuelto por el proveedor.",
        direccion_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"), resultado="EXITOSO",
    ))
    db.commit()
    flash(request, "Culminación confirmada. La orden firmada por el proveedor quedó en el expediente.")
    return RedirectResponse(f"/expedientes/{eid}#seccion-cierre", status_code=303)


def _cuerpo_notificacion_proveedor(orden):
    """Mismo contenido para el proveedor y la copia solicitada a SSOMA."""
    numero_html = html.escape(orden.numero_orden or "")
    monto_html = html.escape(f"{orden.moneda or ''} {orden.monto:,.2f}".strip())
    plazo_html = html.escape(orden.plazo or "")
    return _correo_aviso_html(
        "Ha sido seleccionado en un proceso de contratación",
        [
            "AMSAC le informa que su empresa ha sido seleccionada en el "
            f"proceso de contratación con número de orden "
            f"<b>{numero_html}</b>.",
            f"Monto: <b>{monto_html}</b>."
            + (f" &nbsp;·&nbsp; Plazo: <b>{plazo_html}</b>." if orden.plazo else ""),
            "En breve recibirá la orden y las indicaciones para la "
            "ejecución del servicio o entrega de los bienes.",
        ],
        "Visitar AMSAC",
        "https://www.amsac.pe",
        tipo="success",
        etiqueta="Proveedor seleccionado",
    )


def _fecha_devolucion(valor: str) -> date:
    try:
        fecha = date.fromisoformat(valor)
    except (TypeError, ValueError):
        raise HTTPException(422, "Indique una fecha límite válida para la devolución.")
    if fecha < date.today():
        raise HTTPException(422, "La fecha límite no puede ser anterior a hoy.")
    return fecha


def _correo_orden_firmada(orden, expediente, enlace: str, fecha: date):
    return _correo_aviso_html(
        "Orden de servicio para su firma",
        [f"AMSAC le envía la orden N.° <b>{html.escape(orden.numero_orden)}</b> del expediente <b>{html.escape(expediente.codigo)}</b>.",
         "Ingrese al portal, descargue la orden firmada por AMSAC y devuelva allí el PDF firmado por su empresa.",
         f"Fecha límite para devolverla: <b>{fecha.strftime('%d/%m/%Y')}</b>."],
        "Abrir orden en el portal", enlace, tipo="info", etiqueta="Firma del proveedor",
    )


@router.post("/expedientes/{eid}/orden/reenviar")
async def reenviar_orden_proveedor(
    eid: int, request: Request, db: Session = Depends(get_db),
    correo_proveedor: str = Form(""), fecha_limite_devolucion: str = Form(""),
):
    usuario = permissions.require_roles(request, db, permissions.ANALISTA)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(404, "Expediente no encontrado.")
    if expediente.analista_responsable_id != usuario.id:
        raise HTTPException(403, "No tiene acceso a este expediente.")
    if expediente.estado != "ORDEN_NOTIFICADA":
        raise HTTPException(409, "La orden no está pendiente de devolución.")
    orden = db.scalar(select(OrdenExpediente).where(OrdenExpediente.expediente_id == eid))
    if orden is None:
        raise HTTPException(409, "No se encontró la orden del expediente.")
    devuelta = db.scalar(select(Documento.id).where(
        Documento.expediente_id == eid,
        Documento.proveedor_id == orden.proveedor_id,
        Documento.tipo_documento == "ORDEN_FIRMADA_PROVEEDOR",
        Documento.estado_documento == "VIGENTE",
    ))
    if devuelta:
        raise HTTPException(409, "El proveedor ya devolvió la orden firmada.")
    destinatario = correo_proveedor.strip().lower()
    if not destinatario or len(destinatario) > 254 or parseaddr(destinatario)[1] != destinatario or "@" not in destinatario:
        raise HTTPException(422, "Indique un correo válido para el proveedor ganador.")
    fecha = _fecha_devolucion(fecha_limite_devolucion)
    participante = db.scalar(select(ParticipanteExpediente).where(
        ParticipanteExpediente.expediente_id == eid,
        ParticipanteExpediente.proveedor_id == orden.proveedor_id,
    ))
    if participante is None or not participante.token_portal:
        raise HTTPException(409, "No se encontró el acceso del proveedor ganador.")
    enlace = f"{settings.app_base_url.rstrip('/')}/orden-proveedor/{participante.token_portal}"
    enviado = await graph_mail.send_mail(
        [destinatario], f"AMSAC — Firme y devuelva la orden N.° {orden.numero_orden}",
        _correo_orden_firmada(orden, expediente, enlace, fecha),
    )
    if not enviado:
        flash(request, "No se pudo reenviar la orden. Revise el correo e inténtelo de nuevo.", "error")
        return RedirectResponse(f"/expedientes/{eid}#seccion-cierre", status_code=303)
    orden.correo_envio_proveedor = destinatario
    orden.fecha_limite_devolucion = fecha
    db.add(Auditoria(
        usuario_id=usuario.id, usuario_correo=usuario.correo, expediente_id=eid,
        evento="ORDEN_REENVIADA_PROVEEDOR", entidad="EXPEDIENTE", entidad_id=str(eid),
        detalle=f"Orden reenviada a {destinatario}; devolución hasta {fecha.isoformat()}.",
        direccion_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"), resultado="EXITOSO",
    ))
    db.commit()
    flash(request, f"Orden reenviada a {destinatario}. Plazo de devolución: {fecha.strftime('%d/%m/%Y')}.")
    return RedirectResponse(f"/expedientes/{eid}#seccion-cierre", status_code=303)

@router.post("/expedientes/{eid}/cerrar")
async def close_expediente(
    eid: int,
    request: Request,
    db: Session = Depends(get_db),
    configurar_copia_ssoma: str = Form(""),
    copia_ssoma: str = Form(""),
    correo_proveedor: str = Form(""),
    fecha_limite_devolucion: str = Form(""),
):
    """Comunica el resultado y cierra el expediente: pasa a ejecución
    contractual. Notifica por correo al área usuaria del ERP y al proveedor
    ganador."""
    current_user = permissions.require_roles(request, db, permissions.ANALISTA)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if expediente.analista_responsable_id != current_user.id:
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    if expediente.estado != "ORDEN_EMITIDA":
        flash(
            request,
            "El expediente debe tener una orden registrada (y no estar ya cerrado) "
            "para notificar y cerrar.",
            "warning",
        )
        return RedirectResponse(f"/expedientes/{eid}#seccion-orden", status_code=303)

    orden = db.scalar(
        select(OrdenExpediente)
        .options(selectinload(OrdenExpediente.proveedor))
        .where(OrdenExpediente.expediente_id == eid)
    )
    if orden is None:
        flash(
            request,
            "No se encontró la orden registrada para este expediente; comuníquese "
            "con el administrador.",
            "error",
        )
        return RedirectResponse(f"/expedientes/{eid}#seccion-orden", status_code=303)
    if not firma_orden_service.firmas_completas(db, orden):
        flash(
            request,
            "La orden de servicio aún no tiene las tres firmas digitales (analista, Jefe de "
            "Logística y Gerente de Administración y Finanzas): no se puede notificar todavía.",
            "warning",
        )
        return RedirectResponse(f"/expedientes/{eid}#seccion-firma-orden", status_code=303)

    destinatario = correo_proveedor.strip().lower()
    if not destinatario or len(destinatario) > 254 or parseaddr(destinatario)[1] != destinatario or "@" not in destinatario:
        flash(request, "Indique un correo válido para enviar la orden al proveedor ganador.", "error")
        return RedirectResponse(f"/expedientes/{eid}#seccion-cierre", status_code=303)
    fecha_limite = _fecha_devolucion(fecha_limite_devolucion)
    participante = db.scalar(select(ParticipanteExpediente).where(
        ParticipanteExpediente.expediente_id == eid,
        ParticipanteExpediente.proveedor_id == orden.proveedor_id,
    ))
    if participante is None:
        raise HTTPException(409, "No se encontró al proveedor ganador en el expediente.")
    if not participante.token_portal:
        participante.token_portal = secrets.token_urlsafe(32)
    orden.correo_envio_proveedor = destinatario
    orden.fecha_limite_devolucion = fecha_limite

    enlace = f"{settings.app_base_url.rstrip('/')}/orden-proveedor/{participante.token_portal}"
    cuerpo_proveedor = _correo_orden_firmada(orden, expediente, enlace, fecha_limite)
    if not await graph_mail.send_mail([destinatario], f"AMSAC — Firme y devuelva la orden N.° {orden.numero_orden}", cuerpo_proveedor):
        db.rollback()
        flash(request, "No se pudo enviar el correo al proveedor. Revise la dirección e inténtelo de nuevo; el expediente sigue pendiente.", "error")
        return RedirectResponse(f"/expedientes/{eid}#seccion-cierre", status_code=303)

    if configurar_copia_ssoma == "1":
        if orden.tipo_orden != "ORDEN_DE_SERVICIO" or copia_ssoma not in ("","1"):
            raise HTTPException(422,"La copia a SSOMA corresponde a una orden de servicio.")
        expediente.copia_ssoma = copia_ssoma == "1"
    estado_anterior = expediente.estado
    expediente.estado = "ORDEN_NOTIFICADA"
    db.add(HistorialEstado(
        expediente_id=expediente.id,
        estado_anterior=estado_anterior,
        estado_nuevo=expediente.estado,
        comentario="Resultado comunicado a los interesados.",
        usuario_id=current_user.id,
    ))

    expediente.modificado_por_id = current_user.id
    expediente.fecha_modificacion = datetime.now()
    db.add(Auditoria(
        usuario_id=current_user.id,
        usuario_correo=current_user.correo,
        expediente_id=expediente.id,
        evento="ORDEN_ENVIADA_PROVEEDOR",
        entidad="EXPEDIENTE",
        entidad_id=str(expediente.id),
        detalle=f"Orden enviada a {destinatario}; pendiente de devolución firmada.",
        direccion_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        resultado="EXITOSO",
    ))
    if expediente.copia_ssoma and expediente.tdr_firmado and expediente.tdr_firmado.datos_json:
        from app.services import documentos_tecnicos as dt
        dt.encolar_aviso(db, expediente.tdr_firmado, f"os:{orden.id}",
            f"Copia de notificación: OS {orden.numero_orden}, expediente {expediente.codigo}, proveedor {orden.proveedor.razon_social}. Monto {orden.moneda} {orden.monto}.", rol=permissions.SSOMA,
            cuerpo_html=_cuerpo_notificacion_proveedor(orden), url=f"/expedientes/{expediente.id}")
    db.commit()
    if expediente.copia_ssoma and expediente.tdr_firmado and expediente.tdr_firmado.datos_json:
        from app.services.documentos_tecnicos import procesar_avisos
        try:
            await run_in_threadpool(procesar_avisos)
        except Exception:
            logger.exception("La copia a SSOMA quedó en cola para reintento, expediente %s", eid)

    if expediente.copia_ssoma and (not expediente.tdr_firmado or not expediente.tdr_firmado.datos_json):
        # Expedientes anteriores a la vinculación de TDR: mismo aviso registrado que los demás destinatarios.
        usuarios_ssoma=db.scalars(select(Usuario).join(UsuarioRol,UsuarioRol.usuario_id==Usuario.id)
            .where(Usuario.activo==True,UsuarioRol.rol==permissions.SSOMA).distinct()).all()
        enviado_ssoma=await _enviar_aviso_registrado(db,request,current_user,expediente.id,
            sorted({u.correo for u in usuarios_ssoma if u.correo}),
            f"Copia SSOMA — OS {orden.numero_orden}",_cuerpo_notificacion_proveedor(orden),"Copia de OS a SSOMA")
        _flash_resultado_correo(request,(enviado_ssoma,"SSOMA"),"SSOMA")

    area_email = None
    try:
        # pymssql es bloqueante: fuera del event loop.
        erp_header = await run_in_threadpool(
            get_requirement_header,
            expediente.requisicion_numero,
            expediente.compania_socio,
        )
        area_email = (erp_header or {}).get("preparada_por_email")
        area_nombre = (erp_header or {}).get("preparada_por_nombre")
    except Exception as error:
        logger.warning("No se pudo leer del ERP el correo del área de %s: %s", expediente.codigo, error)
        area_email = None
        area_nombre = None

    monto_texto = f"{orden.moneda or ''} {'{:,.2f}'.format(orden.monto)}".strip()
    # Datos escritos por usuarios o traídos del ERP: se escapan para el HTML.
    codigo_html = html.escape(expediente.codigo)
    numero_html = html.escape(orden.numero_orden or "")
    proveedor_html = html.escape(orden.proveedor.razon_social or "")
    monto_html = html.escape(monto_texto)
    plazo_html = html.escape(orden.plazo or "")

    flash(request, f"Orden enviada a {destinatario}. El expediente queda pendiente de la copia firmada por el proveedor.")

    cuerpo = _correo_aviso_html(
        "Se emitió la orden de su requerimiento",
        [
            f"El expediente <b>{codigo_html}</b> ya cuenta con "
            f"{orden.tipo_orden.replace('_', ' ').lower()} registrada.",
            f"Número: <b>{numero_html}</b> &nbsp;·&nbsp; "
            f"Proveedor: <b>{proveedor_html}</b> &nbsp;·&nbsp; "
            f"Monto: <b>{monto_html}</b>.",
            "El proveedor debe devolver la orden firmada para culminar el expediente.",
        ],
        "Ver expediente",
        f"{settings.app_base_url}/expedientes/{eid}",
        tipo="success",
        etiqueta="Orden emitida",
    )
    enviado_area = await _enviar_aviso_registrado(
        db, request, current_user, expediente.id, [area_email] if area_email else [],
        f"[Contratos Menores] Orden emitida — {expediente.codigo}",
        cuerpo,
        "Aviso de orden emitida al área usuaria",
    )
    _flash_resultado_correo(
        request,
        (enviado_area, area_nombre or area_email or "según el ERP"),
        "el área usuaria",
    )

    return RedirectResponse(f"/expedientes/{eid}#seccion-cierre", status_code=303)

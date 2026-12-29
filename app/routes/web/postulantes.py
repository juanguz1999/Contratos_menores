"""Postulantes, documentos del expediente y cotizaciones."""

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from fastapi import Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app import permissions
from app.services import expedientes_area
from app.db import get_db
from app.tipo_proveedor import tipo_persona
from app.flash import flash
from app.models import (
    Auditoria,
    CriterioEvaluacion,
    Documento,
    Expediente,
    HistorialEstado,
    ParticipanteExpediente,
    Proveedor,
    Subsanacion,
    Usuario,
)
from app.services import save_pdf
from app.services.archivos import save_archivo, tipo_mime
from app import template_filters
from app.routes.web.comun import (
    _documento_con_articulo,
    _etiqueta_documento,
    _get_or_create_user,
    logger,
    _mensaje_error_tecnico,
    router,
    settings,
    _TIPOS_DOC_APROBACION,
    _TIPOS_DOC_FEMENINO,
    _TIPOS_DOC_PRINCIPAL,
)
from app.routes.web.expediente import (
    _consultar_ruc,
    _documento_postor_legible,
    _ESTADOS_SIN_COTIZACION,
    _TIPOS_DOC_POR_PROVEEDOR,
)


def _telefono_valido(telefono: str | None) -> bool:
    return not telefono or re.fullmatch(r"[0-9]{9}", telefono) is not None


@router.post("/expedientes/{eid}/postulantes")
async def register_candidate(
    eid: int,
    request: Request,
    # Form(""): un campo vacío no debe terminar en un error 422 genérico,
    # sino en el aviso junto al formulario.
    nombre: str = Form(""),
    documento: str = Form(""),
    email: Optional[str] = Form(None),
    telefono: Optional[str] = Form(None),
    representante_legal: str = Form(""),
    representante_documento: str = Form(""),
    domicilio_legal: str = Form(""),
    db: Session = Depends(get_db),
):
    """Registra un proveedor y lo vincula con el expediente."""
    current_user = permissions.require_roles(request, db, permissions.ANALISTA, permissions.ADMIN)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if not expedientes_area.puede_gestionar_proveedores(current_user, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    bloqueo = _redirigir_si_no_aprobado(request, expediente)
    if bloqueo is not None:
        return bloqueo
    user = _get_or_create_user(db, request)
    supplier_name = nombre.strip()
    document_number = documento.strip().replace(" ", "").replace("-", "")
    supplier_email = email.strip().lower() if email and email.strip() else None
    supplier_phone = telefono.strip() if telefono and telefono.strip() else None

    # Ante un rechazo se vuelve al formulario con lo escrito (no a una
    # página de error).
    valores_previos = {
        "documento": documento, "nombre": nombre, "email": email, "telefono": telefono,
        "representante_legal": representante_legal, "representante_documento": representante_documento, "domicilio_legal": domicilio_legal,
    }
    if not document_number.isdigit() or len(document_number) not in {8, 11}:
        return _rechazar_formulario(
            request, eid, "seccion-proveedores",
            "Ingrese un DNI de 8 dígitos o un RUC de 11 dígitos.",
            "proveedor", valores_previos, "documento",
        )
    if not supplier_name:
        return _rechazar_formulario(
            request, eid, "seccion-proveedores",
            "La razón social es obligatoria: ingrese el RUC y espere a que se "
            "complete con los datos de SUNAT.",
            "proveedor", valores_previos, "documento",
        )
    if not _telefono_valido(supplier_phone):
        return _rechazar_formulario(
            request, eid, "seccion-proveedores",
            "El teléfono debe tener exactamente 9 dígitos, sin espacios ni símbolos.",
            "proveedor", valores_previos, "telefono",
        )

    document_type = "RUC" if len(document_number) == 11 else "DNI"
    ruc_data = None
    rnp_data = None

    # La razón social de un RUC no se toma del formulario: el campo es
    # de solo lectura en el frontend (se completa con la consulta a SUNAT
    # al ingresar el RUC), y aquí se vuelve a validar contra SUNAT para
    # que tampoco se pueda alterar enviando el formulario manualmente.
    if document_type == "RUC":
        ruc_data, rnp_data = await _consultar_ruc(document_number)
        if ruc_data and ruc_data.get("razon_social"):
            supplier_name = ruc_data["razon_social"]
        elif rnp_data and rnp_data.get("razon_social"):
            supplier_name = rnp_data["razon_social"]

        # No se puede registrar a un proveedor que el RNP marca como no
        # apto para contratar con el Estado (no inscrito, con sanciones,
        # medidas cautelares, inhabilitaciones o penalidades vigentes).
        if rnp_data is not None and not rnp_data.get("apto_contratar"):
            motivos = []
            if not rnp_data.get("registrado_rnp"):
                motivos.append("no está inscrito en el RNP")
            if rnp_data.get("cantidad_sanciones"):
                motivos.append(f"{rnp_data['cantidad_sanciones']} sanción(es)")
            if rnp_data.get("cantidad_medidas_cautelares"):
                motivos.append(
                    f"{rnp_data['cantidad_medidas_cautelares']} medida(s) cautelar(es)"
                )
            if rnp_data.get("cantidad_inhabilitaciones_judicial"):
                motivos.append(
                    f"{rnp_data['cantidad_inhabilitaciones_judicial']} "
                    "inhabilitación(es) judicial(es)"
                )
            if rnp_data.get("cantidad_inhabilitaciones_administrativa"):
                motivos.append(
                    f"{rnp_data['cantidad_inhabilitaciones_administrativa']} "
                    "inhabilitación(es) administrativa(s)"
                )
            if rnp_data.get("cantidad_penalidades"):
                motivos.append(f"{rnp_data['cantidad_penalidades']} penalidad(es)")

            detalle_motivo = "; ".join(motivos) or "no cumple los requisitos del RNP"
            return _rechazar_formulario(
                request, eid, "seccion-proveedores",
                f"{supplier_name} no es apto para contratar con el Estado "
                f"según el RNP ({detalle_motivo}). No se puede registrar.",
                "proveedor", valores_previos, "documento",
            )

    try:
        supplier = db.scalar(
            select(Proveedor).where(Proveedor.numero_documento == document_number)
        )
        representante_oece = (rnp_data or {}).get("representante_principal") or {}
        representante_legal = (representante_legal.strip() or (supplier.representante_legal if supplier else None)
                                or representante_oece.get("nombre") or "")
        representante_documento = (representante_documento.strip() or (supplier.representante_documento if supplier else None)
                                   or representante_oece.get("documento") or "")
        domicilio_legal = (domicilio_legal.strip() or (supplier.domicilio_legal if supplier else None)
                           or (ruc_data or {}).get("direccion") or "")
        for campo, valor, limite in (("representante_legal", representante_legal, 250), ("representante_documento", representante_documento, 20), ("domicilio_legal", domicilio_legal, 500)):
            if len(valor.strip()) > limite:
                return _rechazar_formulario(request, eid, "seccion-proveedores", f"Revise {campo.replace('_', ' ')}: máximo {limite} caracteres.", "proveedor", valores_previos, campo)
        # Los expedientes con datos estructurados exigen completar la ficha de empresa.
        if expediente.datos_tecnicos_json:
            if not (domicilio_legal.strip() or (supplier and supplier.domicilio_legal)):
                return _rechazar_formulario(request, eid, "seccion-proveedores", "Complete el domicilio legal del proveedor en el formulario o directorio.", "proveedor", valores_previos, "domicilio_legal")
            if tipo_persona(document_number) == "Persona jurídica" and not (representante_legal.strip() or (supplier and supplier.representante_legal)):
                return _rechazar_formulario(request, eid, "seccion-proveedores", "Complete el representante legal de la empresa en el formulario o directorio.", "proveedor", valores_previos, "representante_legal")
        if supplier is None:
            supplier = Proveedor(
                razon_social=supplier_name,
                numero_documento=document_number,
                tipo_documento=document_type,
                correo=supplier_email,
                telefono=supplier_phone,
                activo=True,
            )
            db.add(supplier)
            db.flush()
        else:
            supplier.razon_social = supplier_name
            supplier.tipo_documento = document_type
            supplier.correo = supplier_email or supplier.correo
            supplier.telefono = supplier_phone or supplier.telefono
            supplier.activo = True
            supplier.fecha_modificacion = datetime.now()

        supplier.representante_legal = representante_legal or supplier.representante_legal
        supplier.representante_documento = representante_documento or supplier.representante_documento
        supplier.domicilio_legal = domicilio_legal or supplier.domicilio_legal

        existing = db.scalar(
            select(ParticipanteExpediente).where(
                ParticipanteExpediente.expediente_id == expediente.id,
                ParticipanteExpediente.proveedor_id == supplier.id,
            )
        )
        if existing is not None:
            # El proveedor ya participa en este expediente: en vez de
            # rechazar el envío, se aprovecha para actualizar su correo y
            # teléfono (permite corregir un dato mal ingresado).
            db.add(Auditoria(
                usuario_id=user.id,
                usuario_correo=user.correo,
                expediente_id=expediente.id,
                evento="PROVEEDOR_ACTUALIZADO",
                entidad="PARTICIPANTE_EXPEDIENTE",
                entidad_id=str(existing.id),
                detalle=(
                    f"Datos de contacto actualizados para {supplier.razon_social} "
                    f"({supplier.tipo_documento} {supplier.numero_documento})."
                ),
                direccion_ip=request.client.host if request.client else None,
                user_agent=request.headers.get("user-agent"),
                resultado="EXITOSO",
            ))
            db.commit()
            flash(request, f"Datos de {supplier.razon_social} actualizados correctamente.")
            return RedirectResponse(
                f"/expedientes/{eid}#proveedor-{existing.id}", status_code=303
            )

        participation = ParticipanteExpediente(
            expediente_id=expediente.id,
            proveedor_id=supplier.id,
            estado="REGISTRADO",
            registrado_por_id=user.id,
        )
        db.add(participation)
        db.flush()
        db.add(Auditoria(
            usuario_id=user.id,
            usuario_correo=user.correo,
            expediente_id=expediente.id,
            evento="PROVEEDOR_REGISTRADO",
            entidad="PARTICIPANTE_EXPEDIENTE",
            entidad_id=str(participation.id),
            detalle=(
                f"Proveedor {supplier.razon_social} "
                f"({supplier.tipo_documento} {supplier.numero_documento})."
            ),
            direccion_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            resultado="EXITOSO",
        ))

        # El primer proveedor registrado saca al expediente de "pendiente
        # de registro de proveedores" y lo deja pendiente de evaluación.
        if expediente.estado == "PENDIENTE_REGISTRO_PROVEEDORES":
            estado_anterior = expediente.estado
            expediente.estado = "PENDIENTE_EVALUACION"
            db.add(HistorialEstado(
                expediente_id=expediente.id,
                estado_anterior=estado_anterior,
                estado_nuevo=expediente.estado,
                comentario=f"Primer proveedor registrado: {supplier.razon_social}.",
                usuario_id=user.id,
            ))

        _sincronizar_etapa_evaluacion(db, expediente, user.id)
        db.commit()
    except HTTPException:
        raise
    except IntegrityError:
        db.rollback()
        return _rechazar_formulario(
            request, eid, "seccion-proveedores",
            "El proveedor ya se encuentra registrado en este expediente.",
            nivel="warning",
        )
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=_mensaje_error_tecnico("No fue posible registrar el proveedor.", error),
        ) from error

    flash(request, f"Proveedor {supplier.razon_social} registrado correctamente.")
    return RedirectResponse(
        f"/expedientes/{eid}#proveedor-{participation.id}", status_code=303
    )


def _subsanacion_que_usa(db: Session, documento_ids: list[int]) -> Optional[Subsanacion]:
    """La subsanación que tiene alguno de estos documentos como documento
    observado o subsanado (None si ninguna). Ese documento es parte del
    registro de la subsanación: no se elimina."""
    if not documento_ids:
        return None
    return db.scalars(
        select(Subsanacion)
        .options(selectinload(Subsanacion.criterio))
        .where(
            Subsanacion.documento_observado_id.in_(documento_ids)
            | Subsanacion.documento_subsanado_id.in_(documento_ids)
        )
        .order_by(Subsanacion.id)
    ).first()


@router.post("/expedientes/{eid}/postulantes/{pid}/eliminar")
def remove_candidate(eid: int, pid: int, request: Request, db: Session = Depends(get_db)):
    """Quita a un proveedor del expediente, junto con el CV que haya subido."""
    current_user = permissions.require_roles(request, db, permissions.ANALISTA, permissions.ADMIN)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if not expedientes_area.puede_gestionar_proveedores(current_user, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    bloqueo = _redirigir_si_no_aprobado(request, expediente)
    if bloqueo is not None:
        return bloqueo

    participation = db.scalar(
        select(ParticipanteExpediente)
        .options(selectinload(ParticipanteExpediente.proveedor))
        .where(
            ParticipanteExpediente.id == pid,
            ParticipanteExpediente.expediente_id == eid,
        )
    )
    if participation is None:
        raise HTTPException(status_code=404, detail="Proveedor no encontrado en este expediente.")

    user = _get_or_create_user(db, request)
    razon_social = participation.proveedor.razon_social
    archivos_borrar: list[Path] = []

    try:
        documentos = db.scalars(
            select(Documento).where(
                Documento.expediente_id == eid,
                Documento.proveedor_id == participation.proveedor_id,
            )
        ).all()
        # Su evaluación (requisitos y subsanaciones) se va con él: sus filas
        # apuntan a la participación y a sus documentos, y sin quitarlas la
        # base rechaza el borrado. La evaluación con IA queda en Auditoría.
        criterios = db.scalars(
            select(CriterioEvaluacion)
            .options(selectinload(CriterioEvaluacion.subsanacion))
            .where(CriterioEvaluacion.participante_expediente_id == participation.id)
        ).all()
        for criterio in criterios:
            if criterio.subsanacion is not None:
                db.delete(criterio.subsanacion)
        db.flush()
        for criterio in criterios:
            db.delete(criterio)
        for documento in documentos:
            if documento.url_archivo:
                archivos_borrar.append(Path(documento.url_archivo))
            db.delete(documento)

        db.add(Auditoria(
            usuario_id=user.id,
            usuario_correo=user.correo,
            expediente_id=expediente.id,
            evento="PROVEEDOR_ELIMINADO",
            entidad="PARTICIPANTE_EXPEDIENTE",
            entidad_id=str(participation.id),
            detalle=(
                f"Proveedor {razon_social} eliminado del expediente "
                f"({len(documentos)} documento(s) removido(s)"
                + (f", {len(criterios)} requisito(s) evaluado(s)" if criterios else "")
                + ")."
            ),
            direccion_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            resultado="EXITOSO",
        ))
        db.flush()
        db.delete(participation)
        _sincronizar_etapa_evaluacion(db, expediente, current_user.id)
        db.commit()
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=_mensaje_error_tecnico("No fue posible eliminar al proveedor.", error),
        ) from error

    # Los archivos se borran del disco solo después de confirmar.
    for ruta in archivos_borrar:
        try:
            if ruta.exists():
                ruta.unlink()
        except OSError as error:
            logger.warning("No se pudo borrar el archivo %s: %s", ruta, error)

    flash(request, f"Proveedor {razon_social} eliminado del expediente.")
    return RedirectResponse(f"/expedientes/{eid}#seccion-proveedores", status_code=303)


@router.post("/expedientes/{eid}/postulantes/{pid}/editar")
def update_candidate(
    eid: int,
    pid: int,
    request: Request,
    email: Optional[str] = Form(None),
    telefono: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    """Corrige el correo o teléfono de un proveedor ya registrado en el expediente."""
    current_user = permissions.require_roles(request, db, permissions.ANALISTA, permissions.ADMIN)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if not expedientes_area.puede_gestionar_proveedores(current_user, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    bloqueo = _redirigir_si_no_aprobado(request, expediente, solo_contacto=True)
    if bloqueo is not None:
        return bloqueo

    participation = db.scalar(
        select(ParticipanteExpediente)
        .options(selectinload(ParticipanteExpediente.proveedor))
        .where(
            ParticipanteExpediente.id == pid,
            ParticipanteExpediente.expediente_id == eid,
        )
    )
    if participation is None:
        raise HTTPException(status_code=404, detail="Proveedor no encontrado en este expediente.")

    user = _get_or_create_user(db, request)
    supplier = participation.proveedor
    telefono_limpio = telefono.strip() if telefono and telefono.strip() else None
    if not _telefono_valido(telefono_limpio):
        flash(request, "El teléfono debe tener exactamente 9 dígitos, sin espacios ni símbolos.", "error")
        return RedirectResponse(f"/expedientes/{eid}#proveedor-{pid}", status_code=303)
    supplier.correo = email.strip().lower() if email and email.strip() else None
    supplier.telefono = telefono_limpio
    supplier.fecha_modificacion = datetime.now()

    db.add(Auditoria(
        usuario_id=user.id,
        usuario_correo=user.correo,
        expediente_id=expediente.id,
        evento="PROVEEDOR_ACTUALIZADO",
        entidad="PARTICIPANTE_EXPEDIENTE",
        entidad_id=str(participation.id),
        detalle=f"Datos de contacto actualizados para {supplier.razon_social}.",
        direccion_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        resultado="EXITOSO",
    ))
    db.commit()

    flash(request, f"Datos de {supplier.razon_social} actualizados correctamente.")
    return RedirectResponse(f"/expedientes/{eid}#proveedor-{pid}", status_code=303)


@router.post("/expedientes/{eid}/postulantes/{pid}/cv/eliminar")
def remove_candidate_cv(eid: int, pid: int, request: Request, db: Session = Depends(get_db)):
    """Borra el CV cargado de un proveedor para que pueda volver a subirlo."""
    current_user = permissions.require_roles(request, db, permissions.ANALISTA, permissions.ADMIN)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if not expedientes_area.puede_gestionar_proveedores(current_user, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    bloqueo = _redirigir_si_no_aprobado(request, expediente)
    if bloqueo is not None:
        return bloqueo

    participation = db.scalar(
        select(ParticipanteExpediente)
        .options(selectinload(ParticipanteExpediente.proveedor))
        .where(
            ParticipanteExpediente.id == pid,
            ParticipanteExpediente.expediente_id == eid,
        )
    )
    if participation is None:
        raise HTTPException(status_code=404, detail="Proveedor no encontrado en este expediente.")

    user = _get_or_create_user(db, request)
    razon_social = participation.proveedor.razon_social

    documentos = db.scalars(
        select(Documento).where(
            Documento.expediente_id == eid,
            Documento.tipo_documento == "CV",
            Documento.proveedor_id == participation.proveedor_id,
        )
    ).all()
    if not documentos:
        flash(request, "Este proveedor no tiene un CV cargado.", "warning")
        return RedirectResponse(f"/expedientes/{eid}#proveedor-{pid}", status_code=303)
    subsanacion = _subsanacion_que_usa(db, [documento.id for documento in documentos])
    if subsanacion is not None:
        flash(
            request,
            f"El CV de {razon_social} es el documento observado en la subsanación de "
            f"«{subsanacion.criterio.requisito}»: no se puede eliminar. El documento "
            "corregido se adjunta al cerrar la subsanación.",
            "warning",
        )
        return RedirectResponse(f"/expedientes/{eid}#proveedor-{pid}", status_code=303)

    try:
        for documento in documentos:
            if documento.url_archivo:
                ruta = Path(documento.url_archivo)
                if ruta.exists():
                    ruta.unlink()
            db.delete(documento)

        db.add(Auditoria(
            usuario_id=user.id,
            usuario_correo=user.correo,
            expediente_id=expediente.id,
            evento="DOCUMENTO_ELIMINADO",
            entidad="PARTICIPANTE_EXPEDIENTE",
            entidad_id=str(participation.id),
            detalle=f"CV de {razon_social} eliminado ({len(documentos)} archivo(s)).",
            direccion_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            resultado="EXITOSO",
        ))
        _sincronizar_etapa_evaluacion(db, expediente, current_user.id)
        db.commit()
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=_mensaje_error_tecnico("No fue posible eliminar el CV.", error),
        ) from error

    flash(request, f"CV de {razon_social} eliminado. Ya puede volver a subirlo.")
    return RedirectResponse(f"/expedientes/{eid}#proveedor-{pid}", status_code=303)


@router.post("/expedientes/{eid}/documentos/{doc_id}/eliminar")
def remove_document(eid: int, doc_id: int, request: Request, db: Session = Depends(get_db)):
    """Elimina un documento técnico (TDR, EETT, etc.) para volver a subirlo."""
    current_user = permissions.require_roles(request, db, permissions.ANALISTA, permissions.ADMIN)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if not expedientes_area.puede_gestionar_proveedores(current_user, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")

    documento = db.get(Documento, doc_id)
    if documento is None or documento.expediente_id != eid:
        raise HTTPException(status_code=404, detail="Documento no encontrado en este expediente.")

    tdr_firmado = expediente.tdr_firmado
    if (
        tdr_firmado is not None
        and documento.tipo_documento in _TIPOS_DOC_PRINCIPAL
        and documento.hash_sha256 == tdr_firmado.hash_sha256
    ):
        flash(
            request,
            f"Este {_etiqueta_documento(documento.tipo_documento)} es el {tdr_firmado.codigo} verificado CONFORME "
            "que respalda el expediente: no se puede eliminar ni reemplazar.",
            "warning",
        )
        return RedirectResponse(f"/expedientes/{eid}#seccion-documentos", status_code=303)
    # Los anexos que llegaron con el TDR/EETT verificado los gestiona el área
    # usuaria: el analista no los elimina ni reemplaza (decisión del usuario,
    # 2026-10-12).
    if tdr_firmado is not None and documento.tipo_documento in _TIPOS_DOC_APROBACION:
        flash(
            request,
            f"Este anexo llegó con el {tdr_firmado.codigo} verificado CONFORME: no se puede "
            "eliminar desde el expediente; solo el área usuaria puede cambiarlo.",
            "warning",
        )
        return RedirectResponse(f"/expedientes/{eid}#seccion-documentos", status_code=303)

    # Misma regla de etapas que para cargarlos.
    if (
        documento.tipo_documento in _TIPOS_DOC_PRINCIPAL | _TIPOS_DOC_APROBACION
        and expediente.estado != "PENDIENTE_ENVIO_APROBACION"
    ):
        flash(
            request,
            "El documento técnico ya se envió a aprobación con el expediente: "
            "no se puede eliminar ni reemplazar.",
            "warning",
        )
        return RedirectResponse(f"/expedientes/{eid}#seccion-documentos", status_code=303)
    if documento.tipo_documento in _TIPOS_DOC_PROVEEDOR:
        bloqueo = _redirigir_si_no_aprobado(request, expediente)
        if bloqueo is not None:
            return bloqueo
    # Lo que respalda decisiones ya tomadas no se elimina: el PDF de la orden
    # (se registra una sola vez), los documentos de un expediente cerrado y
    # los que forman parte de una subsanación.
    motivo_bloqueo = None
    if expediente.estado in _ESTADOS_CERRADOS:
        motivo_bloqueo = "El expediente está cerrado: sus documentos ya no se pueden eliminar."
    elif documento.tipo_documento in _TIPOS_ORDEN:
        motivo_bloqueo = (
            f"{_etiqueta_documento(documento.tipo_documento)} es el PDF de la orden registrada: "
            "no se puede eliminar."
        )
    else:
        subsanacion = _subsanacion_que_usa(db, [documento.id])
        if subsanacion is not None:
            motivo_bloqueo = (
                f"Este documento forma parte de la subsanación de «{subsanacion.criterio.requisito}»: "
                "no se puede eliminar."
            )
    if motivo_bloqueo:
        flash(request, motivo_bloqueo, "warning")
        return RedirectResponse(f"/expedientes/{eid}#seccion-documentos", status_code=303)

    user = _get_or_create_user(db, request)
    tipo_documento = documento.tipo_documento
    nombre_archivo = documento.nombre_archivo
    proveedor_doc_id = documento.proveedor_id

    try:
        if documento.url_archivo:
            ruta = Path(documento.url_archivo)
            if ruta.exists():
                ruta.unlink()
        db.delete(documento)

        db.add(Auditoria(
            usuario_id=user.id,
            usuario_correo=user.correo,
            expediente_id=expediente.id,
            evento="DOCUMENTO_ELIMINADO",
            entidad="DOCUMENTO",
            entidad_id=str(doc_id),
            detalle=f"{_etiqueta_documento(tipo_documento)}: {nombre_archivo} eliminado.",
            direccion_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            resultado="EXITOSO",
        ))
        _sincronizar_etapa_evaluacion(db, expediente, current_user.id)
        db.commit()
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=_mensaje_error_tecnico("No fue posible eliminar el documento.", error),
        ) from error

    etiqueta = _etiqueta_documento(tipo_documento)
    if tipo_documento in ("COTIZACION", "DOC_POSTOR") and proveedor_doc_id is not None:
        # La cotización y los documentos del postor viven en la tarjeta del
        # proveedor: se vuelve a ella.
        participacion_doc = db.scalar(
            select(ParticipanteExpediente.id).where(
                ParticipanteExpediente.expediente_id == eid,
                ParticipanteExpediente.proveedor_id == proveedor_doc_id,
            )
        )
        if participacion_doc is not None:
            if tipo_documento == "DOC_POSTOR":
                flash(request, f"{etiqueta} «{nombre_archivo}» eliminado.")
            else:
                flash(request, f"{etiqueta} eliminada. Ya puede volver a subirla.")
            return RedirectResponse(
                f"/expedientes/{eid}#proveedor-{participacion_doc}", status_code=303
            )
    flash(
        request,
        f"{etiqueta} eliminado"
        f"{'a' if tipo_documento in _TIPOS_DOC_FEMENINO else ''}. "
        f"Ya puede volver a subirl{'a' if tipo_documento in _TIPOS_DOC_FEMENINO else 'o'}.",
    )
    return RedirectResponse(f"/expedientes/{eid}#seccion-documentos", status_code=303)


@router.post("/expedientes/{eid}/documentos/{tipo}")
def upload_document(
    eid: int,
    tipo: str,
    request: Request,
    file: UploadFile = File(...),
    proveedor_id: Optional[int] = Form(None),
    db: Session = Depends(get_db),
):
    """Procesa un PDF y registra sus metadatos en SQL Server."""
    current_user = permissions.require_roles(request, db, permissions.ANALISTA, permissions.ADMIN)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if not expedientes_area.puede_gestionar_proveedores(current_user, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")

    document_type = tipo.strip().upper()
    allowed_types = {
        "TDR",
        "EETT",
        "DOCUMENTO_TECNICO",
        "CV",
        "FICHA_TECNICA",
        "CATALOGO",
        "CERTIFICADO",
        "COTIZACION",
        "FICHA_RUC",
        "RNP",
        "DECLARACION_JURADA",
        "OTRO",
    } | _TIPOS_DOC_APROBACION
    if document_type not in allowed_types:
        raise HTTPException(status_code=400, detail="Tipo de documento no permitido.")

    if document_type in _TIPOS_DOC_PROVEEDOR:
        bloqueo = _redirigir_si_no_aprobado(request, expediente)
        if bloqueo is not None:
            return bloqueo

    # El documento técnico y sus anexos son lo que aprueban los niveles: solo
    # se cargan antes de enviar a aprobación.
    if (
        document_type in _TIPOS_DOC_PRINCIPAL | _TIPOS_DOC_APROBACION
        and expediente.estado != "PENDIENTE_ENVIO_APROBACION"
    ):
        flash(
            request,
            "Los documentos que revisa el aprobador solo se pueden cargar antes de "
            "enviar el expediente a aprobación.",
            "warning",
        )
        return RedirectResponse(f"/expedientes/{eid}#seccion-documentos", status_code=303)

    # Con un TDR/EETT verificado, el documento técnico y sus anexos los
    # gestiona el área usuaria. El anexo opcional de proveedores puede
    # añadirse al expediente antes de enviarlo a aprobación.
    if expediente.tdr_firmado is not None and (
        document_type in _TIPOS_DOC_PRINCIPAL
        or (document_type in _TIPOS_DOC_APROBACION and document_type != "PROVEEDORES_PROPUESTOS")
    ):
        flash(
            request,
            f"El expediente se respalda en el {expediente.tdr_firmado.codigo} verificado CONFORME: "
            "su documento técnico y sus anexos los gestiona el área usuaria.",
            "warning",
        )
        return RedirectResponse(f"/expedientes/{eid}#seccion-documentos", status_code=303)

    # Un anexo de cada tipo: para cambiarlo, primero se elimina el actual.
    if document_type in _TIPOS_DOC_APROBACION and db.scalar(
        select(Documento.id).where(
            Documento.expediente_id == expediente.id,
            Documento.tipo_documento == document_type,
        )
    ) is not None:
        flash(
            request,
            "Este documento ya está cargado. Elimine el actual si necesita reemplazarlo.",
            "warning",
        )
        return RedirectResponse(f"/expedientes/{eid}#seccion-documentos", status_code=303)

    # Un solo documento técnico principal por expediente: para cambiarlo,
    # primero hay que eliminar el actual.
    if document_type in _TIPOS_DOC_PRINCIPAL:
        existente = db.scalar(
            select(Documento.id).where(
                Documento.expediente_id == expediente.id,
                Documento.tipo_documento.in_(_TIPOS_DOC_PRINCIPAL),
            )
        )
        if existente is not None:
            flash(
                request,
                "Este expediente ya tiene su documento técnico cargado. "
                "Solo se admite uno; elimine el actual si necesita reemplazarlo.",
                "warning",
            )
            return RedirectResponse(f"/expedientes/{eid}#seccion-documentos", status_code=303)

    etiqueta = _etiqueta_documento(document_type)
    ancla = "seccion-documentos"
    if document_type in _TIPOS_DOC_POR_PROVEEDOR:
        if proveedor_id is None:
            return _rechazar_formulario(
                request, eid, "seccion-proveedores",
                f"Indique a qué proveedor pertenece {_documento_con_articulo(document_type)}.",
            )
        participacion = db.scalar(
            select(ParticipanteExpediente).where(
                ParticipanteExpediente.expediente_id == expediente.id,
                ParticipanteExpediente.proveedor_id == proveedor_id,
            )
        )
        if participacion is None:
            return _rechazar_formulario(
                request, eid, "seccion-proveedores",
                "El proveedor indicado no está registrado en este expediente.",
            )
        ancla = f"proveedor-{participacion.id}"
    else:
        proveedor_id = None

    if not file.filename or not file.filename.lower().endswith(".pdf"):
        return _rechazar_formulario(
            request, eid, ancla,
            "Solo se permiten archivos PDF. Vuelva a adjuntar "
            f"{_documento_con_articulo(document_type)} en formato PDF.",
        )

    user = _get_or_create_user(db, request)

    try:
        _registrar_documento_pdf(
            db, request, expediente, user, file, document_type, proveedor_id
        )
        _sincronizar_etapa_evaluacion(db, expediente, user.id)
        db.commit()
    except ValueError as error:
        db.rollback()
        return _rechazar_formulario(
            request, eid, ancla, _mensaje_pdf_rechazado(error, document_type)
        )
    except HTTPException:
        db.rollback()
        raise
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=_mensaje_error_tecnico("No fue posible registrar el documento.", error),
        ) from error

    flash(request, f"{etiqueta} cargado correctamente." if document_type not in _TIPOS_DOC_FEMENINO
          else f"{etiqueta} cargada correctamente.")
    return RedirectResponse(f"/expedientes/{eid}#{ancla}", status_code=303)


def _guardar_documentos_postor(
    db: Session,
    request: Request,
    expediente: Expediente,
    participation: ParticipanteExpediente,
    user: Usuario,
    archivos: list[UploadFile],
    descripcion: str,
    origen: str = "",
    descripciones: Optional[list[str]] = None,
) -> list[str]:
    """Guarda los archivos del postor (cm.Documento DOC_POSTOR + auditoría)
    sin confirmar la transacción. Lo usan el analista (detalle) y el propio
    postor (portal, `origen`="desde el portal del postor"). Si un archivo no
    es válido lanza ValueError y borra del disco los que ya había guardado."""
    razon_social = participation.proveedor.razon_social
    guardados: list[Path] = []
    nombres: list[str] = []
    try:
        for indice, archivo in enumerate(archivos):
            descripcion_archivo = descripciones[indice] if descripciones is not None else descripcion
            ruta, sha, tamano = save_archivo(archivo, expediente.codigo, "postor", fecha_expediente=expediente.fecha_creacion)
            guardados.append(Path(ruta))
            documento = Documento(
                expediente_id=expediente.id,
                proveedor_id=participation.proveedor_id,
                tipo_documento="DOC_POSTOR",
                nombre_archivo=Path(archivo.filename).name,
                url_archivo=ruta,
                hash_sha256=sha,
                mime_type=tipo_mime(archivo.filename),
                tamano_bytes=tamano,
                descripcion=descripcion_archivo or None,
                estado_documento="VIGENTE",
                cargado_por_id=user.id,
            )
            db.add(documento)
            db.flush()
            nombres.append(documento.nombre_archivo)
            db.add(Auditoria(
                usuario_id=user.id,
                usuario_correo=user.correo,
                expediente_id=expediente.id,
                evento="DOCUMENTO_CARGADO",
                entidad="DOCUMENTO",
                entidad_id=str(documento.id),
                detalle=(
                    f"Documento del postor {razon_social}: {documento.nombre_archivo}"
                    + (f" ({descripcion_archivo})" if descripcion_archivo else "")
                    + (f" {origen}" if origen else "")
                    + "."
                ),
                direccion_ip=request.client.host if request.client else None,
                user_agent=request.headers.get("user-agent"),
                resultado="EXITOSO",
            ))
    except Exception:
        for ruta_guardada in guardados:
            try:
                ruta_guardada.unlink(missing_ok=True)
            except OSError:
                pass
        raise
    return nombres


@router.post("/expedientes/{eid}/postulantes/{pid}/documentos")
def subir_documentos_postor(
    eid: int,
    pid: int,
    request: Request,
    archivos: list[UploadFile] = File(...),
    descripcion: Optional[str] = Form(None),
    descripciones: Optional[list[str]] = Form(None),
    db: Session = Depends(get_db),
):
    """Adjunta uno o varios documentos del postor (CV, experiencia,
    certificados, brochure, Word, Excel, imágenes...) con una descripción
    libre. Se guardan como cm.Documento de tipo DOC_POSTOR ligados al
    proveedor y se muestran en su tarjeta para evaluarlos después."""
    current_user = permissions.require_roles(request, db, permissions.ANALISTA, permissions.ADMIN)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if not expedientes_area.puede_gestionar_proveedores(current_user, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    bloqueo = _redirigir_si_no_aprobado(request, expediente)
    if bloqueo is not None:
        return bloqueo

    participation = db.scalar(
        select(ParticipanteExpediente)
        .options(selectinload(ParticipanteExpediente.proveedor))
        .where(
            ParticipanteExpediente.id == pid,
            ParticipanteExpediente.expediente_id == eid,
        )
    )
    if participation is None:
        raise HTTPException(status_code=404, detail="Proveedor no encontrado en este expediente.")

    ancla = f"proveedor-{pid}"
    formulario = f"docs-postor-{pid}"
    texto_descripcion = " ".join((descripcion or "").split())[:300]
    valores_previos = {"descripcion": texto_descripcion}
    pares = [(a, " ".join(((descripciones or [])[i] if i < len(descripciones or []) else texto_descripcion).split())[:300])
             for i, a in enumerate(archivos) if a is not None and a.filename]
    con_contenido = [a for a, _ in pares]
    if not con_contenido:
        return _rechazar_formulario(
            request, eid, ancla,
            "Elija al menos un archivo del postor para adjuntar.",
            formulario, valores_previos, "archivos",
        )
    if len(con_contenido) > 10:
        return _rechazar_formulario(
            request, eid, ancla,
            "Adjunte como máximo 10 archivos por vez.",
            formulario, valores_previos, "archivos",
        )

    user = _get_or_create_user(db, request)
    razon_social = participation.proveedor.razon_social
    try:
        nombres = _guardar_documentos_postor(
            db, request, expediente, participation, user, con_contenido, texto_descripcion,
            descripciones=[d for _, d in pares],
        )
        _sincronizar_etapa_evaluacion(db, expediente, user.id)
        db.commit()
    except ValueError as error:
        db.rollback()
        return _rechazar_formulario(
            request, eid, ancla,
            f"{error} Vuelva a adjuntar los archivos.",
            formulario, valores_previos, "archivos",
        )
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=_mensaje_error_tecnico("No fue posible registrar los documentos del postor.", error),
        ) from error

    if len(nombres) == 1:
        flash(request, f"Documento del postor {razon_social} cargado: {nombres[0]}.")
    else:
        flash(request, f"{len(nombres)} documentos del postor {razon_social} cargados.")
    return RedirectResponse(f"/expedientes/{eid}#{ancla}", status_code=303)


def _mensaje_pdf_rechazado(error: BaseException, tipo: str) -> str:
    """Mensaje cuando save_pdf rechaza el archivo. El archivo elegido no se
    conserva al volver al formulario: se pide adjuntarlo de nuevo."""
    texto = str(error).strip() or "El archivo no es un PDF válido."
    if "límite" in texto:
        texto = f"El PDF supera el tamaño máximo permitido ({settings.max_pdf_mb} MB)."
    return f"{texto} Vuelva a adjuntar {_documento_con_articulo(tipo)} en un PDF válido."


def _registrar_documento_pdf(
    db: Session,
    request: Request,
    expediente: Expediente,
    user: Usuario,
    file: UploadFile,
    tipo: str,
    proveedor_id: Optional[int],
) -> Documento:
    """Guarda el PDF en disco y lo registra en cm.Documento con su evento de
    auditoría (sin confirmar la transacción). Lanza ValueError si el archivo
    no es un PDF válido o supera el tamaño máximo."""
    file_path, file_hash, pages = save_pdf(file, expediente.codigo, tipo, fecha_expediente=expediente.fecha_creacion)
    saved_path = Path(file_path)
    file_size = saved_path.stat().st_size if saved_path.exists() else None

    document = Documento(
        expediente_id=expediente.id,
        proveedor_id=proveedor_id,
        tipo_documento=tipo,
        nombre_archivo=file.filename,
        url_archivo=str(file_path),
        hash_sha256=file_hash,
        mime_type=file.content_type or "application/pdf",
        tamano_bytes=file_size,
        estado_documento="VIGENTE",
        cargado_por_id=user.id,
    )
    db.add(document)
    db.flush()

    db.add(
        Auditoria(
            usuario_id=user.id,
            usuario_correo=user.correo,
            expediente_id=expediente.id,
            evento="DOCUMENTO_CARGADO",
            entidad="DOCUMENTO",
            entidad_id=str(document.id),
            detalle=f"{_etiqueta_documento(tipo)}: {file.filename}. Páginas: {pages}.",
            direccion_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            resultado="EXITOSO",
        )
    )
    return document


@router.post("/expedientes/{eid}/postulantes/{pid}/cotizacion")
def save_quotation(
    eid: int,
    pid: int,
    request: Request,
    monto_cotizado: Optional[str] = Form(None),
    moneda: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
):
    """Registra la cotización de un proveedor: el monto cotizado y/o su PDF.
    Si ya tenía un PDF de cotización, el nuevo lo reemplaza. `moneda` es la
    del requerimiento (la misma con la que luego se registra la selección)."""
    current_user = permissions.require_roles(request, db, permissions.ANALISTA, permissions.ADMIN)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if not expedientes_area.puede_gestionar_proveedores(current_user, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    bloqueo = _redirigir_si_no_aprobado(request, expediente)
    if bloqueo is not None:
        return bloqueo

    participation = db.scalar(
        select(ParticipanteExpediente)
        .options(selectinload(ParticipanteExpediente.proveedor))
        .where(
            ParticipanteExpediente.id == pid,
            ParticipanteExpediente.expediente_id == eid,
        )
    )
    if participation is None:
        raise HTTPException(status_code=404, detail="Proveedor no encontrado en este expediente.")

    ancla = f"proveedor-{pid}"
    formulario = f"cotizacion-{pid}"
    texto_monto = (monto_cotizado or "").strip()
    hay_archivo = file is not None and bool(file.filename)
    valores_previos = {"monto_cotizado": texto_monto, "moneda": (moneda or "").strip().upper()}

    if not texto_monto and not hay_archivo:
        return _rechazar_formulario(
            request, eid, ancla,
            "Indique el monto cotizado o adjunte el PDF de la cotización.",
            formulario, valores_previos, "monto_cotizado",
        )
    monto_valor: Optional[float] = None
    if texto_monto:
        monto_valor = _monto_valido(texto_monto)
        if monto_valor is None:
            return _rechazar_formulario(
                request, eid, ancla,
                "El monto cotizado debe ser un número mayor a cero, sin separador "
                "de miles y con hasta 2 decimales (ej. 1500.50)."
                + (" Vuelva a adjuntar el PDF de la cotización." if hay_archivo else ""),
                formulario, valores_previos, "monto_cotizado",
            )
    if hay_archivo and not file.filename.lower().endswith(".pdf"):
        return _rechazar_formulario(
            request, eid, ancla,
            "Solo se permiten archivos PDF. Vuelva a adjuntar la cotización en formato PDF.",
            formulario, valores_previos, "archivo",
        )

    user = _get_or_create_user(db, request)
    razon_social = participation.proveedor.razon_social
    cambios: list[str] = []
    archivos_reemplazados: list[Path] = []

    try:
        if monto_valor is not None:
            # Soles o dólares, según lo que eligió el analista (PEN/USD).
            codigo_moneda = template_filters.codigo_moneda(moneda) if (moneda or "").strip() else None
            participation.monto_cotizado = monto_valor
            participation.moneda_cotizacion = codigo_moneda
            cambios.append(f"monto cotizado {codigo_moneda or ''} {monto_valor:,.2f}".replace("  ", " "))

        if hay_archivo:
            anteriores = db.scalars(
                select(Documento).where(
                    Documento.expediente_id == eid,
                    Documento.tipo_documento == "COTIZACION",
                    Documento.proveedor_id == participation.proveedor_id,
                )
            ).all()
            documento = _registrar_documento_pdf(
                db, request, expediente, user, file, "COTIZACION",
                participation.proveedor_id,
            )
            for anterior in anteriores:
                if anterior.url_archivo:
                    archivos_reemplazados.append(Path(anterior.url_archivo))
                db.delete(anterior)
            cambios.append(
                f"PDF {documento.nombre_archivo}"
                + (" (reemplaza al anterior)" if anteriores else "")
            )

        db.add(Auditoria(
            usuario_id=user.id,
            usuario_correo=user.correo,
            expediente_id=expediente.id,
            # Mismo evento que la corrección de datos del proveedor (ya tiene
            # etiqueta en Auditoría); el detalle indica que es su cotización.
            evento="PROVEEDOR_ACTUALIZADO",
            entidad="PARTICIPANTE_EXPEDIENTE",
            entidad_id=str(participation.id),
            detalle=f"Cotización de {razon_social}: " + "; ".join(cambios) + ".",
            direccion_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            resultado="EXITOSO",
        ))
        db.commit()
    except ValueError as error:
        db.rollback()
        return _rechazar_formulario(
            request, eid, ancla, _mensaje_pdf_rechazado(error, "COTIZACION"),
            formulario, valores_previos, "archivo",
        )
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=_mensaje_error_tecnico("No fue posible registrar la cotización.", error),
        ) from error

    # Los PDF reemplazados se borran del disco solo después de confirmar.
    for ruta in archivos_reemplazados:
        try:
            if ruta.exists():
                ruta.unlink()
        except OSError as error:
            logger.warning("No se pudo borrar la cotización reemplazada %s: %s", ruta, error)

    flash(request, f"Cotización de {razon_social} guardada correctamente.")
    return RedirectResponse(f"/expedientes/{eid}#{ancla}", status_code=303)


_ESTADOS_ETAPA_EVALUACION = {"PENDIENTE_EVALUACION", "EN_EVALUACION", "PENDIENTE_CUADRO_COMPARATIVO"}


def _sincronizar_etapa_evaluacion(
    db: Session, expediente: Expediente, usuario_id: int
) -> None:
    """Pasa el expediente a «Pendiente de cuadro comparativo» (paso 4,
    Selección) cuando ya se evaluó con IA a todos los proveedores que tienen
    CV o documentos (y al menos a uno), y lo regresa a «Pendiente de
    evaluación» (paso 3) si luego se agrega un proveedor o un CV sin evaluar.
    Misma regla que la pestaña Selección de detalle.html. Solo con TDR (con
    EETT no hay evaluación por proveedor). No hace commit."""
    if expediente.estado not in _ESTADOS_ETAPA_EVALUACION:
        return
    db.flush()
    hay_tdr = db.scalar(
        select(Documento.id).where(
            Documento.expediente_id == expediente.id, Documento.tipo_documento == "TDR"
        )
    )
    if not hay_tdr:
        return
    participaciones = db.scalars(
        select(ParticipanteExpediente).where(ParticipanteExpediente.expediente_id == expediente.id)
    ).all()
    evaluados = set(db.scalars(
        select(Auditoria.entidad_id).where(
            Auditoria.expediente_id == expediente.id,
            Auditoria.evento == "EVALUACION_IA_EJECUTADA",
            Auditoria.entidad == "PARTICIPANTE_EXPEDIENTE",
        )
    ).all())
    proveedores_con_docs: set[int] = set()
    for documento in db.scalars(
        select(Documento).where(
            Documento.expediente_id == expediente.id,
            Documento.tipo_documento.in_(["CV", "DOC_POSTOR"]),
            Documento.proveedor_id.isnot(None),
        )
    ).all():
        if documento.tipo_documento == "CV" or _documento_postor_legible(documento):
            proveedores_con_docs.add(documento.proveedor_id)

    alguno_evaluado = any(str(p.id) in evaluados for p in participaciones)
    pendientes = [
        p for p in participaciones
        if str(p.id) not in evaluados and p.proveedor_id in proveedores_con_docs
    ]
    nuevo = (
        "PENDIENTE_CUADRO_COMPARATIVO"
        if alguno_evaluado and not pendientes
        else "PENDIENTE_EVALUACION"
    )
    if nuevo == expediente.estado or (
        nuevo == "PENDIENTE_EVALUACION" and expediente.estado == "EN_EVALUACION"
    ):
        return
    estado_anterior = expediente.estado
    expediente.estado = nuevo
    db.add(HistorialEstado(
        expediente_id=expediente.id,
        estado_anterior=estado_anterior,
        estado_nuevo=nuevo,
        comentario=(
            "Proveedores evaluados: pasa a la selección (cuadro comparativo)."
            if nuevo == "PENDIENTE_CUADRO_COMPARATIVO"
            else "Hay proveedores con CV o documentos sin evaluar: vuelve a la evaluación."
        ),
        usuario_id=usuario_id,
    ))

# Documentos que pertenecen a un proveedor: igual que el registro de
# proveedores, solo se admiten con el expediente ya aprobado.
_TIPOS_DOC_PROVEEDOR = {
    "CV", "COTIZACION", "FICHA_RUC", "RNP", "DECLARACION_JURADA", "CERTIFICADO",
    "FICHA_TECNICA", "CATALOGO",  # sustento técnico presentado por el proveedor
    "DOC_POSTOR",  # documentos libres del postor (CV, experiencia, brochure...)
}


# Etapa en que se registran, documentan y evalúan proveedores: después de la
# aprobación y antes de seleccionar al ganador.
_ESTADOS_PROVEEDORES_ABIERTOS = {
    "PENDIENTE_REGISTRO_PROVEEDORES",
    # Los mismos de _ESTADOS_SELECCIONABLES (definido más abajo).
    "PENDIENTE_EVALUACION", "EN_EVALUACION", "PENDIENTE_CUADRO_COMPARATIVO",
}
_ESTADOS_CERRADOS = {"ORDEN_NOTIFICADA", "CULMINADO", "CANCELADO"}


def _redirigir_si_no_aprobado(
    request: Request, expediente: Expediente, solo_contacto: bool = False
) -> Optional[RedirectResponse]:
    """Regla única del flujo de proveedores (la misma que aplica la vista):
    - Nada antes de que el expediente esté aprobado por todos los niveles.
    - Registrar, subir documentos y evaluar: solo hasta seleccionar al ganador.
    - Corregir el contacto (`solo_contacto`): hasta el cierre, porque el
      correo se usa al notificar la orden.
    Devuelve la redirección con el aviso, o None si se puede continuar."""
    estado = expediente.estado
    if estado == "CANCELADO":
        mensaje = "El expediente está cancelado: ya no se pueden gestionar proveedores."
    elif estado in _ESTADOS_SIN_COTIZACION:
        mensaje = (
            "Todavía no se pueden gestionar proveedores: el expediente debe "
            "estar aprobado por todos los niveles antes de cotizar."
        )
    elif solo_contacto:
        if estado not in _ESTADOS_CERRADOS:
            return None
        mensaje = "El expediente está cerrado: ya no se pueden modificar los proveedores."
    elif estado in _ESTADOS_PROVEEDORES_ABIERTOS:
        return None
    elif estado in _ESTADOS_CERRADOS:
        mensaje = "El expediente está cerrado: ya no se pueden modificar los proveedores ni sus documentos."
    else:
        mensaje = (
            "Ya se seleccionó al proveedor: no se pueden registrar, documentar "
            "ni evaluar más proveedores en este expediente."
        )
    flash(request, mensaje, "warning")
    # Antes de la aprobación (o si fue rechazado) la sección de proveedores
    # no se muestra: se vuelve a la de aprobación, que explica el estado.
    ancla = "#seccion-aprobacion" if estado in _ESTADOS_SIN_COTIZACION else "#seccion-proveedores"
    return RedirectResponse(f"/expedientes/{expediente.id}{ancla}", status_code=303)


# Lo escrito en un formulario del detalle que el servidor rechazó se guarda
# en la sesión. La sesión es una cookie firmada (el navegador descarta las
# de más de 4 KB, y con ella la sesión entera): el formulario guardado no
# pasa de este tamaño en JSON; si hace falta, se recortan los textos largos.
_FORM_PREVIO_MAX_JSON = 1500


def _rechazar_formulario(
    request: Request,
    eid: int,
    ancla: str,
    mensaje: str,
    formulario: Optional[str] = None,
    valores: Optional[dict[str, Any]] = None,
    campo_error: Optional[str] = None,
    nivel: str = "error",
) -> RedirectResponse:
    """Rechaza un formulario del detalle sin sacar al usuario a una página de
    error: muestra el aviso, vuelve al formulario (`ancla`) y, si se indica
    `formulario`, conserva lo escrito para precargarlo una sola vez (el
    detalle lo toma de la sesión y lo descarta). `campo_error` es el nombre
    del campo a marcar como inválido. Los archivos no se pueden conservar:
    el mensaje debe pedir que se vuelvan a adjuntar."""
    flash(request, mensaje, nivel)
    if formulario:
        previo = {
            "eid": eid,
            "formulario": formulario,
            "valores": {
                clave: "" if valor is None else str(valor)
                for clave, valor in (valores or {}).items()
            },
            "campo_error": campo_error,
            "error": mensaje[:300],
        }
        # Recorta el texto más largo hasta que quepa (o se rinde: mejor
        # perder lo escrito que la sesión).
        while len(json.dumps(previo)) > _FORM_PREVIO_MAX_JSON:
            clave_larga = max(previo["valores"], key=lambda k: len(previo["valores"][k]), default=None)
            if clave_larga is None or len(previo["valores"][clave_larga]) < 20:
                previo = None
                break
            texto = previo["valores"][clave_larga]
            previo["valores"][clave_larga] = texto[: len(texto) // 2]
            previo["recortado"] = True
        if previo is not None:
            request.session["form_previo"] = previo
    return RedirectResponse(f"/expedientes/{eid}#{ancla.lstrip('#')}", status_code=303)


def _monto_valido(texto: Optional[str]) -> Optional[float]:
    """"1,500.50" -> 1500.5; None si no es un número mayor a cero."""
    try:
        valor = float((texto or "").replace(",", "").strip())
    except ValueError:
        return None
    if valor != valor or valor <= 0 or valor >= 10 ** 16:  # NaN o fuera de DECIMAL(18,2)
        return None
    return round(valor, 2)


_TIPOS_ORDEN = {"ORDEN_DE_COMPRA", "ORDEN_DE_SERVICIO", "CONTRATO"}

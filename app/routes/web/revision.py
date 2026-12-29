"""Criterios, subsanaciones, envío a aprobación, revisión del aprobador y selección del proveedor."""

import html
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional

from fastapi import Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import permissions
from app.db import get_db
from app.flash import flash
from app.integrations.erp import (
    ERPConnectionError,
    ERPQueryError,
    get_formato_requerimiento,
    get_requirement_header,
)
from app.models import (
    Auditoria,
    CriterioEvaluacion,
    Documento,
    Expediente,
    HistorialEstado,
    Notificacion,
    ParticipanteExpediente,
    RevisionAprobador,
    SeleccionProveedor,
    Subsanacion,
    TdrFirmado,
    Usuario,
)
from app.services import save_pdf
from app.services.formato_requerimiento import construir_pdf as construir_pdf_formato_requerimiento
from app.services.pdf import save_pdf_bytes
from app.services import correccion_tdr_expediente as correccion_tdr
from app import template_filters
from app.routes.web.comun import (
    _estados_aprobacion,
    _get_or_create_user,
    _le_toca_aprobar,
    _mensaje_error_tecnico,
    _pasos_aprobacion,
    _requisitos_envio_aprobacion_db,
    logger,
    router,
    settings,
)
from app.routes.web.expediente import (
    _bloqueo_autoaprobacion,
    _documentos_revision,
    _enlace_portal,
    _estado_aprobacion_expediente,
    _ESTADOS_SELECCIONABLES,
    _mensaje_nivel_sin_aprobadores,
    _parse_evaluacion,
    _resultado_general_desde,
)
from app.routes.web.postulantes import (
    _mensaje_pdf_rechazado,
    _monto_valido,
    _rechazar_formulario,
)
from app.routes.web.evaluacion import (
    _correo_aviso_html,
    _personas_del_nivel,
    _redirigir_si_evaluacion_cerrada,
    _redirigir_si_recepcion_pendiente,
)
from app.routes.web.cotizaciones import (
    _enviar_aviso_registrado,
    _RESULTADOS_CRITERIO_VALIDOS,
)


# Decisión del formulario (verbo, lo que hace el aprobador) -> valor
# guardado en cm.RevisionAprobador (participio, lo que quedó decidido) y
# estado resultante del expediente (para APROBAR, solo cuando aprobó el
# último nivel; antes sigue en PENDIENTE_APROBACION).
_DECISIONES_APROBACION = {
    "APROBAR": ("APROBADO", "PENDIENTE_REGISTRO_PROVEEDORES"),
    "DEVOLVER_CON_OBSERVACIONES": ("DEVUELTO_CON_OBSERVACIONES", "PENDIENTE_ENVIO_APROBACION"),
    "RECHAZAR": ("RECHAZADO", "CANCELADO"),
}


def _documento_observado_para_criterio(
    db: Session, eid: int, criterio: CriterioEvaluacion
) -> Optional[Documento]:
    """Deduce a qué documento se refiere una subsanación según el criterio.

    TDR-CV: el CV del proveedor evaluado. EETT: la ficha técnica o el
    catálogo cargado. No requiere que el analista lo seleccione a mano.
    """
    if criterio.participante_expediente_id is not None:
        participation = db.get(ParticipanteExpediente, criterio.participante_expediente_id)
        if participation is None:
            return None
        return db.scalars(
            select(Documento)
            .where(
                Documento.expediente_id == eid,
                Documento.tipo_documento == "CV",
                Documento.proveedor_id == participation.proveedor_id,
            )
            .order_by(Documento.id.desc())
        ).first()

    return db.scalars(
        select(Documento)
        .where(
            Documento.expediente_id == eid,
            Documento.tipo_documento.in_(["FICHA_TECNICA", "CATALOGO"]),
        )
        .order_by(Documento.id.desc())
    ).first()


@router.post("/expedientes/{eid}/criterios/{cid}/resultado")
def update_criterio(
    eid: int,
    cid: int,
    request: Request,
    resultado: str = Form(...),
    observacion: Optional[str] = Form(None),
    plazo_subsanacion: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    """El analista corrige el resultado de un requisito evaluado por la IA.
    (La pantalla usa el guardado de todos los requisitos a la vez; esta ruta
    queda para un requisito suelto y aplica las mismas validaciones.)"""
    current_user = permissions.require_roles(request, db, permissions.ANALISTA)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if expediente.analista_responsable_id != current_user.id:
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")

    criterio = db.scalar(
        select(CriterioEvaluacion)
        .options(selectinload(CriterioEvaluacion.subsanacion))
        .where(
            CriterioEvaluacion.id == cid,
            CriterioEvaluacion.expediente_id == eid,
        )
    )
    if criterio is None:
        raise HTTPException(status_code=404, detail="Criterio no encontrado en este expediente.")

    bloqueo = _redirigir_si_evaluacion_cerrada(
        request, db, expediente,
        criterio.participante_expediente_id is not None, f"#criterio-{cid}",
    )
    if bloqueo is not None:
        return bloqueo

    # Se valida antes de modificar nada: con un dato faltante se vuelve al
    # criterio con un mensaje claro, sin guardar cambios a medias.
    error, _campo, resultado, plazo = _validar_resultado_criterio(
        criterio, resultado, observacion, plazo_subsanacion
    )
    if error:
        return _rechazar_formulario(request, eid, f"criterio-{cid}", error, nivel="warning")

    user = _get_or_create_user(db, request)
    _aplicar_resultado_criterio(db, request, eid, criterio, user, resultado, observacion, plazo)
    db.commit()

    flash(request, "Resultado del criterio actualizado.")
    return RedirectResponse(f"/expedientes/{eid}#criterio-{cid}", status_code=303)


def _validar_resultado_criterio(
    criterio: CriterioEvaluacion,
    resultado: Optional[str],
    observacion: Optional[str],
    plazo_texto: Optional[str],
) -> tuple[Optional[str], str, str, Optional[date]]:
    """(mensaje de error o None, campo con error, resultado normalizado,
    plazo) del resultado que el analista indica para un requisito.

    El plazo de subsanación no puede ser una fecha pasada, salvo que sea
    exactamente el que ya estaba guardado (volver a guardar un requisito
    con su plazo vencido no debe obligar a cambiarlo; la pantalla permite lo
    mismo)."""
    resultado = (resultado or "").strip().upper()
    if resultado not in _RESULTADOS_CRITERIO_VALIDOS:
        return (
            f"Seleccione un resultado válido para «{criterio.requisito}».",
            "resultado", resultado, None,
        )
    if resultado != "REQUIERE_SUBSANACION":
        return None, "", resultado, None

    if not observacion or not observacion.strip():
        return (
            f"Para solicitar la subsanación de «{criterio.requisito}» indique la "
            "observación: qué debe corregir o presentar el proveedor.",
            "observacion", resultado, None,
        )
    try:
        plazo = datetime.strptime((plazo_texto or "").strip(), "%Y-%m-%d").date()
    except ValueError:
        return (
            f"Para solicitar la subsanación de «{criterio.requisito}» indique el "
            "plazo (fecha límite) que tiene el proveedor para subsanar.",
            "plazo_subsanacion", resultado, None,
        )
    plazo_guardado = (
        criterio.subsanacion.plazo_subsanacion if criterio.subsanacion is not None else None
    )
    if plazo < date.today() and plazo != plazo_guardado:
        return (
            f"El plazo de subsanación de «{criterio.requisito}» no puede ser una "
            "fecha pasada. Indique hoy o una fecha posterior.",
            "plazo_subsanacion", resultado, None,
        )
    return None, "", resultado, plazo


def _aplicar_resultado_criterio(
    db: Session,
    request: Request,
    eid: int,
    criterio: CriterioEvaluacion,
    user: Usuario,
    resultado: str,
    observacion: Optional[str],
    plazo: Optional[date],
) -> bool:
    """Guarda el resultado ya validado de un requisito (y su subsanación).
    Devuelve False si no cambió nada (no se registra auditoría)."""
    observacion_limpia = (observacion or "").strip()
    subsanacion = criterio.subsanacion
    sin_cambios = criterio.resultado == resultado and (
        resultado != "REQUIERE_SUBSANACION"
        or (
            subsanacion is not None
            and (subsanacion.observacion or "") == observacion_limpia
            and subsanacion.plazo_subsanacion == plazo
        )
    )
    if sin_cambios:
        return False

    criterio.resultado = resultado
    criterio.fuente = "ANALISTA"
    criterio.actualizado_por_id = user.id
    criterio.fecha_modificacion = datetime.now()

    if resultado == "REQUIERE_SUBSANACION":
        if subsanacion is not None:
            subsanacion.observacion = observacion_limpia
            subsanacion.plazo_subsanacion = plazo
        else:
            documento_observado = _documento_observado_para_criterio(db, eid, criterio)
            db.add(Subsanacion(
                criterio_evaluacion_id=criterio.id,
                documento_observado_id=documento_observado.id if documento_observado else None,
                observacion=observacion_limpia,
                plazo_subsanacion=plazo,
                solicitado_por_id=user.id,
            ))

    db.add(Auditoria(
        usuario_id=user.id,
        usuario_correo=user.correo,
        expediente_id=eid,
        evento="CRITERIO_ACTUALIZADO",
        entidad="CRITERIO_EVALUACION",
        entidad_id=str(criterio.id),
        detalle=(
            f"Resultado de «{criterio.requisito}» cambiado a "
            f"{_ETIQUETAS_RESULTADO_CRITERIO.get(resultado, resultado)} por el analista."
        ),
        direccion_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        resultado="EXITOSO",
    ))
    return True


_ETIQUETAS_RESULTADO_CRITERIO = {
    "CUMPLE": "Cumple",
    "NO_CUMPLE": "No cumple",
    "NO_ACREDITADO": "No acreditado",
    "REQUIERE_SUBSANACION": "Requiere subsanación",
}


@router.post("/expedientes/{eid}/criterios/resultados")
async def update_criterios(eid: int, request: Request, db: Session = Depends(get_db)):
    """Guarda de una vez la evaluación de todos los requisitos de un
    proveedor (o de la evaluación general). Valida todo antes de guardar:
    si un requisito tiene un dato faltante no se guarda ninguno y se vuelve
    al formulario con lo escrito.

    Campos: `criterio_id` (repetido) y, por cada id N, `resultado_N`,
    `observacion_N` y `plazo_subsanacion_N`."""
    current_user = permissions.require_roles(request, db, permissions.ANALISTA)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if expediente.analista_responsable_id != current_user.id:
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")

    formulario = await request.form()
    try:
        ids = list(dict.fromkeys(int(valor) for valor in formulario.getlist("criterio_id")))
    except ValueError:
        raise HTTPException(status_code=400, detail="Requisito no válido.")
    if not ids:
        flash(request, "No hay requisitos que guardar.", "warning")
        return RedirectResponse(f"/expedientes/{eid}", status_code=303)

    criterios = db.scalars(
        select(CriterioEvaluacion)
        .options(selectinload(CriterioEvaluacion.subsanacion))
        .where(
            CriterioEvaluacion.id.in_(ids),
            CriterioEvaluacion.expediente_id == eid,
        )
    ).all()
    por_id = {criterio.id: criterio for criterio in criterios}
    if len(por_id) != len(ids):
        raise HTTPException(status_code=404, detail="Criterio no encontrado en este expediente.")
    participantes = {criterio.participante_expediente_id for criterio in criterios}
    if len(participantes) != 1:
        raise HTTPException(status_code=400, detail="Los requisitos deben ser de una misma evaluación.")
    participante_id = next(iter(participantes))

    # Mismo formulario y ancla que la tarjeta del proveedor o la evaluación general.
    grupo = f"proveedor-{participante_id}" if participante_id is not None else "general"
    ancla = f"proveedor-{participante_id}" if participante_id is not None else "seccion-documentos"

    bloqueo = _redirigir_si_evaluacion_cerrada(
        request, db, expediente, participante_id is not None, f"#{ancla}"
    )
    if bloqueo is not None:
        return bloqueo

    valores_previos: dict[str, Any] = {}
    for cid in ids:
        for campo in ("resultado", "observacion", "plazo_subsanacion"):
            valores_previos[f"{campo}_{cid}"] = formulario.get(f"{campo}_{cid}")

    validados: list[tuple[CriterioEvaluacion, str, Optional[str], Optional[date]]] = []
    for cid in ids:
        criterio = por_id[cid]
        observacion = formulario.get(f"observacion_{cid}")
        error, campo, resultado, plazo = _validar_resultado_criterio(
            criterio,
            formulario.get(f"resultado_{cid}"),
            observacion,
            formulario.get(f"plazo_subsanacion_{cid}"),
        )
        if error:
            campo_error = f"{campo}_{cid}"
            return _rechazar_formulario(
                request, eid, f"criterio-{cid}",
                f"{error} No se guardó ningún cambio de esta evaluación.",
                f"criterios-{grupo}", valores_previos, campo_error, nivel="warning",
            )
        validados.append((criterio, resultado, observacion, plazo))

    user = _get_or_create_user(db, request)
    cambiados = sum(
        1 for criterio, resultado, observacion, plazo in validados
        if _aplicar_resultado_criterio(
            db, request, eid, criterio, user, resultado, observacion, plazo
        )
    )
    db.commit()

    if cambiados:
        flash(
            request,
            "Evaluación guardada: "
            + (f"{cambiados} requisitos actualizados." if cambiados != 1 else "1 requisito actualizado."),
        )
    else:
        flash(request, "No había cambios que guardar en la evaluación.", "info")
    return RedirectResponse(f"/expedientes/{eid}#{ancla}", status_code=303)


@router.post("/expedientes/{eid}/subsanaciones/{sid}/resolver")
def resolve_subsanacion(
    eid: int,
    sid: int,
    request: Request,
    resultado_revision: str = Form(""),
    observacion_revision: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
):
    """Cierra una subsanación: registra el documento corregido (si lo hay) y el resultado."""
    current_user = permissions.require_roles(request, db, permissions.ANALISTA)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if expediente.analista_responsable_id != current_user.id:
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")

    subsanacion = db.scalar(
        select(Subsanacion)
        .options(selectinload(Subsanacion.criterio))
        .where(Subsanacion.id == sid)
    )
    if subsanacion is None or subsanacion.criterio.expediente_id != eid:
        raise HTTPException(status_code=404, detail="Subsanación no encontrada en este expediente.")

    ancla = f"criterio-{subsanacion.criterio_evaluacion_id}"
    bloqueo = _redirigir_si_evaluacion_cerrada(
        request, db, expediente,
        subsanacion.criterio.participante_expediente_id is not None, f"#{ancla}",
    )
    if bloqueo is not None:
        return bloqueo
    if subsanacion.resultado_revision:
        flash(request, "Esta subsanación ya fue cerrada; no se puede modificar.", "warning")
        return RedirectResponse(f"/expedientes/{eid}#{ancla}", status_code=303)

    hay_archivo = file is not None and bool(file.filename)
    aviso_archivo = " Vuelva a adjuntar el documento subsanado." if hay_archivo else ""
    resultado_revision = resultado_revision.strip().upper()
    if resultado_revision not in {"CUMPLE", "NO_CUMPLE", "NO_ACREDITADO"}:
        return _rechazar_formulario(
            request, eid, ancla,
            "Seleccione el resultado de la revisión de la subsanación." + aviso_archivo,
            f"subsanacion-{sid}", {"observacion_revision": observacion_revision},
            "resultado_revision",
        )
    if hay_archivo and not file.filename.lower().endswith(".pdf"):
        return _rechazar_formulario(
            request, eid, ancla,
            "Solo se permiten archivos PDF. Vuelva a adjuntar el documento subsanado en formato PDF.",
            f"subsanacion-{sid}",
            {"observacion_revision": observacion_revision, "resultado_revision": resultado_revision},
            "archivo",
        )

    user = _get_or_create_user(db, request)

    try:
        proveedor_id_observado: Optional[int] = None
        if subsanacion.criterio.participante_expediente_id is not None:
            participation_observada = db.get(
                ParticipanteExpediente, subsanacion.criterio.participante_expediente_id
            )
            if participation_observada is not None:
                proveedor_id_observado = participation_observada.proveedor_id

        if hay_archivo:
            file_path, file_hash, pages = save_pdf(file, expediente.codigo, "SUBSANACION", fecha_expediente=expediente.fecha_creacion)
            saved_path = Path(file_path)
            documento_subsanado = Documento(
                expediente_id=eid,
                proveedor_id=proveedor_id_observado,
                tipo_documento="SUBSANACION",
                nombre_archivo=file.filename,
                url_archivo=str(file_path),
                hash_sha256=file_hash,
                mime_type=file.content_type or "application/pdf",
                tamano_bytes=saved_path.stat().st_size if saved_path.exists() else None,
                estado_documento="VIGENTE",
                cargado_por_id=user.id,
            )
            db.add(documento_subsanado)
            db.flush()
            subsanacion.documento_subsanado_id = documento_subsanado.id

        subsanacion.resultado_revision = resultado_revision
        subsanacion.observacion_revision = (
            observacion_revision.strip() if observacion_revision else None
        )
        subsanacion.revisado_por_id = user.id
        subsanacion.fecha_revision = datetime.now()

        criterio = subsanacion.criterio
        criterio.resultado = resultado_revision
        criterio.fuente = "ANALISTA"
        criterio.actualizado_por_id = user.id
        criterio.fecha_modificacion = datetime.now()

        db.add(Auditoria(
            usuario_id=user.id,
            usuario_correo=user.correo,
            expediente_id=eid,
            evento="SUBSANACION_RESUELTA",
            entidad="CRITERIO_EVALUACION",
            entidad_id=str(criterio.id),
            detalle=(
                f"Subsanación de «{criterio.requisito}» resuelta como "
                f"{_ETIQUETAS_RESULTADO_CRITERIO.get(resultado_revision, resultado_revision)}."
            ),
            direccion_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            resultado="EXITOSO",
        ))
        db.commit()
    except ValueError as error:
        db.rollback()
        return _rechazar_formulario(
            request, eid, ancla, _mensaje_pdf_rechazado(error, "SUBSANACION"),
            f"subsanacion-{sid}",
            {"observacion_revision": observacion_revision, "resultado_revision": resultado_revision},
            "archivo",
        )
    except HTTPException:
        db.rollback()
        raise
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=_mensaje_error_tecnico("No fue posible resolver la subsanación.", error),
        ) from error

    flash(request, "Subsanación resuelta.")
    return RedirectResponse(
        f"/expedientes/{eid}#criterio-{subsanacion.criterio_evaluacion_id}", status_code=303
    )


@router.post("/expedientes/{eid}/corregir-tdr")
def iniciar_correccion_tdr(eid: int, request: Request, db: Session = Depends(get_db)):
    """El analista deriva al área una nueva versión del TDR/EETT observado."""
    usuario = permissions.require_login(request, db)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(404, "Expediente no encontrado.")
    from app.services import devolucion_expediente
    if not (expediente.analista_responsable_id == usuario.id
            and permissions.ANALISTA in permissions.get_role_codes(usuario)) and not devolucion_expediente.puede_atender(db, expediente, usuario):
        raise HTTPException(403, "Solo el remitente del expediente o el analista responsable puede solicitar la corrección.")
    ultima = db.scalar(select(RevisionAprobador).where(
        RevisionAprobador.expediente_id == eid,
        RevisionAprobador.etapa == "EXPEDIENTE",
    ).order_by(RevisionAprobador.id.desc()).limit(1))
    if expediente.estado != "PENDIENTE_ENVIO_APROBACION" or not ultima or ultima.decision != "DEVUELTO_CON_OBSERVACIONES":
        raise HTTPException(409, "No hay una observación vigente que permita corregir el TDR/EETT.")
    original = db.scalar(select(TdrFirmado).where(TdrFirmado.expediente_id == eid))
    if original is None:
        raise HTTPException(409, "El expediente no tiene un TDR/EETT firmado vinculado.")
    existente = correccion_tdr.pendiente(db, original)
    if existente:
        flash(request, f"Ya está en curso la corrección de {correccion_tdr.codigo_visible(db, existente)}.", "info")
        return RedirectResponse(f"/expedientes/{eid}#seccion-aprobacion", status_code=303)
    nuevo = correccion_tdr.crear(db, original, usuario, ultima.id, ultima.observaciones or "")
    db.add(Notificacion(
        usuario_id=nuevo.cargado_por_id,
        titulo=f"Corregir {original.codigo}"[:200],
        mensaje=f"El expediente {expediente.codigo} fue devuelto. Prepare una nueva versión, solicite su revisión y complete las firmas. Observación: {ultima.observaciones or ''}"[:1000],
        url=(f"/documentos-tecnicos/{nuevo.id}/editar" if nuevo.datos_json else f"/tdr-eett/{nuevo.id}"),
        tipo="warning", leida=False,
    ))
    db.add(HistorialEstado(
        expediente_id=eid, estado_anterior=expediente.estado,
        estado_nuevo=expediente.estado,
        comentario=f"El analista solicitó una nueva versión de {original.codigo}. El área debe corregirla, enviarla a revisión y firmarla antes de reenviar el expediente.",
        usuario_id=usuario.id,
    ))
    db.add(Auditoria(
        usuario_id=usuario.id, usuario_correo=usuario.correo, expediente_id=eid,
        evento="TDR_CORRECCION_SOLICITADA", entidad="TDR_FIRMADO", entidad_id=str(nuevo.id),
        detalle=f"Corrección {nuevo.codigo} de {original.codigo}; observación: {ultima.observaciones or ''}",
        resultado="EXITOSO",
    ))
    db.commit()
    flash(request, f"Corrección de {correccion_tdr.codigo_visible(db, nuevo)} abierta. El área usuaria debe preparar una nueva versión y enviarla a revisión.")
    return RedirectResponse(f"/expedientes/{eid}#seccion-aprobacion", status_code=303)


@router.post("/expedientes/{eid}/enviar-aprobacion")
async def send_to_approval(
    eid: int,
    request: Request,
    respuesta_observacion: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    """El analista asignado o el área usuaria inicia la aprobación escalonada."""
    from app.services import expedientes_area
    current_user = permissions.require_login(request, db)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if not expedientes_area.puede_enviar_aprobacion(current_user, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    if expediente.estado != "PENDIENTE_ENVIO_APROBACION":
        flash(request, "El expediente ya fue enviado a aprobación o no está en un estado válido para hacerlo.", "warning")
        return RedirectResponse(f"/expedientes/{eid}", status_code=303)

    original = db.scalar(select(TdrFirmado).where(TdrFirmado.expediente_id == eid))
    correccion_pendiente = correccion_tdr.pendiente(db, original)
    if correccion_pendiente:
        flash(request, f"Espere a que la nueva versión de {correccion_tdr.codigo_visible(db, correccion_pendiente)} termine su revisión y firma antes de reenviar el expediente.", "warning")
        return RedirectResponse(f"/expedientes/{eid}#seccion-aprobacion", status_code=303)

    ultima_decision = db.scalar(
        select(RevisionAprobador)
        .where(
            RevisionAprobador.expediente_id == eid,
            RevisionAprobador.etapa == "EXPEDIENTE",
        )
        .order_by(RevisionAprobador.id.desc())
        .limit(1)
    )
    devuelto = bool(ultima_decision and ultima_decision.decision == "DEVUELTO_CON_OBSERVACIONES")
    respuesta = (respuesta_observacion or "").strip()
    if devuelto and not respuesta:
        flash(request, "Explique qué subsanó o aclare la observación antes de volver a enviar.", "warning")
        return RedirectResponse(f"/expedientes/{eid}#seccion-aprobacion", status_code=303)
    if len(respuesta) > 2000:
        flash(request, "La respuesta a las observaciones no puede superar 2000 caracteres.", "warning")
        return RedirectResponse(f"/expedientes/{eid}#seccion-aprobacion", status_code=303)

    # El documento técnico es obligatorio; ambos anexos son opcionales.
    # Misma regla que el detalle y que la decisión del aprobador (solo
    # cuentan los documentos con archivo).
    requisitos_envio = _requisitos_envio_aprobacion_db(db, eid, expediente)
    formato_requerimiento = next(
        item for item in requisitos_envio
        if item["codigo"] == "formato_requerimiento"
    )
    if not formato_requerimiento["cumple"]:
        flash(
            request,
            "No se puede enviar a aprobación. " + formato_requerimiento["aviso"],
            "warning",
        )
        return RedirectResponse(f"/expedientes/{eid}#seccion-aprobacion", status_code=303)

    faltan = [
        item["falta"]
        for item in requisitos_envio
        if item["codigo"] != "formato_requerimiento" and not item["cumple"]
    ]
    if faltan:
        flash(
            request,
            "No se puede enviar a aprobación: falta " + " y ".join(faltan)
            + (". Adjúntelos" if len(faltan) > 1 else ". Adjúntelo")
            + " en la pestaña Resumen y documentos.",
            "warning",
        )
        return RedirectResponse(f"/expedientes/{eid}#seccion-documentos", status_code=303)

    niveles = _pasos_aprobacion(db)
    if not niveles:
        flash(
            request,
            "No hay aprobadores configurados. Un administrador debe configurar al menos "
            "un rol con personas activas en Aprobación del expediente, dentro de Flujos de aprobación.",
            "warning",
        )
        return RedirectResponse(f"/expedientes/{eid}", status_code=303)

    # La ruta debe contar con integrantes activos en todos sus niveles.
    aprobacion_previa = _estados_aprobacion(db, [eid], niveles)[eid]
    aviso_bloqueo = _mensaje_nivel_sin_aprobadores(aprobacion_previa)
    if aviso_bloqueo:
        flash(
            request,
            f"No se puede enviar a aprobación. {aviso_bloqueo} "
            "Comuníquese con el administrador del sistema.",
            "error",
        )
        return RedirectResponse(f"/expedientes/{eid}#seccion-aprobacion", status_code=303)

    try:
        formato = get_formato_requerimiento(
            expediente.requisicion_numero, expediente.compania_socio
        )
        firmantes = (formato or {}).get("firmantes") or []
        if len(firmantes) < 3 or any(
            not firmante.get("nombre") or not firmante.get("fecha")
            for firmante in firmantes[:3]
        ):
            flash(
                request,
                "No se puede enviar a aprobación: el formato del requerimiento no "
                "contiene las tres firmas completas. Complete el formato en ERP "
                "Spring o SAFNET y vuelva a intentar.",
                "warning",
            )
            return RedirectResponse(f"/expedientes/{eid}#seccion-aprobacion", status_code=303)
        contenido_formato = construir_pdf_formato_requerimiento(formato)
        ruta_formato, hash_formato, _ = save_pdf_bytes(
            contenido_formato, expediente.codigo, "formato_requerimiento", fecha_expediente=expediente.fecha_creacion
        )
    except (ERPConnectionError, ERPQueryError) as error:
        flash(
            request,
            _mensaje_error_tecnico(
                "No se pudo generar y archivar el formato de requerimiento.", error
            ),
            "warning",
        )
        return RedirectResponse(f"/expedientes/{eid}#seccion-aprobacion", status_code=303)
    except Exception as error:
        flash(
            request,
            _mensaje_error_tecnico(
                "No se pudo generar y archivar el formato de requerimiento.", error
            ),
            "warning",
        )
        return RedirectResponse(f"/expedientes/{eid}#seccion-aprobacion", status_code=303)

    anteriores = db.scalars(
        select(Documento).where(
            Documento.expediente_id == eid,
            Documento.tipo_documento == "FORMATO_REQUERIMIENTO",
            Documento.estado_documento == "VIGENTE",
        )
    ).all()
    for anterior in anteriores:
        anterior.estado_documento = "ARCHIVADO"
    db.add(Documento(
        expediente_id=eid,
        tipo_documento="FORMATO_REQUERIMIENTO",
        nombre_archivo=f"Requerimiento_{expediente.requisicion_numero}.pdf",
        url_archivo=ruta_formato,
        hash_sha256=hash_formato,
        mime_type="application/pdf",
        tamano_bytes=len(contenido_formato),
        descripcion="Copia del formato al enviar a aprobación.",
        estado_documento="VIGENTE",
        cargado_por_id=current_user.id,
    ))

    estado_anterior = expediente.estado
    expediente.estado = "PENDIENTE_APROBACION"
    expediente.modificado_por_id = current_user.id
    expediente.fecha_modificacion = datetime.now()

    texto_niveles = "1 nivel" if len(niveles) == 1 else f"{len(niveles)} niveles"
    db.add(HistorialEstado(
        expediente_id=expediente.id,
        estado_anterior=estado_anterior,
        estado_nuevo=expediente.estado,
        comentario=(
            f"{'El analista' if permissions.ANALISTA in permissions.get_role_codes(current_user) else 'El área usuaria'} {'volvió a enviar' if devuelto else 'envió'} el expediente "
            f"a aprobación ({texto_niveles})."
            + (f" Respuesta a la observación: {respuesta}" if devuelto else "")
        ),
        usuario_id=current_user.id,
    ))
    db.add(Auditoria(
        usuario_id=current_user.id,
        usuario_correo=current_user.correo,
        expediente_id=expediente.id,
        evento="EXPEDIENTE_ENVIADO_APROBACION",
        entidad="EXPEDIENTE",
        entidad_id=str(expediente.id),
        detalle=f"Expediente enviado a aprobación escalonada ({texto_niveles}).",
        direccion_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        resultado="EXITOSO",
    ))
    db.commit()

    nivel_1 = aprobacion_previa["nivel_actual"] or niveles[0][0]
    personas = _personas_del_nivel(aprobacion_previa, nivel_1)
    aviso = await _avisar_nivel(db, request, expediente, nivel_1, personas, current_user, respuesta if devuelto else "")

    flash(request, "Expediente enviado a aprobación.")
    _flash_resultado_correo(request, aviso, f"los aprobadores del nivel {nivel_1}")
    return RedirectResponse(f"/expedientes/{eid}#seccion-aprobacion", status_code=303)


def _nombres(personas: list[Usuario]) -> str:
    return ", ".join(p.nombre_completo or p.correo for p in personas) or "los destinatarios"


def _flash_resultado_correo(
    request: Request, aviso: tuple[Optional[bool], str], descripcion: str
) -> None:
    """Flash veraz sobre el correo de aviso: enviado, fallido o sin correo.
    `aviso` es (resultado del envío, nombres de los destinatarios)."""
    enviado, nombres = aviso
    if enviado:
        flash(request, f"Se avisó por correo a {descripcion} ({nombres}).", "info")
    elif enviado is None:
        flash(
            request,
            f"No se envió correo de aviso porque no hay un correo registrado para "
            f"{descripcion}. Avise por otro medio.",
            "warning",
        )
    else:
        flash(
            request,
            f"No se pudo enviar el correo de aviso; avise manualmente a {descripcion} "
            f"({nombres}).",
            "warning",
        )


async def _avisar_nivel(
    db: Session,
    request: Request,
    expediente: Expediente,
    nivel: int,
    personas: list[Usuario],
    remitente: Usuario,
    respuesta_subsanacion: str = "",
) -> tuple[Optional[bool], str]:
    """Correo a los aprobadores del nivel al que le toca decidir.
    Devuelve (enviado, nombres) para el mensaje al usuario."""
    correos = [p.correo for p in personas if p.correo]
    codigo = html.escape(expediente.codigo)
    cuerpo = _correo_aviso_html(
        "Expediente pendiente de su aprobación",
        [
            f"El expediente <b>{codigo}</b> espera su aprobación "
            f"(nivel {nivel}).",
            *([f"Respuesta del analista a las observaciones: <i>{html.escape(respuesta_subsanacion)}</i>"] if respuesta_subsanacion else []),
            "Revíselo y registre su decisión: aprobar, devolver con observaciones o rechazar. "
            "Cuando todos los niveles lo aprueben, el analista podrá cotizar con los proveedores.",
        ],
        "Revisar y decidir",
        f"{settings.app_base_url}/expedientes/{expediente.id}/revision",
        tipo="info",
        etiqueta=f"Aprobación nivel {nivel}",
    tipo_correo="expediente_aprobacion")
    enviado = await _enviar_aviso_registrado(
        db, request, remitente, expediente.id, correos,
        f"[Contratos Menores] Aprobación pendiente (nivel {nivel}) — {expediente.codigo}",
        cuerpo,
        f"Aviso de aprobación pendiente al nivel {nivel}",
    )
    return enviado, _nombres(personas)


@router.post("/expedientes/{eid}/decision-aprobacion")
async def registrar_decision_aprobacion(
    eid: int,
    request: Request,
    decision: str = Form(...),
    observaciones: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    """Un aprobador del nivel en curso aprueba, devuelve o rechaza el expediente.

    La aprobación es escalonada: solo decide quien está en el nivel en curso.
    Cuando todas las personas de ese nivel aprueban, se avisa al siguiente;
    cuando aprueba el último nivel, el expediente queda listo para cotizar.
    Una devolución o un rechazo detienen el proceso de inmediato; tras una
    devolución, el analista corrige y la aprobación reinicia desde el nivel 1.
    """
    current_user = permissions.require_login(request, db)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if expediente.estado != "PENDIENTE_APROBACION":
        flash(request, "Este expediente no está pendiente de aprobación.", "warning")
        return RedirectResponse(f"/expedientes/{eid}/revision", status_code=303)

    decision = decision.strip().upper()
    if decision not in _DECISIONES_APROBACION:
        raise HTTPException(status_code=400, detail="Decisión no válida.")

    observaciones = observaciones.strip() if observaciones and observaciones.strip() else None
    if decision != "APROBAR" and not observaciones:
        # Se conserva la opción elegida para que no tenga que volver a marcarla.
        request.session[f"revision_borrador_{eid}"] = {"decision": decision, "observaciones": ""}
        flash(request, "Indique la observación para devolver o rechazar el expediente (no puede quedar en blanco).", "warning")
        return RedirectResponse(f"/expedientes/{eid}/revision#decision-form", status_code=303)

    aprobacion = _estado_aprobacion_expediente(db, eid)
    nivel_actual = aprobacion["nivel_actual"]
    bloqueado, motivo_bloqueo = _bloqueo_autoaprobacion(expediente, aprobacion, current_user.id)
    if bloqueado:
        flash(request, motivo_bloqueo, "warning")
        return RedirectResponse(f"/expedientes/{eid}/revision", status_code=303)
    if not _le_toca_aprobar(aprobacion, current_user.id):
        flash(
            request,
            "No le corresponde decidir en este momento: el expediente está en el "
            f"nivel {nivel_actual} de aprobación o usted ya registró su aprobación.",
            "warning",
        )
        return RedirectResponse(f"/expedientes/{eid}/revision", status_code=303)

    # No se aprueba sin los documentos obligatorios (misma regla que muestra
    # la vista de revisión): solo cabe devolverlo o rechazarlo.
    if decision == "APROBAR":
        faltan = [
            d["titulo"] for d in _documentos_revision(db, expediente)
            if d["obligatorio"] and not d["url"]
        ]
        if faltan:
            request.session[f"revision_borrador_{eid}"] = {
                "decision": "", "observaciones": observaciones or "",
            }
            flash(
                request,
                "No puede aprobar: falta " + ", ".join(faltan)
                + ". Devuelva el expediente al analista para que lo adjunte.",
                "warning",
            )
            return RedirectResponse(f"/expedientes/{eid}/revision#decision-form", status_code=303)

    decision_guardada, estado_destino = _DECISIONES_APROBACION[decision]
    estado_anterior = expediente.estado
    correo_para_analista: Optional[tuple[str, str]] = None  # (asunto, cuerpo_html)
    siguiente_nivel: Optional[tuple[int, list[Usuario]]] = None

    db.add(RevisionAprobador(
        expediente_id=expediente.id,
        decision=decision_guardada,
        etapa="EXPEDIENTE",
        nivel=nivel_actual,
        observaciones=observaciones,
        estado_expediente_anterior=estado_anterior,
        aprobador_id=current_user.id,
    ))
    db.flush()

    nombre_aprobador = current_user.nombre_completo or current_user.correo
    # Todo texto escrito por usuarios se escapa antes de ir al HTML del correo.
    codigo_html = html.escape(expediente.codigo)
    aprobador_html = html.escape(nombre_aprobador)
    observaciones_html = html.escape(observaciones or "")

    if decision_guardada == "APROBADO":
        nueva = _estado_aprobacion_expediente(db, eid)
        if nueva["completa"]:
            expediente.estado = estado_destino
            expediente.modificado_por_id = current_user.id
            expediente.fecha_modificacion = datetime.now()
            db.add(HistorialEstado(
                expediente_id=expediente.id,
                estado_anterior=estado_anterior,
                estado_nuevo=expediente.estado,
                comentario=(
                    "Aprobado por el único nivel. Ya se puede cotizar." if nueva["total_niveles"] == 1
                    else f"Aprobado por los {nueva['total_niveles']} niveles. Ya se puede cotizar."
                ) + (f" Observación: {observaciones}" if observaciones else ""),
                usuario_id=current_user.id,
            ))
            mensaje = "Aprobación registrada. Aprobaron todos los niveles: el analista ya puede cotizar."
            correo_para_analista = (
                f"[Contratos Menores] Expediente aprobado — {expediente.codigo}",
                _correo_aviso_html(
                    "Expediente aprobado",
                    [
                        f"El expediente <b>{codigo_html}</b> fue aprobado por todos los niveles.",
                        "Ya puede registrar a los proveedores y cotizar.",
                    ],
                    "Ir al expediente",
                    f"{settings.app_base_url}/expedientes/{eid}",
                    tipo="success",
                    etiqueta="Aprobado",
                tipo_correo="expediente_aprobado"),
            )
        elif nueva["nivel_actual"] != nivel_actual:
            # Este nivel quedó completo: le toca al siguiente.
            siguiente_nivel = (
                nueva["nivel_actual"],
                _personas_del_nivel(nueva, nueva["nivel_actual"]),
            )
            db.add(HistorialEstado(
                expediente_id=expediente.id,
                estado_anterior=estado_anterior,
                estado_nuevo=expediente.estado,
                comentario=f"Nivel {nivel_actual} aprobado. Pasa al nivel {nueva['nivel_actual']}."
                + (f" Observación: {observaciones}" if observaciones else ""),
                usuario_id=current_user.id,
            ))
            mensaje = (
                f"Aprobación registrada. El nivel {nivel_actual} quedó completo; "
                f"ahora le toca decidir al nivel {nueva['nivel_actual']}."
            )
        else:
            mensaje = f"Aprobación registrada. Falta que aprueben las demás personas del nivel {nivel_actual}."
    else:
        expediente.estado = estado_destino
        expediente.modificado_por_id = current_user.id
        expediente.fecha_modificacion = datetime.now()
        if decision_guardada == "RECHAZADO":
            expediente.fecha_cierre = datetime.now()

        # En lenguaje de usuario (el Historial lo muestra tal cual).
        verbo = (
            "devolvió el expediente con observaciones" if decision_guardada == "DEVUELTO_CON_OBSERVACIONES"
            else "rechazó el expediente"
        )
        db.add(HistorialEstado(
            expediente_id=expediente.id,
            estado_anterior=estado_anterior,
            estado_nuevo=expediente.estado,
            comentario=f"Nivel {nivel_actual} — {nombre_aprobador} {verbo}: {observaciones}",
            usuario_id=current_user.id,
        ))

        if decision_guardada == "DEVUELTO_CON_OBSERVACIONES":
            mensaje = "Expediente devuelto con observaciones al usuario que lo envió a aprobación."
            correo_para_analista = (
                f"[Contratos Menores] Observaciones en {expediente.codigo}",
                _correo_aviso_html(
                    "Su expediente fue devuelto con observaciones",
                    [
                        f"{aprobador_html} (nivel {nivel_actual}) devolvió el expediente "
                        f"<b>{codigo_html}</b> con la siguiente observación:",
                        f"<i>{observaciones_html}</i>",
                        "Corrija lo indicado y vuelva a enviarlo a aprobación; empezará otra vez desde el nivel 1.",
                    ],
                    "Ver expediente",
                    f"{settings.app_base_url}/expedientes/{eid}",
                    tipo="warning",
                    etiqueta="Devuelto con observaciones",
                tipo_correo="expediente_observado"),
            )
        else:
            mensaje = "Expediente rechazado y cerrado."
            correo_para_analista = (
                f"[Contratos Menores] Expediente rechazado — {expediente.codigo}",
                _correo_aviso_html(
                    "Su expediente fue rechazado",
                    [
                        f"{aprobador_html} (nivel {nivel_actual}) rechazó el expediente "
                        f"<b>{codigo_html}</b>:",
                        f"<i>{observaciones_html}</i>",
                        "El expediente queda cerrado (CANCELADO).",
                    ],
                    "Ver expediente",
                    f"{settings.app_base_url}/expedientes/{eid}",
                    tipo="danger",
                    etiqueta="Rechazado",
                tipo_correo="expediente_rechazado"),
            )

    db.add(Auditoria(
        usuario_id=current_user.id,
        usuario_correo=current_user.correo,
        expediente_id=expediente.id,
        evento="APROBACION_EXPEDIENTE_REGISTRADA",
        entidad="EXPEDIENTE",
        entidad_id=str(expediente.id),
        detalle=f"Nivel {nivel_actual}: {decision_guardada}."
        + (f" Observación: {observaciones}" if observaciones else ""),
        direccion_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        resultado="EXITOSO",
    ))
    db.commit()

    flash(request, f"{expediente.codigo}: {mensaje}")
    if siguiente_nivel:
        aviso = await _avisar_nivel(
            db, request, expediente, siguiente_nivel[0], siguiente_nivel[1], current_user
        )
        _flash_resultado_correo(
            request, aviso, f"los aprobadores del nivel {siguiente_nivel[0]}"
        )
    from app.services import devolucion_expediente
    destinatario = (devolucion_expediente.destinatario(db, eid)
                    if decision_guardada == "DEVUELTO_CON_OBSERVACIONES"
                    else expediente.analista_responsable)
    if correo_para_analista and destinatario:
        asunto, cuerpo = correo_para_analista
        enviado = await _enviar_aviso_registrado(
            db, request, current_user, expediente.id, [destinatario.correo],
            asunto, cuerpo, f"Aviso de decisión: {decision_guardada}",
        )
        _flash_resultado_correo(
            request,
            (enviado, destinatario.nombre_completo or destinatario.correo),
            "el usuario que envió el expediente" if decision_guardada == "DEVUELTO_CON_OBSERVACIONES" else "el analista responsable",
        )

    # Vuelve a la bandeja: si quedan expedientes por decidir, ahí aparecen.
    return RedirectResponse("/aprobaciones", status_code=303)


@router.post("/expedientes/{eid}/seleccion-proveedor")
async def select_provider(
    eid: int,
    request: Request,
    participante_expediente_id: str = Form(""),
    monto_seleccionado: str = Form(""),
    sustento_seleccion: str = Form(""),
    db: Session = Depends(get_db),
):
    """El analista formaliza al proveedor ganador después de cotizar.

    No requiere otra aprobación: la aprobación escalonada se hizo sobre el
    expediente antes de cotizar. Se registra como aprobador al último nivel
    que aprobó el expediente. Los demás proveedores quedan como "No
    seleccionado" y, si fueron invitados por el portal, reciben un correo
    corto de agradecimiento.
    """
    current_user = permissions.require_roles(request, db, permissions.ANALISTA)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if expediente.analista_responsable_id != current_user.id:
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    if expediente.estado not in _ESTADOS_SELECCIONABLES:
        flash(
            request,
            "Para seleccionar al proveedor primero debe registrar proveedores y completar la etapa de cotización.",
            "warning",
        )
        return RedirectResponse(f"/expedientes/{eid}", status_code=303)
    bloqueo = _redirigir_si_recepcion_pendiente(request, db, expediente, "#seccion-seleccion")
    if bloqueo is not None:
        return bloqueo

    # Ante un dato inválido se vuelve al formulario con lo escrito.
    valores_previos = {
        "participante_expediente_id": participante_expediente_id,
        "monto_seleccionado": monto_seleccionado,
        "sustento_seleccion": sustento_seleccion,
    }
    sustento_seleccion = sustento_seleccion.strip()
    if not sustento_seleccion:
        return _rechazar_formulario(
            request, eid, "seccion-seleccion",
            "Indique el sustento de la selección.",
            "seleccion", valores_previos, "sustento_seleccion",
        )

    monto_valor = _monto_valido(monto_seleccionado)
    if monto_valor is None:
        return _rechazar_formulario(
            request, eid, "seccion-seleccion",
            "El monto seleccionado debe ser un número mayor a cero, sin separador "
            "de miles y con hasta 2 decimales (ej. 1500.50).",
            "seleccion", valores_previos, "monto_seleccionado",
        )

    participaciones = db.scalars(
        select(ParticipanteExpediente)
        .options(selectinload(ParticipanteExpediente.proveedor))
        .where(ParticipanteExpediente.expediente_id == eid)
    ).all()
    participaciones_por_id = {p.id: p for p in participaciones}
    try:
        ganador = participaciones_por_id.get(int(participante_expediente_id))
    except ValueError:
        ganador = None
    if ganador is None:
        return _rechazar_formulario(
            request, eid, "seccion-seleccion",
            "El proveedor seleccionado no está registrado en este expediente. "
            "Elija uno de la lista.",
            "seleccion", valores_previos, "participante_expediente_id",
        )

    # Último aprobador del expediente (el del nivel más alto). Puede no
    # existir en expedientes creados antes de la aprobación escalonada.
    ultima_aprobacion = db.scalars(
        select(RevisionAprobador)
        .where(
            RevisionAprobador.expediente_id == eid,
            RevisionAprobador.decision == "APROBADO",
        )
        .order_by(RevisionAprobador.id.desc())
    ).first()

    evaluaciones_por_participante: dict[int, Auditoria] = {}
    if participaciones:
        filas_evaluacion = db.scalars(
            select(Auditoria)
            .where(
                Auditoria.expediente_id == eid,
                Auditoria.evento == "EVALUACION_IA_EJECUTADA",
                Auditoria.entidad == "PARTICIPANTE_EXPEDIENTE",
                Auditoria.entidad_id.in_([str(p.id) for p in participaciones]),
            )
            .order_by(Auditoria.id.desc())
        ).all()
        for fila in filas_evaluacion:
            evaluaciones_por_participante.setdefault(int(fila.entidad_id), fila)

    resumen_otros = []
    for participacion in participaciones:
        if participacion.id == ganador.id:
            continue
        fila_eval = evaluaciones_por_participante.get(participacion.id)
        evaluacion = _parse_evaluacion(fila_eval)
        # Misma regla que la pantalla: el resultado sale de los requisitos guardados.
        general = None
        if fila_eval is not None:
            general = _resultado_general_desde(db.scalars(
                select(CriterioEvaluacion.resultado).where(
                    CriterioEvaluacion.auditoria_origen_id == fila_eval.id,
                    CriterioEvaluacion.participante_expediente_id == participacion.id,
                )
            ).all())
        if not general and evaluacion and evaluacion["datos"].get("resultado_general"):
            general = evaluacion["datos"]["resultado_general"]
        if general:
            resultado = general.replace("_", " ")
        else:
            resultado = "sin evaluación registrada"
        if participacion.monto_cotizado is not None:
            resultado += ", cotizó " + template_filters.moneda(
                participacion.monto_cotizado, participacion.moneda_cotizacion
            )
        resumen_otros.append(f"{participacion.proveedor.razon_social}: {resultado}")
    resultado_otros_participantes = (
        "; ".join(resumen_otros) if resumen_otros else "No hubo otros proveedores participantes."
    )

    # La moneda de la selección es la que cotizó el ganador (soles o
    # dólares); si no la registró, la del requerimiento en el ERP.
    moneda_seleccion = ganador.moneda_cotizacion
    if not moneda_seleccion:
        try:
            # En un hilo: la consulta al ERP puede tardar y esta ruta es async.
            cabecera = await run_in_threadpool(
                get_requirement_header, expediente.requisicion_numero, expediente.compania_socio
            )
            moneda_seleccion = cabecera.get("moneda")
        except Exception as error:
            logger.warning(
                "ERP: no se obtuvo la moneda del requerimiento %s (%s).",
                expediente.requisicion_numero, error,
            )
            moneda_seleccion = None

    seleccion = SeleccionProveedor(
        expediente_id=expediente.id,
        participante_expediente_id=ganador.id,
        monto_seleccionado=monto_valor,
        moneda=moneda_seleccion,
        analista_responsable_id=current_user.id,
        aprobador_expediente_id=ultima_aprobacion.aprobador_id if ultima_aprobacion else None,
        revision_aprobador_id=ultima_aprobacion.id if ultima_aprobacion else None,
        sustento_seleccion=sustento_seleccion,
        resultado_otros_participantes=resultado_otros_participantes,
    )
    db.add(seleccion)

    ganador.estado = "SELECCIONADO"
    # Los demás (registrados, invitados o que cotizaron) quedan como no
    # seleccionados; a los invitados por el portal se les avisa por correo.
    por_avisar: list[ParticipanteExpediente] = []
    for participacion in participaciones:
        if participacion.id == ganador.id:
            continue
        if participacion.estado in ("INVITADO", "COTIZO") and (participacion.proveedor.correo or "").strip():
            por_avisar.append(participacion)
        participacion.estado = "NO_SELECCIONADO"

    estado_anterior = expediente.estado
    # Tras la selección va la ficha presupuestal: con la aprobación de
    # Presupuesto el expediente pasa a «Pendiente de orden».
    expediente.estado = "PENDIENTE_FICHA_PRESUPUESTAL"
    expediente.modificado_por_id = current_user.id
    expediente.fecha_modificacion = datetime.now()

    db.add(HistorialEstado(
        expediente_id=expediente.id,
        estado_anterior=estado_anterior,
        estado_nuevo=expediente.estado,
        comentario=(
            f"Proveedor seleccionado: {ganador.proveedor.razon_social}. "
            "Queda pendiente enviar la ficha presupuestal a Presupuesto."
        ),
        usuario_id=current_user.id,
    ))
    db.add(Auditoria(
        usuario_id=current_user.id,
        usuario_correo=current_user.correo,
        expediente_id=expediente.id,
        evento="PROVEEDOR_SELECCIONADO_REGISTRADO",
        entidad="PARTICIPANTE_EXPEDIENTE",
        entidad_id=str(ganador.id),
        detalle=f"Proveedor {ganador.proveedor.razon_social} seleccionado por {monto_valor}.",
        direccion_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        resultado="EXITOSO",
    ))
    db.commit()

    flash(
        request,
        f"Proveedor {ganador.proveedor.razon_social} seleccionado correctamente. "
        "Ahora envíe la ficha presupuestal a Presupuesto; con su aprobación se registra la orden.",
    )

    # Agradecimiento a quienes participaron por el portal y no fueron seleccionados.
    analista = expediente.analista_responsable
    avisados = 0
    for participacion in por_avisar:
        parrafos = [
            f"Estimado proveedor <b>{html.escape(participacion.proveedor.razon_social)}</b>:",
            f"El proceso de cotización del expediente <b>{html.escape(expediente.codigo)}</b> concluyó. "
            "Gracias por participar; en esta oportunidad se seleccionó otra propuesta.",
            "Esperamos contar con su empresa en próximas invitaciones de AMSAC.",
        ]
        cuerpo = _correo_aviso_html(
            "Gracias por participar", parrafos, "Ver mi portal",
            _enlace_portal(participacion.token_portal) or "", tipo="info", etiqueta="Proceso concluido",
            contacto=analista,
        tipo_correo="proveedor_no_seleccionado")
        enviado = await _enviar_aviso_registrado(
            db, request, current_user, expediente.id, [participacion.proveedor.correo.strip()],
            f"Proceso de cotización concluido · {expediente.codigo} · AMSAC", cuerpo,
            f"Aviso de no seleccionado a {participacion.proveedor.razon_social}",
        )
        if enviado:
            avisados += 1
    if avisados == 1:
        flash(request, "Se agradeció por correo al proveedor no seleccionado.", "info")
    elif avisados:
        flash(request, f"Se agradeció por correo a los {avisados} proveedores no seleccionados.", "info")
    elif por_avisar:
        flash(request, "No se pudo enviar el correo a los proveedores no seleccionados; avíseles por otro medio.", "warning")
    return RedirectResponse(f"/expedientes/{eid}#seccion-ficha", status_code=303)

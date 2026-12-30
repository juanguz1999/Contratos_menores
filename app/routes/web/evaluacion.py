"""Correos de aviso y evaluación de postulantes con IA."""

import asyncio
import html
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Optional

from fastapi import Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session, selectinload

from app import permissions
from app.services import expedientes_area
from app.services import requisitos_evaluacion
from app.db import get_db
from app.flash import flash
from app.integrations import groq_ai
from app.models import (
    Auditoria,
    CriterioEvaluacion,
    Documento,
    Expediente,
    HistorialEstado,
    ParticipanteExpediente,
    RevisionAprobador,
    SeleccionProveedor,
    Usuario,
)
from app.services.notificaciones import CorreoAviso
from app.services.ocr import process_pdf
from app.routes.web.comun import (
    _duracion_legible,
    _mensaje_error_ia,
    router,
    settings,
)
from app.routes.web.expediente import (
    _documento_postor_legible,
    _estado_recepcion,
    _parse_evaluacion,
    _resultado_general_desde,
)
from app.routes.web.postulantes import (
    _ESTADOS_CERRADOS,
    _redirigir_si_no_aprobado,
    _sincronizar_etapa_evaluacion,
)


_AMSAC_LOGO_URL = "https://www.amsac.pe/wp-content/uploads/2026/02/LG_AMSAC_BLANCO.png"

# Logo incrustado en los correos (adjunto en línea con contentId): así se ve
# aunque el programa de correo bloquee las imágenes remotas, lo habitual con
# un remitente nuevo. Si falta el archivo se usa la URL pública.
_AMSAC_LOGO_RUTA = Path(__file__).parents[2] / "static" / "img" / "logo-amsac.png"
_AMSAC_LOGO_CID = "logo-amsac"
_AMSAC_LOGO_BYTES: Optional[bytes] = None


def _adjunto_logo() -> Optional[dict[str, Any]]:
    """Adjunto en línea del logo para graph_mail.send_mail (None si no existe)."""
    from app.integrations.logo_correo import adjunto
    return adjunto()





# El diseño vigente vive en un archivo independiente para poder revisar
# todos los tipos de correo sobre una sola plantilla.
_CORREO_AVISO_TEMPLATE = (Path(__file__).parents[2] / "templates" / "mail" / "aviso.html").read_text(encoding="utf-8")


def _contacto_correo(contacto: Any) -> tuple[str, str]:
    """(nombre, correo) de la persona de contacto de un correo: un Usuario
    (el analista responsable del expediente), una tupla (nombre, correo) o
    None. Sin correo no hay contacto."""
    if contacto is None:
        return "", ""
    if isinstance(contacto, (tuple, list)):
        nombre, correo = (list(contacto) + ["", ""])[:2]
    else:
        nombre = getattr(contacto, "nombre_completo", "") or ""
        correo = getattr(contacto, "correo", "") or ""
    correo = (correo or "").strip()
    nombre = (nombre or "").strip() or correo
    return (nombre, correo) if correo else ("", "")


def _correo_aviso_html(
    titulo: str,
    parrafos: list[str],
    boton_texto: str,
    boton_url: str,
    tipo: str = "info",
    etiqueta: str = "Aviso",
    contacto: Any = None,
    firma: str = "",
    tipo_correo: str = "otros",
) -> str:
    """Construye el aviso institucional sin consultar servicios ni la base de datos.

    Conserva titulo, contenido y enlace para las notificaciones, y los valores
    de plantilla para aplicar el diseno vigente al enviar. Los bloques div/table
    y la firma HTML son contenido preparado por el flujo; los demas parrafos
    se envuelven en p. El contacto determina el pie y la direccion de respuesta.
    """
    from app.domain.presentacion_correo import presentar, colores as colores_correo
    colores = colores_correo(tipo)
    presentacion = presentar(titulo, parrafos, tipo)
    cuerpo_parrafos = "".join(
        parrafo if parrafo.lstrip().startswith(("<div", "<table"))
        else f'<p class="email-copy" style="margin:0 0 15px;color:#334155;font-size:14px;line-height:1.65;">{parrafo}</p>'
        for parrafo in presentacion.parrafos
    )
    preheader = html.escape(html.unescape(re.sub(r"<[^>]+>", "", parrafos[0] if parrafos else titulo))[:140])

    nombre_contacto, correo_contacto = _contacto_correo(contacto)
    if correo_contacto:
        pie = (
            f'<p style="margin:0 0 6px;font-size:12px;color:#68758a;">Para consultas escriba a '
            f'<b style="color:#081d38;">{html.escape(nombre_contacto)}</b> &middot; '
            f'<a href="mailto:{html.escape(correo_contacto)}" style="color:#164b7d;">{html.escape(correo_contacto)}</a>.</p>'
            '<p style="margin:0;font-size:11px;color:#94a3b8;">AMSAC nunca le pedirá contraseñas ni pagos por este medio.</p>'
        )
    else:
        pie = '<p style="margin:0;font-size:11px;color:#94a3b8;">Aviso automático del sistema. No responda a este correo.</p>'

    adjunto_logo = _adjunto_logo()
    from app.integrations.logo_correo import adjunto
    logo_oscuro = adjunto("blanco")
    from app.services.configuracion_correos import plantilla_vigente
    from app.domain.plantilla_correo import aplicar
    valores = (
        ("__TITULO_CORTO__", presentacion.titulo), ("__REFERENCIA__", presentacion.referencia),
        ("__ICONO__", presentacion.icono),
        ("__PREHEADER__", preheader), ("__FIRMA__", firma),
        ("__LOGO_URL__", f"cid:{_AMSAC_LOGO_CID}" if adjunto_logo else _AMSAC_LOGO_URL),
        ("__LOGO_OSCURO_URL__", f'cid:{logo_oscuro["content_id"]}' if logo_oscuro else _AMSAC_LOGO_URL),
        ("__ACCENT__", colores.accent), ("__SUAVE__", colores.suave),
        ("__TEXTO_SUAVE__", colores.texto_suave), ("__ETIQUETA__", html.escape(etiqueta)),
        ("__TITULO__", html.escape(titulo)), ("__PARRAFOS__", cuerpo_parrafos),
        ("__BOTON_TEXTO__", html.escape(boton_texto)),
        ("__BOTON_URL__", html.escape(boton_url, quote=True)), ("__PIE__", pie),
    )
    cuerpo = aplicar(plantilla_vigente(), valores)
    # Conserva título, párrafos y enlace para el aviso de la campana.
    aviso = CorreoAviso(cuerpo, titulo=titulo, parrafos=parrafos, url=boton_url, tipo=tipo)
    # graph_mail.send_mail lee estos atributos: respuestas al contacto y logo
    # incrustado, sin cambiar la firma de quien envía el correo.
    aviso.valores_plantilla = valores
    aviso.tipo_correo = tipo_correo
    aviso.responder_a = [correo_contacto] if correo_contacto else []
    aviso.adjuntos_en_linea = [logo for logo in (adjunto_logo, logo_oscuro) if logo]
    return aviso


def _inicio_ronda_revision_id(db: Session, eid: int) -> int:
    """Id de RevisionAprobador a partir del cual cuentan las aprobaciones de
    la ronda vigente: el de la última vez que un aprobador devolvió con
    observaciones o rechazó el expediente (0 si nunca ocurrió). Así, si fue
    devuelto y el analista lo reenvía, la aprobación vuelve a empezar desde
    el nivel 1.

    Se usa el id (entero, monótono) en vez de comparar fechas: HistorialEstado
    y RevisionAprobador no comparten la misma precisión de columna de fecha
    en SQL Server, y comparar marcas de tiempo de distinta precisión puede
    dar resultados erróneos entre eventos separados por fracciones de segundo.
    """
    return db.scalar(
        select(func.max(RevisionAprobador.id)).where(
            RevisionAprobador.expediente_id == eid,
            RevisionAprobador.etapa == "EXPEDIENTE",
            RevisionAprobador.decision.in_(
                ["DEVUELTO_CON_OBSERVACIONES", "RECHAZADO"]
            ),
        )
    ) or 0


def _personas_del_nivel(aprobacion: dict[str, Any], nivel: Optional[int]) -> list[Usuario]:
    for item in aprobacion["niveles"]:
        if item["nivel"] == nivel:
            return [fila["aprobador"] for fila in item["detalle"]]
    return []


def _fechas_envio_aprobacion(db: Session, eids: Iterable[int]) -> dict[int, datetime]:
    """Fecha del último envío a aprobación de cada expediente (cambio de
    estado en el historial), en una consulta por lote de 1000."""
    eids = list(dict.fromkeys(eids))
    envios: dict[int, datetime] = {}
    for inicio in range(0, len(eids), 1000):
        envios.update(dict(db.execute(
            select(HistorialEstado.expediente_id, func.max(HistorialEstado.fecha_cambio))
            .where(
                HistorialEstado.expediente_id.in_(eids[inicio:inicio + 1000]),
                HistorialEstado.estado_nuevo == "PENDIENTE_APROBACION",
                HistorialEstado.estado_anterior == "PENDIENTE_ENVIO_APROBACION",
            )
            .group_by(HistorialEstado.expediente_id)
        ).all()))
    return envios


def _llegada_nivel(aprobacion: dict[str, Any]) -> Optional[datetime]:
    """Llegada del expediente a su nivel en curso: la última aprobación del
    nivel anterior (en la ronda vigente). None en el nivel 1 (ahí cuenta el
    envío a aprobación, ver `_fechas_envio_aprobacion`). Lo usan la bandeja
    de aprobaciones y las alertas de plazos."""
    anterior = None
    for nivel in aprobacion["niveles"]:
        if nivel["nivel"] == aprobacion["nivel_actual"]:
            break
        anterior = nivel
    if anterior is None:
        return None
    fechas = [
        fila["revision"].fecha_revision
        for fila in anterior["detalle"]
        if fila["revision"] is not None and fila["revision"].fecha_revision
    ]
    return max(fechas) if fechas else None


def _guardar_criterios(
    db: Session,
    expediente_id: int,
    participante_expediente_id: Optional[int],
    auditoria_id: int,
    criterios_ia: list[dict[str, Any]],
) -> None:
    """Persiste los criterios de una evaluación con IA como filas editables.

    Se usa solo para evaluaciones "por requisito" (TDR-CV, EETT-ficha), no
    para la recomendación entre proveedores (esa compara proveedores entre
    sí, no requisitos individuales).
    """
    for item in criterios_ia:
        requisito = (
            item.get("requisito")
            or item.get("especificacion_requerida")
            or "Requisito sin descripción"
        )
        resultado_ia = str(item.get("resultado") or "").strip().upper()
        if resultado_ia not in {"CUMPLE", "NO_CUMPLE", "NO_ACREDITADO"}:
            # Compatibilidad con el formato anterior (booleano "cumple"),
            # de antes de que la IA distinguiera "no acreditado".
            resultado_ia = "CUMPLE" if item.get("cumple") else "NO_CUMPLE"
        db.add(CriterioEvaluacion(
            expediente_id=expediente_id,
            participante_expediente_id=participante_expediente_id,
            auditoria_origen_id=auditoria_id,
            requisito=str(requisito)[:1000],
            resultado=resultado_ia,
            justificacion_ia=item.get("justificacion") or item.get("evidencia"),
            fuente="IA",
        ))


def _resultado_criterio_ia(item: dict[str, Any]) -> str:
    """Resultado de un requisito tal como lo devuelve la IA (mismo criterio
    que _guardar_criterios para el formato anterior con "cumple")."""
    resultado = str(item.get("resultado") or "").strip().upper()
    if resultado in {"CUMPLE", "NO_CUMPLE", "NO_ACREDITADO"}:
        return resultado
    return "CUMPLE" if item.get("cumple") else "NO_CUMPLE"


async def _extraer_texto_documento(documento: Documento) -> str:
    """Lee un PDF ya guardado en disco y extrae su texto (híbrido OCR).

    El OCR (PyMuPDF + PaddleOCR) es trabajo síncrono de CPU; se ejecuta en un
    threadpool para no bloquear el único event loop de Uvicorn mientras dura.
    """
    ruta = Path(documento.url_archivo)
    if not ruta.exists():
        raise FileNotFoundError(f"No se encontró el archivo de {documento.tipo_documento}.")
    if ruta.suffix.lower() == ".docx":
        # Documentos del postor en Word: párrafos y tablas, sin OCR.
        return await run_in_threadpool(_texto_docx, ruta)
    raw = ruta.read_bytes()
    resultado = await run_in_threadpool(process_pdf, raw)
    return resultado["texto_completo"]


def _texto_docx(ruta: Path) -> str:
    """Texto plano de un .docx (párrafos y celdas de tablas, en orden)."""
    import docx  # python-docx (ya se usa para generar los TDR)

    try:
        documento = docx.Document(str(ruta))
    except Exception as error:
        raise ValueError(f"No se pudo leer el documento Word «{ruta.name}».") from error
    lineas = [p.text for p in documento.paragraphs if p.text.strip()]
    for tabla in documento.tables:
        for fila in tabla.rows:
            celdas = [c.text.strip() for c in fila.cells if c.text.strip()]
            if celdas:
                lineas.append(" | ".join(celdas))
    return "\n".join(lineas)


# Expedientes con una evaluación de IA en curso, para evitar que un doble
# clic o dos pestañas disparen el mismo procesamiento pesado en paralelo.
_analisis_ia_en_curso: set[int] = set()


@router.post("/expedientes/{eid}/requisitos-evaluacion")
async def agregar_requisito_evaluacion(
    eid: int, request: Request, db: Session = Depends(get_db)
):
    usuario = permissions.require_roles(request, db, permissions.ANALISTA, permissions.ADMIN)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if not expedientes_area.puede_gestionar_proveedores(usuario, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    formulario = await request.form()
    try:
        agregado = requisitos_evaluacion.agregar(
            db, eid, str(formulario.get("requisito") or ""),
            requisitos_evaluacion.FUENTE_MANUAL, usuario.id,
        )
    except ValueError as error:
        flash(request, str(error), "warning")
    else:
        if agregado:
            db.commit()
            flash(request, "Requisito añadido. Vuelva a evaluar a todos los proveedores.")
        else:
            flash(request, "Ese requisito ya figura en la lista común.", "warning")
    return RedirectResponse(f"/expedientes/{eid}#tab-seleccion", status_code=303)


@router.post("/expedientes/{eid}/requisitos-evaluacion/eliminar")
async def eliminar_requisito_evaluacion(
    eid: int, request: Request, db: Session = Depends(get_db)
):
    usuario = permissions.require_roles(request, db, permissions.ANALISTA, permissions.ADMIN)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if not expedientes_area.puede_gestionar_proveedores(usuario, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    formulario = await request.form()
    cantidad_anterior = len(requisitos_evaluacion.listar(db, eid))
    try:
        eliminado = requisitos_evaluacion.eliminar(db, eid, str(formulario.get("requisito") or ""))
    except ValueError as error:
        flash(request, str(error), "warning")
    else:
        if eliminado:
            db.commit()
            mensaje = "Requisito eliminado. Vuelva a evaluar a todos los proveedores."
            if len(requisitos_evaluacion.listar(db, eid)) == cantidad_anterior:
                mensaje += " Otro requisito extraído del TDR ocupó su lugar en la lista de 20."
            flash(request, mensaje)
        else:
            flash(request, "El requisito ya no figura en la lista común.", "warning")
    return RedirectResponse(f"/expedientes/{eid}#tab-seleccion", status_code=303)


# Cada fila resultante: (etiqueta, resultado_groq, entidad, entidad_id) lista
# para registrarse en Auditoria.
_FilaEvaluacion = tuple[str, dict[str, Any], str, str]


async def _ejecutar_evaluacion_ia(
    db: Session,
    expediente: Expediente,
    por_tipo: dict[str, Documento],
    participations: list[ParticipanteExpediente],
) -> list[_FilaEvaluacion]:
    """Evaluación general del expediente (botón único, fuera de las tarjetas
    de proveedor). Con TDR, no vuelve a comparar CVs uno por uno —eso lo hace
    el botón individual de cada proveedor—, sino que compara entre sí las
    evaluaciones ya guardadas para recomendar a cuál proveedor contratar.
    """
    if "TDR" in por_tipo:
        tdr_texto = await _extraer_texto_documento(por_tipo["TDR"])

        if not participations:
            resultado = await groq_ai.analizar_tdr(tdr_texto)
            return [(
                "Análisis de TDR (registre proveedores y evalúe su CV para comparar)",
                resultado,
                "EXPEDIENTE",
                str(expediente.id),
            )]

        evaluados: list[tuple[ParticipanteExpediente, dict[str, Any], int]] = []
        for participation in participations:
            fila_previa = db.scalars(
                select(Auditoria)
                .where(
                    Auditoria.expediente_id == expediente.id,
                    Auditoria.evento == "EVALUACION_IA_EJECUTADA",
                    Auditoria.entidad == "PARTICIPANTE_EXPEDIENTE",
                    Auditoria.entidad_id == str(participation.id),
                )
                .order_by(Auditoria.id.desc())
            ).first()
            evaluacion_previa = _parse_evaluacion(fila_previa)
            if evaluacion_previa:
                evaluados.append((participation, evaluacion_previa, fila_previa.id))

        if not evaluados:
            raise ValueError(
                "Evalúe primero el CV de al menos un proveedor con su propio "
                "botón «Evaluar con IA» antes de pedir la recomendación general."
            )

        # Por proveedor: monto cotizado y el resultado de cada requisito tal
        # como quedó guardado (con las correcciones del analista, si las hubo).
        bloques: list[str] = []
        for participation, evaluacion, auditoria_id in evaluados:
            criterios = db.scalars(
                select(CriterioEvaluacion)
                .where(
                    CriterioEvaluacion.auditoria_origen_id == auditoria_id,
                    CriterioEvaluacion.participante_expediente_id == participation.id,
                )
                .order_by(CriterioEvaluacion.id.asc())
            ).all()
            datos = evaluacion["datos"] or {}
            if participation.monto_cotizado is not None:
                monto = f"{participation.moneda_cotizacion or ''} {participation.monto_cotizado:,.2f}".strip()
            else:
                monto = "sin monto cotizado"
            if criterios:
                detalle = "\n".join(
                    f"- {c.requisito}: {c.resultado}"
                    + (f" ({c.justificacion_ia})" if c.justificacion_ia else "")
                    for c in criterios
                )
            else:
                detalle = json.dumps(datos.get("criterios") or datos, ensure_ascii=False)
            bloques.append(
                f"Proveedor: {participation.proveedor.razon_social}\n"
                f"Monto cotizado: {monto}\n"
                "Resultado general: "
                f"{_resultado_general_desde([c.resultado for c in criterios]) or datos.get('resultado_general') or 'sin dato'}\n"
                f"Resumen: {datos.get('resumen') or ''}\n"
                f"Requisitos:\n{detalle}"
            )
        resumen_evaluaciones = "\n\n".join(bloques)
        recomendacion = await groq_ai.recomendar_proveedor(
            tdr_texto, resumen_evaluaciones
        )
        return [(
            "Recomendación de proveedor",
            recomendacion,
            "EXPEDIENTE",
            str(expediente.id),
        )]

    if "EETT" in por_tipo:
        eett_texto = await _extraer_texto_documento(por_tipo["EETT"])
        ficha = por_tipo.get("FICHA_TECNICA") or por_tipo.get("CATALOGO")
        if ficha:
            ficha_texto = await _extraer_texto_documento(ficha)
            resultado = await groq_ai.comparar_eett_ficha(eett_texto, ficha_texto)
            etiqueta = "Comparación EETT vs ficha técnica"
        else:
            resultado = await groq_ai.analizar_eett(eett_texto)
            etiqueta = "Análisis de EETT (falta cargar la ficha técnica para comparar)"
        return [(etiqueta, resultado, "EXPEDIENTE", str(expediente.id))]

    if "DOCUMENTO_TECNICO" in por_tipo:
        texto = await _extraer_texto_documento(por_tipo["DOCUMENTO_TECNICO"])
        resultado = await groq_ai.extraer_datos_estructurados(texto, "DOCUMENTO_TECNICO")
        etiqueta = "Extracción de datos del documento técnico"
        return [(etiqueta, resultado, "EXPEDIENTE", str(expediente.id))]

    return []


async def _preparar_requisitos_base_tdr(
    db: Session,
    expediente_id: int,
    usuario_id: int,
    texto_tdr: str,
    reemplazar_base: bool = False,
) -> list[str]:
    """Extrae y persiste los requisitos comunes antes de evaluar postores."""
    extraccion = await groq_ai.extraer_requisitos_tdr(texto_tdr)
    if extraccion.get("error") or not extraccion.get("disponible"):
        detalle = _mensaje_error_ia(
            extraccion.get("error") or "La integraciÃ³n de IA no devolviÃ³ una respuesta."
        )
        raise ValueError(f"No se pudieron extraer los requisitos comunes del TDR: {detalle}")
    requisitos = extraccion.get("resultado", {}).get("lista_requisitos") or []
    if not requisitos:
        raise ValueError("La IA no identificó requisitos verificables en el TDR.")
    requisitos = requisitos_evaluacion.priorizar(requisitos)
    if reemplazar_base:
        requisitos = requisitos_evaluacion.reemplazar_base_tdr(
            db, expediente_id, requisitos, usuario_id
        )
    else:
        for requisito in requisitos:
            requisitos_evaluacion.agregar(
                db, expediente_id, requisito, requisitos_evaluacion.FUENTE_BASE, usuario_id
            )
    # La extracción es compartida por todos los proveedores. Guardarla antes
    # de comparar el primero evita repetir el TDR si la API limita la cuota.
    db.commit()
    return requisitos_evaluacion.listar(db, expediente_id)


@router.post("/expedientes/{eid}/analizar")
async def analyze_pending(eid: int, request: Request, db: Session = Depends(get_db)):
    current_user = permissions.require_roles(request, db, permissions.ANALISTA, permissions.ADMIN)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if not expedientes_area.puede_gestionar_proveedores(current_user, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    # Tras seleccionar al proveedor la evaluación queda cerrada.
    bloqueo = _redirigir_si_evaluacion_cerrada(
        request, db, expediente, False, "#seccion-documentos"
    )
    if bloqueo is not None:
        return bloqueo
    # Con invitados que aún no cotizan (recepción abierta) no se evalúa.
    bloqueo = _redirigir_si_recepcion_pendiente(request, db, expediente)
    if bloqueo is not None:
        return bloqueo

    if not settings.groq_enabled:
        flash(request, "La evaluación con IA no está disponible en este momento.", "warning")
        return RedirectResponse(f"/expedientes/{eid}", status_code=303)

    if eid in _analisis_ia_en_curso:
        flash(
            request,
            "Ya hay una evaluación con IA en curso para este expediente. Espere a que termine.",
            "warning",
        )
        return RedirectResponse(f"/expedientes/{eid}", status_code=303)

    docs = db.scalars(
        select(Documento)
        .where(Documento.expediente_id == eid)
        .order_by(Documento.id.desc())
    ).all()
    por_tipo: dict[str, Documento] = {}
    for documento in docs:
        if documento.tipo_documento == "CV":
            continue
        por_tipo.setdefault(documento.tipo_documento, documento)

    participations: list[ParticipanteExpediente] = []
    try:
        participations = db.scalars(
            select(ParticipanteExpediente)
            .options(selectinload(ParticipanteExpediente.proveedor))
            .where(ParticipanteExpediente.expediente_id == eid)
        ).all()
    except ProgrammingError:
        db.rollback()

    # El resultado general se muestra en la pestaña Selección (recomendación
    # entre proveedores evaluados) o junto a los documentos técnicos.
    ancla_resultado = (
        "#seccion-seleccion"
        if "TDR" in por_tipo and participations
        else "#seccion-documentos"
    )

    _analisis_ia_en_curso.add(eid)
    try:
        try:
            filas = await asyncio.wait_for(
                _ejecutar_evaluacion_ia(db, expediente, por_tipo, participations),
                timeout=settings.analisis_ia_timeout_seconds,
            )
        except asyncio.TimeoutError:
            flash(
                request,
                "La evaluación con IA superó el tiempo máximo permitido "
                f"({_duracion_legible(settings.analisis_ia_timeout_seconds)}) y fue "
                "cancelada. No se guardó ningún resultado. Vuelva a intentarlo; "
                "si se repite, el documento puede ser demasiado extenso o estar "
                "escaneado con baja calidad.",
                "warning",
            )
            return RedirectResponse(f"/expedientes/{eid}{ancla_resultado}", status_code=303)
        except (FileNotFoundError, ValueError) as error:
            flash(request, str(error), "warning")
            return RedirectResponse(f"/expedientes/{eid}{ancla_resultado}", status_code=303)
    finally:
        _analisis_ia_en_curso.discard(eid)

    if not filas:
        flash(request, "No hay documentos técnicos cargados para evaluar.", "warning")
        return RedirectResponse(f"/expedientes/{eid}#seccion-documentos", status_code=303)

    completadas: list[str] = []
    errores: list[str] = []
    for etiqueta, resultado, entidad, entidad_id in filas:
        if not resultado["disponible"] or resultado["error"]:
            errores.append(f"{etiqueta}: {_mensaje_error_ia(resultado['error'])}")
            continue

        datos = resultado["resultado"] or {"respuesta_cruda": resultado["bruto"]}
        auditoria = Auditoria(
            usuario_id=current_user.id,
            usuario_correo=current_user.correo,
            expediente_id=expediente.id,
            evento="EVALUACION_IA_EJECUTADA",
            entidad=entidad,
            entidad_id=entidad_id,
            detalle=f"{etiqueta} (modelo {resultado['modelo_utilizado']}): "
            f"{json.dumps(datos, ensure_ascii=False)}",
            direccion_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            resultado="EXITOSO",
        )
        db.add(auditoria)
        db.flush()

        if datos.get("criterios"):
            # Solo ocurre en el flujo EETT vs ficha técnica: no hay un
            # proveedor específico, el criterio aplica al expediente.
            _guardar_criterios(db, expediente.id, None, auditoria.id, datos["criterios"])

        resumen = datos.get("resultado_general") or datos.get("resumen") or etiqueta
        completadas.append(f"{etiqueta}: {resumen}")

    db.commit()

    if completadas:
        # Se nombra la pestaña real donde queda el resultado.
        pestana_resultado = (
            "Proveedores" if ancla_resultado == "#seccion-proveedores" else "Documento técnico"
        )
        flash(
            request,
            f"Evaluación con IA completada ({len(completadas)} resultado(s)). "
            f"Revise el resultado en la pestaña {pestana_resultado} de este expediente.",
        )
    if errores:
        flash(
            request,
            ("No se pudo completar parte de la evaluación con IA (lo demás sí se guardó): "
             if completadas else
             "No se pudo completar la evaluación con IA y no se guardó ningún resultado: ")
            + "; ".join(errores),
            "warning",
        )
    return RedirectResponse(f"/expedientes/{eid}{ancla_resultado}", status_code=303)


@router.post("/expedientes/{eid}/postulantes/{pid}/analizar")
async def analyze_participant(
    eid: int,
    pid: int,
    request: Request,
    recalcular_requisitos: bool = False,
    db: Session = Depends(get_db),
):
    """Compara el TDR contra el CV de un único proveedor participante."""
    current_user = permissions.require_roles(request, db, permissions.ANALISTA, permissions.ADMIN)
    expediente = db.get(Expediente, eid)
    if expediente is None:
        raise HTTPException(status_code=404, detail="Expediente no encontrado.")
    if not expedientes_area.puede_gestionar_proveedores(current_user, expediente):
        raise HTTPException(status_code=403, detail="No tiene acceso a este expediente.")
    bloqueo = _redirigir_si_no_aprobado(request, expediente)
    if bloqueo is not None:
        return bloqueo
    bloqueo = _redirigir_si_recepcion_pendiente(request, db, expediente, "#seccion-seleccion")
    if bloqueo is not None:
        return bloqueo

    if not settings.groq_enabled:
        flash(request, "La evaluación con IA no está disponible en este momento.", "warning")
        return RedirectResponse(f"/expedientes/{eid}", status_code=303)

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

    tdr_doc = db.scalars(
        select(Documento)
        .where(Documento.expediente_id == eid, Documento.tipo_documento == "TDR")
        .order_by(Documento.id.desc())
    ).first()
    if tdr_doc is None:
        flash(request, "Cargue el TDR del expediente antes de evaluar a un proveedor.", "warning")
        return RedirectResponse(f"/expedientes/{eid}", status_code=303)

    cv_doc = db.scalars(
        select(Documento)
        .where(
            Documento.expediente_id == eid,
            Documento.tipo_documento == "CV",
            Documento.proveedor_id == participation.proveedor_id,
        )
        .order_by(Documento.id.desc())
    ).first()
    cotizacion_doc = db.scalars(
        select(Documento)
        .where(
            Documento.expediente_id == eid,
            Documento.tipo_documento == "COTIZACION",
            Documento.proveedor_id == participation.proveedor_id,
        )
        .order_by(Documento.id.desc())
    ).first()
    # Los documentos del postor (PDF y Word) también se leen: completan o
    # sustituyen al CV cuando el postor presentó su información así.
    docs_postor = [
        d for d in db.scalars(
            select(Documento)
            .where(
                Documento.expediente_id == eid,
                Documento.tipo_documento == "DOC_POSTOR",
                Documento.proveedor_id == participation.proveedor_id,
            )
            .order_by(Documento.id.asc())
        ).all()
        if _documento_postor_legible(d)
    ]
    if cv_doc is None and not docs_postor:
        flash(
            request,
            "Este proveedor todavía no tiene un CV cargado ni documentos del postor (PDF o Word) para evaluar.",
            "warning",
        )
        return RedirectResponse(f"/expedientes/{eid}", status_code=303)

    if eid in _analisis_ia_en_curso:
        flash(
            request,
            "Ya hay una evaluación con IA en curso para este expediente. Espere a que termine.",
            "warning",
        )
        return RedirectResponse(f"/expedientes/{eid}", status_code=303)

    # Si otro proveedor de este mismo expediente ya fue evaluado, se reusa
    # exactamente su misma lista de requisitos (en vez de dejar que la IA
    # la vuelva a inventar), para que todos se midan con los mismos puntos.
    requisitos_referencia = [] if recalcular_requisitos else requisitos_evaluacion.listar(db, eid)
    falta_base_tdr = recalcular_requisitos or not requisitos_evaluacion.tiene_base_tdr(db, eid)

    ancla_proveedor = f"#evaluacion-proveedor-{participation.id}"

    async def _leer_y_comparar() -> dict[str, Any]:
        nonlocal requisitos_referencia
        # La lectura de los PDF (OCR incluido) cuenta dentro del mismo
        # tiempo máximo que la consulta a la IA: un CV escaneado muy pesado
        # no puede dejar la solicitud colgada indefinidamente.
        tdr_texto = await _extraer_texto_documento(tdr_doc) if falta_base_tdr else ""
        if falta_base_tdr:
            requisitos_referencia = await _preparar_requisitos_base_tdr(
                db,
                eid,
                current_user.id,
                tdr_texto,
                reemplazar_base=recalcular_requisitos,
            )
        partes: list[str] = []
        if participation.monto_cotizado is not None:
            partes.append(
                f"=== Importe registrado en el portal ===\n"
                f"{participation.moneda_cotizacion or ''} {participation.monto_cotizado}"
            )
        if cotizacion_doc is not None:
            texto_cotizacion = await _extraer_texto_documento(cotizacion_doc)
            partes.append(f"=== Cotización presentada ===\n{texto_cotizacion}")
        if cv_doc is not None:
            partes.append(await _extraer_texto_documento(cv_doc))
        for doc_postor in docs_postor:
            texto_doc = await _extraer_texto_documento(doc_postor)
            if texto_doc.strip():
                encabezado = doc_postor.nombre_archivo + (
                    f" — {doc_postor.descripcion}" if doc_postor.descripcion else ""
                )
                partes.append(f"=== Documento del postor: {encabezado} ===\n{texto_doc}")
        cv_texto = "\n\n".join(partes)
        return await groq_ai.comparar_tdr_cv(
            tdr_texto, cv_texto, requisitos_referencia
        )

    _analisis_ia_en_curso.add(eid)
    try:
        try:
            resultado = await asyncio.wait_for(
                _leer_y_comparar(),
                timeout=settings.analisis_ia_timeout_seconds,
            )
        except asyncio.TimeoutError:
            flash(
                request,
                f"La evaluación de {participation.proveedor.razon_social} superó el "
                "tiempo máximo permitido "
                f"({_duracion_legible(settings.analisis_ia_timeout_seconds)}) y fue "
                "cancelada. No se guardó ningún resultado: la evaluación anterior "
                "(si la había) se mantiene. Vuelva a intentarlo; si se repite, el "
                "TDR o el CV puede ser demasiado extenso o estar escaneado con "
                "baja calidad.",
                "warning",
            )
            return RedirectResponse(f"/expedientes/{eid}{ancla_proveedor}", status_code=303)
        except (FileNotFoundError, ValueError) as error:
            flash(request, str(error), "warning")
            return RedirectResponse(f"/expedientes/{eid}{ancla_proveedor}", status_code=303)
    finally:
        _analisis_ia_en_curso.discard(eid)

    if not resultado["disponible"] or resultado["error"]:
        flash(
            request,
            f"No se pudo evaluar a {participation.proveedor.razon_social}: "
            f"{_mensaje_error_ia(resultado['error'])} No se guardó ningún resultado.",
            "warning",
        )
        return RedirectResponse(f"/expedientes/{eid}{ancla_proveedor}", status_code=303)

    datos = resultado["resultado"] or {"respuesta_cruda": resultado["bruto"]}
    # El resultado general sale de los requisitos con una regla fija (no del
    # criterio libre de la IA); el de la IA se conserva como referencia.
    if isinstance(datos.get("criterios"), list) and datos["criterios"]:
        general = _resultado_general_desde(
            [_resultado_criterio_ia(item) for item in datos["criterios"] if isinstance(item, dict)]
        )
        if general:
            if datos.get("resultado_general") and datos["resultado_general"] != general:
                datos["resultado_general_ia"] = datos["resultado_general"]
            datos["resultado_general"] = general
    auditoria = Auditoria(
        usuario_id=current_user.id,
        usuario_correo=current_user.correo,
        expediente_id=expediente.id,
        evento="EVALUACION_IA_EJECUTADA",
        entidad="PARTICIPANTE_EXPEDIENTE",
        entidad_id=str(participation.id),
        detalle=f"Comparación TDR vs CV — {participation.proveedor.razon_social} "
        f"(modelo {resultado['modelo_utilizado']}): "
        f"{json.dumps(datos, ensure_ascii=False)}",
        direccion_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        resultado="EXITOSO",
    )
    db.add(auditoria)
    db.flush()

    if datos.get("criterios"):
        # No se borran los criterios de evaluaciones anteriores (quedan
        # como historial ligados a su Auditoria de origen); la pantalla
        # solo muestra los de la evaluación más reciente.
        _guardar_criterios(
            db, expediente.id, participation.id, auditoria.id, datos["criterios"]
        )

    _sincronizar_etapa_evaluacion(db, expediente, current_user.id)
    db.commit()

    resumen = datos.get("resultado_general") or datos.get("resumen") or "evaluación completada"
    flash(
        request,
        f"Evaluación de {participation.proveedor.razon_social} completada: "
        f"{resumen}. Revise los criterios en la pestaña Selección.",
    )
    return RedirectResponse(f"/expedientes/{eid}{ancla_proveedor}", status_code=303)


def _redirigir_si_recepcion_pendiente(
    request: Request, db: Session, expediente: Expediente, ancla: str = "#seccion-proveedores"
) -> Optional[RedirectResponse]:
    recepcion = _estado_recepcion(db, expediente)
    if not recepcion["bloquea"]:
        return None
    nombres = ", ".join(recepcion["pendientes"][:3]) + ("…" if len(recepcion["pendientes"]) > 3 else "")
    flash(
        request,
        f"Hay {len(recepcion['pendientes'])} proveedor(es) invitado(s) que aún no cotizan ({nombres}). "
        "Espere a que venza el plazo o cierre la recepción de cotizaciones para evaluar y seleccionar.",
        "warning",
    )
    return RedirectResponse(f"/expedientes/{expediente.id}{ancla}", status_code=303)


# Tras seleccionar al proveedor (o con el expediente cerrado) la evaluación
# queda fija: ya no se cambian requisitos, subsanaciones ni se vuelve a
# evaluar con IA. Misma regla que `evaluacion_general_abierta` en detalle.html.
_ESTADOS_EVALUACION_CERRADA = _ESTADOS_CERRADOS | {"PENDIENTE_FICHA_PRESUPUESTAL", "PENDIENTE_ORDEN", "ORDEN_EMITIDA"}


def _redirigir_si_evaluacion_cerrada(
    request: Request,
    db: Session,
    expediente: Expediente,
    de_proveedor: bool,
    ancla: str,
) -> Optional[RedirectResponse]:
    """Regla única para modificar la evaluación (resultado de requisitos,
    subsanaciones y evaluación con IA):
    - De un proveedor (`de_proveedor`): la misma etapa que el resto del
      flujo de proveedores (`_redirigir_si_no_aprobado`).
    - General del expediente (EETT / documento técnico): hasta que se
      seleccione al proveedor o se cierre el expediente.
    Devuelve la redirección con el aviso, o None si se puede continuar."""
    if de_proveedor:
        return _redirigir_si_no_aprobado(request, expediente)
    try:
        seleccionado = db.scalar(
            select(SeleccionProveedor.id).where(
                SeleccionProveedor.expediente_id == expediente.id
            )
        ) is not None
    except ProgrammingError:
        db.rollback()
        seleccionado = False
    if expediente.estado not in _ESTADOS_EVALUACION_CERRADA and not seleccionado:
        return None
    if expediente.estado == "CANCELADO":
        mensaje = "El expediente está cancelado: la evaluación ya no se puede modificar."
    elif expediente.estado in _ESTADOS_CERRADOS:
        mensaje = "El expediente está cerrado: la evaluación ya no se puede modificar."
    else:
        mensaje = (
            "Ya se seleccionó al proveedor: la evaluación quedó cerrada y ya no "
            "se puede modificar."
        )
    flash(request, mensaje, "warning")
    return RedirectResponse(f"/expedientes/{expediente.id}{ancla}", status_code=303)

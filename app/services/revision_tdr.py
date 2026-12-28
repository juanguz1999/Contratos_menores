"""Decisiones paralelas y cierre único de la ronda técnica de TDR/EETT."""
from dataclasses import dataclass
import html

from sqlalchemy.orm import Session

from app import permissions
from app.models import TdrFirmado, TdrFirmadoRevision, Usuario
from app.services import documentos_tecnicos as dt, flujos


@dataclass(frozen=True)
class DecisionRevision:
    version: int
    decision: str
    observacion: str = ""
    campo: str | None = None
    notificar_orden_ssoma: bool = False


@dataclass(frozen=True)
class ObservacionRevision:
    texto: str
    rol: str
    campo: str | None
    usuario: str | None
    usuario_id: int | None
    apartado: str = ""


@dataclass(frozen=True)
class RondaRevision:
    pendientes: int
    observaciones: tuple[ObservacionRevision, ...]


@dataclass(frozen=True)
class AvisoPendientes:
    responsables: str
    continuacion: str


def aviso_pendientes(tdr: TdrFirmado, personas: list[Usuario]) -> AvisoPendientes:
    pasos = dt.pasos_vigentes(tdr)
    if pasos:
        roles = list(dict.fromkeys(permissions.role_label(p.rol) for p in pasos if p.estado == "PENDIENTE"))
        responsables = "Revisión pendiente: " + ", ".join(roles) + "." if roles else "No quedan especialidades pendientes de revisión."
    else:
        decisiones = flujos.decisiones_tdr_vigentes(tdr)
        pendientes = [u.nombre_completo or "Revisor asignado" for u in personas if u.id not in decisiones]
        responsables = ("Revisión pendiente: " + ", ".join(pendientes) + "." if pendientes
                         else "Consulte la ruta de revisión configurada para este documento.")
    observada = bool(resumir(tdr, personas).observaciones)
    continuacion = ("Ya hay observaciones. Al finalizar las revisiones pendientes, se devolverá al elaborador para corregirlas."
                    if observada else "Las especialidades pendientes pueden revisar en paralelo. Si todas dan conformidad, el documento pasará a firma.")
    return AvisoPendientes(responsables, continuacion)


@dataclass(frozen=True)
class ResultadoRevision:
    estado: str
    mensaje: str
    rol: str


@dataclass(frozen=True)
class CorreccionRevision:
    field: str
    fieldLabel: str
    text: str
    role: str
    user: str | None


def resumir(tdr: TdrFirmado, personas: list[Usuario]) -> RondaRevision:
    from app.services.secciones_revision import etiquetas
    titulos = etiquetas(tdr.tipo_documento)
    pasos = dt.pasos_vigentes(tdr)
    if pasos:
        observaciones = tuple(ObservacionRevision(p.observacion or "", permissions.role_label(p.rol),
            p.campo, p.usuario.nombre_completo if p.usuario else None, p.usuario_id,
            titulos.get(p.campo, "") if (p.campo or "").startswith("apartado_") else "")
            for p in pasos if p.estado == "OBSERVADO")
        return RondaRevision(sum(p.estado == "PENDIENTE" for p in pasos), observaciones)
    decisiones = flujos.decisiones_tdr_vigentes(tdr)
    observaciones = tuple(ObservacionRevision(decisiones[u.id].comentario or "", "Revisión técnica",
        None, u.nombre_completo, u.id) for u in personas
        if u.id in decisiones and decisiones[u.id].accion == "OBSERVADO")
    return RondaRevision(sum(u.id not in decisiones for u in personas), observaciones)


def texto_observaciones(observaciones: tuple[ObservacionRevision, ...]) -> str:
    if len(observaciones) == 1:
        o = observaciones[0]
        return f"{o.apartado}:\n{o.texto}" if o.apartado else o.texto
    return "\n\n".join(f"{o.rol}{' · ' + o.usuario if o.usuario else ''}:\n"
                        f"{o.apartado + ': ' if o.apartado else ''}{o.texto}"
                        for o in observaciones)


def correccion_actual(tdr: TdrFirmado) -> CorreccionRevision | None:
    if tdr.estado != "OBSERVADO":
        return None
    observaciones = resumir(tdr, []).observaciones
    if len(observaciones) == 1:
        observacion = observaciones[0]
        campo = observacion.campo or "general"
        from app.services.secciones_revision import etiquetas
        return CorreccionRevision(campo, etiquetas(tdr.tipo_documento).get(campo, "Documento en general"),
            observacion.texto, observacion.rol, observacion.usuario)
    return CorreccionRevision("general", "Observaciones de las especialidades",
        texto_observaciones(observaciones) or tdr.observacion_verificacion or "",
        "Revisión técnica", None)


def _devolver(db: Session, tdr: TdrFirmado, usuario: Usuario, ronda: RondaRevision) -> None:
    tdr.estado = "OBSERVADO"
    tdr.observacion_verificacion = texto_observaciones(ronda.observaciones)
    tdr.verificado_por_id = ronda.observaciones[-1].usuario_id or usuario.id
    tdr.fecha_verificacion = dt.ahora()
    if tdr.datos_json:
        datos = dt.cargar(tdr.datos_json)
        datos["respuesta"] = ""
        datos.pop("_respuesta_observacion_paso_id", None)
        tdr.datos_json = dt.serializar(datos)
    texto = html.escape(tdr.observacion_verificacion).replace("\n", "<br>")
    dt.encolar_aviso(db, tdr, "observado", "Revisión finalizada: corrija las observaciones de las especialidades",
        usuario_id=tdr.cargado_por_id,
        cuerpo_html=f"<p>La ronda de revisión terminó. Atienda todas las observaciones y envíe una nueva versión.</p><p>{texto}</p>",
        url=f"/documentos-tecnicos/{tdr.id}" if tdr.datos_json else f"/tdr-eett/{tdr.id}")


def finalizar_ronda(db: Session, tdr: TdrFirmado, usuario: Usuario,
                    decision: str = "CONFORME", rol: str = "") -> ResultadoRevision:
    ronda = resumir(tdr, [] if dt.pasos_vigentes(tdr) else flujos.pasos(db, "TDR"))
    if ronda.pendientes:
        accion = "Observación registrada" if decision == "OBSERVADO" else "Conformidad registrada"
        return ResultadoRevision(tdr.estado,
            f"{accion}. La ronda sigue abierta hasta que todas las especialidades terminen.", rol)
    if ronda.observaciones:
        _devolver(db, tdr, usuario, ronda)
        return ResultadoRevision(tdr.estado, "Ronda finalizada: documento devuelto con todas las observaciones.", rol)
    flujos.pasar_a_firma(db, tdr, usuario.id)
    dt.encolar_aviso(db, tdr, "firma", "Revisión aprobada: documento pendiente de firma",
        usuario_id=tdr.elaborador_id or tdr.cargado_por_id,
        url=f"/documentos-tecnicos/{tdr.id}" if tdr.datos_json else f"/tdr-eett/{tdr.id}")
    return ResultadoRevision(tdr.estado, "Todas las especialidades dieron conformidad. Documento listo para firma.", rol)


def registrar(db: Session, tdr: TdrFirmado, usuario: Usuario, entrada: DecisionRevision) -> ResultadoRevision:
    """Reserva el documento, relee las decisiones y registra exactamente una; no hace commit."""
    observacion = entrada.observacion.strip()
    if entrada.decision not in ("CONFORME", "OBSERVADO") or len(observacion) > 4000:
        raise dt.ErrorDocumento("Decisión no válida u observación de más de 4000 caracteres.")
    if entrada.decision == "OBSERVADO" and not observacion:
        raise dt.ErrorDocumento("Indique qué debe corregirse antes de registrar una observación.")
    if tdr.estado != "PENDIENTE_VERIFICACION":
        raise dt.ErrorDocumento("Este documento ya fue validado o devuelto. Actualice la página.")
    if (entrada.decision == "OBSERVADO" and entrada.campo not in (None, "", "general")
            and not (entrada.campo or "").startswith("apartado_")
            and dt.cargar(tdr.datos_json).get("_word_manual")):
        raise dt.ErrorDocumento("Esta versión se editó en Word. Indique la página o el apartado del PDF en una observación general.")
    dt.reservar_revision(db, tdr, entrada.version)
    db.expire(tdr, ["revision_pasos", "revisiones"])
    personas = [] if dt.pasos_vigentes(tdr) else flujos.pasos(db, "TDR")
    if not flujos.le_toca_verificar(tdr, usuario, personas):
        raise dt.ErrorDocumento("No le corresponde revisar esta versión o la revisión ya fue atendida.")
    paso = dt.paso_para_usuario(tdr, usuario)
    rol = paso.rol if paso else ""
    if entrada.decision == "OBSERVADO":
        from app.services.secciones_revision import validar
        validar(db, tdr, usuario, entrada.campo)
    from app.services import avisos_ssoma
    avisos_ssoma.registrar(db, tdr, usuario, entrada.decision, entrada.notificar_orden_ssoma)
    if paso is not None:
        paso.estado, paso.usuario_id, paso.fecha = entrada.decision, usuario.id, dt.ahora()
        paso.campo = entrada.campo if entrada.decision == "OBSERVADO" else None
        paso.observacion = observacion or None
    tdr.revisiones.append(TdrFirmadoRevision(tdr_id=tdr.id, version=tdr.version,
        accion=entrada.decision, comentario=observacion or None, usuario_id=usuario.id))
    db.flush()
    return finalizar_ronda(db, tdr, usuario, entrada.decision, rol)

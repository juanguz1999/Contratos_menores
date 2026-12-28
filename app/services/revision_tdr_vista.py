"""Presentación compartida de revisiones para documentos cargados como PDF."""
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app import permissions
from app.models import TdrFirmado
from app.services import documentos_tecnicos as dt, secciones_revision


@dataclass(frozen=True)
class AtencionObservacion:
    version: int
    fieldLabel: str
    observation: str
    reviewer: str
    response: str
    author: str
    submitted: str
    general: bool


def separar_comentario(comentario: str | None) -> tuple[str, str]:
    texto = (comentario or "").strip().replace(" → ", " reemplazado por ")
    if texto.startswith("Firma digital:"):
        return "", texto
    antes, sep, despues = texto.partition("\nFirma digital:")
    return antes.strip(), (("Firma digital:" + despues).strip() if sep else "")


def atenciones_anteriores(tdr: TdrFirmado) -> dict[str, AtencionObservacion]:
    anteriores = [p for p in tdr.revision_pasos if p.version == tdr.version - 1]
    ruta = max((p.ruta_version or 1 for p in anteriores), default=1)
    observados = [p for p in anteriores if (p.ruta_version or 1) == ruta and p.estado == "OBSERVADO"]
    carga = max((r for r in tdr.revisiones if r.version == tdr.version and r.accion == "NUEVA_VERSION"),
                key=lambda r: r.id or 0, default=None)
    if not observados or carga is None:
        return {}
    texto, _ = separar_comentario(carga.comentario)
    texto = texto.removesuffix("PDF sin firmar (se firma en el aplicativo cuando esté validado).").strip()
    respuesta = texto.removeprefix("Respuesta del área: ").strip()
    etiquetas = secciones_revision.etiquetas(tdr.tipo_documento)
    autor = (carga.usuario.nombre_completo or carga.usuario.correo) if carga.usuario else "Elaborador"
    return {p.rol: AtencionObservacion(p.version, etiquetas.get(p.campo, "Documento en general"),
        p.observacion or "", p.usuario.nombre_completo if p.usuario and p.usuario.nombre_completo
        else permissions.role_label(p.rol), respuesta, autor,
        carga.fecha.strftime("%d/%m/%Y %H:%M") if carga.fecha else "", len(observados) > 1)
        for p in observados}


@dataclass(frozen=True)
class PasoRevisionVista:
    id: int
    status: str
    statusLabel: str
    role: str
    roleLabel: str
    reviewer: str | None
    days: int
    dueLabel: str
    overdue: bool
    current: bool
    observation: str | None
    field: str | None
    fieldLabel: str
    attention: AtencionObservacion | None = None
    dayLabel: str = ""


@dataclass(frozen=True)
class RevisionVista:
    id: int
    phase: int
    version: int
    canEdit: bool
    steps: tuple[PasoRevisionVista, ...]


def para_pdf(db: Session, tdr: TdrFirmado) -> RevisionVista | None:
    from app.services.calendario_laboral import etiqueta_plazo
    pasos = dt.pasos_vigentes(tdr)
    if not pasos:
        return None
    responsables = dt.responsables_por_paso(db, tdr)
    etiquetas = secciones_revision.etiquetas(tdr.tipo_documento)
    ahora = dt.ahora()
    atenciones = atenciones_anteriores(tdr)
    resultado = []
    for paso in pasos:
        pendiente = tdr.estado == "PENDIENTE_VERIFICACION" and paso.estado == "PENDIENTE"
        vencido = bool(pendiente and paso.vence and paso.vence < ahora)
        fecha = ("Venció" if vencido else "Fecha límite") + " · " + paso.vence.strftime("%d/%m/%Y %H:%M") if paso.vence else "Sin fecha límite"
        if paso.estado != "PENDIENTE":
            fecha = "Revisión finalizada" if paso.estado == "CONFORME" else "Observación registrada"
        persona = (paso.usuario.nombre_completo or paso.usuario.correo) if paso.usuario else responsables.get(paso.id)
        resultado.append(PasoRevisionVista(paso.id, paso.estado, paso.estado, paso.rol,
            permissions.role_label(paso.rol), persona, paso.dias, fecha, vencido, pendiente,
            paso.observacion, paso.campo, etiquetas.get(paso.campo, "Documento en general"), atenciones.get(paso.rol),
            etiqueta_plazo(paso)))
    fase = 4 if tdr.estado == "CONFORME" else 3 if tdr.estado == "PENDIENTE_FIRMA" else 2
    return RevisionVista(tdr.id, fase, tdr.version, False, tuple(resultado))
def fase_documento(estado: str, expediente_id: int | None) -> int:
    """La conformidad completa las firmas y habilita generar el expediente."""
    if expediente_id or estado == "CONFORME":
        return 4
    if estado == "PENDIENTE_FIRMA":
        return 3
    return 2 if estado in {"PENDIENTE_VERIFICACION", "OBSERVADO"} else 1



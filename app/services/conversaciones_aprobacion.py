from dataclasses import dataclass

from app.models import HistorialEstado, RevisionAprobador


@dataclass(frozen=True)
class ConversacionAprobacion:
    devolucion: RevisionAprobador
    reenvio: HistorialEstado
    respuesta: str


def respuesta_reenvio(comentario: str | None) -> str:
    for marcador in ("Respuesta a la observación: ", "Respuesta del analista: "):
        _, separador, respuesta = (comentario or "").partition(marcador)
        if separador:
            return respuesta.strip()
    return ""


def conversaciones_aprobacion(
    revisiones: list[RevisionAprobador], historial: list[HistorialEstado],
) -> list[ConversacionAprobacion]:
    """Relaciona cada reenvío con la devolución inmediatamente anterior."""
    envios = sorted(
        (h for h in historial if h.estado_nuevo == "PENDIENTE_APROBACION"),
        key=lambda h: (h.fecha_cambio, h.id),
    )
    decisiones = iter(sorted(revisiones, key=lambda r: (r.fecha_revision, r.id)))
    siguiente = next(decisiones, None)
    resultado = []
    for envio in envios:
        anterior = None
        while siguiente is not None and siguiente.fecha_revision <= envio.fecha_cambio:
            anterior = siguiente
            siguiente = next(decisiones, None)
        respuesta = respuesta_reenvio(envio.comentario)
        if anterior and anterior.decision == "DEVUELTO_CON_OBSERVACIONES" and respuesta:
            resultado.append(ConversacionAprobacion(anterior, envio, respuesta.strip()))
    return resultado

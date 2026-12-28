"""Casos de uso del calendario laboral y ampliación de revisiones."""
from dataclasses import dataclass
from datetime import date, datetime
from urllib.parse import urlsplit

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import permissions
from app.domain.calendario_laboral import CalendarioLaboral, DiaNoLaborable, LIMA, REGLAS, feriados_nacionales
from app.models import Auditoria, CalendarioExcepcion, TdrFirmado, TdrFirmadoRevision, TdrRevisionPaso, Usuario
from app.repositories import calendario_laboral as repo


@dataclass(frozen=True)
class CalendarioVista:
    anio: int
    nacionales: tuple[DiaNoLaborable, ...]
    excepciones: tuple[CalendarioExcepcion, ...]
    reglas: str = REGLAS


def calendario(db: Session, inicio: datetime) -> CalendarioLaboral:
    anio = inicio.astimezone(LIMA).year if inicio.tzinfo else inicio.year
    # Cubre también cierres institucionales largos, sin consultas por día.
    filas = repo.adicionales(db, date(anio, 1, 1), date(2100, 12, 31))
    return CalendarioLaboral(frozenset(f.fecha for f in filas))


def vencimiento(db: Session, inicio: datetime, dias: int) -> datetime:
    return calendario(db, inicio).sumar(inicio, dias)


def vista(db: Session, anio: int) -> CalendarioVista:
    return CalendarioVista(anio, feriados_nacionales(anio), repo.excepciones(db, anio))


def guardar(db: Session, actor: Usuario, dia: DiaNoLaborable, activo: bool, version: int) -> None:
    if permissions.ADMIN not in permissions.get_role_codes(actor):
        raise PermissionError("Solo un administrador puede configurar el calendario.")
    feriados_nacionales(dia.fecha.year)
    enlace = urlsplit(dia.fuente)
    if (not dia.nombre.strip() or len(dia.nombre) > 200 or len(dia.fuente) > 500
            or enlace.scheme != "https" or not enlace.hostname or enlace.username or enlace.password):
        raise ValueError("Indique el motivo y una fuente HTTPS válida (sin credenciales).")
    if version < 0 or dia.fecha in {f.fecha for f in feriados_nacionales(dia.fecha.year)}:
        raise ValueError("Los feriados nacionales no se modifican como excepciones.")
    try:
        if not repo.guardar(db, dia, activo, version, actor.id):
            raise ValueError("El calendario cambió. Recargue antes de guardar.")
        db.add(Auditoria(usuario_id=actor.id, evento="CALENDARIO_ACTUALIZADO", entidad="CALENDARIO",
            entidad_id=dia.fecha.isoformat(), detalle=f"Activo={activo}; versión={version + 1}", resultado="EXITOSO"))
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise ValueError("Otro administrador registró esta fecha. Recargue antes de guardar.") from error
    except Exception:
        db.rollback()
        raise


def etiqueta_plazo(paso: TdrRevisionPaso) -> str:
    extra = paso.dias_habiles_extra or 0
    if paso.tipo_plazo == "HABILES_PE":
        return f"{paso.dias} " + ("día hábil" if paso.dias == 1 else "días hábiles")
    base = paso.dias - extra
    texto = f"{base} " + ("día calendario" if base == 1 else "días calendario")
    return texto + (f" + {extra} días hábiles adicionales" if extra else " (plazo anterior)")


def etiquetas(pasos: list[TdrRevisionPaso]) -> dict[int, str]:
    return {p.id: etiqueta_plazo(p) for p in pasos}


def ampliar(db: Session, tdr: TdrFirmado, actor: Usuario, edicion: int,
            dias: int, motivo: str, rol: str) -> None:
    from app.services import documentos_tecnicos as dt
    if permissions.ADMIN not in permissions.get_role_codes(actor):
        raise PermissionError("Solo un administrador puede ampliar el plazo.")
    if not motivo.strip() or len(motivo) > 2000:
        raise dt.ErrorDocumento("Indique el motivo de la ampliación (máximo 2000 caracteres).")
    dt.reservar(db, tdr, edicion, ("PENDIENTE_VERIFICACION",))
    paso = next((p for p in dt.pasos_vigentes(tdr) if p.estado == "PENDIENTE" and p.rol == rol), None)
    if paso is None or paso.vence is None or not 1 <= dias <= 365 or paso.dias + dias > 365:
        raise dt.ErrorDocumento("No hay un plazo activo ampliable o el total superaría 365 días.")
    anterior = paso.vence
    paso.vence = vencimiento(db, anterior, dias)
    paso.dias += dias
    if paso.tipo_plazo != "HABILES_PE":
        paso.dias_habiles_extra = (paso.dias_habiles_extra or 0) + dias
    detalle = f"{rol}: {anterior.isoformat()} -> {paso.vence.isoformat()}. +{dias} días hábiles. {REGLAS}. Motivo: {motivo}"
    db.add(TdrFirmadoRevision(tdr_id=tdr.id, version=tdr.version, accion="ANEXOS_ACTUALIZADOS",
                             comentario=detalle, usuario_id=actor.id))
    db.add(Auditoria(usuario_id=actor.id, evento="DOCUMENTO_PLAZO_AMPLIADO", entidad="TDR",
                      entidad_id=str(tdr.id), detalle=detalle, resultado="EXITOSO"))

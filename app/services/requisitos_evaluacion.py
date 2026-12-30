"""Lista común de requisitos usada en las evaluaciones de un expediente."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CriterioEvaluacion


FUENTE_BASE = "BASE_TDR"
FUENTE_MANUAL = "BASE_MANUAL"

MAX_REQUISITOS_TDR = 20
_CATEGORIAS = (
    ("experiencia", "facturaci", "monto", "importe"),
    ("suscripci", "licencia", "cantidad", "usuario", "premium", "standard"),
    ("seguridad", "datos", "confidencial", "norma", "certific"),
    ("soporte", "capacit", "disponibilidad", "atenci"),
    ("plazo", "vigencia", "entregable", "garant"),
)


def priorizar(requisitos: list[str], limite: int = MAX_REQUISITOS_TDR) -> list[str]:
    """Escoge hasta veinte condiciones distintas y cubre áreas del TDR."""
    grupos: list[list[str]] = [[] for _ in range(len(_CATEGORIAS) + 1)]
    vistos: set[str] = set()
    for requisito in requisitos:
        texto = " ".join(requisito.split()).strip()
        clave = texto.casefold()
        if not texto or clave in vistos:
            continue
        vistos.add(clave)
        indice = next((i for i, palabras in enumerate(_CATEGORIAS)
                       if any(palabra in clave for palabra in palabras)), len(_CATEGORIAS))
        grupos[indice].append(texto)
    elegidos: list[str] = []
    while len(elegidos) < limite and any(grupos):
        for grupo in grupos:
            if grupo and len(elegidos) < limite:
                elegidos.append(grupo.pop(0))
    return elegidos


def listar(db: Session, expediente_id: int) -> list[str]:
    filas = db.execute(
        select(CriterioEvaluacion.requisito, CriterioEvaluacion.fuente).where(
            CriterioEvaluacion.expediente_id == expediente_id,
            CriterioEvaluacion.participante_expediente_id.is_(None),
            CriterioEvaluacion.fuente.in_((FUENTE_BASE, FUENTE_MANUAL)),
        ).order_by(CriterioEvaluacion.id.asc())
    ).all()
    manuales = [texto for texto, fuente in filas if fuente == FUENTE_MANUAL]
    claves_manuales = {texto.casefold() for texto in manuales}
    base = [texto for texto, fuente in filas
            if fuente == FUENTE_BASE and texto.casefold() not in claves_manuales]
    restantes = max(0, MAX_REQUISITOS_TDR - len(manuales))
    return manuales[:MAX_REQUISITOS_TDR] + priorizar(base, restantes)


def tiene_base_tdr(db: Session, expediente_id: int) -> bool:
    return db.scalar(
        select(CriterioEvaluacion.id).where(
            CriterioEvaluacion.expediente_id == expediente_id,
            CriterioEvaluacion.participante_expediente_id.is_(None),
            CriterioEvaluacion.fuente == FUENTE_BASE,
        ).limit(1)
    ) is not None


def reemplazar_base_tdr(db: Session, expediente_id: int, requisitos: list[str], usuario_id: int) -> list[str]:
    """Reemplaza solo los requisitos derivados del TDR para una reevaluación."""
    filas = db.scalars(
        select(CriterioEvaluacion).where(
            CriterioEvaluacion.expediente_id == expediente_id,
            CriterioEvaluacion.participante_expediente_id.is_(None),
            CriterioEvaluacion.fuente == FUENTE_BASE,
        )
    ).all()
    for fila in filas:
        db.delete(fila)
    db.flush()
    for requisito in requisitos:
        agregar(db, expediente_id, requisito, FUENTE_BASE, usuario_id)
    db.flush()
    return listar(db, expediente_id)


def agregar(db: Session, expediente_id: int, requisito: str, fuente: str, usuario_id: int) -> bool:
    texto = " ".join(requisito.split()).strip()
    if not texto or len(texto) > 1000 or fuente not in (FUENTE_BASE, FUENTE_MANUAL):
        raise ValueError("El requisito debe tener entre 1 y 1000 caracteres.")
    existente = db.scalars(
        select(CriterioEvaluacion).where(
            CriterioEvaluacion.expediente_id == expediente_id,
            CriterioEvaluacion.participante_expediente_id.is_(None),
            CriterioEvaluacion.fuente.in_((FUENTE_BASE, FUENTE_MANUAL)),
        )
    ).all()
    for item in existente:
        if item.requisito.casefold() == texto.casefold():
            if fuente == FUENTE_BASE and item.fuente == FUENTE_MANUAL:
                item.fuente = FUENTE_BASE
                db.flush()
            return False
    db.add(CriterioEvaluacion(
        expediente_id=expediente_id,
        participante_expediente_id=None,
        requisito=texto,
        resultado="NO_ACREDITADO",
        fuente=fuente,
        actualizado_por_id=usuario_id,
    ))
    db.flush()
    return True


def eliminar(db: Session, expediente_id: int, requisito: str) -> bool:
    """Quita un requisito común sin tocar resultados de proveedores."""
    texto = " ".join(requisito.split()).strip()
    if not texto or len(texto) > 1000:
        raise ValueError("Seleccione un requisito válido de la lista común.")
    filas = db.scalars(
        select(CriterioEvaluacion).where(
            CriterioEvaluacion.expediente_id == expediente_id,
            CriterioEvaluacion.participante_expediente_id.is_(None),
            CriterioEvaluacion.fuente.in_((FUENTE_BASE, FUENTE_MANUAL)),
        )
    ).all()
    fila = next((item for item in filas if item.requisito.casefold() == texto.casefold()), None)
    if fila is None:
        return False
    db.delete(fila)
    db.flush()
    return True

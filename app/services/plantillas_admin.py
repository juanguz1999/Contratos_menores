"""Registro, comprobación y activación explícita de plantillas institucionales."""
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
from pathlib import Path
from uuid import uuid4
from docx.oxml.ns import qn

from sqlalchemy.orm import Session
from app import permissions
from app.domain.plantillas_admin import ActivacionPlantilla, ConflictoPlantilla, EstadoPlantillas, VersionPlantilla
from app.integrations.validar_plantilla_docx import inspeccionar
from app.models import Auditoria, Usuario
from app.repositories import plantillas_admin as repo
from app.services import plantillas_tecnicas as pt
from app.services.docx_pdf import convertir_docx_a_pdf
from app.services.tdr.template_headings import nivel_encabezado, niveles_estilo


@dataclass(frozen=True)
class TipoPlantilla:
    tipo: str
    nombre: str
    vigente: str
    identificador: str
    marcadores: tuple[str, ...]
    versiones: tuple[VersionPlantilla, ...]
    historial: tuple[ActivacionPlantilla, ...]


def _autorizar(actor: Usuario) -> None:
    if not actor.activo or permissions.ADMIN not in permissions.get_role_codes(actor):
        raise PermissionError('Solo Administración puede gestionar plantillas.')


def _tipo(tipo: str) -> None:
    if tipo not in pt.ARCHIVOS:
        raise ValueError('Seleccione Servicios (TDR) o Bienes (EETT).')


def _fecha() -> str:
    return datetime.now(timezone.utc).isoformat()


def _motivo(motivo: str) -> str:
    if not 10 <= len(motivo.strip()) <= 500:
        raise ValueError('Indique un motivo de entre 10 y 500 caracteres.')
    return motivo.strip()


def _contar(document, styles) -> tuple[int, int, int]:
    mapping = niveles_estilo(styles)
    levels = Counter()
    previous = 0
    for paragraph in document.iter(qn('w:p')):
        level = nivel_encabezado(paragraph, mapping)
        if level is None:
            continue
        if level > previous + 1:
            raise ValueError('Los títulos saltan un nivel de esquema. Revise su jerarquía en Word.')
        number = paragraph.find('w:pPr/w:numPr/w:numId', paragraph.nsmap)
        ilvl = paragraph.find('w:pPr/w:numPr/w:ilvl', paragraph.nsmap)
        if number is not None and number.get(qn('w:val')) != '0':
            if ilvl is None or int(ilvl.get(qn('w:val'))) != level - 1:
                raise ValueError('Un título tiene una numeración distinta a su nivel de esquema. Corríjalo en Word.')
        levels[level] += 1
        previous = level
    return levels[1], levels[2], levels[3]


def _preparar(tipo: str, raw: bytes, nombre: str, actor: Usuario, motivo: str) -> tuple[VersionPlantilla, bytes]:
    permitted = set(pt.campos_por_marcador(tipo)) | set(pt.CLAVES_POR_TIPO[tipo]) | set(pt.variables_plantilla(tipo))
    inspected = inspeccionar(raw, permitted, _contar)
    missing = {'denominacion', 'area_usuaria'} - set(inspected.marcadores)
    if missing:
        raise ValueError('La plantilla debe conservar denominacion y area_usuaria.')
    if not inspected.niveles[0]:
        raise ValueError('Asigne al menos un título principal de nivel 1 al documento.')
    pdf = convertir_docx_a_pdf(inspected.ejemplo)
    version = VersionPlantilla(uuid4().hex, tipo, Path(nombre.replace('\\', '/')).name[:150],
        hashlib.sha256(raw).hexdigest(), _fecha(), actor.id, motivo, inspected.marcadores, inspected.niveles)
    return version, pdf


def pantalla(actor: Usuario) -> tuple[TipoPlantilla, ...]:
    _autorizar(actor)
    state = repo.leer()
    result = []
    for tipo, name in (('TDR', 'Servicios · TDR'), ('EETT', 'Bienes · EETT')):
        raw = pt.ruta_plantilla(tipo).read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        current = next((v.identificador for v in state.versiones if v.tipo == tipo and v.sha256 == digest), '')
        result.append(TipoPlantilla(tipo, name, digest, current, tuple(sorted(pt.variables_plantilla(tipo))),
            tuple(v for v in reversed(state.versiones) if v.tipo == tipo)[:20],
            tuple(a for a in reversed(state.activaciones) if a.tipo == tipo)[:20]))
    return tuple(result)


def _auditar(db: Session, actor: Usuario, evento: str, tipo: str) -> None:
    db.add(Auditoria(usuario_id=actor.id, evento=evento, entidad='PLANTILLA_INSTITUCIONAL',
        entidad_id=tipo, resultado='SOLICITADO', detalle='Operación administrativa validada; el resultado se conserva en el historial de versiones.'))
    db.commit()


def cargar(db: Session, actor: Usuario, tipo: str, raw: bytes, nombre: str, motivo: str) -> VersionPlantilla:
    _autorizar(actor)
    _tipo(tipo)
    motivo = _motivo(motivo)
    if not nombre.lower().endswith('.docx'):
        raise ValueError('Solo se admiten plantillas DOCX.')
    version, pdf = _preparar(tipo, raw, nombre, actor, motivo)
    # Antes de la primera sustitución conservar también la plantilla instalada.
    source = pt.ruta_plantilla(tipo).read_bytes()
    original, original_pdf = _preparar(tipo, source, pt.ARCHIVOS[tipo], actor, 'Plantilla instalada antes de registrar una actualización.')
    _auditar(db, actor, 'PLANTILLA_CARGA_SOLICITADA', tipo)
    with repo.bloqueo():
        state = repo.leer()
        versions = list(state.versiones)
        if not any(v.tipo == tipo and v.sha256 == original.sha256 for v in versions):
            repo.conservar(original, source, original_pdf)
            versions.append(original)
        repo.conservar(version, raw, pdf)
        repo.guardar(EstadoPlantillas(tuple(versions) + (version,), state.activaciones))
    return version


def version(actor: Usuario, tipo: str, identificador: str) -> VersionPlantilla:
    _autorizar(actor)
    _tipo(tipo)
    result = next((v for v in repo.leer().versiones if v.tipo == tipo and v.identificador == identificador), None)
    if result is None:
        raise LookupError('No se encontró esa versión para el tipo de documento seleccionado.')
    return result


def descargar(actor: Usuario, tipo: str, identificador: str, extension: str) -> Path:
    return repo.archivo(version(actor, tipo, identificador), extension)


def vigente(actor: Usuario, tipo: str) -> Path:
    _autorizar(actor)
    _tipo(tipo)
    return pt.ruta_plantilla(tipo)


def activar(db: Session, actor: Usuario, tipo: str, identificador: str, esperada: str, motivo: str) -> None:
    selected = version(actor, tipo, identificador)
    motivo = _motivo(motivo)
    repo.archivo(selected, 'docx')
    _auditar(db, actor, 'PLANTILLA_ACTIVACION_SOLICITADA', tipo)
    with repo.bloqueo():
        actual = hashlib.sha256(pt.ruta_plantilla(tipo).read_bytes()).hexdigest()
        if actual != esperada:
            raise ConflictoPlantilla('La plantilla vigente cambió. Recargue y revise antes de activar otra versión.')
        state = repo.leer()
        activation = ActivacionPlantilla(tipo, selected.identificador, _fecha(), actor.id, motivo)
        repo.guardar(EstadoPlantillas(state.versiones, state.activaciones + (activation,)))
    # El editor actualiza su esquema al abrir; aquí la publicación solo cambia
    # el manifiesto de forma atómica y no regenera documentos de usuarios.

"""Catálogo de encabezados y alcance de revisión asignado por administración."""
from dataclasses import dataclass
import hashlib
import json
import re

from docx import Document
from docx.oxml.ns import qn
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Auditoria, ConfiguracionRevisionPaso, ConfiguracionSeccionesRevision, Rol, TdrFirmado, Usuario
from app.services import documentos_tecnicos as dt, plantillas_tecnicas as pt
from app.services.tdr.template_headings import nivel_encabezado, niveles_estilo
from app.services.tdr.template_metadata_cache import metadatos_plantilla


@dataclass(frozen=True)
class Apartado:
    value: str
    label: str
    level: int
    ancestors: tuple[str, ...]
    fields: tuple[str, ...]


@dataclass(frozen=True)
class EspecialidadApartados:
    rol: str
    nombre: str


@dataclass(frozen=True)
class PanelApartados:
    apartados: tuple[Apartado, ...]
    asignaciones: dict[str, list[str]]
    especialidades: tuple[EspecialidadApartados, ...]


@metadatos_plantilla
def catalogo(tipo: str) -> tuple[Apartado, ...]:
    doc = Document(pt.ruta_plantilla(tipo))
    estilos = niveles_estilo(doc.styles.element)
    pila: list[tuple[int, str, str]] = []
    filas: list[Apartado] = []
    campos: dict[str, list[str]] = {}
    marcadores = pt.campos_por_marcador(tipo)
    for p in doc.element.body.iter(qn("w:p")):
        texto = " ".join("".join(t.text or "" for t in p.iter(qn("w:t"))).split())
        nivel = nivel_encabezado(p, estilos)
        if nivel and texto:
            while pila and pila[-1][0] >= nivel:
                pila.pop()
            ruta = "/".join([item[2] for item in pila] + [texto])
            clave = "apartado_" + hashlib.sha256(ruta.encode()).hexdigest()[:24]
            etiqueta = " › ".join([item[2] for item in pila] + [texto])
            filas.append(Apartado(clave, etiqueta, nivel, tuple(item[1] for item in pila), ()))
            pila.append((nivel, clave, texto))
        for marcador in re.findall(r"{{\s*(?:r\s+)?([^{}]+?)\s*}}", texto):
            campo = marcadores.get(marcador, marcador)
            for _, clave, _ in pila:
                campos.setdefault(clave, []).append(campo)
    return tuple(Apartado(f.value, f.label, f.level, f.ancestors,
                         tuple(dict.fromkeys(campos.get(f.value, ())))) for f in filas)


def configuracion(db: Session, tipo: str) -> dict[str, list[str]]:
    filas = db.scalars(select(ConfiguracionSeccionesRevision).where(
        ConfiguracionSeccionesRevision.tipo == tipo))
    return {fila.rol: json.loads(fila.secciones_json) for fila in filas}


def panel(db: Session) -> dict[str, PanelApartados]:
    return {tipo: PanelApartados(catalogo(tipo), configuracion(db, tipo), especialidades(db, tipo))
            for tipo in ("TDR", "EETT")}


def especialidades(db: Session, tipo: str) -> tuple[EspecialidadApartados, ...]:
    filas = db.execute(select(Rol.codigo, Rol.nombre).join(
        ConfiguracionRevisionPaso, ConfiguracionRevisionPaso.rol == Rol.codigo
    ).where(ConfiguracionRevisionPaso.tipo == tipo, Rol.activo == True)  # noqa: E712
      .order_by(ConfiguracionRevisionPaso.orden, ConfiguracionRevisionPaso.id))
    return tuple(EspecialidadApartados(codigo, nombre) for codigo, nombre in filas)


def etiquetas(tipo: str) -> dict[str, str]:
    return dict(dt.ETIQUETAS, **{a.value: a.label for a in catalogo(tipo)})


def guardar(db: Session, actor: Usuario, tipo: str, rol: str, secciones: list[str], todos: bool) -> None:
    if tipo not in ("TDR", "EETT"):
        raise ValueError("Tipo de documento no válido.")
    titular = db.get(Rol, rol)
    if titular is None or not titular.activo:
        raise ValueError("Seleccione una especialidad activa.")
    validas = {a.value for a in catalogo(tipo)}
    if not todos and (not secciones or not set(secciones) <= validas):
        raise ValueError("Seleccione al menos un apartado válido para esta especialidad.")
    fila = db.get(ConfiguracionSeccionesRevision, (tipo, rol))
    if fila is None:
        fila = ConfiguracionSeccionesRevision(tipo=tipo, rol=rol)
        db.add(fila)
    fila.secciones_json = json.dumps([] if todos else sorted(set(secciones)))
    fila.modificado_por_id = actor.id
    db.add(Auditoria(usuario_id=actor.id, evento="SECCIONES_REVISION_MODIFICADAS",
        entidad="FLUJO", entidad_id=f"{tipo}:{rol}", resultado="EXITOSO",
        detalle=json.dumps({"todos": todos, "secciones": json.loads(fila.secciones_json)})))
    db.commit()


def opciones(db: Session, tdr: TdrFirmado, usuario: Usuario) -> list[dict[str, str]]:
    paso = dt.paso_para_usuario(tdr, usuario)
    fila = db.get(ConfiguracionSeccionesRevision, (tdr.tipo_documento, paso.rol)) if paso else None
    asignadas = set(json.loads(fila.secciones_json)) if fila else set()
    apartados = catalogo(tdr.tipo_documento)
    if asignadas:
        permitidos = [a for a in apartados if a.value in asignadas or asignadas.intersection(a.ancestors)]
        resultado = [{"value": a.value, "label": a.label} for a in permitidos]
        if tdr.datos_json and not dt.cargar(tdr.datos_json).get("_word_manual"):
            campos = {campo for a in permitidos for campo in a.fields}
            resultado.extend({"value": k, "label": etiqueta} for k, etiqueta, aplica, _
                             in dt.campos_para(dt.cargar(tdr.datos_json))
                             if k in campos and aplica in ("ambos", tdr.tipo_documento))
        return resultado
    resultado = [{"value": "general", "label": "Documento en general"}]
    if not fila and dt.cargar(tdr.datos_json).get("_word_manual"):
        return resultado
    resultado.extend({"value": a.value, "label": a.label} for a in apartados)
    if tdr.datos_json:
        resultado.extend({"value": k, "label": etiqueta} for k, etiqueta, aplica, _
                         in dt.campos_para(dt.cargar(tdr.datos_json))
                         if aplica in ("ambos", tdr.tipo_documento))
        resultado.append({"value": "revisar_ssoma", "label": "Participación de SSOMA"})
    return resultado


def validar(db: Session, tdr: TdrFirmado, usuario: Usuario, campo: str | None) -> None:
    opciones_validas = {o["value"] for o in opciones(db, tdr, usuario)}
    if (campo or "general") not in opciones_validas:
        raise dt.ErrorDocumento("Seleccione un apartado autorizado por el administrador para su especialidad.")

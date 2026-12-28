"""Registro transaccional e idempotente de TDR/EETT cargados como PDF."""
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import logging

from fastapi import UploadFile
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from app import areas, permissions
from app.integrations import graph_directory
from app.models import Auditoria, TdrFirmado, TdrFirmadoRevision, Usuario
from app.repositories import cargas_tdr as repo
from app.services import documentos_tecnicos as dt, flujos, jefes_departamento
from app.services import firma_orden as fo, gerente_tdr, organizacion_creadores
from app.services import carga_tdr_archivos as archivos
from app.services.pdf import save_pdf_bytes

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class EntradaCarga:
    tipo: str
    denominacion: str
    area: str
    jefe: str
    clave: str = ""
    elaborador: str = ""


@dataclass(frozen=True)
class RequisitosFirma:
    jefe_requerido: bool
    gerente_requerido: bool


@dataclass(frozen=True)
class ResultadoCarga:
    id: int
    codigo: str
    reintento: bool = False


class ErrorCarga(ValueError):
    def __init__(self, mensaje: str, campo: str = "file", status: int = 422):
        super().__init__(mensaje)
        self.campo = campo
        self.status = status


def nuevo_codigo(db: Session, tipo: str) -> str:
    try:
        return repo.siguiente_codigo(db, tipo)
    except repo.ReservaOcupada as error:
        raise ErrorCarga(str(error), status=503) from error


def requisitos_firma(db: Session) -> RequisitosFirma:
    ruta = fo.plantilla_firma(db, "TDR")
    return RequisitosFirma(
        any(rol == fo.FIRMA_JEFE_AREA for _, rol, _, _ in ruta),
        any(rol == fo.FIRMA_GERENTE_AREA or (paso == 3 and rol == permissions.GERENTE)
            for paso, rol, _, _ in ruta))


def _validar_datos(db: Session, entrada: EntradaCarga) -> str:
    if len(entrada.tipo) > 50 or not repo.tipo_activo(db, entrada.tipo):
        raise ErrorCarga("Indique si el documento es un TDR o unas EETT.", "tipo_documento")
    if not entrada.denominacion or len(entrada.denominacion) > 500:
        raise ErrorCarga("Indique una denominación de hasta 500 caracteres.", "denominacion")
    area = areas.canonica(entrada.area)
    if area is None:
        raise ErrorCarga("Seleccione el área usuaria de la lista.", "area_usuaria")
    if not flujos.ruta_revision(db, entrada.tipo):
        raise ErrorCarga(f"Administración no configuró una ruta de revisión para {entrada.tipo}.", "tipo_documento")
    return area


def _resolver_jefe(db: Session, usuario: Usuario, entrada: EntradaCarga) -> Usuario | None:
    requisitos = requisitos_firma(db)
    jefe = None
    if entrada.jefe:
        jefe = jefes_departamento.resolver(db, entrada.jefe, usuario.id, incluir_autor=True)
        if jefe is None or not jefe.activo:
            raise ErrorCarga("Seleccione un jefe del área entre los integrantes activos de su departamento en Entra ID.", "jefe_area_id")
    elif requisitos.jefe_requerido:
        perfil = graph_directory.jefe_de(usuario.correo)
        jefe = jefes_departamento.sugerido(db, usuario, perfil, crear=True) if perfil and perfil.get("correo") else None
        if jefe and (not jefe.activo or jefe.id == usuario.id):
            jefe = None
    if requisitos.jefe_requerido and jefe is None:
        raise ErrorCarga("Seleccione al jefe del área usuaria que firmará el documento.", "jefe_area_id")
    if requisitos.gerente_requerido:
        gerente, mensaje = gerente_tdr.resolver(db, usuario)
        if gerente is None:
            raise ErrorCarga(mensaje, "jefe_area_id")
    return jefe


def _clave(usuario_id: int, entrada: EntradaCarga, raw: bytes) -> str:
    if entrada.clave and not 16 <= len(entrada.clave) <= 100:
        raise ErrorCarga("El formulario venció. Abra de nuevo la pantalla de carga.")
    # Los clientes anteriores sin clave conservan protección para cargas idénticas.
    solicitud = entrada.clave or json.dumps((entrada.tipo, entrada.denominacion,
        entrada.area, entrada.jefe, hashlib.sha256(raw).hexdigest()))
    return hashlib.sha256(f"carga-pdf:{usuario_id}:{solicitud}".encode()).hexdigest()


def _resolver_elaborador(db: Session, usuario: Usuario, entrada: EntradaCarga) -> Usuario:
    if not entrada.elaborador or entrada.elaborador == str(usuario.id):
        return usuario
    elegido = jefes_departamento.resolver(db, entrada.elaborador, usuario.id, incluir_autor=True)
    if elegido is None:
        raise ErrorCarga("Seleccione un responsable activo de su departamento en Entra ID.", "elaborador_id")
    return elegido


def _reintento(existente: TdrFirmado, entrada: EntradaCarga, raw: bytes) -> ResultadoCarga:
    inicial = next((r for r in existente.revisiones if r.accion == "CARGA" and r.version == 1), None)
    sha_original = inicial.hash_sha256 if inicial else existente.hash_sha256
    area = areas.canonica(entrada.area)
    if entrada.elaborador and not jefes_departamento.coincide_seleccion(
            entrada.elaborador, existente.elaborador or existente.cargado_por):
        raise ErrorCarga("La solicitud ya fue registrada con otro elaborador. Abra una nueva carga.", status=409)
    if (sha_original != hashlib.sha256(raw).hexdigest()
            or existente.tipo_documento != entrada.tipo
            or existente.denominacion != entrada.denominacion
            or (area is not None and existente.area_usuaria != area)
            or (entrada.jefe and not jefes_departamento.coincide_seleccion(entrada.jefe, existente.jefe_area))):
        raise ErrorCarga("La solicitud ya fue registrada con otro contenido. Abra una nueva carga.", status=409)
    return ResultadoCarga(existente.id, existente.codigo, True)


@dataclass(frozen=True)
class RegistroCarga:
    entrada: EntradaCarga
    area: str
    jefe_id: int | None
    clave: str
    codigo: str
    fecha: datetime
    origen: organizacion_creadores.OrganizacionCreador


@dataclass(frozen=True)
class PdfGuardado:
    nombre: str
    ruta: str
    sha: str
    tamano: int
    analisis: str


def _registrar(db: Session, usuario: Usuario, registro: RegistroCarga, archivo: PdfGuardado) -> TdrFirmado:
    entrada = registro.entrada
    elaborador = _resolver_elaborador(db, usuario, entrada)
    tdr = TdrFirmado(
        codigo=registro.codigo,
        fecha_creacion=registro.fecha,
        tipo_documento=entrada.tipo,
        denominacion=entrada.denominacion,
        area_usuaria=registro.area,
        especialista_firmante=elaborador.nombre_completo or elaborador.correo,
        elaborador_id=elaborador.id,
        estado="PENDIENTE_VERIFICACION",
        version=1,
        nombre_archivo=archivo.nombre,
        url_archivo=archivo.ruta,
        hash_sha256=archivo.sha,
        tamano_bytes=archivo.tamano,
        firma_estado="SIN_FIRMA",
        firma_analisis=archivo.analisis,
        cargado_por_id=usuario.id,
        jefe_area_id=registro.jefe_id,
        clave_creacion=registro.clave,
    )
    organizacion_creadores.registrar(tdr, usuario, registro.origen)
    db.add(tdr)
    db.flush()
    dt.preparar_pasos(db, tdr, {})
    db.add(TdrFirmadoRevision(
        tdr_id=tdr.id,
        version=1,
        accion="CARGA",
        comentario="PDF sin firmar registrado para revisión.",
        nombre_archivo=archivo.nombre,
        url_archivo=archivo.ruta,
        hash_sha256=archivo.sha,
        usuario_id=usuario.id,
    ))
    db.add(Auditoria(
        usuario_id=usuario.id,
        evento="TDR_FIRMADO_CARGADO",
        entidad="TDR_FIRMADO",
        entidad_id=str(tdr.id),
        detalle=f"{registro.codigo} registrado para revisión por especialidades.",
        resultado="EXITOSO",
    ))
    for paso in dt.pasos_vigentes(tdr):
        dt.encolar_aviso(db, tdr, f"revision-{paso.rol}", "Documento enviado a revisión",
                        rol=paso.rol, url=f"/tdr-eett/{tdr.id}")
    return tdr


def _limpiar_fallo(db: Session, ruta: str | None, clave: str, usuario_id: int) -> None:
    try:
        db.rollback()
    except SQLAlchemyError:
        logger.warning("No se pudo revertir la conexión; se conserva el archivo de carga.")
        return
    if not ruta:
        return
    # Si la confirmación se perdió, comprobar el registro antes de borrar su PDF.
    try:
        confirmado = repo.por_clave(db, clave, usuario_id)
    except Exception:
        logger.warning("No se pudo confirmar la transacción de carga; se conserva su archivo.")
        return
    if confirmado is None or confirmado.url_archivo != ruta:
        archivos.borrar_nuevo(ruta)


def registrar(db: Session, usuario: Usuario, entrada: EntradaCarga, archivo: UploadFile) -> ResultadoCarga:
    if not permissions.puede_cargar_tdr(usuario):
        raise ErrorCarga("Su perfil actual no permite cargar TDR/EETT.", status=403)
    ruta = None
    clave = ""
    try:
        raw = archivos.leer_pdf(archivo)
        clave = _clave(usuario.id, entrada, raw)
        repo.reservar(db, f"carga-pdf.{clave}")
        existente = repo.por_clave(db, clave, usuario.id)
        if existente:
            return _reintento(existente, entrada, raw)
        area = _validar_datos(db, entrada)
        jefe = _resolver_jefe(db, usuario, entrada)
        elaborador = _resolver_elaborador(db, usuario, entrada)
        if jefe and jefe.id == elaborador.id:
            raise ErrorCarga("Elija personas distintas para la elaboración y la firma del jefe del área.", "jefe_area_id")
        analisis = archivos.validar_sin_firma(archivo, raw)
        origen = organizacion_creadores.consultar(usuario)
        codigo = nuevo_codigo(db, entrada.tipo)
        fecha = datetime.now()
        ruta, sha, _ = save_pdf_bytes(raw, codigo, "v1", fecha_tdr=fecha)
        registro = RegistroCarga(entrada, area, jefe.id if jefe else None, clave, codigo, fecha, origen)
        guardado = PdfGuardado(archivo.filename, ruta, sha, len(raw), json.dumps(analisis, ensure_ascii=False))
        tdr = _registrar(db, usuario, registro, guardado)
        resultado = ResultadoCarga(tdr.id, tdr.codigo)
        db.commit()
        return resultado
    except Exception as error:
        _limpiar_fallo(db, ruta, clave, usuario.id)
        if isinstance(error, repo.ReservaOcupada):
            raise ErrorCarga(str(error), status=503) from error
        if isinstance(error, SQLAlchemyError):
            raise ErrorCarga("No se pudo confirmar el registro. Vuelva a enviar; se comprobará si ya fue guardado.",
                             status=503) from error
        raise

"""Corrección de un TDR/EETT ya usado sin alterar el documento firmado original."""

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Auditoria, Documento, Expediente, HistorialEstado, Notificacion, TdrFirmado, TdrFirmadoRevision, Usuario
from app.services import documentos_tecnicos as dt
from app.services.storage_paths import carpeta_expediente


TIPOS = ("TDR", "EETT", "PROVEEDORES_PROPUESTOS", "INFORME_TECNICO_PREVIO")


def codigo_visible(db: Session, tdr: TdrFirmado) -> str:
    """Conserva el número del documento a través de sus correcciones."""
    actual = tdr
    visitados = {tdr.id}
    while actual.correccion_de_id and actual.correccion_de_id not in visitados:
        visitados.add(actual.correccion_de_id)
        padre = db.get(TdrFirmado, actual.correccion_de_id)
        if padre is None:
            break
        actual = padre
    return actual.codigo


def version_visible(db: Session, tdr: TdrFirmado) -> int:
    """Número acumulado de versión del documento lógico."""
    version = tdr.version or 0
    actual = tdr
    visitados = {tdr.id}
    while actual.correccion_de_id and actual.correccion_de_id not in visitados:
        visitados.add(actual.correccion_de_id)
        padre = db.get(TdrFirmado, actual.correccion_de_id)
        if padre is None:
            break
        version += padre.version or 0
        actual = padre
    return version


def pendiente(db: Session, original: TdrFirmado | None) -> TdrFirmado | None:
    if original is None:
        return None
    return db.scalar(select(TdrFirmado).where(
        TdrFirmado.correccion_de_id == original.id,
        TdrFirmado.expediente_id.is_(None),
    ).order_by(TdrFirmado.id.desc()).limit(1))


def crear(db: Session, original: TdrFirmado, actor: Usuario, revision_id: int, observacion: str) -> TdrFirmado:
    """Abre una copia editable para el área; la firma y el expediente quedan intactos."""
    if original.estado != "CONFORME" or original.expediente_id is None:
        raise ValueError("El TDR/EETT original debe estar firmado y vinculado.")
    if pendiente(db, original):
        raise ValueError("Ya existe una corrección en curso para este documento.")
    codigo = f"COR-{original.id}-{revision_id}"
    if len(codigo) > 30:
        raise ValueError("El código del TDR/EETT no admite otra corrección; contacte al administrador.")
    nuevo = TdrFirmado(
        codigo=codigo, correccion_de_id=original.id,
        tipo_documento=original.tipo_documento, denominacion=original.denominacion,
        area_usuaria=original.area_usuaria, especialista_firmante=original.especialista_firmante,
        estado="OBSERVADO", version=0, edicion=0,
        nombre_archivo=original.nombre_archivo, url_archivo=original.url_archivo,
        hash_sha256=original.hash_sha256, tamano_bytes=original.tamano_bytes,
        firma_estado="SIN_FIRMA", datos_json=original.datos_json,
        cargado_por_id=original.cargado_por_id, jefe_area_id=original.jefe_area_id,
        elaborador_id=original.elaborador_id,
        creador_gerencia=original.creador_gerencia, creador_area=original.creador_area,
        proveedores_nombre_archivo=original.proveedores_nombre_archivo,
        proveedores_url_archivo=original.proveedores_url_archivo,
        proveedores_hash_sha256=original.proveedores_hash_sha256,
        informe_nombre_archivo=original.informe_nombre_archivo,
        informe_url_archivo=original.informe_url_archivo,
        informe_hash_sha256=original.informe_hash_sha256,
        observacion_verificacion=observacion,
    )
    db.add(nuevo)
    db.flush()
    db.add(TdrFirmadoRevision(
        tdr_id=nuevo.id, version=0, accion="CORRECCION_EXPEDIENTE",
        comentario=f"Derivado de {original.codigo} para corregir el expediente {original.expediente.codigo}. Observación: {observacion}",
        nombre_archivo=original.nombre_archivo, url_archivo=original.url_archivo,
        hash_sha256=original.hash_sha256, usuario_id=actor.id,
    ))
    return nuevo


def aplicar_si_corresponde(db: Session, nuevo: TdrFirmado, actor: Usuario) -> Expediente | None:
    """Al completar las firmas, sustituye la copia vigente de forma transaccional."""
    if not nuevo.correccion_de_id or nuevo.estado != "CONFORME":
        return None
    original = db.get(TdrFirmado, nuevo.correccion_de_id)
    if original is None or original.expediente_id is None:
        raise ValueError("El TDR/EETT original ya no respalda un expediente.")
    expediente = db.get(Expediente, original.expediente_id)
    if expediente is None or expediente.estado != "PENDIENTE_ENVIO_APROBACION":
        raise ValueError("El expediente ya no está pendiente de subsanación.")

    carpeta = carpeta_expediente(expediente.codigo, expediente.fecha_creacion)
    carpeta.mkdir(parents=True, exist_ok=True)
    archivos = (
        (nuevo.tipo_documento, nuevo.nombre_archivo, nuevo.url_archivo, nuevo.hash_sha256),
        ("PROVEEDORES_PROPUESTOS", nuevo.proveedores_nombre_archivo,
         nuevo.proveedores_url_archivo, nuevo.proveedores_hash_sha256),
        ("INFORME_TECNICO_PREVIO", nuevo.informe_nombre_archivo,
         nuevo.informe_url_archivo, nuevo.informe_hash_sha256),
    )
    nuevos_documentos = []
    for tipo, nombre, url, sha in archivos:
        if not url:
            if tipo == nuevo.tipo_documento:
                raise ValueError(f"Falta el documento obligatorio {tipo}.")
            continue
        origen = Path(url)
        if not origen.is_file():
            raise ValueError(f"No se encuentra el archivo de {tipo}.")
        destino = carpeta / f"{tipo.lower()}_correccion_{nuevo.id}_{(sha or 'doc')[:10]}.pdf"
        destino.write_bytes(origen.read_bytes())
        nuevos_documentos.append(Documento(
            expediente_id=expediente.id, tipo_documento=tipo,
            nombre_archivo=nombre or origen.name, url_archivo=str(destino),
            hash_sha256=sha, mime_type="application/pdf", tamano_bytes=destino.stat().st_size,
            estado_documento="VIGENTE", cargado_por_id=actor.id,
        ))

    anteriores = list(db.scalars(select(Documento).where(
        Documento.expediente_id == expediente.id,
        Documento.tipo_documento.in_(TIPOS),
        Documento.estado_documento == "VIGENTE",
    )).all())
    for anterior in anteriores:
        anterior.estado_documento = "HISTORICO"
    db.add_all(nuevos_documentos)
    if nuevo.datos_json:
        expediente.datos_tecnicos_json = nuevo.datos_json
        expediente.copia_ssoma = bool(dt.cargar(nuevo.datos_json).get("copia_ssoma"))
    original.expediente_id = None
    original.estado = "SUSTITUIDO"
    db.flush()
    nuevo.expediente_id = expediente.id
    db.add(TdrFirmadoRevision(
        tdr_id=nuevo.id, version=nuevo.version, accion="USADO_EN_EXPEDIENTE",
        comentario=f"Sustituyó a {original.codigo} en {expediente.codigo} tras nueva revisión y firma.",
        usuario_id=actor.id,
    ))
    db.add(HistorialEstado(
        expediente_id=expediente.id, estado_anterior=expediente.estado,
        estado_nuevo=expediente.estado,
        comentario=f"Nueva versión de {codigo_visible(db, nuevo)} incorporada tras revisión y firma. El expediente puede volver a enviarse a aprobación.",
        usuario_id=actor.id,
    ))
    db.add(Auditoria(
        usuario_id=actor.id, usuario_correo=actor.correo, expediente_id=expediente.id,
        evento="TDR_CORRECCION_APLICADA", entidad="TDR_FIRMADO", entidad_id=str(nuevo.id),
        detalle=f"{original.codigo} sustituido por {nuevo.codigo} en {expediente.codigo}.",
        resultado="EXITOSO",
    ))
    if expediente.analista_responsable_id:
        db.add(Notificacion(
            usuario_id=expediente.analista_responsable_id,
            titulo=f"Corrección lista: {expediente.codigo}"[:200],
            mensaje=f"La nueva versión de {codigo_visible(db, nuevo)} completó la revisión y las firmas. Revise el PDF actualizado y responda la observación antes de reenviar.",
            url=f"/expedientes/{expediente.id}#seccion-aprobacion", tipo="success", leida=False,
        ))
    return expediente

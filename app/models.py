"""
Modelos SQLAlchemy de la base BD_CONTRATOS_MENORES.

Estos modelos representan únicamente información propia de la aplicación.
Los datos del requerimiento se consultan en BD_SPRING usando CompaniaSocio
y RequisicionNumero, por lo que no se duplican en esta base.
"""

from datetime import date, datetime
from typing import Optional

from sqlalchemy import BigInteger, CheckConstraint, Date, ForeignKey, Integer, Numeric, String, Text, Unicode, UnicodeText, UniqueConstraint, text
from sqlalchemy.dialects.mssql import DATETIME2 as DateTime
from sqlalchemy.dialects.mssql import ROWVERSION, UNIQUEIDENTIFIER
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.domain.historial_tdr import ACCIONES_REVISION_TDR


class ConfiguracionAnalistaPredeterminado(Base):
    __tablename__ = "ConfiguracionAnalistaPredeterminado"
    __table_args__ = {"schema": "cm"}
    id: Mapped[int] = mapped_column("Id", Integer, primary_key=True)
    analista_id: Mapped[Optional[int]] = mapped_column("AnalistaId", ForeignKey("cm.Usuario.UsuarioId"))
    version: Mapped[int] = mapped_column("Version", Integer, nullable=False, default=0)


class ConfiguracionCorreoSistema(Base):
    __tablename__ = "ConfiguracionCorreoSistema"
    __table_args__ = {"schema": "cm"}
    id: Mapped[int] = mapped_column("Id", Integer, primary_key=True)
    habilitado: Mapped[bool] = mapped_column("Habilitado", nullable=False)
    html: Mapped[str] = mapped_column("Html", Text, nullable=False)
    version: Mapped[int] = mapped_column("Version", Integer, nullable=False)
    modificado_por_id: Mapped[Optional[int]] = mapped_column("ModificadoPorId", ForeignKey("cm.Usuario.UsuarioId"))


class ConfiguracionTipoCorreoSistema(Base):
    __tablename__ = "ConfiguracionTipoCorreoSistema"
    __table_args__ = {"schema": "cm"}
    codigo: Mapped[str] = mapped_column("Codigo", String(80), primary_key=True)
    habilitado: Mapped[bool] = mapped_column("Habilitado", nullable=False)
    html: Mapped[str] = mapped_column("Html", UnicodeText, nullable=False)
    asunto: Mapped[str] = mapped_column("Asunto", Unicode(500), nullable=False)
    version: Mapped[int] = mapped_column("Version", Integer, nullable=False)
    modificado_por_id: Mapped[Optional[int]] = mapped_column("ModificadoPorId", ForeignKey("cm.Usuario.UsuarioId"))


class VersionTipoCorreoSistema(Base):
    __tablename__ = "VersionTipoCorreoSistema"
    __table_args__ = {"schema": "cm"}
    codigo: Mapped[str] = mapped_column("Codigo", String(80), primary_key=True)
    version: Mapped[int] = mapped_column("Version", Integer, primary_key=True)
    habilitado: Mapped[bool] = mapped_column("Habilitado", nullable=False)
    html: Mapped[str] = mapped_column("Html", UnicodeText, nullable=False)
    asunto: Mapped[str] = mapped_column("Asunto", Unicode(500), nullable=False)
    usuario_id: Mapped[int] = mapped_column("UsuarioId", ForeignKey("cm.Usuario.UsuarioId"))
    motivo: Mapped[str] = mapped_column("Motivo", Unicode(500), nullable=False)
    fecha: Mapped[datetime] = mapped_column("Fecha", DateTime, server_default=text("SYSDATETIME()"))


class VersionCorreoSistema(Base):
    __tablename__ = "VersionCorreoSistema"
    __table_args__ = {"schema": "cm"}
    version: Mapped[int] = mapped_column("Version", Integer, primary_key=True)
    habilitado: Mapped[bool] = mapped_column("Habilitado", nullable=False)
    html: Mapped[str] = mapped_column("Html", Text, nullable=False)
    usuario_id: Mapped[int] = mapped_column("UsuarioId", ForeignKey("cm.Usuario.UsuarioId"))
    motivo: Mapped[str] = mapped_column("Motivo", String(500), nullable=False)
    fecha: Mapped[datetime] = mapped_column("Fecha", DateTime, server_default=text("SYSDATETIME()"))


class Rol(Base):
    """Catálogo de roles de la aplicación.

    Las asignaciones viven exclusivamente en ``UsuarioRol``; las reglas de
    autorización se mantienen en :mod:`app.permissions`.
    """

    __tablename__ = "Rol"
    __table_args__ = {"schema": "cm"}

    codigo: Mapped[str] = mapped_column("Codigo", String(40), primary_key=True)
    nombre: Mapped[str] = mapped_column("Nombre", String(100), nullable=False)
    activo: Mapped[bool] = mapped_column("Activo", nullable=False, server_default=text("1"))
    fecha_creacion: Mapped[datetime] = mapped_column(
        "FechaCreacion", DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )


class CargoFirma(Base):
    """Cargo de Microsoft 365 que define quién tiene un rol de firma
    (migración 2026-10-22). Ver app/services/cargos_firma.py."""

    __tablename__ = "CargoFirma"
    __table_args__ = {"schema": "cm"}

    rol: Mapped[str] = mapped_column("Rol", String(40), ForeignKey("cm.Rol.Codigo"), primary_key=True)
    cargo: Mapped[Optional[str]] = mapped_column("Cargo", String(200), nullable=True)
    firmantes_entra: Mapped[Optional[str]] = mapped_column("FirmantesEntra", Text, nullable=True)
    fecha_modificacion: Mapped[datetime] = mapped_column(
        "FechaModificacion", DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )
    modificado_por: Mapped[Optional[str]] = mapped_column("ModificadoPor", String(200), nullable=True)


class ConfiguracionCompletadoIA(Base):
    """Interruptor global del completado; independiente de otras funciones de IA."""

    __tablename__ = "ConfiguracionCompletadoIA"
    __table_args__ = {"schema": "cm"}
    id: Mapped[int] = mapped_column("Id", Integer, primary_key=True, autoincrement=False)
    habilitado: Mapped[bool] = mapped_column("Habilitado", nullable=False)
    version: Mapped[int] = mapped_column("Version", Integer, nullable=False, default=0)
    modificado_por_id: Mapped[Optional[int]] = mapped_column(
        "ModificadoPorId", ForeignKey("cm.Usuario.UsuarioId"), nullable=True
    )
    fecha_modificacion: Mapped[datetime] = mapped_column(
        "FechaModificacion", DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )


class ConfiguracionAvisoSSOMA(Base):
    """Habilita la elección del revisor SSOMA y el envío posterior de avisos de OS."""
    __tablename__ = "ConfiguracionAvisoSSOMA"
    __table_args__ = {"schema": "cm"}
    id: Mapped[int] = mapped_column("Id", Integer, primary_key=True, autoincrement=False)
    habilitado: Mapped[bool] = mapped_column("Habilitado", nullable=False, default=True)
    version: Mapped[int] = mapped_column("Version", Integer, nullable=False, default=0)
    modificado_por_id: Mapped[Optional[int]] = mapped_column("ModificadoPorId", ForeignKey("cm.Usuario.UsuarioId"))
    fecha_modificacion: Mapped[datetime] = mapped_column("FechaModificacion", DateTime, server_default=text("SYSDATETIME()"))


class SolicitudAvisoSSOMA(Base):
    """Elección de una ronda: independiente del contenido editable del documento."""
    __tablename__ = "SolicitudAvisoSSOMA"
    __table_args__ = {"schema": "cm"}
    tdr_id: Mapped[int] = mapped_column("TdrFirmadoId", ForeignKey("cm.TdrFirmado.TdrFirmadoId"), primary_key=True)
    version: Mapped[int] = mapped_column("Version", Integer, primary_key=True)
    ruta_version: Mapped[int] = mapped_column("RutaVersion", Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column("UsuarioId", ForeignKey("cm.Usuario.UsuarioId"), nullable=False)
    recibir: Mapped[bool] = mapped_column("Recibir", nullable=False)
    fecha: Mapped[datetime] = mapped_column("Fecha", DateTime, server_default=text("SYSDATETIME()"))


class ConfiguracionSeccionesRevision(Base):
    """Apartados autorizados por tipo de documento y especialidad."""
    __tablename__ = "ConfiguracionSeccionesRevision"
    __table_args__ = {"schema": "cm"}
    tipo: Mapped[str] = mapped_column("Tipo", String(8), primary_key=True)
    rol: Mapped[str] = mapped_column("Rol", ForeignKey("cm.Rol.Codigo"), primary_key=True)
    secciones_json: Mapped[str] = mapped_column("SeccionesJson", UnicodeText, nullable=False)
    modificado_por_id: Mapped[int] = mapped_column("ModificadoPorId", ForeignKey("cm.Usuario.UsuarioId"))


class CalendarioExcepcion(Base):
    """Días no laborables de AMSAC con fuente y control de concurrencia."""
    __tablename__ = "CalendarioExcepcion"
    __table_args__ = {"schema": "cm"}
    fecha: Mapped[date] = mapped_column("Fecha", Date, primary_key=True)
    motivo: Mapped[str] = mapped_column("Motivo", Unicode(200), nullable=False)
    fuente: Mapped[str] = mapped_column("Fuente", String(500), nullable=False)
    activo: Mapped[bool] = mapped_column("Activo", nullable=False)
    version: Mapped[int] = mapped_column("Version", Integer, nullable=False)
    modificado_por_id: Mapped[int] = mapped_column("ModificadoPorId", ForeignKey("cm.Usuario.UsuarioId"), nullable=False)


class ConfiguracionRevisionPaso(Base):
    """Plantilla administrable de especialidades para los próximos TDR/EETT.

    Al enviar un documento sus filas se copian a ``TdrRevisionPaso``; por
    ello los cambios posteriores no alteran revisiones que ya comenzaron.
    """
    __tablename__ = "ConfiguracionRevisionPaso"
    __table_args__ = (
        UniqueConstraint("Tipo", "Orden", name="UQ_ConfiguracionRevisionPaso_Orden"),
        UniqueConstraint("Tipo", "Rol", name="UQ_ConfiguracionRevisionPaso_Rol"),
        {"schema": "cm"},
    )
    id: Mapped[int] = mapped_column("ConfiguracionRevisionPasoId", BigInteger, primary_key=True, autoincrement=True)
    tipo: Mapped[str] = mapped_column("Tipo", String(8), nullable=False)
    orden: Mapped[int] = mapped_column("Orden", Integer, nullable=False)
    rol: Mapped[str] = mapped_column("Rol", ForeignKey("cm.Rol.Codigo"), nullable=False)
    dias: Mapped[int] = mapped_column("Dias", Integer, nullable=False)
    modificado_por_id: Mapped[Optional[int]] = mapped_column("ModificadoPorId", ForeignKey("cm.Usuario.UsuarioId"), nullable=True)
    fecha_modificacion: Mapped[datetime] = mapped_column("FechaModificacion", DateTime, nullable=False, server_default=text("SYSDATETIME()"))


class ConfiguracionFirmaPaso(Base):
    """Plantilla de firmantes por rol para los próximos documentos.

    Las filas se copian a ``FirmaOrden`` cuando comienza la firma, de modo
    que los cambios administrativos no alteran documentos en curso.
    """
    __tablename__ = "ConfiguracionFirmaPaso"
    __table_args__ = (
        UniqueConstraint("Tipo", "Orden", name="UQ_ConfiguracionFirmaPaso_Orden"),
        UniqueConstraint("Tipo", "Rol", name="UQ_ConfiguracionFirmaPaso_Rol"),
        {"schema": "cm"},
    )
    id: Mapped[int] = mapped_column("ConfiguracionFirmaPasoId", BigInteger, primary_key=True, autoincrement=True)
    tipo: Mapped[str] = mapped_column("Tipo", String(20), nullable=False)
    orden: Mapped[int] = mapped_column("Orden", Integer, nullable=False)
    # AREA_USUARIA y JEFE_AREA son actores del TDR, no roles del catálogo.
    rol: Mapped[str] = mapped_column("Rol", String(40), nullable=False)
    modificado_por_id: Mapped[Optional[int]] = mapped_column("ModificadoPorId", ForeignKey("cm.Usuario.UsuarioId"), nullable=True)
    fecha_modificacion: Mapped[datetime] = mapped_column("FechaModificacion", DateTime, nullable=False, server_default=text("SYSDATETIME()"))


class TipoDocumento(Base):
    """Catálogo de tipos de documento (migración 2026-10-21) de
    Documento.TipoDocumento y TdrFirmado.TipoDocumento. Los que tienen
    `permite_tdr_firmado` son los que el área usuaria elige al cargar un
    TDR/EETT; la base lo exige con una FK compuesta en cm.TdrFirmado."""

    __tablename__ = "TipoDocumento"
    __table_args__ = {"schema": "cm"}

    codigo: Mapped[str] = mapped_column("Codigo", String(50), primary_key=True)
    nombre: Mapped[str] = mapped_column("Nombre", String(150), nullable=False)
    # Aclaración que acompaña al nombre en las listas: "servicios", "bienes".
    aplica_a: Mapped[Optional[str]] = mapped_column("AplicaA", String(100), nullable=True)
    permite_tdr_firmado: Mapped[bool] = mapped_column(
        "PermiteTdrFirmado", nullable=False, server_default=text("0")
    )
    orden: Mapped[int] = mapped_column("Orden", Integer, nullable=False, server_default=text("0"))
    activo: Mapped[bool] = mapped_column("Activo", nullable=False, server_default=text("1"))
    fecha_creacion: Mapped[datetime] = mapped_column(
        "FechaCreacion", DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )


class Usuario(Base):
    """Usuario autenticado mediante Microsoft Entra ID."""

    __tablename__ = "Usuario"
    __table_args__ = {"schema": "cm"}

    id: Mapped[int] = mapped_column(
        "UsuarioId",
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    entra_object_id: Mapped[Optional[str]] = mapped_column(
        "EntraObjectId",
        UNIQUEIDENTIFIER,
        nullable=True,
    )
    correo: Mapped[str] = mapped_column(
        "Correo",
        String(256),
        nullable=False,
        unique=True,
    )
    nombre_completo: Mapped[Optional[str]] = mapped_column(
        "NombreCompleto",
        String(250),
        nullable=True,
    )
    activo: Mapped[bool] = mapped_column(
        "Activo",
        nullable=False,
        server_default=text("1"),
    )
    fecha_creacion: Mapped[datetime] = mapped_column(
        "FechaCreacion",
        DateTime,
        nullable=False,
        server_default=text("SYSDATETIME()"),
    )
    fecha_modificacion: Mapped[Optional[datetime]] = mapped_column(
        "FechaModificacion",
        DateTime,
        nullable=True,
    )
    version_fila: Mapped[bytes] = mapped_column(
        "VersionFila",
        ROWVERSION,
        nullable=False,
    )

    expedientes_creados: Mapped[list["Expediente"]] = relationship(
        back_populates="creado_por",
        foreign_keys="Expediente.creado_por_id",
    )
    roles: Mapped[list["UsuarioRol"]] = relationship(
        back_populates="usuario",
        cascade="all, delete-orphan",
    )


class ResumenSemanalEnviado(Base):
    """Registro persistente de reservas de envío, ya creado por la migración 2026-10-09."""
    __tablename__ = "ResumenSemanalEnviado"
    __table_args__ = {"schema": "cm"}
    semana: Mapped[str] = mapped_column("Semana", String(10), primary_key=True)
    usuario_id: Mapped[int] = mapped_column("UsuarioId", ForeignKey("cm.Usuario.UsuarioId"), primary_key=True)
    cantidad_alertas: Mapped[int] = mapped_column("CantidadAlertas", Integer, nullable=False, server_default=text("0"))
    enviado: Mapped[Optional[bool]] = mapped_column("Enviado", nullable=True)
    fecha_registro: Mapped[datetime] = mapped_column("FechaRegistro", DateTime, nullable=False,
                                                   server_default=text("SYSDATETIME()"))


class SesionUsuario(Base):
    """Solo conserva el hash del identificador de sesión, nunca la cookie."""
    __tablename__ = "SesionUsuario"
    __table_args__ = {"schema": "cm"}
    token_hash: Mapped[str] = mapped_column("TokenHash", String(64), primary_key=True)
    usuario_id: Mapped[int] = mapped_column("UsuarioId", ForeignKey("cm.Usuario.UsuarioId"), nullable=False)
    expira: Mapped[datetime] = mapped_column("Expira", DateTime, nullable=False)
    revocada: Mapped[bool] = mapped_column("Revocada", nullable=False, default=False)


class UsuarioRol(Base):
    """Rol asignado a un usuario; fuente única de autorización local."""

    __tablename__ = "UsuarioRol"
    __table_args__ = (
        UniqueConstraint("UsuarioId", "Rol", name="UQ_UsuarioRol"),
        {"schema": "cm"},
    )

    id: Mapped[int] = mapped_column(
        "UsuarioRolId",
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    usuario_id: Mapped[int] = mapped_column(
        "UsuarioId",
        ForeignKey("cm.Usuario.UsuarioId"),
        nullable=False,
    )
    rol: Mapped[str] = mapped_column(
        "Rol",
        String(40),
        ForeignKey("cm.Rol.Codigo"),
        nullable=False,
    )
    fecha_asignacion: Mapped[datetime] = mapped_column(
        "FechaAsignacion",
        DateTime,
        nullable=False,
        server_default=text("SYSDATETIME()"),
    )

    usuario: Mapped[Usuario] = relationship(back_populates="roles")


class Expediente(Base):
    """Expediente local vinculado lógicamente con un requerimiento del ERP."""

    __tablename__ = "Expediente"
    __table_args__ = {"schema": "cm"}

    id: Mapped[int] = mapped_column(
        "ExpedienteId",
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    codigo: Mapped[str] = mapped_column(
        "CodigoExpediente",
        String(30),
        nullable=False,
        unique=True,
    )
    compania_socio: Mapped[str] = mapped_column(
        "CompaniaSocio",
        String(20),
        nullable=False,
    )
    datos_tecnicos_json: Mapped[Optional[str]] = mapped_column("DatosTecnicosJson", Text, nullable=True)
    copia_ssoma: Mapped[bool] = mapped_column("CopiaSsoma", nullable=False, server_default=text("0"))
    requisicion_numero: Mapped[str] = mapped_column(
        "RequisicionNumero",
        String(30),
        nullable=False,
    )
    estado: Mapped[str] = mapped_column(
        "Estado",
        String(50),
        nullable=False,
        server_default=text("'PENDIENTE_REGISTRO_PROVEEDORES'"),
    )
    analista_responsable_id: Mapped[Optional[int]] = mapped_column(
        "AnalistaResponsableId",
        ForeignKey("cm.Usuario.UsuarioId"),
        nullable=True,
    )
    observaciones: Mapped[Optional[str]] = mapped_column(
        "Observaciones",
        Text,
        nullable=True,
    )
    fecha_inicio: Mapped[datetime] = mapped_column(
        "FechaInicio",
        DateTime,
        nullable=False,
        server_default=text("SYSDATETIME()"),
    )
    fecha_cierre: Mapped[Optional[datetime]] = mapped_column(
        "FechaCierre",
        DateTime,
        nullable=True,
    )
    # Portal del postor (migración 2026-10-11): plazo para cotizar y cierre
    # manual de la recepción de cotizaciones.
    fecha_limite_cotizacion: Mapped[Optional[datetime]] = mapped_column(
        "FechaLimiteCotizacion", DateTime, nullable=True
    )
    recepcion_cotizaciones_cerrada_en: Mapped[Optional[datetime]] = mapped_column(
        "RecepcionCotizacionesCerradaEn", DateTime, nullable=True
    )
    creado_por_id: Mapped[int] = mapped_column(
        "CreadoPorId",
        ForeignKey("cm.Usuario.UsuarioId"),
        nullable=False,
    )
    # Organización del creador al iniciar, independiente del área del requerimiento.
    creador_gerencia: Mapped[Optional[str]] = mapped_column("CreadorGerencia", Unicode(300), nullable=True)
    creador_area: Mapped[Optional[str]] = mapped_column("CreadorArea", Unicode(300), nullable=True)
    fecha_creacion: Mapped[datetime] = mapped_column(
        "FechaCreacion",
        DateTime,
        nullable=False,
        server_default=text("SYSDATETIME()"),
    )
    modificado_por_id: Mapped[Optional[int]] = mapped_column(
        "ModificadoPorId",
        ForeignKey("cm.Usuario.UsuarioId"),
        nullable=True,
    )
    fecha_modificacion: Mapped[Optional[datetime]] = mapped_column(
        "FechaModificacion",
        DateTime,
        nullable=True,
    )
    version_fila: Mapped[bytes] = mapped_column(
        "VersionFila",
        ROWVERSION,
        nullable=False,
    )

    creado_por: Mapped[Usuario] = relationship(
        back_populates="expedientes_creados",
        foreign_keys=[creado_por_id],
    )
    analista_responsable: Mapped[Optional[Usuario]] = relationship(
        foreign_keys=[analista_responsable_id],
    )
    modificado_por: Mapped[Optional[Usuario]] = relationship(
        foreign_keys=[modificado_por_id],
    )
    historial: Mapped[list["HistorialEstado"]] = relationship(
        back_populates="expediente",
        cascade="all, delete-orphan",
    )
    documentos: Mapped[list["Documento"]] = relationship(
        back_populates="expediente",
        cascade="all, delete-orphan",
    )
    auditorias: Mapped[list["Auditoria"]] = relationship(
        back_populates="expediente",
    )
    revisiones_aprobador: Mapped[list["RevisionAprobador"]] = relationship(
        back_populates="expediente",
        order_by="RevisionAprobador.id",
    )
    seleccion: Mapped[Optional["SeleccionProveedor"]] = relationship(
        back_populates="expediente",
        uselist=False,
    )
    orden: Mapped[Optional["OrdenExpediente"]] = relationship(
        back_populates="expediente",
        uselist=False,
    )
    tdr_firmado: Mapped[Optional["TdrFirmado"]] = relationship(
        back_populates="expediente",
        uselist=False,
    )


class HistorialEstado(Base):
    """Registro de los cambios de estado de un expediente."""

    __tablename__ = "HistorialEstado"
    __table_args__ = {"schema": "cm"}

    id: Mapped[int] = mapped_column(
        "HistorialEstadoId",
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    expediente_id: Mapped[int] = mapped_column(
        "ExpedienteId",
        ForeignKey("cm.Expediente.ExpedienteId"),
        nullable=False,
    )
    estado_anterior: Mapped[Optional[str]] = mapped_column(
        "EstadoAnterior",
        String(50),
        nullable=True,
    )
    estado_nuevo: Mapped[str] = mapped_column(
        "EstadoNuevo",
        String(50),
        nullable=False,
    )
    comentario: Mapped[Optional[str]] = mapped_column(
        "Comentario",
        Text,
        nullable=True,
    )
    usuario_id: Mapped[int] = mapped_column(
        "UsuarioId",
        ForeignKey("cm.Usuario.UsuarioId"),
        nullable=False,
    )
    fecha_cambio: Mapped[datetime] = mapped_column(
        "FechaCambio",
        DateTime,
        nullable=False,
        server_default=text("SYSDATETIME()"),
    )

    expediente: Mapped[Expediente] = relationship(back_populates="historial")
    usuario: Mapped[Usuario] = relationship()


class Documento(Base):
    """Metadatos de un documento asociado con el expediente."""

    __tablename__ = "Documento"
    __table_args__ = {"schema": "cm"}

    id: Mapped[int] = mapped_column(
        "DocumentoId",
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    expediente_id: Mapped[int] = mapped_column(
        "ExpedienteId",
        ForeignKey("cm.Expediente.ExpedienteId"),
        nullable=False,
    )
    proveedor_id: Mapped[Optional[int]] = mapped_column(
        "ProveedorId",
        ForeignKey("cm.Proveedor.ProveedorId"),
        nullable=True,
    )
    tipo_documento: Mapped[str] = mapped_column(
        "TipoDocumento",
        String(50),
        ForeignKey("cm.TipoDocumento.Codigo"),
        nullable=False,
    )
    nombre_archivo: Mapped[str] = mapped_column(
        "NombreArchivo",
        String(500),
        nullable=False,
    )
    url_archivo: Mapped[Optional[str]] = mapped_column(
        "UrlArchivo",
        String(1000),
        nullable=True,
    )
    sharepoint_item_id: Mapped[Optional[str]] = mapped_column(
        "SharePointItemId",
        String(200),
        nullable=True,
    )
    hash_sha256: Mapped[Optional[str]] = mapped_column(
        "HashSHA256",
        String(64),
        nullable=True,
    )
    mime_type: Mapped[Optional[str]] = mapped_column(
        "MimeType",
        String(150),
        nullable=True,
    )
    tamano_bytes: Mapped[Optional[int]] = mapped_column(
        "TamanoBytes",
        BigInteger,
        nullable=True,
    )
    # Descripción libre (documentos del postor: "CV del jefe de proyecto",
    # "Experiencia en minería"...). Migración 2026-10-11.
    descripcion: Mapped[Optional[str]] = mapped_column(
        "Descripcion",
        String(300),
        nullable=True,
    )
    estado_documento: Mapped[str] = mapped_column(
        "EstadoDocumento",
        String(30),
        nullable=False,
        server_default=text("'VIGENTE'"),
    )
    cargado_por_id: Mapped[int] = mapped_column(
        "CargadoPorId",
        ForeignKey("cm.Usuario.UsuarioId"),
        nullable=False,
    )
    fecha_carga: Mapped[datetime] = mapped_column(
        "FechaCarga",
        DateTime,
        nullable=False,
        server_default=text("SYSDATETIME()"),
    )
    version_fila: Mapped[bytes] = mapped_column(
        "VersionFila",
        ROWVERSION,
        nullable=False,
    )

    expediente: Mapped[Expediente] = relationship(back_populates="documentos")
    cargado_por: Mapped[Usuario] = relationship()
    proveedor: Mapped[Optional["Proveedor"]] = relationship()
    tipo: Mapped[TipoDocumento] = relationship()


class Auditoria(Base):
    """Registro de auditoría de las actuaciones realizadas en el sistema."""

    __tablename__ = "Auditoria"
    __table_args__ = {"schema": "cm"}

    id: Mapped[int] = mapped_column(
        "AuditoriaId",
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    usuario_id: Mapped[Optional[int]] = mapped_column(
        "UsuarioId",
        ForeignKey("cm.Usuario.UsuarioId"),
        nullable=True,
    )
    usuario_correo: Mapped[Optional[str]] = mapped_column(
        "UsuarioCorreo",
        String(256),
        nullable=True,
    )
    expediente_id: Mapped[Optional[int]] = mapped_column(
        "ExpedienteId",
        ForeignKey("cm.Expediente.ExpedienteId"),
        nullable=True,
    )
    evento: Mapped[str] = mapped_column(
        "Evento",
        String(80),
        nullable=False,
    )
    entidad: Mapped[Optional[str]] = mapped_column(
        "Entidad",
        String(80),
        nullable=True,
    )
    entidad_id: Mapped[Optional[str]] = mapped_column(
        "EntidadId",
        String(100),
        nullable=True,
    )
    detalle: Mapped[Optional[str]] = mapped_column(
        "Detalle",
        Text,
        nullable=True,
    )
    direccion_ip: Mapped[Optional[str]] = mapped_column(
        "DireccionIP",
        String(50),
        nullable=True,
    )
    user_agent: Mapped[Optional[str]] = mapped_column(
        "UserAgent",
        String(1000),
        nullable=True,
    )
    resultado: Mapped[str] = mapped_column(
        "Resultado",
        String(20),
        nullable=False,
        server_default=text("'EXITOSO'"),
    )
    fecha_evento: Mapped[datetime] = mapped_column(
        "FechaEvento",
        DateTime,
        nullable=False,
        server_default=text("SYSDATETIME()"),
    )

    usuario: Mapped[Optional[Usuario]] = relationship()
    expediente: Mapped[Optional[Expediente]] = relationship(
        back_populates="auditorias"
    )


# Alias temporal para reducir cambios en imports existentes.
Audit = Auditoria
Document = Documento


class TdrDatosVersion(Base):
    __tablename__ = "TdrDatosVersion"
    __table_args__ = (UniqueConstraint("TdrFirmadoId", "Edicion", name="UQ_TdrDatosVersion_Edicion"), {"schema": "cm"})
    id: Mapped[int] = mapped_column("TdrDatosVersionId", BigInteger, primary_key=True, autoincrement=True)
    tdr_id: Mapped[int] = mapped_column("TdrFirmadoId", ForeignKey("cm.TdrFirmado.TdrFirmadoId"), nullable=False)
    edicion: Mapped[int] = mapped_column("Edicion", Integer, nullable=False)
    version: Mapped[int] = mapped_column("Version", Integer, nullable=False)
    datos_json: Mapped[str] = mapped_column("DatosJson", Text, nullable=False)
    cambios_json: Mapped[str] = mapped_column("CambiosJson", Text, nullable=False)
    usuario_id: Mapped[int] = mapped_column("UsuarioId", ForeignKey("cm.Usuario.UsuarioId"), nullable=False)
    fecha: Mapped[datetime] = mapped_column("Fecha", DateTime, nullable=False, server_default=text("SYSDATETIME()"))
    tdr: Mapped["TdrFirmado"] = relationship(back_populates="datos_versiones")
    usuario: Mapped[Usuario] = relationship()


class TdrRevisionPaso(Base):
    __tablename__ = "TdrRevisionPaso"
    __table_args__ = (UniqueConstraint("TdrFirmadoId", "Version", "RutaVersion", "Orden", name="UQ_TdrRevisionPaso_Orden"), {"schema": "cm"})
    id: Mapped[int] = mapped_column("TdrRevisionPasoId", BigInteger, primary_key=True, autoincrement=True)
    tdr_id: Mapped[int] = mapped_column("TdrFirmadoId", ForeignKey("cm.TdrFirmado.TdrFirmadoId"), nullable=False)
    version: Mapped[int] = mapped_column("Version", Integer, nullable=False)
    ruta_version: Mapped[int] = mapped_column("RutaVersion", Integer, nullable=False, default=1, server_default=text("1"))
    orden: Mapped[int] = mapped_column("Orden", Integer, nullable=False)
    rol: Mapped[str] = mapped_column("Rol", ForeignKey("cm.Rol.Codigo"), nullable=False)
    dias: Mapped[int] = mapped_column("Dias", Integer, nullable=False)
    tipo_plazo: Mapped[str] = mapped_column("TipoPlazo", String(20), nullable=False, default="CALENDARIO", server_default=text("'CALENDARIO'"))
    dias_habiles_extra: Mapped[int] = mapped_column("DiasHabilesExtra", Integer, nullable=False, default=0, server_default=text("0"))
    inicio: Mapped[Optional[datetime]] = mapped_column("Inicio", DateTime, nullable=True)
    vence: Mapped[Optional[datetime]] = mapped_column("Vence", DateTime, nullable=True)
    estado: Mapped[str] = mapped_column("Estado", String(20), nullable=False, server_default=text("'PENDIENTE'"))
    usuario_id: Mapped[Optional[int]] = mapped_column("UsuarioId", ForeignKey("cm.Usuario.UsuarioId"), nullable=True)
    campo: Mapped[Optional[str]] = mapped_column("Campo", String(80), nullable=True)
    observacion: Mapped[Optional[str]] = mapped_column("Observacion", Text, nullable=True)
    fecha: Mapped[Optional[datetime]] = mapped_column("Fecha", DateTime, nullable=True)
    tdr: Mapped["TdrFirmado"] = relationship(back_populates="revision_pasos")
    usuario: Mapped[Optional[Usuario]] = relationship()


class TdrAviso(Base):
    __tablename__ = "TdrAviso"
    __table_args__ = {"schema": "cm"}
    id: Mapped[int] = mapped_column("TdrAvisoId", BigInteger, primary_key=True, autoincrement=True)
    clave: Mapped[str] = mapped_column("Clave", String(150), unique=True, nullable=False)
    tdr_id: Mapped[int] = mapped_column("TdrFirmadoId", ForeignKey("cm.TdrFirmado.TdrFirmadoId"), nullable=False)
    destinatarios: Mapped[str] = mapped_column("Destinatarios", Text, nullable=False)
    asunto: Mapped[str] = mapped_column("Asunto", String(300), nullable=False)
    cuerpo: Mapped[str] = mapped_column("Cuerpo", Text, nullable=False)
    estado: Mapped[str] = mapped_column("Estado", String(20), nullable=False, server_default=text("'PENDIENTE'"))
    intentos: Mapped[int] = mapped_column("Intentos", Integer, nullable=False, server_default=text("0"))
    proximo: Mapped[datetime] = mapped_column("Proximo", DateTime, nullable=False, server_default=text("SYSDATETIME()"))
    error: Mapped[Optional[str]] = mapped_column("Error", String(300), nullable=True)


class Proveedor(Base):
    """Proveedor registrado para participar en expedientes."""

    __tablename__ = "Proveedor"
    __table_args__ = {"schema": "cm"}

    id: Mapped[int] = mapped_column(
        "ProveedorId", BigInteger, primary_key=True, autoincrement=True
    )
    razon_social: Mapped[str] = mapped_column(
        "RazonSocial", String(250), nullable=False
    )
    numero_documento: Mapped[str] = mapped_column(
        "NumeroDocumento", String(20), nullable=False, unique=True
    )
    tipo_documento: Mapped[str] = mapped_column(
        "TipoDocumento",
        String(10),
        nullable=False,
        server_default=text("'RUC'"),
    )
    correo: Mapped[Optional[str]] = mapped_column(
        "Correo", String(256), nullable=True
    )
    telefono: Mapped[Optional[str]] = mapped_column(
        "Telefono", String(30), nullable=True
    )
    activo: Mapped[bool] = mapped_column(
        "Activo", nullable=False, server_default=text("1")
    )
    origen_registro: Mapped[str] = mapped_column("OrigenRegistro", String(20), nullable=False, server_default=text("'DIRECTORIO'"))
    fecha_creacion: Mapped[datetime] = mapped_column(
        "FechaCreacion",
        DateTime,
        nullable=False,
        server_default=text("SYSDATETIME()"),
    )
    fecha_modificacion: Mapped[Optional[datetime]] = mapped_column(
        "FechaModificacion", DateTime, nullable=True
    )
    version_fila: Mapped[bytes] = mapped_column(
        "VersionFila", ROWVERSION, nullable=False
    )

    representante_legal: Mapped[Optional[str]] = mapped_column("RepresentanteLegal", String(250), nullable=True)
    representante_documento: Mapped[Optional[str]] = mapped_column("RepresentanteDocumento", String(20), nullable=True)
    domicilio_legal: Mapped[Optional[str]] = mapped_column("DomicilioLegal", String(500), nullable=True)
    datos_empresa_json: Mapped[Optional[str]] = mapped_column("DatosEmpresaJson", Text, nullable=True)

    participaciones: Mapped[list["ParticipanteExpediente"]] = relationship(
        back_populates="proveedor"
    )


class TdrPropuestaProveedores(Base):
    __tablename__ = "TdrPropuestaProveedores"
    __table_args__ = (UniqueConstraint("TdrFirmadoId", "Version", "Edicion", name="UQ_TdrPropuesta_VersionEdicion"), {"schema": "cm"})
    id: Mapped[int] = mapped_column("PropuestaId", BigInteger, primary_key=True, autoincrement=True)
    tdr_id: Mapped[int] = mapped_column("TdrFirmadoId", ForeignKey("cm.TdrFirmado.TdrFirmadoId"), nullable=False)
    version: Mapped[int] = mapped_column("Version", Integer, nullable=False)
    edicion: Mapped[int] = mapped_column("Edicion", Integer, nullable=False)
    modo: Mapped[str] = mapped_column("Modo", String(10), nullable=False)
    origen: Mapped[str] = mapped_column("Origen", String(20), nullable=False)
    usuario_id: Mapped[int] = mapped_column("UsuarioId", ForeignKey("cm.Usuario.UsuarioId"), nullable=False)
    fecha: Mapped[datetime] = mapped_column("Fecha", DateTime, nullable=False, server_default=text("SYSDATETIME()"))
    proveedores: Mapped[list["TdrProveedorPropuesto"]] = relationship(cascade="all, delete-orphan", order_by="TdrProveedorPropuesto.orden")


class TdrProveedorPropuesto(Base):
    __tablename__ = "TdrProveedorPropuesto"
    __table_args__ = (UniqueConstraint("PropuestaId", "Orden", name="UQ_TdrProveedor_Orden"), {"schema": "cm"})
    id: Mapped[int] = mapped_column("TdrProveedorPropuestoId", BigInteger, primary_key=True, autoincrement=True)
    propuesta_id: Mapped[int] = mapped_column("PropuestaId", ForeignKey("cm.TdrPropuestaProveedores.PropuestaId"), nullable=False)
    proveedor_id: Mapped[Optional[int]] = mapped_column("ProveedorId", ForeignKey("cm.Proveedor.ProveedorId"), nullable=True)
    orden: Mapped[int] = mapped_column("Orden", Integer, nullable=False)
    razon_social: Mapped[str] = mapped_column("RazonSocial", Unicode(250), nullable=False)
    documento: Mapped[str] = mapped_column("NumeroDocumento", Unicode(50), nullable=False)
    tipo: Mapped[str] = mapped_column("TipoDocumento", String(10), nullable=False)
    persona_contacto: Mapped[str] = mapped_column("PersonaContacto", Unicode(250), nullable=False, default="")
    correo: Mapped[str] = mapped_column("Correo", Unicode(256), nullable=False, default="")
    telefono: Mapped[str] = mapped_column("Telefono", Unicode(50), nullable=False, default="")
    sustento: Mapped[str] = mapped_column("Sustento", UnicodeText, nullable=False)
    representante_legal: Mapped[str] = mapped_column("RepresentanteLegal", Unicode(250), nullable=False, default="")
    representante_documento: Mapped[str] = mapped_column("RepresentanteDocumento", Unicode(20), nullable=False, default="")
    domicilio_legal: Mapped[str] = mapped_column("DomicilioLegal", Unicode(500), nullable=False, default="")


class ParticipanteExpediente(Base):
    """Relación entre proveedor y expediente de contratación."""

    __tablename__ = "ParticipanteExpediente"
    __table_args__ = (
        UniqueConstraint(
            "ExpedienteId", "ProveedorId", name="UQ_ParticipanteExpediente_Expediente_Proveedor"
        ),
        {"schema": "cm"},
    )

    id: Mapped[int] = mapped_column(
        "ParticipanteExpedienteId",
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    expediente_id: Mapped[int] = mapped_column(
        "ExpedienteId",
        ForeignKey("cm.Expediente.ExpedienteId"),
        nullable=False,
    )
    proveedor_id: Mapped[int] = mapped_column(
        "ProveedorId",
        ForeignKey("cm.Proveedor.ProveedorId"),
        nullable=False,
    )
    estado: Mapped[str] = mapped_column(
        "Estado",
        String(30),
        nullable=False,
        server_default=text("'REGISTRADO'"),
    )
    registrado_por_id: Mapped[int] = mapped_column(
        "RegistradoPorId",
        ForeignKey("cm.Usuario.UsuarioId"),
        nullable=False,
    )
    fecha_registro: Mapped[datetime] = mapped_column(
        "FechaRegistro",
        DateTime,
        nullable=False,
        server_default=text("SYSDATETIME()"),
    )
    # Cotización presentada por el proveedor (el PDF va en cm.Documento con
    # TipoDocumento = 'COTIZACION' y su ProveedorId).
    monto_cotizado: Mapped[Optional[float]] = mapped_column(
        "MontoCotizado", Numeric(18, 2), nullable=True
    )
    moneda_cotizacion: Mapped[Optional[str]] = mapped_column(
        "MonedaCotizacion", String(10), nullable=True
    )
    # Portal del postor (migración 2026-10-11): enlace único de invitación,
    # fechas de invitación y de envío de la cotización, y código de acceso
    # (solo su hash, con caducidad e intentos). Estado: REGISTRADO ->
    # INVITADO -> COTIZO (-> SELECCIONADO / NO_SELECCIONADO).
    token_portal: Mapped[Optional[str]] = mapped_column(
        "TokenPortal", String(64), nullable=True
    )
    fecha_invitacion: Mapped[Optional[datetime]] = mapped_column(
        "FechaInvitacion", DateTime, nullable=True
    )
    fecha_cotizacion_enviada: Mapped[Optional[datetime]] = mapped_column(
        "FechaCotizacionEnviada", DateTime, nullable=True
    )
    codigo_portal_hash: Mapped[Optional[str]] = mapped_column(
        "CodigoPortalHash", String(64), nullable=True
    )
    codigo_portal_expira: Mapped[Optional[datetime]] = mapped_column(
        "CodigoPortalExpira", DateTime, nullable=True
    )
    codigo_portal_intentos: Mapped[int] = mapped_column(
        "CodigoPortalIntentos", Integer, nullable=False, server_default=text("0")
    )
    codigo_portal_enviado_en: Mapped[Optional[datetime]] = mapped_column(
        "CodigoPortalEnviadoEn", DateTime, nullable=True
    )
    version_fila: Mapped[bytes] = mapped_column(
        "VersionFila", ROWVERSION, nullable=False
    )

    expediente: Mapped[Expediente] = relationship()
    proveedor: Mapped[Proveedor] = relationship(back_populates="participaciones")
    registrado_por: Mapped[Usuario] = relationship()


class CriterioEvaluacion(Base):
    """Resultado de un requisito individual evaluado (TDR-CV o EETT-ficha).

    Cada fila representa un criterio puntual de una evaluación con IA
    (p. ej. "Experiencia mínima de 3 años") con un resultado que el
    analista puede corregir manualmente después de ver el veredicto de
    la IA.
    """

    __tablename__ = "CriterioEvaluacion"
    __table_args__ = {"schema": "cm"}

    id: Mapped[int] = mapped_column(
        "CriterioEvaluacionId", BigInteger, primary_key=True, autoincrement=True
    )
    expediente_id: Mapped[int] = mapped_column(
        "ExpedienteId", ForeignKey("cm.Expediente.ExpedienteId"), nullable=False
    )
    participante_expediente_id: Mapped[Optional[int]] = mapped_column(
        "ParticipanteExpedienteId",
        ForeignKey("cm.ParticipanteExpediente.ParticipanteExpedienteId"),
        nullable=True,
    )
    auditoria_origen_id: Mapped[Optional[int]] = mapped_column(
        "AuditoriaOrigenId", ForeignKey("cm.Auditoria.AuditoriaId"), nullable=True
    )
    requisito: Mapped[str] = mapped_column("Requisito", String(1000), nullable=False)
    resultado: Mapped[str] = mapped_column(
        "Resultado", String(30), nullable=False, server_default=text("'CUMPLE'")
    )
    justificacion_ia: Mapped[Optional[str]] = mapped_column(
        "JustificacionIA", Text, nullable=True
    )
    fuente: Mapped[str] = mapped_column(
        "Fuente", String(20), nullable=False, server_default=text("'IA'")
    )
    actualizado_por_id: Mapped[Optional[int]] = mapped_column(
        "ActualizadoPorId", ForeignKey("cm.Usuario.UsuarioId"), nullable=True
    )
    fecha_creacion: Mapped[datetime] = mapped_column(
        "FechaCreacion", DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )
    fecha_modificacion: Mapped[Optional[datetime]] = mapped_column(
        "FechaModificacion", DateTime, nullable=True
    )
    version_fila: Mapped[bytes] = mapped_column(
        "VersionFila", ROWVERSION, nullable=False
    )

    expediente: Mapped[Expediente] = relationship()
    participante: Mapped[Optional["ParticipanteExpediente"]] = relationship()
    actualizado_por: Mapped[Optional[Usuario]] = relationship()
    subsanacion: Mapped[Optional["Subsanacion"]] = relationship(
        back_populates="criterio", uselist=False
    )


class Subsanacion(Base):
    """Registro de subsanación de un criterio marcado REQUIERE_SUBSANACION."""

    __tablename__ = "Subsanacion"
    __table_args__ = {"schema": "cm"}

    id: Mapped[int] = mapped_column(
        "SubsanacionId", BigInteger, primary_key=True, autoincrement=True
    )
    criterio_evaluacion_id: Mapped[int] = mapped_column(
        "CriterioEvaluacionId",
        ForeignKey("cm.CriterioEvaluacion.CriterioEvaluacionId"),
        nullable=False,
    )
    documento_observado_id: Mapped[Optional[int]] = mapped_column(
        "DocumentoObservadoId", ForeignKey("cm.Documento.DocumentoId"), nullable=True
    )
    observacion: Mapped[str] = mapped_column("Observacion", Text, nullable=False)
    fecha_solicitud: Mapped[datetime] = mapped_column(
        "FechaSolicitud", DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )
    plazo_subsanacion: Mapped[Optional[date]] = mapped_column(
        "PlazoSubsanacion", Date, nullable=True
    )
    documento_subsanado_id: Mapped[Optional[int]] = mapped_column(
        "DocumentoSubsanadoId", ForeignKey("cm.Documento.DocumentoId"), nullable=True
    )
    resultado_revision: Mapped[Optional[str]] = mapped_column(
        "ResultadoRevision", String(30), nullable=True
    )
    observacion_revision: Mapped[Optional[str]] = mapped_column(
        "ObservacionRevision", Text, nullable=True
    )
    solicitado_por_id: Mapped[int] = mapped_column(
        "SolicitadoPorId", ForeignKey("cm.Usuario.UsuarioId"), nullable=False
    )
    revisado_por_id: Mapped[Optional[int]] = mapped_column(
        "RevisadoPorId", ForeignKey("cm.Usuario.UsuarioId"), nullable=True
    )
    fecha_revision: Mapped[Optional[datetime]] = mapped_column(
        "FechaRevision", DateTime, nullable=True
    )
    fecha_creacion: Mapped[datetime] = mapped_column(
        "FechaCreacion", DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )
    version_fila: Mapped[bytes] = mapped_column(
        "VersionFila", ROWVERSION, nullable=False
    )

    criterio: Mapped[CriterioEvaluacion] = relationship(back_populates="subsanacion")
    documento_observado: Mapped[Optional["Documento"]] = relationship(
        foreign_keys=[documento_observado_id]
    )
    documento_subsanado: Mapped[Optional["Documento"]] = relationship(
        foreign_keys=[documento_subsanado_id]
    )
    solicitado_por: Mapped[Usuario] = relationship(foreign_keys=[solicitado_por_id])
    revisado_por: Mapped[Optional[Usuario]] = relationship(foreign_keys=[revisado_por_id])


class RevisionAprobador(Base):
    """Decisión de un aprobador (aprobador) sobre el expediente.

    Hoy registra la aprobación escalonada del expediente antes de cotizar
    (etapa EXPEDIENTE, con el nivel del aprobador). Las filas con etapa
    RECOMENDACION son del flujo anterior, en que se aprobaba la
    recomendación del analista después de evaluar.
    """

    __tablename__ = "RevisionAprobador"
    __table_args__ = {"schema": "cm"}

    id: Mapped[int] = mapped_column(
        "RevisionAprobadorId", BigInteger, primary_key=True, autoincrement=True
    )
    expediente_id: Mapped[int] = mapped_column(
        "ExpedienteId", ForeignKey("cm.Expediente.ExpedienteId"), nullable=False
    )
    decision: Mapped[str] = mapped_column("Decision", String(40), nullable=False)
    # EXPEDIENTE: aprobación escalonada del expediente antes de cotizar.
    # RECOMENDACION: aprobación de la recomendación del analista (flujo
    # anterior, solo queda como historial).
    etapa: Mapped[str] = mapped_column(
        "Etapa", String(20), nullable=False, server_default=text("'RECOMENDACION'")
    )
    nivel: Mapped[Optional[int]] = mapped_column("Nivel", Integer, nullable=True)
    observaciones: Mapped[Optional[str]] = mapped_column(
        "Observaciones", Text, nullable=True
    )
    estado_expediente_anterior: Mapped[str] = mapped_column(
        "EstadoExpedienteAnterior", String(50), nullable=False
    )
    aprobador_id: Mapped[int] = mapped_column(
        "AprobadorId", ForeignKey("cm.Usuario.UsuarioId"), nullable=False
    )
    fecha_revision: Mapped[datetime] = mapped_column(
        "FechaRevision", DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )
    version_fila: Mapped[bytes] = mapped_column(
        "VersionFila", ROWVERSION, nullable=False
    )

    expediente: Mapped[Expediente] = relationship(back_populates="revisiones_aprobador")
    aprobador: Mapped[Usuario] = relationship()


class SeleccionProveedor(Base):
    """Registro trazable de la selección del proveedor de un expediente.

    Solo puede existir una selección por expediente (relación 1:1):
    una vez aprobada la recomendación por el aprobador, el analista
    formaliza aquí al proveedor ganador y el sustento de la decisión.
    """

    __tablename__ = "SeleccionProveedor"
    __table_args__ = {"schema": "cm"}

    id: Mapped[int] = mapped_column(
        "SeleccionProveedorId", BigInteger, primary_key=True, autoincrement=True
    )
    expediente_id: Mapped[int] = mapped_column(
        "ExpedienteId",
        ForeignKey("cm.Expediente.ExpedienteId"),
        nullable=False,
        unique=True,
    )
    participante_expediente_id: Mapped[int] = mapped_column(
        "ParticipanteExpedienteId",
        ForeignKey("cm.ParticipanteExpediente.ParticipanteExpedienteId"),
        nullable=False,
    )
    monto_seleccionado: Mapped[float] = mapped_column(
        "MontoSeleccionado", Numeric(18, 2), nullable=False
    )
    moneda: Mapped[Optional[str]] = mapped_column("Moneda", String(10), nullable=True)
    fecha_seleccion: Mapped[datetime] = mapped_column(
        "FechaSeleccion", DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )
    analista_responsable_id: Mapped[int] = mapped_column(
        "AnalistaResponsableId", ForeignKey("cm.Usuario.UsuarioId"), nullable=False
    )
    # Último aprobador del expediente; NULL en expedientes creados antes de
    # la aprobación escalonada que nunca pasaron por ella.
    aprobador_expediente_id: Mapped[Optional[int]] = mapped_column(
        "AprobadorExpedienteId", ForeignKey("cm.Usuario.UsuarioId"), nullable=True
    )
    revision_aprobador_id: Mapped[Optional[int]] = mapped_column(
        "RevisionAprobadorId",
        ForeignKey("cm.RevisionAprobador.RevisionAprobadorId"),
        nullable=True,
    )
    sustento_seleccion: Mapped[str] = mapped_column(
        "SustentoSeleccion", Text, nullable=False
    )
    resultado_otros_participantes: Mapped[Optional[str]] = mapped_column(
        "ResultadoOtrosParticipantes", Text, nullable=True
    )
    fecha_creacion: Mapped[datetime] = mapped_column(
        "FechaCreacion", DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )
    version_fila: Mapped[bytes] = mapped_column(
        "VersionFila", ROWVERSION, nullable=False
    )

    expediente: Mapped[Expediente] = relationship(back_populates="seleccion")
    participante: Mapped["ParticipanteExpediente"] = relationship()
    analista_responsable: Mapped[Usuario] = relationship(
        foreign_keys=[analista_responsable_id]
    )
    aprobador_expediente: Mapped[Optional[Usuario]] = relationship(
        foreign_keys=[aprobador_expediente_id]
    )
    revision_aprobador: Mapped[Optional[RevisionAprobador]] = relationship()


class OrdenExpediente(Base):
    """Orden de Compra, Orden de Servicio o Contrato que formaliza la
    adjudicación de un expediente con proveedor ya seleccionado.

    Solo puede existir una orden por expediente (relación 1:1), tal como
    ocurre con `SeleccionProveedor`.
    """

    __tablename__ = "OrdenExpediente"
    __table_args__ = {"schema": "cm"}

    id: Mapped[int] = mapped_column(
        "OrdenExpedienteId", BigInteger, primary_key=True, autoincrement=True
    )
    expediente_id: Mapped[int] = mapped_column(
        "ExpedienteId",
        ForeignKey("cm.Expediente.ExpedienteId"),
        nullable=False,
        unique=True,
    )
    proveedor_id: Mapped[int] = mapped_column(
        "ProveedorId", ForeignKey("cm.Proveedor.ProveedorId"), nullable=False
    )
    tipo_orden: Mapped[str] = mapped_column("TipoOrden", String(20), nullable=False)
    numero_orden: Mapped[str] = mapped_column("NumeroOrden", String(50), nullable=False)
    fecha_emision: Mapped[date] = mapped_column("FechaEmision", Date, nullable=False)
    monto: Mapped[float] = mapped_column("Monto", Numeric(18, 2), nullable=False)
    moneda: Mapped[Optional[str]] = mapped_column("Moneda", String(10), nullable=True)
    plazo: Mapped[Optional[str]] = mapped_column("Plazo", String(150), nullable=True)
    correo_envio_proveedor: Mapped[Optional[str]] = mapped_column("CorreoEnvioProveedor", String(254), nullable=True)
    fecha_limite_devolucion: Mapped[Optional[date]] = mapped_column("FechaLimiteDevolucion", Date, nullable=True)
    estado_orden: Mapped[str] = mapped_column(
        "EstadoOrden", String(30), nullable=False, server_default=text("'VIGENTE'")
    )
    registrado_por_id: Mapped[int] = mapped_column(
        "RegistradoPorId", ForeignKey("cm.Usuario.UsuarioId"), nullable=False
    )
    fecha_registro: Mapped[datetime] = mapped_column(
        "FechaRegistro", DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )
    version_fila: Mapped[bytes] = mapped_column(
        "VersionFila", ROWVERSION, nullable=False
    )

    expediente: Mapped[Expediente] = relationship(back_populates="orden")
    proveedor: Mapped["Proveedor"] = relationship()
    registrado_por: Mapped[Usuario] = relationship()


class FirmaOrden(Base):
    """Un paso de la firma digital de la orden de servicio (1 analista, 2 Jefe
    de Logística, 3 Gerente) o de la ficha presupuestal (1 analista, 2 Jefe de
    Logística, 3 Presupuesto), en ese orden. `documento_id`
    es el PDF tras esa firma; el token es el enlace de un solo uso con el que
    el firmador de la PC descarga y sube el documento."""

    __tablename__ = "FirmaOrden"
    __table_args__ = {"schema": "cm"}

    id: Mapped[int] = mapped_column("FirmaOrdenId", BigInteger, primary_key=True, autoincrement=True)
    # Documento firmado: la orden de servicio O la ficha presupuestal.
    orden_id: Mapped[Optional[int]] = mapped_column(
        "OrdenExpedienteId", ForeignKey("cm.OrdenExpediente.OrdenExpedienteId"), nullable=True
    )
    ficha_id: Mapped[Optional[int]] = mapped_column(
        "FichaPresupuestalId", ForeignKey("cm.FichaPresupuestal.FichaPresupuestalId"), nullable=True
    )
    # O el TDR/EETT validado (migración 2026-10-20): 1 área usuaria, 2 jefe
    # del área. Sin expediente aún: el PDF vigente es TdrFirmado.url_archivo
    # y `documento_id` queda vacío.
    tdr_id: Mapped[Optional[int]] = mapped_column(
        "TdrFirmadoId", ForeignKey("cm.TdrFirmado.TdrFirmadoId"), nullable=True
    )
    paso: Mapped[int] = mapped_column("Paso", Integer, nullable=False)
    rol: Mapped[str] = mapped_column("Rol", String(30), nullable=False)
    estado: Mapped[str] = mapped_column(
        "Estado", String(20), nullable=False, server_default=text("'PENDIENTE'")
    )
    usuario_id: Mapped[Optional[int]] = mapped_column(
        "UsuarioId", ForeignKey("cm.Usuario.UsuarioId"), nullable=True
    )
    fecha_firma: Mapped[Optional[datetime]] = mapped_column("FechaFirma", DateTime, nullable=True)
    firmante: Mapped[Optional[str]] = mapped_column("Firmante", String(300), nullable=True)
    documento_id: Mapped[Optional[int]] = mapped_column(
        "DocumentoId", ForeignKey("cm.Documento.DocumentoId"), nullable=True
    )
    token_hash: Mapped[Optional[str]] = mapped_column("TokenHash", String(64), nullable=True)
    token_usuario_id: Mapped[Optional[int]] = mapped_column(
        "TokenUsuarioId", ForeignKey("cm.Usuario.UsuarioId"), nullable=True
    )
    token_expira: Mapped[Optional[datetime]] = mapped_column("TokenExpira", DateTime, nullable=True)

    orden: Mapped[Optional[OrdenExpediente]] = relationship()
    ficha: Mapped[Optional["FichaPresupuestal"]] = relationship()
    tdr: Mapped[Optional["TdrFirmado"]] = relationship()
    usuario: Mapped[Optional[Usuario]] = relationship(foreign_keys=[usuario_id])
    documento: Mapped[Optional["Documento"]] = relationship(foreign_keys=[documento_id])

    @property
    def es_ficha(self) -> bool:
        return self.ficha_id is not None

    @property
    def es_tdr(self) -> bool:
        return self.tdr_id is not None


class SelloFirma(Base):
    """Sello de firma digital de un usuario: imagen, nombre y cargo que van en
    el sello al firmar la orden de servicio. Uno por usuario."""

    __tablename__ = "SelloFirma"
    __table_args__ = {"schema": "cm"}

    usuario_id: Mapped[int] = mapped_column(
        "UsuarioId", ForeignKey("cm.Usuario.UsuarioId"), primary_key=True
    )
    imagen_ruta: Mapped[Optional[str]] = mapped_column("ImagenRuta", String(500), nullable=True)
    nombre: Mapped[Optional[str]] = mapped_column("Nombre", String(150), nullable=True)
    cargo: Mapped[Optional[str]] = mapped_column("Cargo", String(150), nullable=True)
    fecha_modificacion: Mapped[datetime] = mapped_column(
        "FechaModificacion", DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )


class FichaPresupuestal(Base):
    """Ficha de autorización - contratación (ficha presupuestal) de un
    expediente: tras seleccionar al proveedor el analista la envía a
    Presupuesto (estado PENDIENTE); Presupuesto la aprueba (se habilita la
    orden) u observa (el analista la corrige y la reenvía). Una por
    expediente: el reenvío actualiza la misma fila."""

    __tablename__ = "FichaPresupuestal"
    __table_args__ = {"schema": "cm"}

    id: Mapped[int] = mapped_column(
        "FichaPresupuestalId", BigInteger, primary_key=True, autoincrement=True
    )
    expediente_id: Mapped[int] = mapped_column(
        "ExpedienteId", ForeignKey("cm.Expediente.ExpedienteId"), nullable=False, unique=True
    )
    fecha: Mapped[date] = mapped_column("Fecha", Date, nullable=False)
    plazo_dias: Mapped[Optional[int]] = mapped_column("PlazoDias", Integer, nullable=True)
    monto: Mapped[float] = mapped_column("Monto", Numeric(18, 2), nullable=False)
    moneda: Mapped[Optional[str]] = mapped_column("Moneda", String(10), nullable=True)
    observaciones: Mapped[Optional[str]] = mapped_column("Observaciones", String(1000), nullable=True)
    calendario_json: Mapped[Optional[str]] = mapped_column("CalendarioJson", Text, nullable=True)
    estado: Mapped[str] = mapped_column(
        "Estado", String(20), nullable=False, server_default=text("'PENDIENTE'")
    )
    documento_id: Mapped[Optional[int]] = mapped_column(
        "DocumentoId", ForeignKey("cm.Documento.DocumentoId"), nullable=True
    )
    enviada_por_id: Mapped[int] = mapped_column(
        "EnviadaPorId", ForeignKey("cm.Usuario.UsuarioId"), nullable=False
    )
    fecha_envio: Mapped[datetime] = mapped_column(
        "FechaEnvio", DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )
    revisada_por_id: Mapped[Optional[int]] = mapped_column(
        "RevisadaPorId", ForeignKey("cm.Usuario.UsuarioId"), nullable=True
    )
    fecha_revision: Mapped[Optional[datetime]] = mapped_column("FechaRevision", DateTime, nullable=True)
    observacion_revision: Mapped[Optional[str]] = mapped_column(
        "ObservacionRevision", String(1000), nullable=True
    )

    expediente: Mapped[Expediente] = relationship()
    documento: Mapped[Optional["Documento"]] = relationship()
    enviada_por: Mapped[Usuario] = relationship(foreign_keys=[enviada_por_id])
    revisada_por: Mapped[Optional[Usuario]] = relationship(foreign_keys=[revisada_por_id])


class SugerenciaSeace(Base):
    """Resultado de la búsqueda en línea de proveedores que ganaron procesos
    similares en el SEACE (app/services/sugerencias_seace.py). Solo se guarda
    la lista final de sugerencias, no datos del SEACE. Una por expediente."""

    __tablename__ = "SugerenciaSeace"
    __table_args__ = {"schema": "cm"}

    id: Mapped[int] = mapped_column(
        "SugerenciaSeaceId", BigInteger, primary_key=True, autoincrement=True
    )
    expediente_id: Mapped[int] = mapped_column(
        "ExpedienteId", ForeignKey("cm.Expediente.ExpedienteId"), nullable=False, unique=True
    )
    estado: Mapped[str] = mapped_column(
        "Estado", String(20), nullable=False, server_default=text("'PROCESANDO'")
    )
    terminos: Mapped[Optional[str]] = mapped_column("Terminos", String(500), nullable=True)
    resultado_json: Mapped[Optional[str]] = mapped_column("ResultadoJson", Text, nullable=True)
    mensaje: Mapped[Optional[str]] = mapped_column("Mensaje", String(500), nullable=True)
    fecha_inicio: Mapped[datetime] = mapped_column(
        "FechaInicio", DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )
    fecha_fin: Mapped[Optional[datetime]] = mapped_column("FechaFin", DateTime, nullable=True)


class TdrFirmado(Base):
    """TDR o EETT del área usuaria. Se carga sin firmar; lo validan las
    personas del flujo TDR (analista, contabilidad, presupuesto) y, sin
    observaciones, lo firman en el aplicativo quien lo cargó y el jefe del
    área (PENDIENTE_FIRMA). Con ambas firmas queda CONFORME.

    No está ligado a un expediente al nacer: el vínculo (`expediente_id`)
    se completa cuando el analista crea el expediente respaldado en este
    documento, y solo se admite si está CONFORME y todavía no fue usado.
    """

    __tablename__ = "TdrFirmado"
    __table_args__ = {"schema": "cm"}

    id: Mapped[int] = mapped_column(
        "TdrFirmadoId", BigInteger, primary_key=True, autoincrement=True
    )
    correccion_de_id: Mapped[Optional[int]] = mapped_column(
        "CorreccionDeTdrId", ForeignKey("cm.TdrFirmado.TdrFirmadoId"), nullable=True
    )
    codigo: Mapped[str] = mapped_column("Codigo", String(30), nullable=False, unique=True)
    # En BD la FK es compuesta (TipoDocumento, PermiteTdrFirmado = 1): solo
    # admite tipos del catálogo marcados para TDR/EETT.
    tipo_documento: Mapped[str] = mapped_column(
        "TipoDocumento", String(50), ForeignKey("cm.TipoDocumento.Codigo"), nullable=False
    )
    clave_creacion: Mapped[Optional[str]] = mapped_column("ClaveCreacion", String(64), nullable=True)
    datos_json: Mapped[Optional[str]] = mapped_column("DatosJson", Text, nullable=True)
    edicion: Mapped[int] = mapped_column("Edicion", Integer, nullable=False, server_default=text("0"))
    revision_pasos: Mapped[list["TdrRevisionPaso"]] = relationship(back_populates="tdr", order_by="TdrRevisionPaso.orden")
    datos_versiones: Mapped[list["TdrDatosVersion"]] = relationship(back_populates="tdr", order_by="TdrDatosVersion.edicion")
    denominacion: Mapped[str] = mapped_column("Denominacion", String(500), nullable=False)
    area_usuaria: Mapped[Optional[str]] = mapped_column("AreaUsuaria", String(300), nullable=True)
    especialista_firmante: Mapped[Optional[str]] = mapped_column(
        "EspecialistaFirmante", String(250), nullable=True
    )
    elaborador_id: Mapped[Optional[int]] = mapped_column(
        "ElaboradorId", ForeignKey("cm.Usuario.UsuarioId"), nullable=True
    )
    elaborador: Mapped[Optional[Usuario]] = relationship(foreign_keys=[elaborador_id])
    estado: Mapped[str] = mapped_column(
        "Estado",
        String(30),
        nullable=False,
        server_default=text("'PENDIENTE_VERIFICACION'"),
    )
    version: Mapped[int] = mapped_column(
        "Version", Integer, nullable=False, server_default=text("1")
    )
    nombre_archivo: Mapped[str] = mapped_column("NombreArchivo", String(500), nullable=False)
    url_archivo: Mapped[str] = mapped_column("UrlArchivo", String(1000), nullable=False)
    hash_sha256: Mapped[Optional[str]] = mapped_column("HashSHA256", String(64), nullable=True)
    tamano_bytes: Mapped[Optional[int]] = mapped_column("TamanoBytes", BigInteger, nullable=True)
    # Validación de la firma digital del PDF vigente (ver
    # app.services.firma_digital): estado normalizado y detalle en JSON.
    firma_estado: Mapped[Optional[str]] = mapped_column("FirmaEstado", String(20), nullable=True)
    firma_analisis: Mapped[Optional[str]] = mapped_column("FirmaAnalisis", Text, nullable=True)
    # Anexos que revisa el gerente al aprobar el expediente (migración
    # 2026-10-08): proveedores propuestos o referidos e informe técnico
    # previo, ambos opcionales después de aprobar el TDR/EETT.
    proveedores_nombre_archivo: Mapped[Optional[str]] = mapped_column("ProveedoresNombreArchivo", String(500), nullable=True)
    proveedores_url_archivo: Mapped[Optional[str]] = mapped_column("ProveedoresUrlArchivo", String(1000), nullable=True)
    proveedores_hash_sha256: Mapped[Optional[str]] = mapped_column("ProveedoresHashSHA256", String(64), nullable=True)
    proveedores_firmado: Mapped[bool] = mapped_column("ProveedoresFirmado", nullable=False, server_default=text("0"))
    proveedores_firma_token_hash: Mapped[Optional[str]] = mapped_column("ProveedoresFirmaTokenHash", String(64), nullable=True)
    proveedores_firma_token_expira: Mapped[Optional[datetime]] = mapped_column("ProveedoresFirmaTokenExpira", DateTime, nullable=True)
    proveedores_firma_usuario_id: Mapped[Optional[int]] = mapped_column("ProveedoresFirmaUsuarioId", ForeignKey("cm.Usuario.UsuarioId"), nullable=True)
    informe_nombre_archivo: Mapped[Optional[str]] = mapped_column("InformeNombreArchivo", String(500), nullable=True)
    informe_url_archivo: Mapped[Optional[str]] = mapped_column("InformeUrlArchivo", String(1000), nullable=True)
    informe_hash_sha256: Mapped[Optional[str]] = mapped_column("InformeHashSHA256", String(64), nullable=True)
    cargado_por_id: Mapped[int] = mapped_column(
        "CargadoPorId", ForeignKey("cm.Usuario.UsuarioId"), nullable=False
    )
    # Instantánea de Entra: Office = gerencia; Department = área del elaborador.
    creador_gerencia: Mapped[Optional[str]] = mapped_column("CreadorGerencia", Unicode(300), nullable=True)
    creador_area: Mapped[Optional[str]] = mapped_column("CreadorArea", Unicode(300), nullable=True)
    fecha_carga: Mapped[datetime] = mapped_column(
        "FechaCarga", DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )
    verificado_por_id: Mapped[Optional[int]] = mapped_column(
        "VerificadoPorId", ForeignKey("cm.Usuario.UsuarioId"), nullable=True
    )
    analista_revisor_id: Mapped[Optional[int]] = mapped_column(
        "AnalistaRevisorId", ForeignKey("cm.Usuario.UsuarioId"), nullable=True
    )
    anexos_confirmados: Mapped[bool] = mapped_column(
        "AnexosConfirmados", nullable=False, server_default=text("0")
    )
    fecha_verificacion: Mapped[Optional[datetime]] = mapped_column(
        "FechaVerificacion", DateTime, nullable=True
    )
    observacion_verificacion: Mapped[Optional[str]] = mapped_column(
        "ObservacionVerificacion", Text, nullable=True
    )
    # Jefe del área usuaria: firma el TDR después de quien lo cargó, una vez
    # validado (migración 2026-10-20).
    jefe_area_id: Mapped[Optional[int]] = mapped_column(
        "JefeAreaId", ForeignKey("cm.Usuario.UsuarioId"), nullable=True
    )
    # Único por expediente mediante índice filtrado en BD (los NULL se
    # repiten: muchos TDR pueden estar aún sin expediente).
    expediente_id: Mapped[Optional[int]] = mapped_column(
        "ExpedienteId",
        ForeignKey("cm.Expediente.ExpedienteId"),
        nullable=True,
    )
    fecha_creacion: Mapped[datetime] = mapped_column(
        "FechaCreacion", DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )
    version_fila: Mapped[bytes] = mapped_column("VersionFila", ROWVERSION, nullable=False)

    cargado_por: Mapped[Usuario] = relationship(foreign_keys=[cargado_por_id])
    verificado_por: Mapped[Optional[Usuario]] = relationship(foreign_keys=[verificado_por_id])
    analista_revisor: Mapped[Optional[Usuario]] = relationship(foreign_keys=[analista_revisor_id])
    jefe_area: Mapped[Optional[Usuario]] = relationship(foreign_keys=[jefe_area_id])
    tipo: Mapped[TipoDocumento] = relationship()
    expediente: Mapped[Optional[Expediente]] = relationship(back_populates="tdr_firmado")
    revisiones: Mapped[list["TdrFirmadoRevision"]] = relationship(
        back_populates="tdr",
        order_by="TdrFirmadoRevision.id",
        cascade="all, delete-orphan",
    )


class TdrFirmadoRevision(Base):
    """Historial de un TDR firmado: cada carga (con su archivo) y cada
    decisión del analista."""

    __tablename__ = "TdrFirmadoRevision"
    __table_args__ = (
        CheckConstraint("Accion IN (" + ",".join(repr(accion) for accion in ACCIONES_REVISION_TDR) + ")",
                        name="CK_TdrFirmadoRevision_Accion"),
        {"schema": "cm"},
    )

    id: Mapped[int] = mapped_column(
        "TdrFirmadoRevisionId", BigInteger, primary_key=True, autoincrement=True
    )
    tdr_id: Mapped[int] = mapped_column(
        "TdrFirmadoId", ForeignKey("cm.TdrFirmado.TdrFirmadoId"), nullable=False
    )
    version: Mapped[int] = mapped_column("Version", Integer, nullable=False)
    accion: Mapped[str] = mapped_column("Accion", String(30), nullable=False)
    comentario: Mapped[Optional[str]] = mapped_column("Comentario", Text, nullable=True)
    nombre_archivo: Mapped[Optional[str]] = mapped_column("NombreArchivo", String(500), nullable=True)
    url_archivo: Mapped[Optional[str]] = mapped_column("UrlArchivo", String(1000), nullable=True)
    hash_sha256: Mapped[Optional[str]] = mapped_column("HashSHA256", String(64), nullable=True)
    usuario_id: Mapped[int] = mapped_column(
        "UsuarioId", ForeignKey("cm.Usuario.UsuarioId"), nullable=False
    )
    fecha: Mapped[datetime] = mapped_column(
        "Fecha", DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )

    tdr: Mapped[TdrFirmado] = relationship(back_populates="revisiones")
    usuario: Mapped[Usuario] = relationship()


class AprobadorFlujo(Base):
    """Paso de un flujo de aprobación SECUENCIAL configurado por
    Administración (migración 2026-10-08_aprobador_flujo.sql).

    `flujo` es TDR (verificación de los documentos del requerimiento) o
    EXPEDIENTE (aprobación del expediente). Cada fila es un paso con una
    sola persona y se aprueba en el orden de `orden`. Sin filas, el flujo
    funciona como antes (ver app.services.flujos).
    """

    __tablename__ = "AprobadorFlujo"
    __table_args__ = {"schema": "cm"}

    id: Mapped[int] = mapped_column("AprobadorFlujoId", BigInteger, primary_key=True, autoincrement=True)
    flujo: Mapped[str] = mapped_column("Flujo", String(20), nullable=False)
    orden: Mapped[int] = mapped_column("Orden", Integer, nullable=False)
    usuario_id: Mapped[int] = mapped_column("UsuarioId", ForeignKey("cm.Usuario.UsuarioId"), nullable=False)
    creado_por_id: Mapped[Optional[int]] = mapped_column("CreadoPorId", ForeignKey("cm.Usuario.UsuarioId"), nullable=True)
    fecha_creacion: Mapped[datetime] = mapped_column(
        "FechaCreacion", DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )

    usuario: Mapped[Usuario] = relationship(foreign_keys=[usuario_id])


class ConfiguracionAprobacionPaso(Base):
    """Ruta vigente de aprobación del expediente, definida por roles."""

    __tablename__ = "ConfiguracionAprobacionPaso"
    __table_args__ = {"schema": "cm"}

    id: Mapped[int] = mapped_column("ConfiguracionAprobacionPasoId", BigInteger, primary_key=True, autoincrement=True)
    orden: Mapped[int] = mapped_column("Orden", Integer, nullable=False)
    rol: Mapped[str] = mapped_column("Rol", ForeignKey("cm.Rol.Codigo"), nullable=False)
    modificado_por_id: Mapped[Optional[int]] = mapped_column("ModificadoPorId", ForeignKey("cm.Usuario.UsuarioId"), nullable=True)
    fecha_modificacion: Mapped[datetime] = mapped_column("FechaModificacion", DateTime, nullable=False, server_default=text("SYSDATETIME()"))


class CuadroNecesidades(Base):
    """Cuadro Multianual de Necesidades (Anexo N.° 02) registrado a partir
    de un Excel adjunto. No está ligado a un expediente: es un registro
    propio, de consulta, con sus ítems (partidas de gasto programadas)."""

    __tablename__ = "CuadroNecesidades"
    __table_args__ = {"schema": "cm"}

    id: Mapped[int] = mapped_column(
        "CuadroNecesidadesId", BigInteger, primary_key=True, autoincrement=True
    )
    periodo: Mapped[int] = mapped_column("Periodo", Integer, nullable=False)
    entidad: Mapped[Optional[str]] = mapped_column("Entidad", String(200), nullable=True)
    nombre_archivo: Mapped[str] = mapped_column("NombreArchivo", String(500), nullable=False)
    url_archivo: Mapped[Optional[str]] = mapped_column("UrlArchivo", String(1000), nullable=True)
    hash_sha256: Mapped[Optional[str]] = mapped_column("HashSHA256", String(64), nullable=True)
    cantidad_items: Mapped[int] = mapped_column(
        "CantidadItems", Integer, nullable=False, server_default=text("0")
    )
    monto_total: Mapped[float] = mapped_column(
        "MontoTotal", Numeric(18, 2), nullable=False, server_default=text("0")
    )
    estado_cuadro: Mapped[str] = mapped_column(
        "EstadoCuadro", String(30), nullable=False, server_default=text("'VIGENTE'")
    )
    registrado_por_id: Mapped[int] = mapped_column(
        "RegistradoPorId", ForeignKey("cm.Usuario.UsuarioId"), nullable=False
    )
    fecha_registro: Mapped[datetime] = mapped_column(
        "FechaRegistro", DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )
    version_fila: Mapped[bytes] = mapped_column("VersionFila", ROWVERSION, nullable=False)

    registrado_por: Mapped[Usuario] = relationship()
    items: Mapped[list["CuadroNecesidadesItem"]] = relationship(
        back_populates="cuadro",
        order_by="CuadroNecesidadesItem.numero_orden",
        cascade="all, delete-orphan",
    )


class CuadroNecesidadesItem(Base):
    """Una fila (partida de gasto) del Cuadro Multianual de Necesidades."""

    __tablename__ = "CuadroNecesidadesItem"
    __table_args__ = {"schema": "cm"}

    id: Mapped[int] = mapped_column(
        "CuadroNecesidadesItemId", BigInteger, primary_key=True, autoincrement=True
    )
    cuadro_id: Mapped[int] = mapped_column(
        "CuadroNecesidadesId",
        ForeignKey("cm.CuadroNecesidades.CuadroNecesidadesId"),
        nullable=False,
    )
    numero_orden: Mapped[int] = mapped_column("NumeroOrden", Integer, nullable=False)
    codigo_ff: Mapped[Optional[str]] = mapped_column("CodigoFF", String(20), nullable=True)
    fuente_financiamiento: Mapped[Optional[str]] = mapped_column(
        "FuenteFinanciamiento", String(200), nullable=True
    )
    codigo_proyecto: Mapped[Optional[str]] = mapped_column("CodigoProyecto", String(50), nullable=True)
    proyecto: Mapped[Optional[str]] = mapped_column("Proyecto", String(300), nullable=True)
    codigo_centro_gestor: Mapped[Optional[str]] = mapped_column(
        "CodigoCentroGestor", String(50), nullable=True
    )
    centro_gestor: Mapped[Optional[str]] = mapped_column("CentroGestor", String(300), nullable=True)
    codigo_area_usuaria: Mapped[Optional[str]] = mapped_column(
        "CodigoAreaUsuaria", String(50), nullable=True
    )
    area_usuaria: Mapped[Optional[str]] = mapped_column("AreaUsuaria", String(300), nullable=True)
    clasificador_gasto: Mapped[Optional[str]] = mapped_column(
        "ClasificadorGasto", String(500), nullable=True
    )
    plan_estrategico: Mapped[Optional[str]] = mapped_column("PlanEstrategico", String(50), nullable=True)
    descripcion: Mapped[Optional[str]] = mapped_column("Descripcion", String(1000), nullable=True)
    importe: Mapped[float] = mapped_column(
        "Importe", Numeric(18, 2), nullable=False, server_default=text("0")
    )

    cuadro: Mapped[CuadroNecesidades] = relationship(back_populates="items")


class Notificacion(Base):
    """Aviso dentro del sistema (campana de la cabecera). Se crea junto a
    cada correo de aviso, aunque el correo falle (migración
    2026-10-09_notificaciones.sql; ver app.services.notificaciones)."""

    __tablename__ = "Notificacion"
    __table_args__ = {"schema": "cm"}

    id: Mapped[int] = mapped_column("NotificacionId", BigInteger, primary_key=True, autoincrement=True)
    usuario_id: Mapped[int] = mapped_column("UsuarioId", ForeignKey("cm.Usuario.UsuarioId"), nullable=False)
    titulo: Mapped[str] = mapped_column("Titulo", String(200), nullable=False)
    mensaje: Mapped[Optional[str]] = mapped_column("Mensaje", String(1000), nullable=True)
    url: Mapped[Optional[str]] = mapped_column("Url", String(500), nullable=True)
    tipo: Mapped[str] = mapped_column("Tipo", String(40), nullable=False, server_default=text("'info'"))
    leida: Mapped[bool] = mapped_column("Leida", nullable=False, server_default=text("0"))
    fecha_creacion: Mapped[datetime] = mapped_column(
        "FechaCreacion", DateTime, nullable=False, server_default=text("SYSDATETIME()")
    )
    fecha_lectura: Mapped[Optional[datetime]] = mapped_column("FechaLectura", DateTime, nullable=True)

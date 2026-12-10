# 09. Modelo de datos

[VERIFICADO] Los modelos ORM actuales se declaran en `app/models.py:19-1456`; los datos del requerimiento provienen del ERP y no se duplican en esta base según el encabezado del archivo (`app/models.py:1-6`). Este catálogo enumera todas las clases que heredan de `Base` y sus columnas `mapped_column`. El significado de cada campo se infiere de su nombre y del docstring del modelo; la nulabilidad inferida por `Optional` se marca [INFERIDO].

## `cm.Rol` (`Rol`)

[VERIFICADO] Tabla y modelo: `app/models.py:19`. [INFERIDO] Propósito: Catálogo de roles de la aplicación.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `codigo` / `Codigo` | `String(40)` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] codigo | `app/models.py:29` |
| `nombre` / `Nombre` | `String(100)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] nombre | `app/models.py:30` |
| `activo` / `Activo` | `[INFERIDO] Mapped[bool]` | False | `text('1')` |  | no declarado | `?` | [INFERIDO] activo | `app/models.py:31` |
| `fecha_creacion` / `FechaCreacion` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha creacion | `app/models.py:32` |

## `cm.CargoFirma` (`CargoFirma`)

[VERIFICADO] Tabla y modelo: `app/models.py:37`. [INFERIDO] Propósito: Cargo de Microsoft 365 que define quién tiene un rol de firma (migración 2026-10-22).

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `rol` / `Rol` | `String(40)` | [INFERIDO] no | `no declarado` | PK | no declarado | `ForeignKey('cm.Rol.Codigo')` | [INFERIDO] rol | `app/models.py:44` |
| `cargo` / `Cargo` | `String(200)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] cargo | `app/models.py:45` |
| `firmantes_entra` / `FirmantesEntra` | `Text` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] firmantes entra | `app/models.py:46` |
| `fecha_modificacion` / `FechaModificacion` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha modificacion | `app/models.py:47` |
| `modificado_por` / `ModificadoPor` | `String(200)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] modificado por | `app/models.py:50` |

## `cm.ConfiguracionRevisionPaso` (`ConfiguracionRevisionPaso`)

[VERIFICADO] Tabla y modelo: `app/models.py:53`. [INFERIDO] Propósito: Plantilla administrable de especialidades para los próximos TDR/EETT.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `ConfiguracionRevisionPasoId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:65` |
| `tipo` / `Tipo` | `String(8)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] tipo | `app/models.py:66` |
| `orden` / `Orden` | `Integer` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] orden | `app/models.py:67` |
| `rol` / `Rol` | `[INFERIDO] Mapped[str]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Rol.Codigo')` | [INFERIDO] rol | `app/models.py:68` |
| `dias` / `Dias` | `Integer` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] dias | `app/models.py:69` |
| `modificado_por_id` / `ModificadoPorId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] modificado por id | `app/models.py:70` |
| `fecha_modificacion` / `FechaModificacion` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha modificacion | `app/models.py:71` |

Restricciones declaradas: `UniqueConstraint('Tipo', 'Orden', name='UQ_ConfiguracionRevisionPaso_Orden')` (`app/models.py:60`); `UniqueConstraint('Tipo', 'Rol', name='UQ_ConfiguracionRevisionPaso_Rol')` (`app/models.py:60`).

## `cm.ConfiguracionFirmaPaso` (`ConfiguracionFirmaPaso`)

[VERIFICADO] Tabla y modelo: `app/models.py:74`. [INFERIDO] Propósito: Plantilla de firmantes por rol para los próximos documentos.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `ConfiguracionFirmaPasoId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:86` |
| `tipo` / `Tipo` | `String(20)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] tipo | `app/models.py:87` |
| `orden` / `Orden` | `Integer` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] orden | `app/models.py:88` |
| `rol` / `Rol` | `String(40)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] rol | `app/models.py:90` |
| `modificado_por_id` / `ModificadoPorId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] modificado por id | `app/models.py:91` |
| `fecha_modificacion` / `FechaModificacion` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha modificacion | `app/models.py:92` |

Restricciones declaradas: `UniqueConstraint('Tipo', 'Orden', name='UQ_ConfiguracionFirmaPaso_Orden')` (`app/models.py:81`); `UniqueConstraint('Tipo', 'Rol', name='UQ_ConfiguracionFirmaPaso_Rol')` (`app/models.py:81`).

## `cm.TipoDocumento` (`TipoDocumento`)

[VERIFICADO] Tabla y modelo: `app/models.py:95`. [INFERIDO] Propósito: Catálogo de tipos de documento (migración 2026-10-21) de Documento.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `codigo` / `Codigo` | `String(50)` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] codigo | `app/models.py:104` |
| `nombre` / `Nombre` | `String(150)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] nombre | `app/models.py:105` |
| `aplica_a` / `AplicaA` | `String(100)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] aplica a | `app/models.py:107` |
| `permite_tdr_firmado` / `PermiteTdrFirmado` | `[INFERIDO] Mapped[bool]` | False | `text('0')` |  | no declarado | `?` | [INFERIDO] permite tdr firmado | `app/models.py:108` |
| `orden` / `Orden` | `Integer` | False | `text('0')` |  | no declarado | `?` | [INFERIDO] orden | `app/models.py:111` |
| `activo` / `Activo` | `[INFERIDO] Mapped[bool]` | False | `text('1')` |  | no declarado | `?` | [INFERIDO] activo | `app/models.py:112` |
| `fecha_creacion` / `FechaCreacion` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha creacion | `app/models.py:113` |

## `cm.Usuario` (`Usuario`)

[VERIFICADO] Tabla y modelo: `app/models.py:118`. [INFERIDO] Propósito: Usuario autenticado mediante Microsoft Entra ID.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `UsuarioId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:124` |
| `entra_object_id` / `EntraObjectId` | `UNIQUEIDENTIFIER` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] entra object id | `app/models.py:130` |
| `correo` / `Correo` | `String(256)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] correo | `app/models.py:135` |
| `nombre_completo` / `NombreCompleto` | `String(250)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] nombre completo | `app/models.py:141` |
| `activo` / `Activo` | `[INFERIDO] Mapped[bool]` | False | `text('1')` |  | no declarado | `?` | [INFERIDO] activo | `app/models.py:146` |
| `fecha_creacion` / `FechaCreacion` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha creacion | `app/models.py:151` |
| `fecha_modificacion` / `FechaModificacion` | `DateTime` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] fecha modificacion | `app/models.py:157` |
| `version_fila` / `VersionFila` | `ROWVERSION` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] version fila | `app/models.py:162` |

## `cm.UsuarioRol` (`UsuarioRol`)

[VERIFICADO] Tabla y modelo: `app/models.py:178`. [INFERIDO] Propósito: Rol asignado a un usuario; fuente única de autorización local.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `UsuarioRolId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:187` |
| `usuario_id` / `UsuarioId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] usuario id | `app/models.py:193` |
| `rol` / `Rol` | `String(40)` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Rol.Codigo')` | [INFERIDO] rol | `app/models.py:198` |
| `fecha_asignacion` / `FechaAsignacion` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha asignacion | `app/models.py:204` |

Restricciones declaradas: `UniqueConstraint('UsuarioId', 'Rol', name='UQ_UsuarioRol')` (`app/models.py:182`).

## `cm.Expediente` (`Expediente`)

[VERIFICADO] Tabla y modelo: `app/models.py:214`. [INFERIDO] Propósito: Expediente local vinculado lógicamente con un requerimiento del ERP.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `ExpedienteId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:220` |
| `codigo` / `CodigoExpediente` | `String(30)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] codigo | `app/models.py:226` |
| `compania_socio` / `CompaniaSocio` | `String(20)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] compania socio | `app/models.py:232` |
| `datos_tecnicos_json` / `DatosTecnicosJson` | `Text` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] datos tecnicos json | `app/models.py:237` |
| `copia_ssoma` / `CopiaSsoma` | `[INFERIDO] Mapped[bool]` | False | `text('0')` |  | no declarado | `?` | [INFERIDO] copia ssoma | `app/models.py:238` |
| `requisicion_numero` / `RequisicionNumero` | `String(30)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] requisicion numero | `app/models.py:239` |
| `estado` / `Estado` | `String(50)` | False | `text("'PENDIENTE_REGISTRO_PROVEEDORES'")` |  | no declarado | `?` | [INFERIDO] estado | `app/models.py:244` |
| `analista_responsable_id` / `AnalistaResponsableId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] analista responsable id | `app/models.py:250` |
| `observaciones` / `Observaciones` | `Text` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] observaciones | `app/models.py:255` |
| `fecha_inicio` / `FechaInicio` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha inicio | `app/models.py:260` |
| `fecha_cierre` / `FechaCierre` | `DateTime` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] fecha cierre | `app/models.py:266` |
| `fecha_limite_cotizacion` / `FechaLimiteCotizacion` | `DateTime` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] fecha limite cotizacion | `app/models.py:273` |
| `recepcion_cotizaciones_cerrada_en` / `RecepcionCotizacionesCerradaEn` | `DateTime` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] recepcion cotizaciones cerrada en | `app/models.py:276` |
| `creado_por_id` / `CreadoPorId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] creado por id | `app/models.py:279` |
| `fecha_creacion` / `FechaCreacion` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha creacion | `app/models.py:284` |
| `modificado_por_id` / `ModificadoPorId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] modificado por id | `app/models.py:290` |
| `fecha_modificacion` / `FechaModificacion` | `DateTime` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] fecha modificacion | `app/models.py:295` |
| `version_fila` / `VersionFila` | `ROWVERSION` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] version fila | `app/models.py:300` |

## `cm.HistorialEstado` (`HistorialEstado`)

[VERIFICADO] Tabla y modelo: `app/models.py:345`. [INFERIDO] Propósito: Registro de los cambios de estado de un expediente.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `HistorialEstadoId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:351` |
| `expediente_id` / `ExpedienteId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Expediente.ExpedienteId')` | [INFERIDO] expediente id | `app/models.py:357` |
| `estado_anterior` / `EstadoAnterior` | `String(50)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] estado anterior | `app/models.py:362` |
| `estado_nuevo` / `EstadoNuevo` | `String(50)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] estado nuevo | `app/models.py:367` |
| `comentario` / `Comentario` | `Text` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] comentario | `app/models.py:372` |
| `usuario_id` / `UsuarioId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] usuario id | `app/models.py:377` |
| `fecha_cambio` / `FechaCambio` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha cambio | `app/models.py:382` |

## `cm.Documento` (`Documento`)

[VERIFICADO] Tabla y modelo: `app/models.py:393`. [INFERIDO] Propósito: Metadatos de un documento asociado con el expediente.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `DocumentoId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:399` |
| `expediente_id` / `ExpedienteId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Expediente.ExpedienteId')` | [INFERIDO] expediente id | `app/models.py:405` |
| `proveedor_id` / `ProveedorId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Proveedor.ProveedorId')` | [INFERIDO] proveedor id | `app/models.py:410` |
| `tipo_documento` / `TipoDocumento` | `String(50)` | False | `no declarado` |  | no declarado | `ForeignKey('cm.TipoDocumento.Codigo')` | [INFERIDO] tipo documento | `app/models.py:415` |
| `nombre_archivo` / `NombreArchivo` | `String(500)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] nombre archivo | `app/models.py:421` |
| `url_archivo` / `UrlArchivo` | `String(1000)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] url archivo | `app/models.py:426` |
| `sharepoint_item_id` / `SharePointItemId` | `String(200)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] sharepoint item id | `app/models.py:431` |
| `hash_sha256` / `HashSHA256` | `String(64)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] hash sha256 | `app/models.py:436` |
| `mime_type` / `MimeType` | `String(150)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] mime type | `app/models.py:441` |
| `tamano_bytes` / `TamanoBytes` | `BigInteger` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] tamano bytes | `app/models.py:446` |
| `descripcion` / `Descripcion` | `String(300)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] descripcion | `app/models.py:453` |
| `estado_documento` / `EstadoDocumento` | `String(30)` | False | `text("'VIGENTE'")` |  | no declarado | `?` | [INFERIDO] estado documento | `app/models.py:458` |
| `cargado_por_id` / `CargadoPorId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] cargado por id | `app/models.py:464` |
| `fecha_carga` / `FechaCarga` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha carga | `app/models.py:469` |
| `version_fila` / `VersionFila` | `ROWVERSION` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] version fila | `app/models.py:475` |

## `cm.Auditoria` (`Auditoria`)

[VERIFICADO] Tabla y modelo: `app/models.py:487`. [INFERIDO] Propósito: Registro de auditoría de las actuaciones realizadas en el sistema.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `AuditoriaId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:493` |
| `usuario_id` / `UsuarioId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] usuario id | `app/models.py:499` |
| `usuario_correo` / `UsuarioCorreo` | `String(256)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] usuario correo | `app/models.py:504` |
| `expediente_id` / `ExpedienteId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Expediente.ExpedienteId')` | [INFERIDO] expediente id | `app/models.py:509` |
| `evento` / `Evento` | `String(80)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] evento | `app/models.py:514` |
| `entidad` / `Entidad` | `String(80)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] entidad | `app/models.py:519` |
| `entidad_id` / `EntidadId` | `String(100)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] entidad id | `app/models.py:524` |
| `detalle` / `Detalle` | `Text` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] detalle | `app/models.py:529` |
| `direccion_ip` / `DireccionIP` | `String(50)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] direccion ip | `app/models.py:534` |
| `user_agent` / `UserAgent` | `String(1000)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] user agent | `app/models.py:539` |
| `resultado` / `Resultado` | `String(20)` | False | `text("'EXITOSO'")` |  | no declarado | `?` | [INFERIDO] resultado | `app/models.py:544` |
| `fecha_evento` / `FechaEvento` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha evento | `app/models.py:550` |

## `cm.TdrDatosVersion` (`TdrDatosVersion`)

[VERIFICADO] Tabla y modelo: `app/models.py:568`. [NO DETERMINADO] Sin descripción de clase.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `TdrDatosVersionId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:571` |
| `tdr_id` / `TdrFirmadoId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.TdrFirmado.TdrFirmadoId')` | [INFERIDO] tdr id | `app/models.py:572` |
| `edicion` / `Edicion` | `Integer` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] edicion | `app/models.py:573` |
| `version` / `Version` | `Integer` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] version | `app/models.py:574` |
| `datos_json` / `DatosJson` | `Text` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] datos json | `app/models.py:575` |
| `cambios_json` / `CambiosJson` | `Text` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] cambios json | `app/models.py:576` |
| `usuario_id` / `UsuarioId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] usuario id | `app/models.py:577` |
| `fecha` / `Fecha` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha | `app/models.py:578` |

Restricciones declaradas: `UniqueConstraint('TdrFirmadoId', 'Edicion', name='UQ_TdrDatosVersion_Edicion')` (`app/models.py:570`).

## `cm.TdrRevisionPaso` (`TdrRevisionPaso`)

[VERIFICADO] Tabla y modelo: `app/models.py:583`. [NO DETERMINADO] Sin descripción de clase.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `TdrRevisionPasoId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:586` |
| `tdr_id` / `TdrFirmadoId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.TdrFirmado.TdrFirmadoId')` | [INFERIDO] tdr id | `app/models.py:587` |
| `version` / `Version` | `Integer` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] version | `app/models.py:588` |
| `ruta_version` / `RutaVersion` | `Integer` | False | `text('1')` |  | no declarado | `?` | [INFERIDO] ruta version | `app/models.py:589` |
| `orden` / `Orden` | `Integer` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] orden | `app/models.py:590` |
| `rol` / `Rol` | `[INFERIDO] Mapped[str]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Rol.Codigo')` | [INFERIDO] rol | `app/models.py:591` |
| `dias` / `Dias` | `Integer` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] dias | `app/models.py:592` |
| `inicio` / `Inicio` | `DateTime` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] inicio | `app/models.py:593` |
| `vence` / `Vence` | `DateTime` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] vence | `app/models.py:594` |
| `estado` / `Estado` | `String(20)` | False | `text("'PENDIENTE'")` |  | no declarado | `?` | [INFERIDO] estado | `app/models.py:595` |
| `usuario_id` / `UsuarioId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] usuario id | `app/models.py:596` |
| `campo` / `Campo` | `String(80)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] campo | `app/models.py:597` |
| `observacion` / `Observacion` | `Text` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] observacion | `app/models.py:598` |
| `fecha` / `Fecha` | `DateTime` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] fecha | `app/models.py:599` |

Restricciones declaradas: `UniqueConstraint('TdrFirmadoId', 'Version', 'RutaVersion', 'Orden', name='UQ_TdrRevisionPaso_Orden')` (`app/models.py:585`).

## `cm.TdrAviso` (`TdrAviso`)

[VERIFICADO] Tabla y modelo: `app/models.py:604`. [NO DETERMINADO] Sin descripción de clase.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `TdrAvisoId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:607` |
| `clave` / `Clave` | `String(150)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] clave | `app/models.py:608` |
| `tdr_id` / `TdrFirmadoId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.TdrFirmado.TdrFirmadoId')` | [INFERIDO] tdr id | `app/models.py:609` |
| `destinatarios` / `Destinatarios` | `Text` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] destinatarios | `app/models.py:610` |
| `asunto` / `Asunto` | `String(300)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] asunto | `app/models.py:611` |
| `cuerpo` / `Cuerpo` | `Text` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] cuerpo | `app/models.py:612` |
| `estado` / `Estado` | `String(20)` | False | `text("'PENDIENTE'")` |  | no declarado | `?` | [INFERIDO] estado | `app/models.py:613` |
| `intentos` / `Intentos` | `Integer` | False | `text('0')` |  | no declarado | `?` | [INFERIDO] intentos | `app/models.py:614` |
| `proximo` / `Proximo` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] proximo | `app/models.py:615` |
| `error` / `Error` | `String(300)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] error | `app/models.py:616` |

## `cm.Proveedor` (`Proveedor`)

[VERIFICADO] Tabla y modelo: `app/models.py:619`. [INFERIDO] Propósito: Proveedor registrado para participar en expedientes.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `ProveedorId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:625` |
| `razon_social` / `RazonSocial` | `String(250)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] razon social | `app/models.py:628` |
| `numero_documento` / `NumeroDocumento` | `String(20)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] numero documento | `app/models.py:631` |
| `tipo_documento` / `TipoDocumento` | `String(10)` | False | `text("'RUC'")` |  | no declarado | `?` | [INFERIDO] tipo documento | `app/models.py:634` |
| `correo` / `Correo` | `String(256)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] correo | `app/models.py:640` |
| `telefono` / `Telefono` | `String(30)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] telefono | `app/models.py:643` |
| `activo` / `Activo` | `[INFERIDO] Mapped[bool]` | False | `text('1')` |  | no declarado | `?` | [INFERIDO] activo | `app/models.py:646` |
| `fecha_creacion` / `FechaCreacion` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha creacion | `app/models.py:649` |
| `fecha_modificacion` / `FechaModificacion` | `DateTime` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] fecha modificacion | `app/models.py:655` |
| `version_fila` / `VersionFila` | `ROWVERSION` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] version fila | `app/models.py:658` |
| `representante_legal` / `RepresentanteLegal` | `String(250)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] representante legal | `app/models.py:662` |
| `representante_documento` / `RepresentanteDocumento` | `String(20)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] representante documento | `app/models.py:663` |
| `domicilio_legal` / `DomicilioLegal` | `String(500)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] domicilio legal | `app/models.py:664` |
| `datos_empresa_json` / `DatosEmpresaJson` | `Text` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] datos empresa json | `app/models.py:665` |

## `cm.ParticipanteExpediente` (`ParticipanteExpediente`)

[VERIFICADO] Tabla y modelo: `app/models.py:672`. [INFERIDO] Propósito: Relación entre proveedor y expediente de contratación.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `ParticipanteExpedienteId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:683` |
| `expediente_id` / `ExpedienteId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Expediente.ExpedienteId')` | [INFERIDO] expediente id | `app/models.py:689` |
| `proveedor_id` / `ProveedorId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Proveedor.ProveedorId')` | [INFERIDO] proveedor id | `app/models.py:694` |
| `estado` / `Estado` | `String(30)` | False | `text("'REGISTRADO'")` |  | no declarado | `?` | [INFERIDO] estado | `app/models.py:699` |
| `registrado_por_id` / `RegistradoPorId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] registrado por id | `app/models.py:705` |
| `fecha_registro` / `FechaRegistro` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha registro | `app/models.py:710` |
| `monto_cotizado` / `MontoCotizado` | `Numeric(18, 2)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] monto cotizado | `app/models.py:718` |
| `moneda_cotizacion` / `MonedaCotizacion` | `String(10)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] moneda cotizacion | `app/models.py:721` |
| `token_portal` / `TokenPortal` | `String(64)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] token portal | `app/models.py:728` |
| `fecha_invitacion` / `FechaInvitacion` | `DateTime` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] fecha invitacion | `app/models.py:731` |
| `fecha_cotizacion_enviada` / `FechaCotizacionEnviada` | `DateTime` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] fecha cotizacion enviada | `app/models.py:734` |
| `codigo_portal_hash` / `CodigoPortalHash` | `String(64)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] codigo portal hash | `app/models.py:737` |
| `codigo_portal_expira` / `CodigoPortalExpira` | `DateTime` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] codigo portal expira | `app/models.py:740` |
| `codigo_portal_intentos` / `CodigoPortalIntentos` | `Integer` | False | `text('0')` |  | no declarado | `?` | [INFERIDO] codigo portal intentos | `app/models.py:743` |
| `codigo_portal_enviado_en` / `CodigoPortalEnviadoEn` | `DateTime` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] codigo portal enviado en | `app/models.py:746` |
| `version_fila` / `VersionFila` | `ROWVERSION` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] version fila | `app/models.py:749` |

Restricciones declaradas: `UniqueConstraint('ExpedienteId', 'ProveedorId', name='UQ_ParticipanteExpediente_Expediente_Proveedor')` (`app/models.py:676`).

## `cm.CriterioEvaluacion` (`CriterioEvaluacion`)

[VERIFICADO] Tabla y modelo: `app/models.py:758`. [INFERIDO] Propósito: Resultado de un requisito individual evaluado (TDR-CV o EETT-ficha).

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `CriterioEvaluacionId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:770` |
| `expediente_id` / `ExpedienteId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Expediente.ExpedienteId')` | [INFERIDO] expediente id | `app/models.py:773` |
| `participante_expediente_id` / `ParticipanteExpedienteId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.ParticipanteExpediente.ParticipanteExpedienteId')` | [INFERIDO] participante expediente id | `app/models.py:776` |
| `auditoria_origen_id` / `AuditoriaOrigenId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Auditoria.AuditoriaId')` | [INFERIDO] auditoria origen id | `app/models.py:781` |
| `requisito` / `Requisito` | `String(1000)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] requisito | `app/models.py:784` |
| `resultado` / `Resultado` | `String(30)` | False | `text("'CUMPLE'")` |  | no declarado | `?` | [INFERIDO] resultado | `app/models.py:785` |
| `justificacion_ia` / `JustificacionIA` | `Text` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] justificacion ia | `app/models.py:788` |
| `fuente` / `Fuente` | `String(20)` | False | `text("'IA'")` |  | no declarado | `?` | [INFERIDO] fuente | `app/models.py:791` |
| `actualizado_por_id` / `ActualizadoPorId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] actualizado por id | `app/models.py:794` |
| `fecha_creacion` / `FechaCreacion` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha creacion | `app/models.py:797` |
| `fecha_modificacion` / `FechaModificacion` | `DateTime` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] fecha modificacion | `app/models.py:800` |
| `version_fila` / `VersionFila` | `ROWVERSION` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] version fila | `app/models.py:803` |

## `cm.Subsanacion` (`Subsanacion`)

[VERIFICADO] Tabla y modelo: `app/models.py:815`. [INFERIDO] Propósito: Registro de subsanación de un criterio marcado REQUIERE_SUBSANACION.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `SubsanacionId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:821` |
| `criterio_evaluacion_id` / `CriterioEvaluacionId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.CriterioEvaluacion.CriterioEvaluacionId')` | [INFERIDO] criterio evaluacion id | `app/models.py:824` |
| `documento_observado_id` / `DocumentoObservadoId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Documento.DocumentoId')` | [INFERIDO] documento observado id | `app/models.py:829` |
| `observacion` / `Observacion` | `Text` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] observacion | `app/models.py:832` |
| `fecha_solicitud` / `FechaSolicitud` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha solicitud | `app/models.py:833` |
| `plazo_subsanacion` / `PlazoSubsanacion` | `Date` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] plazo subsanacion | `app/models.py:836` |
| `documento_subsanado_id` / `DocumentoSubsanadoId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Documento.DocumentoId')` | [INFERIDO] documento subsanado id | `app/models.py:839` |
| `resultado_revision` / `ResultadoRevision` | `String(30)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] resultado revision | `app/models.py:842` |
| `observacion_revision` / `ObservacionRevision` | `Text` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] observacion revision | `app/models.py:845` |
| `solicitado_por_id` / `SolicitadoPorId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] solicitado por id | `app/models.py:848` |
| `revisado_por_id` / `RevisadoPorId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] revisado por id | `app/models.py:851` |
| `fecha_revision` / `FechaRevision` | `DateTime` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] fecha revision | `app/models.py:854` |
| `fecha_creacion` / `FechaCreacion` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha creacion | `app/models.py:857` |
| `version_fila` / `VersionFila` | `ROWVERSION` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] version fila | `app/models.py:860` |

## `cm.RevisionAprobador` (`RevisionAprobador`)

[VERIFICADO] Tabla y modelo: `app/models.py:875`. [INFERIDO] Propósito: Decisión de un aprobador (aprobador) sobre el expediente.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `RevisionAprobadorId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:887` |
| `expediente_id` / `ExpedienteId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Expediente.ExpedienteId')` | [INFERIDO] expediente id | `app/models.py:890` |
| `decision` / `Decision` | `String(40)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] decision | `app/models.py:893` |
| `etapa` / `Etapa` | `String(20)` | False | `text("'RECOMENDACION'")` |  | no declarado | `?` | [INFERIDO] etapa | `app/models.py:897` |
| `nivel` / `Nivel` | `Integer` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] nivel | `app/models.py:900` |
| `observaciones` / `Observaciones` | `Text` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] observaciones | `app/models.py:901` |
| `estado_expediente_anterior` / `EstadoExpedienteAnterior` | `String(50)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] estado expediente anterior | `app/models.py:904` |
| `aprobador_id` / `AprobadorId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] aprobador id | `app/models.py:907` |
| `fecha_revision` / `FechaRevision` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha revision | `app/models.py:910` |
| `version_fila` / `VersionFila` | `ROWVERSION` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] version fila | `app/models.py:913` |

## `cm.SeleccionProveedor` (`SeleccionProveedor`)

[VERIFICADO] Tabla y modelo: `app/models.py:921`. [INFERIDO] Propósito: Registro trazable de la selección del proveedor de un expediente.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `SeleccionProveedorId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:932` |
| `expediente_id` / `ExpedienteId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Expediente.ExpedienteId')` | [INFERIDO] expediente id | `app/models.py:935` |
| `participante_expediente_id` / `ParticipanteExpedienteId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.ParticipanteExpediente.ParticipanteExpedienteId')` | [INFERIDO] participante expediente id | `app/models.py:941` |
| `monto_seleccionado` / `MontoSeleccionado` | `Numeric(18, 2)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] monto seleccionado | `app/models.py:946` |
| `moneda` / `Moneda` | `String(10)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] moneda | `app/models.py:949` |
| `fecha_seleccion` / `FechaSeleccion` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha seleccion | `app/models.py:950` |
| `analista_responsable_id` / `AnalistaResponsableId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] analista responsable id | `app/models.py:953` |
| `aprobador_expediente_id` / `AprobadorExpedienteId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] aprobador expediente id | `app/models.py:958` |
| `revision_aprobador_id` / `RevisionAprobadorId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.RevisionAprobador.RevisionAprobadorId')` | [INFERIDO] revision aprobador id | `app/models.py:961` |
| `sustento_seleccion` / `SustentoSeleccion` | `Text` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] sustento seleccion | `app/models.py:966` |
| `resultado_otros_participantes` / `ResultadoOtrosParticipantes` | `Text` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] resultado otros participantes | `app/models.py:969` |
| `fecha_creacion` / `FechaCreacion` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha creacion | `app/models.py:972` |
| `version_fila` / `VersionFila` | `ROWVERSION` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] version fila | `app/models.py:975` |

## `cm.OrdenExpediente` (`OrdenExpediente`)

[VERIFICADO] Tabla y modelo: `app/models.py:990`. [INFERIDO] Propósito: Orden de Compra, Orden de Servicio o Contrato que formaliza la adjudicación de un expediente con proveedor ya seleccionado.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `OrdenExpedienteId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:1001` |
| `expediente_id` / `ExpedienteId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Expediente.ExpedienteId')` | [INFERIDO] expediente id | `app/models.py:1004` |
| `proveedor_id` / `ProveedorId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Proveedor.ProveedorId')` | [INFERIDO] proveedor id | `app/models.py:1010` |
| `tipo_orden` / `TipoOrden` | `String(20)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] tipo orden | `app/models.py:1013` |
| `numero_orden` / `NumeroOrden` | `String(50)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] numero orden | `app/models.py:1014` |
| `fecha_emision` / `FechaEmision` | `Date` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] fecha emision | `app/models.py:1015` |
| `monto` / `Monto` | `Numeric(18, 2)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] monto | `app/models.py:1016` |
| `moneda` / `Moneda` | `String(10)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] moneda | `app/models.py:1017` |
| `plazo` / `Plazo` | `String(150)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] plazo | `app/models.py:1018` |
| `correo_envio_proveedor` / `CorreoEnvioProveedor` | `String(254)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] correo envio proveedor | `app/models.py:1019` |
| `fecha_limite_devolucion` / `FechaLimiteDevolucion` | `Date` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] fecha limite devolucion | `app/models.py:1020` |
| `estado_orden` / `EstadoOrden` | `String(30)` | False | `text("'VIGENTE'")` |  | no declarado | `?` | [INFERIDO] estado orden | `app/models.py:1021` |
| `registrado_por_id` / `RegistradoPorId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] registrado por id | `app/models.py:1024` |
| `fecha_registro` / `FechaRegistro` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha registro | `app/models.py:1027` |
| `version_fila` / `VersionFila` | `ROWVERSION` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] version fila | `app/models.py:1030` |

## `cm.FirmaOrden` (`FirmaOrden`)

[VERIFICADO] Tabla y modelo: `app/models.py:1039`. [INFERIDO] Propósito: Un paso de la firma digital de la orden de servicio (1 analista, 2 Jefe de Logística, 3 Gerente) o de la ficha presupuestal (1 analista, 2 Jefe de Logística, 3 Presupuesto), en ese orden.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `FirmaOrdenId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:1049` |
| `orden_id` / `OrdenExpedienteId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.OrdenExpediente.OrdenExpedienteId')` | [INFERIDO] orden id | `app/models.py:1051` |
| `ficha_id` / `FichaPresupuestalId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.FichaPresupuestal.FichaPresupuestalId')` | [INFERIDO] ficha id | `app/models.py:1054` |
| `tdr_id` / `TdrFirmadoId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.TdrFirmado.TdrFirmadoId')` | [INFERIDO] tdr id | `app/models.py:1060` |
| `paso` / `Paso` | `Integer` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] paso | `app/models.py:1063` |
| `rol` / `Rol` | `String(30)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] rol | `app/models.py:1064` |
| `estado` / `Estado` | `String(20)` | False | `text("'PENDIENTE'")` |  | no declarado | `?` | [INFERIDO] estado | `app/models.py:1065` |
| `usuario_id` / `UsuarioId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] usuario id | `app/models.py:1068` |
| `fecha_firma` / `FechaFirma` | `DateTime` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] fecha firma | `app/models.py:1071` |
| `firmante` / `Firmante` | `String(300)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] firmante | `app/models.py:1072` |
| `documento_id` / `DocumentoId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Documento.DocumentoId')` | [INFERIDO] documento id | `app/models.py:1073` |
| `token_hash` / `TokenHash` | `String(64)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] token hash | `app/models.py:1076` |
| `token_usuario_id` / `TokenUsuarioId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] token usuario id | `app/models.py:1077` |
| `token_expira` / `TokenExpira` | `DateTime` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] token expira | `app/models.py:1080` |

## `cm.SelloFirma` (`SelloFirma`)

[VERIFICADO] Tabla y modelo: `app/models.py:1097`. [INFERIDO] Propósito: Sello de firma digital de un usuario: imagen, nombre y cargo que van en el sello al firmar la orden de servicio.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `usuario_id` / `UsuarioId` | `[INFERIDO] Mapped[int]` | [INFERIDO] no | `no declarado` | PK | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] usuario id | `app/models.py:1104` |
| `imagen_ruta` / `ImagenRuta` | `String(500)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] imagen ruta | `app/models.py:1107` |
| `nombre` / `Nombre` | `String(150)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] nombre | `app/models.py:1108` |
| `cargo` / `Cargo` | `String(150)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] cargo | `app/models.py:1109` |
| `fecha_modificacion` / `FechaModificacion` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha modificacion | `app/models.py:1110` |

## `cm.FichaPresupuestal` (`FichaPresupuestal`)

[VERIFICADO] Tabla y modelo: `app/models.py:1115`. [INFERIDO] Propósito: Ficha de autorización - contratación (ficha presupuestal) de un expediente: tras seleccionar al proveedor el analista la envía a Presupuesto (estado PENDIENTE); Presupuesto la aprueba (se habilita la orden) u observa (el analista la corrige y la reenvía).

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `FichaPresupuestalId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:1125` |
| `expediente_id` / `ExpedienteId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Expediente.ExpedienteId')` | [INFERIDO] expediente id | `app/models.py:1128` |
| `fecha` / `Fecha` | `Date` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] fecha | `app/models.py:1131` |
| `plazo_dias` / `PlazoDias` | `Integer` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] plazo dias | `app/models.py:1132` |
| `monto` / `Monto` | `Numeric(18, 2)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] monto | `app/models.py:1133` |
| `moneda` / `Moneda` | `String(10)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] moneda | `app/models.py:1134` |
| `observaciones` / `Observaciones` | `String(1000)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] observaciones | `app/models.py:1135` |
| `calendario_json` / `CalendarioJson` | `Text` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] calendario json | `app/models.py:1136` |
| `estado` / `Estado` | `String(20)` | False | `text("'PENDIENTE'")` |  | no declarado | `?` | [INFERIDO] estado | `app/models.py:1137` |
| `documento_id` / `DocumentoId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Documento.DocumentoId')` | [INFERIDO] documento id | `app/models.py:1140` |
| `enviada_por_id` / `EnviadaPorId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] enviada por id | `app/models.py:1143` |
| `fecha_envio` / `FechaEnvio` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha envio | `app/models.py:1146` |
| `revisada_por_id` / `RevisadaPorId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] revisada por id | `app/models.py:1149` |
| `fecha_revision` / `FechaRevision` | `DateTime` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] fecha revision | `app/models.py:1152` |
| `observacion_revision` / `ObservacionRevision` | `String(1000)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] observacion revision | `app/models.py:1153` |

## `cm.SugerenciaSeace` (`SugerenciaSeace`)

[VERIFICADO] Tabla y modelo: `app/models.py:1163`. [INFERIDO] Propósito: Resultado de la búsqueda en línea de proveedores que ganaron procesos similares en el SEACE (app/services/sugerencias_seace.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `SugerenciaSeaceId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:1171` |
| `expediente_id` / `ExpedienteId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Expediente.ExpedienteId')` | [INFERIDO] expediente id | `app/models.py:1174` |
| `estado` / `Estado` | `String(20)` | False | `text("'PROCESANDO'")` |  | no declarado | `?` | [INFERIDO] estado | `app/models.py:1177` |
| `terminos` / `Terminos` | `String(500)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] terminos | `app/models.py:1180` |
| `resultado_json` / `ResultadoJson` | `Text` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] resultado json | `app/models.py:1181` |
| `mensaje` / `Mensaje` | `String(500)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] mensaje | `app/models.py:1182` |
| `fecha_inicio` / `FechaInicio` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha inicio | `app/models.py:1183` |
| `fecha_fin` / `FechaFin` | `DateTime` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] fecha fin | `app/models.py:1186` |

## `cm.TdrFirmado` (`TdrFirmado`)

[VERIFICADO] Tabla y modelo: `app/models.py:1189`. [INFERIDO] Propósito: TDR o EETT del área usuaria.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `TdrFirmadoId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:1203` |
| `correccion_de_id` / `CorreccionDeTdrId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.TdrFirmado.TdrFirmadoId')` | [INFERIDO] correccion de id | `app/models.py:1206` |
| `codigo` / `Codigo` | `String(30)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] codigo | `app/models.py:1209` |
| `tipo_documento` / `TipoDocumento` | `String(50)` | False | `no declarado` |  | no declarado | `ForeignKey('cm.TipoDocumento.Codigo')` | [INFERIDO] tipo documento | `app/models.py:1212` |
| `clave_creacion` / `ClaveCreacion` | `String(64)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] clave creacion | `app/models.py:1215` |
| `datos_json` / `DatosJson` | `Text` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] datos json | `app/models.py:1216` |
| `edicion` / `Edicion` | `Integer` | False | `text('0')` |  | no declarado | `?` | [INFERIDO] edicion | `app/models.py:1217` |
| `denominacion` / `Denominacion` | `String(500)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] denominacion | `app/models.py:1220` |
| `area_usuaria` / `AreaUsuaria` | `String(300)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] area usuaria | `app/models.py:1221` |
| `especialista_firmante` / `EspecialistaFirmante` | `String(250)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] especialista firmante | `app/models.py:1222` |
| `estado` / `Estado` | `String(30)` | False | `text("'PENDIENTE_VERIFICACION'")` |  | no declarado | `?` | [INFERIDO] estado | `app/models.py:1225` |
| `version` / `Version` | `Integer` | False | `text('1')` |  | no declarado | `?` | [INFERIDO] version | `app/models.py:1231` |
| `nombre_archivo` / `NombreArchivo` | `String(500)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] nombre archivo | `app/models.py:1234` |
| `url_archivo` / `UrlArchivo` | `String(1000)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] url archivo | `app/models.py:1235` |
| `hash_sha256` / `HashSHA256` | `String(64)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] hash sha256 | `app/models.py:1236` |
| `tamano_bytes` / `TamanoBytes` | `BigInteger` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] tamano bytes | `app/models.py:1237` |
| `firma_estado` / `FirmaEstado` | `String(20)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] firma estado | `app/models.py:1240` |
| `firma_analisis` / `FirmaAnalisis` | `Text` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] firma analisis | `app/models.py:1241` |
| `proveedores_nombre_archivo` / `ProveedoresNombreArchivo` | `String(500)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] proveedores nombre archivo | `app/models.py:1245` |
| `proveedores_url_archivo` / `ProveedoresUrlArchivo` | `String(1000)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] proveedores url archivo | `app/models.py:1246` |
| `proveedores_hash_sha256` / `ProveedoresHashSHA256` | `String(64)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] proveedores hash sha256 | `app/models.py:1247` |
| `proveedores_firmado` / `ProveedoresFirmado` | `[INFERIDO] Mapped[bool]` | False | `text('0')` |  | no declarado | `?` | [INFERIDO] proveedores firmado | `app/models.py:1248` |
| `proveedores_firma_token_hash` / `ProveedoresFirmaTokenHash` | `String(64)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] proveedores firma token hash | `app/models.py:1249` |
| `proveedores_firma_token_expira` / `ProveedoresFirmaTokenExpira` | `DateTime` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] proveedores firma token expira | `app/models.py:1250` |
| `proveedores_firma_usuario_id` / `ProveedoresFirmaUsuarioId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] proveedores firma usuario id | `app/models.py:1251` |
| `informe_nombre_archivo` / `InformeNombreArchivo` | `String(500)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] informe nombre archivo | `app/models.py:1252` |
| `informe_url_archivo` / `InformeUrlArchivo` | `String(1000)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] informe url archivo | `app/models.py:1253` |
| `informe_hash_sha256` / `InformeHashSHA256` | `String(64)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] informe hash sha256 | `app/models.py:1254` |
| `cargado_por_id` / `CargadoPorId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] cargado por id | `app/models.py:1255` |
| `fecha_carga` / `FechaCarga` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha carga | `app/models.py:1258` |
| `verificado_por_id` / `VerificadoPorId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] verificado por id | `app/models.py:1261` |
| `analista_revisor_id` / `AnalistaRevisorId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] analista revisor id | `app/models.py:1264` |
| `anexos_confirmados` / `AnexosConfirmados` | `[INFERIDO] Mapped[bool]` | False | `text('0')` |  | no declarado | `?` | [INFERIDO] anexos confirmados | `app/models.py:1267` |
| `fecha_verificacion` / `FechaVerificacion` | `DateTime` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] fecha verificacion | `app/models.py:1270` |
| `observacion_verificacion` / `ObservacionVerificacion` | `Text` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] observacion verificacion | `app/models.py:1273` |
| `jefe_area_id` / `JefeAreaId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] jefe area id | `app/models.py:1278` |
| `expediente_id` / `ExpedienteId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Expediente.ExpedienteId')` | [INFERIDO] expediente id | `app/models.py:1283` |
| `fecha_creacion` / `FechaCreacion` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha creacion | `app/models.py:1288` |
| `version_fila` / `VersionFila` | `ROWVERSION` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] version fila | `app/models.py:1291` |

## `cm.TdrFirmadoRevision` (`TdrFirmadoRevision`)

[VERIFICADO] Tabla y modelo: `app/models.py:1306`. [INFERIDO] Propósito: Historial de un TDR firmado: cada carga (con su archivo) y cada decisión del analista.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `TdrFirmadoRevisionId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:1313` |
| `tdr_id` / `TdrFirmadoId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.TdrFirmado.TdrFirmadoId')` | [INFERIDO] tdr id | `app/models.py:1316` |
| `version` / `Version` | `Integer` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] version | `app/models.py:1319` |
| `accion` / `Accion` | `String(30)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] accion | `app/models.py:1320` |
| `comentario` / `Comentario` | `Text` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] comentario | `app/models.py:1321` |
| `nombre_archivo` / `NombreArchivo` | `String(500)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] nombre archivo | `app/models.py:1322` |
| `url_archivo` / `UrlArchivo` | `String(1000)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] url archivo | `app/models.py:1323` |
| `hash_sha256` / `HashSHA256` | `String(64)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] hash sha256 | `app/models.py:1324` |
| `usuario_id` / `UsuarioId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] usuario id | `app/models.py:1325` |
| `fecha` / `Fecha` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha | `app/models.py:1328` |

## `cm.AprobadorFlujo` (`AprobadorFlujo`)

[VERIFICADO] Tabla y modelo: `app/models.py:1336`. [INFERIDO] Propósito: Paso de un flujo de aprobación SECUENCIAL configurado por Administración (migración 2026-10-08_aprobador_flujo.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `AprobadorFlujoId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:1349` |
| `flujo` / `Flujo` | `String(20)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] flujo | `app/models.py:1350` |
| `orden` / `Orden` | `Integer` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] orden | `app/models.py:1351` |
| `usuario_id` / `UsuarioId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] usuario id | `app/models.py:1352` |
| `creado_por_id` / `CreadoPorId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] creado por id | `app/models.py:1353` |
| `fecha_creacion` / `FechaCreacion` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha creacion | `app/models.py:1354` |

## `cm.ConfiguracionAprobacionPaso` (`ConfiguracionAprobacionPaso`)

[VERIFICADO] Tabla y modelo: `app/models.py:1361`. [INFERIDO] Propósito: Ruta vigente de aprobación del expediente, definida por roles.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `ConfiguracionAprobacionPasoId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:1367` |
| `orden` / `Orden` | `Integer` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] orden | `app/models.py:1368` |
| `rol` / `Rol` | `[INFERIDO] Mapped[str]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Rol.Codigo')` | [INFERIDO] rol | `app/models.py:1369` |
| `modificado_por_id` / `ModificadoPorId` | `[INFERIDO] Mapped[Optional[int]]` | True | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] modificado por id | `app/models.py:1370` |
| `fecha_modificacion` / `FechaModificacion` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha modificacion | `app/models.py:1371` |

## `cm.CuadroNecesidades` (`CuadroNecesidades`)

[VERIFICADO] Tabla y modelo: `app/models.py:1374`. [INFERIDO] Propósito: Cuadro Multianual de Necesidades (Anexo N.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `CuadroNecesidadesId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:1382` |
| `periodo` / `Periodo` | `Integer` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] periodo | `app/models.py:1385` |
| `entidad` / `Entidad` | `String(200)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] entidad | `app/models.py:1386` |
| `nombre_archivo` / `NombreArchivo` | `String(500)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] nombre archivo | `app/models.py:1387` |
| `url_archivo` / `UrlArchivo` | `String(1000)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] url archivo | `app/models.py:1388` |
| `hash_sha256` / `HashSHA256` | `String(64)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] hash sha256 | `app/models.py:1389` |
| `cantidad_items` / `CantidadItems` | `Integer` | False | `text('0')` |  | no declarado | `?` | [INFERIDO] cantidad items | `app/models.py:1390` |
| `monto_total` / `MontoTotal` | `Numeric(18, 2)` | False | `text('0')` |  | no declarado | `?` | [INFERIDO] monto total | `app/models.py:1393` |
| `estado_cuadro` / `EstadoCuadro` | `String(30)` | False | `text("'VIGENTE'")` |  | no declarado | `?` | [INFERIDO] estado cuadro | `app/models.py:1396` |
| `registrado_por_id` / `RegistradoPorId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] registrado por id | `app/models.py:1399` |
| `fecha_registro` / `FechaRegistro` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha registro | `app/models.py:1402` |
| `version_fila` / `VersionFila` | `ROWVERSION` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] version fila | `app/models.py:1405` |

## `cm.CuadroNecesidadesItem` (`CuadroNecesidadesItem`)

[VERIFICADO] Tabla y modelo: `app/models.py:1415`. [INFERIDO] Propósito: Una fila (partida de gasto) del Cuadro Multianual de Necesidades.

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `CuadroNecesidadesItemId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:1421` |
| `cuadro_id` / `CuadroNecesidadesId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.CuadroNecesidades.CuadroNecesidadesId')` | [INFERIDO] cuadro id | `app/models.py:1424` |
| `numero_orden` / `NumeroOrden` | `Integer` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] numero orden | `app/models.py:1429` |
| `codigo_ff` / `CodigoFF` | `String(20)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] codigo ff | `app/models.py:1430` |
| `fuente_financiamiento` / `FuenteFinanciamiento` | `String(200)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] fuente financiamiento | `app/models.py:1431` |
| `codigo_proyecto` / `CodigoProyecto` | `String(50)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] codigo proyecto | `app/models.py:1434` |
| `proyecto` / `Proyecto` | `String(300)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] proyecto | `app/models.py:1435` |
| `codigo_centro_gestor` / `CodigoCentroGestor` | `String(50)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] codigo centro gestor | `app/models.py:1436` |
| `centro_gestor` / `CentroGestor` | `String(300)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] centro gestor | `app/models.py:1439` |
| `codigo_area_usuaria` / `CodigoAreaUsuaria` | `String(50)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] codigo area usuaria | `app/models.py:1440` |
| `area_usuaria` / `AreaUsuaria` | `String(300)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] area usuaria | `app/models.py:1443` |
| `clasificador_gasto` / `ClasificadorGasto` | `String(500)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] clasificador gasto | `app/models.py:1444` |
| `plan_estrategico` / `PlanEstrategico` | `String(50)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] plan estrategico | `app/models.py:1447` |
| `descripcion` / `Descripcion` | `String(1000)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] descripcion | `app/models.py:1448` |
| `importe` / `Importe` | `Numeric(18, 2)` | False | `text('0')` |  | no declarado | `?` | [INFERIDO] importe | `app/models.py:1449` |

## `cm.Notificacion` (`Notificacion`)

[VERIFICADO] Tabla y modelo: `app/models.py:1456`. [INFERIDO] Propósito: Aviso dentro del sistema (campana de la cabecera).

| Atributo / columna | Tipo ORM | Nulabilidad | Defecto | Clave | Índice | Relación | Significado | Evidencia |
|---|---|---|---|---|---|---|---|---|
| `id` / `NotificacionId` | `BigInteger` | [INFERIDO] no | `no declarado` | PK | no declarado | `?` | [INFERIDO] id | `app/models.py:1464` |
| `usuario_id` / `UsuarioId` | `[INFERIDO] Mapped[int]` | False | `no declarado` |  | no declarado | `ForeignKey('cm.Usuario.UsuarioId')` | [INFERIDO] usuario id | `app/models.py:1465` |
| `titulo` / `Titulo` | `String(200)` | False | `no declarado` |  | no declarado | `?` | [INFERIDO] titulo | `app/models.py:1466` |
| `mensaje` / `Mensaje` | `String(1000)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] mensaje | `app/models.py:1467` |
| `url` / `Url` | `String(500)` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] url | `app/models.py:1468` |
| `tipo` / `Tipo` | `String(40)` | False | `text("'info'")` |  | no declarado | `?` | [INFERIDO] tipo | `app/models.py:1469` |
| `leida` / `Leida` | `[INFERIDO] Mapped[bool]` | False | `text('0')` |  | no declarado | `?` | [INFERIDO] leida | `app/models.py:1470` |
| `fecha_creacion` / `FechaCreacion` | `DateTime` | False | `text('SYSDATETIME()')` |  | no declarado | `?` | [INFERIDO] fecha creacion | `app/models.py:1471` |
| `fecha_lectura` / `FechaLectura` | `DateTime` | True | `no declarado` |  | no declarado | `?` | [INFERIDO] fecha lectura | `app/models.py:1474` |

## Relaciones y estados

```mermaid
erDiagram
    Rol {
        string Codigo PK
        string Nombre 
        string Activo 
        string FechaCreacion 
    }
    CargoFirma {
        string Rol PK
        string Cargo 
        string FirmantesEntra 
        string FechaModificacion 
        string ModificadoPor 
    }
    Rol ||--o{ CargoFirma : referencia
    ConfiguracionRevisionPaso {
        string ConfiguracionRevisionPasoId PK
        string Tipo 
        string Orden 
        string Rol 
        string Dias 
        string ModificadoPorId 
        string FechaModificacion 
    }
    Rol ||--o{ ConfiguracionRevisionPaso : referencia
    Usuario ||--o{ ConfiguracionRevisionPaso : referencia
    ConfiguracionFirmaPaso {
        string ConfiguracionFirmaPasoId PK
        string Tipo 
        string Orden 
        string Rol 
        string ModificadoPorId 
        string FechaModificacion 
    }
    Usuario ||--o{ ConfiguracionFirmaPaso : referencia
    TipoDocumento {
        string Codigo PK
        string Nombre 
        string AplicaA 
        string PermiteTdrFirmado 
        string Orden 
        string Activo 
        string FechaCreacion 
    }
    Usuario {
        string UsuarioId PK
        string EntraObjectId 
        string Correo 
        string NombreCompleto 
        string Activo 
        string FechaCreacion 
        string FechaModificacion 
        string VersionFila 
    }
    UsuarioRol {
        string UsuarioRolId PK
        string UsuarioId 
        string Rol 
        string FechaAsignacion 
    }
    Usuario ||--o{ UsuarioRol : referencia
    Rol ||--o{ UsuarioRol : referencia
    Expediente {
        string ExpedienteId PK
        string CodigoExpediente 
        string CompaniaSocio 
        string DatosTecnicosJson 
        string CopiaSsoma 
        string RequisicionNumero 
        string Estado 
        string AnalistaResponsableId 
    }
    Usuario ||--o{ Expediente : referencia
    Usuario ||--o{ Expediente : referencia
    Usuario ||--o{ Expediente : referencia
    HistorialEstado {
        string HistorialEstadoId PK
        string ExpedienteId 
        string EstadoAnterior 
        string EstadoNuevo 
        string Comentario 
        string UsuarioId 
        string FechaCambio 
    }
    Expediente ||--o{ HistorialEstado : referencia
    Usuario ||--o{ HistorialEstado : referencia
    Documento {
        string DocumentoId PK
        string ExpedienteId 
        string ProveedorId 
        string TipoDocumento 
        string NombreArchivo 
        string UrlArchivo 
        string SharePointItemId 
        string HashSHA256 
    }
    Expediente ||--o{ Documento : referencia
    Proveedor ||--o{ Documento : referencia
    TipoDocumento ||--o{ Documento : referencia
    Usuario ||--o{ Documento : referencia
    Auditoria {
        string AuditoriaId PK
        string UsuarioId 
        string UsuarioCorreo 
        string ExpedienteId 
        string Evento 
        string Entidad 
        string EntidadId 
        string Detalle 
    }
    Usuario ||--o{ Auditoria : referencia
    Expediente ||--o{ Auditoria : referencia
    TdrDatosVersion {
        string TdrDatosVersionId PK
        string TdrFirmadoId 
        string Edicion 
        string Version 
        string DatosJson 
        string CambiosJson 
        string UsuarioId 
        string Fecha 
    }
    TdrFirmado ||--o{ TdrDatosVersion : referencia
    Usuario ||--o{ TdrDatosVersion : referencia
    TdrRevisionPaso {
        string TdrRevisionPasoId PK
        string TdrFirmadoId 
        string Version 
        string RutaVersion 
        string Orden 
        string Rol 
        string Dias 
        string Inicio 
    }
    TdrFirmado ||--o{ TdrRevisionPaso : referencia
    Rol ||--o{ TdrRevisionPaso : referencia
    Usuario ||--o{ TdrRevisionPaso : referencia
    TdrAviso {
        string TdrAvisoId PK
        string Clave 
        string TdrFirmadoId 
        string Destinatarios 
        string Asunto 
        string Cuerpo 
        string Estado 
        string Intentos 
    }
    TdrFirmado ||--o{ TdrAviso : referencia
    Proveedor {
        string ProveedorId PK
        string RazonSocial 
        string NumeroDocumento 
        string TipoDocumento 
        string Correo 
        string Telefono 
        string Activo 
        string FechaCreacion 
    }
    ParticipanteExpediente {
        string ParticipanteExpedienteId PK
        string ExpedienteId 
        string ProveedorId 
        string Estado 
        string RegistradoPorId 
        string FechaRegistro 
        string MontoCotizado 
        string MonedaCotizacion 
    }
    Expediente ||--o{ ParticipanteExpediente : referencia
    Proveedor ||--o{ ParticipanteExpediente : referencia
    Usuario ||--o{ ParticipanteExpediente : referencia
    CriterioEvaluacion {
        string CriterioEvaluacionId PK
        string ExpedienteId 
        string ParticipanteExpedienteId 
        string AuditoriaOrigenId 
        string Requisito 
        string Resultado 
        string JustificacionIA 
        string Fuente 
    }
    Expediente ||--o{ CriterioEvaluacion : referencia
    ParticipanteExpediente ||--o{ CriterioEvaluacion : referencia
    Auditoria ||--o{ CriterioEvaluacion : referencia
    Usuario ||--o{ CriterioEvaluacion : referencia
    Subsanacion {
        string SubsanacionId PK
        string CriterioEvaluacionId 
        string DocumentoObservadoId 
        string Observacion 
        string FechaSolicitud 
        string PlazoSubsanacion 
        string DocumentoSubsanadoId 
        string ResultadoRevision 
    }
    CriterioEvaluacion ||--o{ Subsanacion : referencia
    Documento ||--o{ Subsanacion : referencia
    Documento ||--o{ Subsanacion : referencia
    Usuario ||--o{ Subsanacion : referencia
    Usuario ||--o{ Subsanacion : referencia
    RevisionAprobador {
        string RevisionAprobadorId PK
        string ExpedienteId 
        string Decision 
        string Etapa 
        string Nivel 
        string Observaciones 
        string EstadoExpedienteAnterior 
        string AprobadorId 
    }
    Expediente ||--o{ RevisionAprobador : referencia
    Usuario ||--o{ RevisionAprobador : referencia
    SeleccionProveedor {
        string SeleccionProveedorId PK
        string ExpedienteId 
        string ParticipanteExpedienteId 
        string MontoSeleccionado 
        string Moneda 
        string FechaSeleccion 
        string AnalistaResponsableId 
        string AprobadorExpedienteId 
    }
    Expediente ||--o{ SeleccionProveedor : referencia
    ParticipanteExpediente ||--o{ SeleccionProveedor : referencia
    Usuario ||--o{ SeleccionProveedor : referencia
    Usuario ||--o{ SeleccionProveedor : referencia
    RevisionAprobador ||--o{ SeleccionProveedor : referencia
    OrdenExpediente {
        string OrdenExpedienteId PK
        string ExpedienteId 
        string ProveedorId 
        string TipoOrden 
        string NumeroOrden 
        string FechaEmision 
        string Monto 
        string Moneda 
    }
    Expediente ||--o{ OrdenExpediente : referencia
    Proveedor ||--o{ OrdenExpediente : referencia
    Usuario ||--o{ OrdenExpediente : referencia
    FirmaOrden {
        string FirmaOrdenId PK
        string OrdenExpedienteId 
        string FichaPresupuestalId 
        string TdrFirmadoId 
        string Paso 
        string Rol 
        string Estado 
        string UsuarioId 
    }
    OrdenExpediente ||--o{ FirmaOrden : referencia
    FichaPresupuestal ||--o{ FirmaOrden : referencia
    TdrFirmado ||--o{ FirmaOrden : referencia
    Usuario ||--o{ FirmaOrden : referencia
    Documento ||--o{ FirmaOrden : referencia
    Usuario ||--o{ FirmaOrden : referencia
    SelloFirma {
        string UsuarioId PK
        string ImagenRuta 
        string Nombre 
        string Cargo 
        string FechaModificacion 
    }
    Usuario ||--o{ SelloFirma : referencia
    FichaPresupuestal {
        string FichaPresupuestalId PK
        string ExpedienteId 
        string Fecha 
        string PlazoDias 
        string Monto 
        string Moneda 
        string Observaciones 
        string CalendarioJson 
    }
    Expediente ||--o{ FichaPresupuestal : referencia
    Documento ||--o{ FichaPresupuestal : referencia
    Usuario ||--o{ FichaPresupuestal : referencia
    Usuario ||--o{ FichaPresupuestal : referencia
    SugerenciaSeace {
        string SugerenciaSeaceId PK
        string ExpedienteId 
        string Estado 
        string Terminos 
        string ResultadoJson 
        string Mensaje 
        string FechaInicio 
        string FechaFin 
    }
    Expediente ||--o{ SugerenciaSeace : referencia
    TdrFirmado {
        string TdrFirmadoId PK
        string CorreccionDeTdrId 
        string Codigo 
        string TipoDocumento 
        string ClaveCreacion 
        string DatosJson 
        string Edicion 
        string Denominacion 
    }
    TipoDocumento ||--o{ TdrFirmado : referencia
    Usuario ||--o{ TdrFirmado : referencia
    Usuario ||--o{ TdrFirmado : referencia
    Usuario ||--o{ TdrFirmado : referencia
    Usuario ||--o{ TdrFirmado : referencia
    Usuario ||--o{ TdrFirmado : referencia
    Expediente ||--o{ TdrFirmado : referencia
    TdrFirmadoRevision {
        string TdrFirmadoRevisionId PK
        string TdrFirmadoId 
        string Version 
        string Accion 
        string Comentario 
        string NombreArchivo 
        string UrlArchivo 
        string HashSHA256 
    }
    TdrFirmado ||--o{ TdrFirmadoRevision : referencia
    Usuario ||--o{ TdrFirmadoRevision : referencia
    AprobadorFlujo {
        string AprobadorFlujoId PK
        string Flujo 
        string Orden 
        string UsuarioId 
        string CreadoPorId 
        string FechaCreacion 
    }
    Usuario ||--o{ AprobadorFlujo : referencia
    Usuario ||--o{ AprobadorFlujo : referencia
    ConfiguracionAprobacionPaso {
        string ConfiguracionAprobacionPasoId PK
        string Orden 
        string Rol 
        string ModificadoPorId 
        string FechaModificacion 
    }
    Rol ||--o{ ConfiguracionAprobacionPaso : referencia
    Usuario ||--o{ ConfiguracionAprobacionPaso : referencia
    CuadroNecesidades {
        string CuadroNecesidadesId PK
        string Periodo 
        string Entidad 
        string NombreArchivo 
        string UrlArchivo 
        string HashSHA256 
        string CantidadItems 
        string MontoTotal 
    }
    Usuario ||--o{ CuadroNecesidades : referencia
    CuadroNecesidadesItem {
        string CuadroNecesidadesItemId PK
        string CuadroNecesidadesId 
        string NumeroOrden 
        string CodigoFF 
        string FuenteFinanciamiento 
        string CodigoProyecto 
        string Proyecto 
        string CodigoCentroGestor 
    }
    CuadroNecesidades ||--o{ CuadroNecesidadesItem : referencia
    Notificacion {
        string NotificacionId PK
        string UsuarioId 
        string Titulo 
        string Mensaje 
        string Url 
        string Tipo 
        string Leida 
        string FechaCreacion 
    }
    Usuario ||--o{ Notificacion : referencia
```

**[NO DETERMINADO]** El diagrama representa solo FK del ORM y limita columnas mostradas para legibilidad; SQL de migración puede crear índices adicionales. Los estados se catalogan con sus transiciones en la sección 11. No se consultó ninguna base real (`app/models.py:1-16`, `app/migraciones.py:85`).

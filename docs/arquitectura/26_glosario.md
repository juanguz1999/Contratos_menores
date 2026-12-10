# 26. Glosario

| Término | Significado en el proyecto | Evidencia |
|---|---|---|
| AMSAC | Activos Mineros S.A.C., entidad usuaria del sistema. | `app/main.py:1-9` |
| CMN | Cuadro de necesidades; módulo y modelos propios. | `app/models.py:1374-1455`, `app/routes/cmn.py:1` |
| TDR | Términos de referencia; documento técnico para servicios. | `app/models.py:1189-1305`, `app/routes/tdr_firmado.py:1` |
| EETT | Especificaciones técnicas; documento técnico para bienes. | `app/services/plantillas_tecnicas.py:1`, `app/models.py:95-117` |
| SPRING | ERP de origen para requerimientos, órdenes y datos presupuestales. | `app/main.py:4-9`, `app/integrations/erp.py:366-676` |
| SAFNET | Base/sistema auxiliar consultado mediante conexión separada. | `app/config.py:131-136`, `app/integrations/erp.py:175-195` |
| Entra ID | Identidad corporativa Microsoft para el login y roles de aplicación. | `app/routes/auth.py:150-197`, `app/permissions.py:12-14` |
| Graph | API Microsoft para correo, directorio y perfil. | `app/integrations/graph_mail.py:183`, `app/integrations/graph_directory.py:87-135` |
| Firma Perú | Servicio/flujo de firma y validación de PDF. | `app/integrations/firmaperu_web.py:160`, `app/routes/firma_orden.py:416` |
| SEACE | Sistema de consultas de proveedores/contrataciones usado para sugerencias. | `app/services/sugerencias_seace.py:1`, `app/main.py:196-204` |
| OECE | Fuente externa de información de proveedores. | `app/integrations/oece.py:63`, `app/config.py:191-192` |
| RUC | Identificador tributario consultado al proveedor. | `app/integrations/json_pe.py:8`, `app/models.py:619-671` |
| UIT | Unidad Impositiva Tributaria usada en parámetros de cálculo. | `app/config.py:71`, `app/models.py:214-344` |
| Postor | Participante invitado que entra por enlace y código para cotizar. | `app/routes/portal.py:285-398`, `app/models.py:672-757` |
| Expediente | Trámite principal que enlaza requerimiento, selección, ficha y orden. | `app/models.py:214-344`, `app/routes/web.py:1` |
| Ficha presupuestal | Documento de autorización/confirmación del presupuesto. | `app/models.py:1115-1162`, `app/routes/presupuesto.py:1` |
| PCM | Modalidad de Firma Perú mencionada en el flujo de firma. | `app/routes/firma_orden.py:1` |
| PWA | Aplicación web progresiva con service worker. | `app/main.py:250-255`, `app/static/service-worker.js:1` |

**[NO DETERMINADO]** Algunas abreviaturas de tablas ERP y documentos heredados carecen de definición formal en comentarios; aquí se explica solo lo respaldado por código y nombres de módulo (`app/integrations/erp.py:1`).

# Proveedores propuestos

La fuente operativa es `cm.TdrPropuestaProveedores` y su detalle
`cm.TdrProveedorPropuesto`. Cada guardado crea una propuesta por TDR,
versión y edición; no modifica las propuestas anteriores. El detalle conserva
nombre, documento, contacto y sustento tal como fueron propuestos.

`ProveedorId` vincula cada detalle al directorio `cm.Proveedor`. La identidad
es única por número de documento. Proponer un proveedor ya registrado no
actualiza sus datos del directorio; los proveedores nuevos se distinguen con
`OrigenRegistro = PROPUESTO`. Esto no crea participaciones, invitaciones ni
adjudicaciones en un expediente.

El servicio `app.services.proveedores_propuestos` valida y coordina el
guardado. El repositorio concentra las consultas y bloquea la búsqueda de
identidad durante la transacción para evitar altas concurrentes duplicadas.
El guardado comparte la transacción y el control de edición del TDR.
La ruta mantiene sus verificaciones de autor, etapa y anexos firmados.

También se registra el modo `adjuntar` o `ninguno`, sin detalles estructurados,
para impedir que reaparezca una lista sustituida. Un PDF adjunto conserva
únicamente su archivo: no se infiere ni extrae automáticamente su contenido.

La migración `2026-12-29_proveedores_propuestos.sql` importa el JSON actual
y las versiones históricas, vincula las identidades existentes y puede
repetirse sin duplicar propuestas. No cambia los JSON, archivos ni hashes de
los documentos firmados. Las identidades históricas inválidas se conservan
en el detalle sin crear un proveedor en el directorio; requieren saneamiento
expreso antes de reutilizarse.

Los JSON se conservan como copias documentales y para compatibilidad con las
plantillas institucionales. La consulta de propuestas y su presentación en el
expediente usan las tablas, sin recuperar listas antiguas desde JSON.

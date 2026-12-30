"""Catálogo explícito de todos los eventos que generan correo."""
from dataclasses import dataclass


@dataclass(frozen=True)
class TipoCorreo:
    codigo: str
    nombre: str
    grupo: str
    descripcion: str
    critico: bool = False


TIPOS = (
    TipoCorreo("expediente_asignado", "Expediente asignado", "Administración", "Aviso al analista designado."),
    TipoCorreo("expediente_retiro", "Asignación de expediente retirada", "Administración", "Aviso al analista que deja de ser responsable."),
    TipoCorreo("tdr_revision", "TDR/EETT pendiente de revisión", "TDR/EETT", "Aviso a la especialidad que debe revisar."),
    TipoCorreo("tdr_nueva_version", "Nueva versión de TDR/EETT", "TDR/EETT", "Aviso al recibir una versión corregida."),
    TipoCorreo("tdr_anexos_actualizados", "Anexos de TDR/EETT actualizados", "TDR/EETT", "Aviso para revisar anexos actualizados."),
    TipoCorreo("tdr_validado", "TDR/EETT validado", "TDR/EETT", "Resultado favorable de la revisión."),
    TipoCorreo("tdr_observado", "TDR/EETT observado", "TDR/EETT", "Observaciones que el elaborador debe corregir."),
    TipoCorreo("tdr_firma", "TDR/EETT pendiente de firma", "TDR/EETT", "Aviso al siguiente firmante de la ruta."),
    TipoCorreo("tdr_firmado", "TDR/EETT firmado y conforme", "TDR/EETT", "Aviso al completar las firmas."),
    TipoCorreo("tdr_ruta", "Ruta de revisión de TDR/EETT actualizada", "TDR/EETT", "Aviso al revisor por cambio de ruta."),
    TipoCorreo("tdr_documentos_pendientes", "Documentos opcionales por confirmar", "TDR/EETT", "Aviso al elaborador tras completar las firmas."),
    TipoCorreo("tdr_anexos_confirmados", "Documentos opcionales confirmados", "TDR/EETT", "Aviso al analista para vincular el requerimiento."),
    TipoCorreo("tdr_jefe", "Jefe firmante designado por Administración", "TDR/EETT", "Aviso al elaborador y al nuevo jefe."),
    TipoCorreo("expediente_aprobacion", "Expediente pendiente de aprobación", "Expedientes", "Aviso a los aprobadores del nivel actual."),
    TipoCorreo("expediente_aprobado", "Expediente aprobado", "Expedientes", "Aviso al analista al completar todos los niveles."),
    TipoCorreo("expediente_observado", "Expediente devuelto con observaciones", "Expedientes", "Motivo de devolución al analista."),
    TipoCorreo("expediente_rechazado", "Expediente rechazado", "Expedientes", "Motivo de rechazo y cierre."),
    TipoCorreo("cotizacion_invitacion", "Invitación a cotizar", "Cotizaciones y portal", "Invitación y enlace personal del proveedor."),
    TipoCorreo("cotizacion_plazo", "Plazo para cotizar actualizado", "Cotizaciones y portal", "Aviso a los proveedores sobre el plazo."),
    TipoCorreo("portal_codigo", "Código de acceso al portal", "Cotizaciones y portal", "Código temporal para acceder al portal o firmar la orden.", True),
    TipoCorreo("cotizacion_constancia", "Constancia de cotización recibida", "Cotizaciones y portal", "Confirmación enviada al proveedor."),
    TipoCorreo("cotizacion_recibida", "Nueva cotización recibida", "Cotizaciones y portal", "Aviso al analista de una cotización nueva."),
    TipoCorreo("cotizacion_actualizada", "Cotización actualizada", "Cotizaciones y portal", "Aviso al analista cuando cambia una cotización."),
    TipoCorreo("proveedor_no_seleccionado", "Proveedor no seleccionado", "Cotizaciones y portal", "Agradecimiento y cierre de la participación."),
    TipoCorreo("ficha_revision", "Ficha presupuestal por revisar", "Presupuesto", "Aviso al revisor presupuestal."),
    TipoCorreo("ficha_conforme", "Ficha conforme y lista para firmar", "Presupuesto", "Aviso al analista tras la conformidad."),
    TipoCorreo("ficha_aprobada", "Ficha presupuestal aprobada", "Presupuesto", "Resultado favorable de Presupuesto."),
    TipoCorreo("ficha_observada", "Ficha presupuestal observada", "Presupuesto", "Motivo de observación de la ficha."),
    TipoCorreo("ficha_firma", "Ficha presupuestal pendiente de firma", "Presupuesto", "Aviso al siguiente firmante de la ficha."),
    TipoCorreo("ficha_completa", "Ficha lista para registrar la orden", "Presupuesto", "Aviso al completar las firmas de la ficha."),
    TipoCorreo("orden_seleccionado", "Proveedor seleccionado", "Órdenes", "Aviso de selección al proveedor."),
    TipoCorreo("orden_proveedor", "Orden para firma del proveedor", "Órdenes", "Envío o reenvío del acceso a la orden y su plazo."),
    TipoCorreo("orden_devuelta", "Orden firmada devuelta", "Órdenes", "Aviso al analista cuando el proveedor devuelve la orden firmada."),
    TipoCorreo("orden_emitida", "Orden emitida para el área usuaria", "Órdenes", "Aviso al área sobre la orden registrada."),
    TipoCorreo("orden_firma", "Orden pendiente de firma interna", "Órdenes", "Aviso al siguiente firmante interno."),
    TipoCorreo("orden_firmada", "Orden con todas sus firmas internas", "Órdenes", "Aviso al analista para notificar al proveedor."),
    TipoCorreo("orden_ssoma", "Copia de orden de servicio a SSOMA", "Órdenes", "Aviso solicitado por SSOMA al enviar la orden."),
    TipoCorreo("resumen_semanal", "Resumen semanal de alertas", "Alertas", "Resumen de vencimientos y procesos detenidos."),
    TipoCorreo("otros", "Otros avisos y mensajes heredados", "Compatibilidad", "Cobertura para mensajes sin identificador; no sustituye a los tipos conocidos."),
)
POR_CODIGO = {tipo.codigo: tipo for tipo in TIPOS}


def obtener(codigo: str) -> TipoCorreo:
    if codigo not in POR_CODIGO:
        raise ValueError("El tipo de correo no existe en el catálogo.")
    return POR_CODIGO[codigo]


def evento_tdr(evento: str) -> str:
    exactos = {"observado": "tdr_observado", "firma": "tdr_firma",
        "anexos-confirmados": "tdr_anexos_confirmados", "documentos-opcionales-pendientes": "tdr_documentos_pendientes"}
    if evento in exactos:
        return exactos[evento]
    for prefijo, codigo in (("revision-", "tdr_revision"), ("ruta-", "tdr_ruta"), ("jefe-admin-", "tdr_jefe")):
        if evento.startswith(prefijo):
            return codigo
    return "otros"


@dataclass(frozen=True)
class ConfiguracionTipoCorreo:
    codigo: str
    habilitado: bool = True
    html: str = ""
    asunto: str = "__ASUNTO__"
    version: int = 0
    disponible: bool = True


def desde_clave(clave: str) -> str:
    return "orden_ssoma" if clave.startswith("ssoma:os:") else evento_tdr(clave.split(":", 4)[-1])

"""Aplica el dise?o institucional vigente tambi?n a los mensajes heredados."""
from dataclasses import replace

from app.domain.contenido_correo import ContenidoPreparado, preparar as preparar_contenido
from app.domain.plantilla_correo import ConfiguracionCorreo
from app.domain.tipos_correo import ConfiguracionTipoCorreo
from app.services.configuracion_correos import actualizar_diseno_institucional


def preparar(asunto: str, cuerpo: str, general: ConfiguracionCorreo,
             evento: ConfiguracionTipoCorreo) -> ContenidoPreparado:
    politica = replace(general, html=actualizar_diseno_institucional(general.html))
    evento_vigente = replace(evento, html=actualizar_diseno_institucional(evento.html) if evento.html else "")
    return preparar_contenido(asunto, cuerpo, politica, evento_vigente)

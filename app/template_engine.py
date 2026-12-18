"""Adaptador de presentación para la API explícita de Starlette 1.x.

Centraliza la compatibilidad de las rutas existentes (nombre, contexto).
Las rutas nuevas pueden usar directamente request=, name= y context=.
"""
from starlette.templating import Jinja2Templates as StarletteTemplates


class Jinja2Templates(StarletteTemplates):
    def TemplateResponse(self, *args, **kwargs):
        if args and isinstance(args[0], str):
            nombre = args[0]
            contexto = args[1] if len(args) > 1 else kwargs.pop("context", {})
            return super().TemplateResponse(contexto["request"], nombre, contexto,
                                            *args[2:], **kwargs)
        return super().TemplateResponse(*args, **kwargs)

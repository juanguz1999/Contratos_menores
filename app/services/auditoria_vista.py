"""
Auditoría tal como se muestra (ruta /auditoria): el registro guarda textos
pensados para el programador (códigos de estado, fuentes de validación,
listas de roles, JSON de la evaluación con IA). Aquí se preparan para el
usuario sin tocar lo guardado:

  * `detalle_para_usuario` separa cada detalle en una frase en lenguaje de
    usuario y, cuando el texto original trae códigos o datos internos, un
    "Detalle técnico" con el texto completo (la pantalla lo pliega).
  * `agrupar_consecutivos` junta en una fila los eventos idénticos y
    consecutivos (mismo evento, usuario, entidad, resultado y detalle, por
    ejemplo una corrección masiva de estado en 10 expedientes) para que una
    página no se llene de filas repetidas.

Solo para mostrar: la exportación a Excel sigue llevando el detalle tal
cual está guardado.
"""

from __future__ import annotations

import json
import re
from typing import Any, Iterable, Optional

from app.template_filters import ESTADO_LABELS, estado_label, estados_legibles, sin_rutas

# Palabras en mayúsculas que son códigos de estado sin "_" (estados_legibles
# solo traduce los compuestos). Si van tras un verbo en minúsculas ("marcado
# CONFORME", "verificado CONFORME") la etiqueta también va en minúsculas.
_ESTADO_SIMPLE = re.compile(r"(?<![A-Za-z0-9_])(APROBADO|RECHAZADO|CONFORME|OBSERVADO)(?![A-Za-z0-9_])")

# Lo que delata un texto interno aunque ya se hayan traducido los estados:
# códigos con guion bajo, JSON, listas de Python o fuentes de validación.
_RASTRO_TECNICO = re.compile(
    r"[A-Z0-9]{2,}_[A-Z0-9_]+|[{\[]|\bhard\b|\(LOCAL\)|\(FIRMA_PERU_WEB\)|->"
)
_CODIGO_SUELTO = re.compile(r"(?<![A-Za-z0-9_])([A-Z0-9]{2,}_[A-Z0-9_]+)(?![A-Za-z0-9_])")
_LISTA_PY = re.compile(r"\[([^\]]*)\]")
_FUENTE_FIRMA = re.compile(r"\s*\((LOCAL|FIRMA_PERU_WEB|[A-Z_]{3,})\):")
_FIRMANTES = re.compile(r"\s*\((?:[^()]*\b(?:DNI|RUC|FAU|hard|sin firmante)\b[^()]*)\)")
_DOCS_REMOVIDOS = re.compile(r"(\d+) documento\(s\) removido\(s\)")
_NIVELES = re.compile(r"(\d+) nivel\(es\)")


def _estado_simple(m: re.Match) -> str:
    etiqueta = ESTADO_LABELS.get(m.group(1), m.group(1).capitalize())
    inicio = m.start()
    previo = m.string[:inicio].rstrip()
    if previo and previo[-1].islower():
        return etiqueta[:1].lower() + etiqueta[1:]
    return etiqueta


def _roles_legibles(m: re.Match) -> str:
    from app.permissions import role_label

    codigos = [c.strip(" '\"") for c in m.group(1).split(",") if c.strip(" '\"")]
    return ", ".join(role_label(c) for c in codigos) if codigos else "ninguno"


def _humanizar_codigos(texto: str) -> str:
    """Códigos que quedaron sin traducir ("FIRMA_PERU_WEB") en palabras."""
    return _CODIGO_SUELTO.sub(lambda m: estado_label(m.group(1)), texto)


def _texto_usuario(evento: str, texto: str) -> str:
    """Frase en lenguaje de usuario para cada tipo de evento."""
    evento = (evento or "").upper()
    texto = texto.strip()

    if evento == "ESTADO_CORREGIDO":
        # "A -> B. Corrección de datos: nota para el programador."
        cambio, _, _nota = texto.partition(".")
        cambio = " a ".join(p.strip() for p in cambio.split("->"))
        return f"Estado ajustado al flujo de aprobación actual: de {cambio}." if cambio else "Estado ajustado al flujo de aprobación actual."

    if evento == "TDR_FIRMADO_FIRMA_REVALIDADA":
        # "TDR-… v1: firma digital revalidada (FUENTE): Resultado (firmantes…)."
        texto = _FUENTE_FIRMA.sub(":", texto)
        texto = _FIRMANTES.sub("", texto)
        return texto

    if evento == "TDR_FIRMADO_ANEXOS":
        # Los registros antiguos usaban una flecha.
        return texto.replace(" → ", " reemplazado por ")

    if evento == "TDR_FIRMADO_CARGADO":
        # El resultado de la firma al cargar es dato técnico: se deja en el detalle.
        principal, _, _firma = texto.partition(" Firma digital:")
        return principal.strip()

    if evento == "ROL_USUARIO_MODIFICADO":
        # "Roles de x: ['USUARIO'] a ['GERENTE_GENERAL', 'USUARIO']."
        texto = texto.replace(": [", ": antes [", 1).replace("] a [", "]; ahora [")
        return _LISTA_PY.sub(_roles_legibles, texto)

    if evento == "EVALUACION_IA_EJECUTADA":
        # "Comparación … (modelo x): {json}"
        cabecera, sep, cuerpo = texto.partition(": {")
        if sep:
            cabecera = re.sub(r"\s*\(modelo [^)]*\)", "", cabecera)
            resultado = ""
            try:
                datos = json.loads("{" + cuerpo)
                general = datos.get("resultado_general") or (datos.get("resultado") or {}).get("resumen")
                if general:
                    resultado = f" Resultado general: {estado_label(general) if '_' in str(general) or str(general).isupper() else general}."
            except (ValueError, AttributeError):
                pass
            return f"{cabecera.strip()}.{resultado}"
        return texto

    if evento == "EXPEDIENTE_CREADO":
        texto = texto.replace("Creado desde la requisición ERP", "Generado desde el requerimiento N.°")
        texto = texto.replace("de la compañía 00000000, ", "")
        return texto

    texto = _DOCS_REMOVIDOS.sub(lambda m: f"{m.group(1)} documento quitado" if m.group(1) == "1" else f"{m.group(1)} documentos quitados", texto)
    texto = _NIVELES.sub(lambda m: f"{m.group(1)} nivel" if m.group(1) == "1" else f"{m.group(1)} niveles", texto)
    return texto


def detalle_para_usuario(evento: Optional[str], detalle: Optional[str]) -> dict[str, Any]:
    """{"texto": frase para el usuario, "tecnico": texto completo o None}.

    `tecnico` solo viene cuando el detalle guardado trae algo que la frase
    no muestra (códigos, JSON, firmantes, notas internas): la pantalla lo
    ofrece plegado como "Detalle técnico"."""
    original = (detalle or "").strip()
    if not original:
        return {"texto": "", "tecnico": None}
    base = estados_legibles(sin_rutas(original))
    base = _ESTADO_SIMPLE.sub(_estado_simple, base)
    texto = _texto_usuario(evento or "", base)
    texto = _humanizar_codigos(_ESTADO_SIMPLE.sub(_estado_simple, texto)).strip()
    tecnico = original if (texto != original and (texto != base or _RASTRO_TECNICO.search(original))) else None
    if tecnico is not None and tecnico.strip() == texto.strip():
        tecnico = None
    return {"texto": texto or original, "tecnico": tecnico}


def _clave(x: Any) -> tuple:
    return (
        (x.evento or ""),
        (x.usuario_correo or ""),
        (x.entidad or ""),
        (x.resultado or ""),
    )


# Dos eventos consecutivos del mismo tipo, usuario, entidad y resultado se
# consideran la misma operación (p. ej. una corrección masiva) si tienen el
# mismo detalle o si ocurrieron con esta separación como máximo.
SEGUNDOS_MISMA_OPERACION = 2


def _misma_operacion(a: Any, b: Any) -> bool:
    if _clave(a) != _clave(b):
        return False
    if (a.detalle or "").strip() == (b.detalle or "").strip():
        return True
    fa, fb = a.fecha_evento, b.fecha_evento
    if fa is None or fb is None:
        return False
    return abs((fa - fb).total_seconds()) <= SEGUNDOS_MISMA_OPERACION


def agrupar_consecutivos(items: Iterable[Any], codigos: Optional[dict[int, str]] = None) -> list[dict[str, Any]]:
    """Filas de la pantalla: cada una con `filas` (los eventos originales,
    del más reciente al más antiguo), `n`, `expediente_ids` y los campos
    comunes. Un evento que no se repite forma un grupo de 1.

    Si los eventos agrupados no dicen exactamente lo mismo (p. ej. cada
    expediente corregido venía de un estado distinto), la fila muestra la
    parte común y el "Detalle técnico" lista el texto de cada uno, con el
    código del expediente (`codigos`: {id: código})."""
    codigos = codigos or {}
    grupos: list[dict[str, Any]] = []
    for x in items:
        if grupos and _misma_operacion(grupos[-1]["primero"], x) and _misma_operacion(grupos[-1]["filas"][-1], x):
            g = grupos[-1]
            g["filas"].append(x)
            g["n"] += 1
            g["fecha_hasta"] = x.fecha_evento
            if x.expediente_id and x.expediente_id not in g["expediente_ids"]:
                g["expediente_ids"].append(x.expediente_id)
            continue
        grupos.append({
            "primero": x,
            "filas": [x],
            "n": 1,
            "evento": x.evento,
            "usuario_correo": x.usuario_correo,
            "entidad": x.entidad,
            "resultado": x.resultado,
            "fecha_evento": x.fecha_evento,
            "fecha_hasta": x.fecha_evento,
            "expediente_ids": [x.expediente_id] if x.expediente_id else [],
        })

    def _nombre(x: Any) -> str:
        if x.expediente_id:
            return codigos.get(x.expediente_id) or f"#{x.expediente_id}"
        return f"{estado_label(x.entidad)} {x.entidad_id}" if x.entidad_id else "—"

    for g in grupos:
        vistas = [detalle_para_usuario(x.evento, x.detalle) for x in g["filas"]]
        textos = {v["texto"] for v in vistas}
        if len(textos) == 1:
            g["detalle"] = vistas[0]["texto"]
            tecnicos = [v["tecnico"] for v in vistas if v["tecnico"]]
            g["detalle_tecnico"] = tecnicos[0] if tecnicos else None
        else:
            # Parte común antes de ":" (p. ej. "Estado ajustado al flujo de
            # aprobación actual"); si no la hay, el primero y cuántos más.
            comun = vistas[0]["texto"].split(":", 1)[0].strip()
            if comun and all(v["texto"].startswith(comun) for v in vistas):
                g["detalle"] = comun + ". El detalle de cada uno está en «Detalle técnico»."
            else:
                g["detalle"] = f"{vistas[0]['texto']} (y {g['n'] - 1} más; ver «Detalle técnico»)."
            g["detalle_tecnico"] = "\n".join(
                f"{_nombre(x)}: {(x.detalle or '').strip()}" for x in g["filas"]
            )
    return grupos

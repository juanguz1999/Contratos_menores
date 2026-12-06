"""Emparejamiento entre requerimientos del ERP Spring y TDR/EETT conformes.

Da un puntaje (0-100) de qué tan probable es que un TDR/EETT verificado
CONFORME respalde un requerimiento aprobado, para:

- preseleccionar el documento "Sugerido" en la bandeja de Requerimientos, y
- listar, en el detalle del TDR/EETT, los requerimientos que podrían
  corresponderle (el camino inverso).

Solo sugiere: la decisión final sigue siendo del analista al pulsar Generar.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Iterable, Optional

from app import areas

# Puntaje mínimo para preseleccionar un TDR en un requerimiento, y ventaja
# mínima sobre el segundo mejor: si dos documentos se parecen casi igual, no
# se preselecciona ninguno (no sería una coincidencia "clara").
UMBRAL_SUGERIDO = 50
MARGEN_SUGERIDO = 12
# En el detalle solo se muestra una coincidencia exacta del nombre.
UMBRAL_CANDIDATO = 100
MAX_CANDIDATOS = 5

# Palabras que no distinguen una contratación de otra.
_VACIAS = {
    "a", "al", "con", "de", "del", "el", "en", "es", "la", "las", "lo", "los",
    "o", "para", "por", "que", "se", "su", "sus", "un", "una", "y",
    "servicio", "servicios", "adquisicion", "contratacion", "compra",
    "suministro", "bienes", "bien", "tdr", "eett", "terminos", "referencia",
    "especificaciones", "tecnicas", "amsac", "requerimiento",
}


def _palabras(texto: Optional[str]) -> set[str]:
    base = areas.normalizar(texto)
    return {
        p for p in re.findall(r"[a-z0-9]+", base)
        if len(p) > 2 and p not in _VACIAS
    }


def _fecha(valor: Any) -> Optional[date]:
    if valor is None:
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    try:
        return datetime.fromisoformat(str(valor)[:19]).date()
    except ValueError:
        return None


def area_req(req: dict[str, Any]) -> Optional[str]:
    return req.get("area") or req.get("departamento") or req.get("area_usuaria")


def objeto_req(req: dict[str, Any]) -> str:
    return req.get("observacion") or req.get("objeto") or ""


def similitud_nombre(tdr: Any, req: dict[str, Any]) -> float:
    """Proporción de términos relevantes compartidos por ambos objetos."""
    a, b = _palabras(tdr.denominacion), _palabras(objeto_req(req))
    return len(a & b) / len(a | b) if a and b else 0.0


def puntaje(tdr: Any, req: dict[str, Any]) -> int:
    """0-100: solo similitud del nombre u objeto de la contratación."""
    from app.services.documentos_tecnicos import cargar
    datos = cargar(getattr(tdr, "datos_json", None))
    if datos and req.get("tipo_documento_tecnico") in ("TDR", "EETT") and getattr(tdr, "tipo_documento", req["tipo_documento_tecnico"]) != req["tipo_documento_tecnico"]:
        return 0
    if datos.get("req_numero") and datos.get("req_compania"):
        numero = str(req.get("numero") or req.get("requisicion_numero") or "").strip()
        compania = str(req.get("compania") or req.get("compania_socio") or "").strip()
        return 100 if datos["req_numero"].strip() == numero and datos["req_compania"].strip() == compania else 0
    if areas.normalizar(tdr.denominacion) == areas.normalizar(objeto_req(req)):
        return 100
    return min(99, round(100 * similitud_nombre(tdr, req)))


def diferencias(tdr: Any, req: dict[str, Any]) -> list[str]:
    """Motivos visibles por los que una sugerencia no llega a 100/100."""
    motivos = []
    if areas.normalizar(tdr.denominacion) != areas.normalizar(objeto_req(req)):
        coincidencia = round(100 * similitud_nombre(tdr, req))
        motivos.append(f"Denominación diferente ({coincidencia}% de términos relevantes compartidos)")
    return motivos


def sugerido(req: dict[str, Any], tdrs: Iterable[Any]) -> Optional[Any]:
    """El TDR que encaja claramente con el requerimiento, o None."""
    puntuados = sorted(
        ((puntaje(t, req), t) for t in tdrs if similitud_nombre(t, req) >= 0.25 or puntaje(t, req) == 100),
        key=lambda par: par[0], reverse=True,
    )
    if not puntuados or puntuados[0][0] < UMBRAL_SUGERIDO:
        return None
    if len(puntuados) > 1 and puntuados[0][0] - puntuados[1][0] < MARGEN_SUGERIDO:
        return None
    return puntuados[0][1]


def candidatos(tdr: Any, reqs: Iterable[dict[str, Any]]) -> list[tuple[dict[str, Any], int]]:
    """Requerimientos con coincidencia de nombre 100/100."""
    puntuados = []
    for req in reqs:
        p = puntaje(tdr, req)
        if p == UMBRAL_CANDIDATO:
            puntuados.append((req, p))
    puntuados.sort(key=lambda par: par[1], reverse=True)
    return puntuados[:MAX_CANDIDATOS]

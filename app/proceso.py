"""Etapas del proceso de un expediente (definición ÚNICA).

Las 7 etapas que ve el usuario (barra de /expedientes y /mis-expedientes y
avance de la cabecera del detalle) salen de aquí. Cada estado real de
`Expediente.estado` pertenece a una sola etapa; los cancelados (incluidos
los rechazados por el aprobador, que quedan en CANCELADO) van aparte.

Si se agrega un estado nuevo al flujo, debe agregarse aquí
(tests/test_barra_proceso.py comprueba que ninguno quede sin etapa).
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping, Optional

# (número, clave para la URL ?etapa=, nombre, pestaña del detalle, estados)
_DEFINICION: tuple[tuple[int, str, str, str, tuple[str, ...]], ...] = (
    # Desde que se genera el expediente hasta que se envía a aprobación
    # (incluye los devueltos con observaciones, que vuelven a este estado).
    (1, "preparacion", "Preparación", "resumen", ("PENDIENTE_ENVIO_APROBACION",)),
    (2, "aprobacion", "Aprobación", "aprobacion", ("PENDIENTE_APROBACION",)),
    (3, "proveedores", "Proveedores y evaluación", "proveedores", (
        "PENDIENTE_REGISTRO_PROVEEDORES",
        "PENDIENTE_EVALUACION",
        "EN_EVALUACION",
        "PENDIENTE_VALIDACION_TECNICA",
        "PENDIENTE_DEBIDA_DILIGENCIA",
        "DEBIDA_DILIGENCIA_OBSERVADA",
        "DOCUMENTOS_INCOMPLETOS",
    )),
    (4, "seleccion", "Selección", "seleccion", ("PENDIENTE_CUADRO_COMPARATIVO",)),
    (5, "orden", "Ficha y orden", "orden", (
        "PROVEEDOR_SELECCIONADO",
        "PENDIENTE_FICHA_PRESUPUESTAL",
        "FICHA_PRESUPUESTAL_APROBADA",
        "PENDIENTE_ORDEN",
    )),
    (6, "notificacion", "Notificación y cierre", "orden", ("ORDEN_EMITIDA", "ORDEN_NOTIFICADA")),
    (7, "culminado", "Culminado", "orden", ("CULMINADO",)),
)

ETAPAS: tuple[dict[str, Any], ...] = tuple(
    {"n": n, "clave": clave, "nombre": nombre, "tab": tab, "estados": estados}
    for n, clave, nombre, tab, estados in _DEFINICION
)
TOTAL_ETAPAS = len(ETAPAS)

# Fuera del flujo: cancelados por el administrador o rechazados.
CANCELADOS: dict[str, Any] = {
    "n": None, "clave": "cancelados", "nombre": "Cancelados o rechazados",
    "tab": "aprobacion", "estados": ("CANCELADO",),
}

# Estados en los que el expediente está observado dentro de su etapa.
ESTADOS_OBSERVADOS = frozenset({"DOCUMENTOS_INCOMPLETOS", "DEBIDA_DILIGENCIA_OBSERVADA"})

_POR_CLAVE: dict[str, dict[str, Any]] = {e["clave"]: e for e in (*ETAPAS, CANCELADOS)}
ETAPA_POR_ESTADO: dict[str, dict[str, Any]] = {
    estado: etapa for etapa in (*ETAPAS, CANCELADOS) for estado in etapa["estados"]
}
# Todos los estados posibles de un expediente.
ESTADOS_EXPEDIENTE: frozenset[str] = frozenset(ETAPA_POR_ESTADO)


def etapa_de_estado(estado: Optional[str]) -> Optional[dict[str, Any]]:
    """Etapa (o el grupo de cancelados) de un estado; None si es desconocido."""
    return ETAPA_POR_ESTADO.get((estado or "").strip().upper())


def etapa_por_clave(clave: Optional[str]) -> Optional[dict[str, Any]]:
    """Etapa elegida en la URL (?etapa=aprobacion); None si no es válida."""
    return _POR_CLAVE.get((clave or "").strip().lower())


def barra(
    conteo_por_estado: Mapping[Optional[str], int],
    etapa_sel: Optional[str] = None,
) -> dict[str, Any]:
    """Datos de la barra de 7 pasos a partir de {estado: cantidad}.

    Devuelve {"etapas": [...7], "cancelados": {...}, "total", "etapa_sel"}.
    Cada etapa lleva su cantidad y si es la elegida."""
    sel = etapa_por_clave(etapa_sel)
    clave_sel = sel["clave"] if sel else ""

    def _contar(etapa: Mapping[str, Any]) -> int:
        return sum(int(conteo_por_estado.get(e, 0) or 0) for e in etapa["estados"])

    etapas = [
        {**etapa, "cantidad": _contar(etapa), "activa": etapa["clave"] == clave_sel}
        for etapa in ETAPAS
    ]
    cancelados = {**CANCELADOS, "cantidad": _contar(CANCELADOS), "activa": clave_sel == "cancelados"}
    return {
        "etapas": etapas,
        "cancelados": cancelados,
        "total": sum(e["cantidad"] for e in etapas) + cancelados["cantidad"],
        "etapa_sel": clave_sel,
        "etapa_sel_nombre": sel["nombre"] if sel else "",
    }


def contar_estados(estados: Iterable[Optional[str]]) -> dict[str, int]:
    """{estado: cantidad} de una lista de estados (para listas ya cargadas)."""
    conteo: dict[str, int] = {}
    for estado in estados:
        conteo[estado or ""] = conteo.get(estado or "", 0) + 1
    return conteo


def avance(estado: Optional[str], estado_antes_de_cancelar: Optional[str] = None) -> dict[str, Any]:
    """Avance de la cabecera del detalle con las mismas 7 etapas.

    Cada paso: situacion = "hecho" | "actual" | "pendiente" | "detenido".
    En un expediente cancelado, el paso en el que se detuvo (según el estado
    que tenía antes de cancelarse; si no se sabe, Aprobación) queda
    "detenido" y los anteriores, hechos. Un culminado tiene los 7 hechos."""
    codigo = (estado or "").strip().upper()
    etapa = etapa_de_estado(codigo)
    cancelado = etapa is CANCELADOS
    if cancelado:
        previa = etapa_de_estado(estado_antes_de_cancelar)
        actual = previa["n"] if previa and previa["n"] else 2
    elif etapa:
        actual = etapa["n"]
    else:
        actual = 1
    terminado = codigo in ETAPAS[-1]["estados"]
    alerta = "warn" if codigo in ESTADOS_OBSERVADOS else ""

    pasos = []
    for e in ETAPAS:
        if terminado or e["n"] < actual:
            situacion = "hecho"
        elif e["n"] == actual:
            situacion = "detenido" if cancelado else "actual"
        else:
            situacion = "pendiente"
        pasos.append({**e, "situacion": situacion})
    paso = ETAPAS[actual - 1]
    return {
        "pasos": pasos,
        "actual": actual,
        "nombre_actual": paso["nombre"],
        "total": TOTAL_ETAPAS,
        "cancelado": cancelado,
        "terminado": terminado,
        "alerta": alerta,
    }

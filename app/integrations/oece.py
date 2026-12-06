"""Integración con OECE para consultar el perfil de proveedor (RNP).

API pública del OSCE/OECE ("ficha-proveedor-cns") que, para un RUC, resume
en una sola consulta: datos de SUNAT, si está inscrito en el Registro
Nacional de Proveedores (RNP) y sus antecedentes (sanciones, medidas
cautelares, inhabilitaciones judiciales/administrativas y penalidades).
No requiere API key.
"""

from typing import Any

import httpx

from app.config import cfg


def _representante_principal(conformacion: dict[str, Any]) -> dict[str, str] | None:
    """Elige un representante solo si la ficha no deja una elección ambigua."""
    representantes = [
        item for item in (conformacion.get("representantes") or [])
        if isinstance(item, dict) and str(item.get("razonSocial") or "").strip().lower() not in {"", "null"}
    ]
    if len(representantes) == 1:
        elegido = representantes[0]
    else:
        legales = [item for item in representantes if "representante legal" in str(item.get("descCargo") or "").lower()]
        if len(legales) != 1:
            return None
        elegido = legales[0]
    return {
        "nombre": str(elegido["razonSocial"]).strip(),
        "documento": str(elegido.get("nroDocumento") or "").strip(),
    }


def _normalizar_antecedente(item: dict[str, Any], tipo_defecto: str) -> dict[str, Any]:
    """Normaliza un ítem de sanción/inhabilitación/penalidad del TCE."""
    return {
        "tipo": item.get("descripcion") or tipo_defecto,
        "resolucion": item.get("nroRes") or None,
        "periodo": item.get("periodo") or None,
        "fecha_inicio": item.get("fechaIni") or None,
        "fecha_fin": item.get("fechaFin") or None,
        "vigente": bool(item.get("vigente")),
        "motivos": [m for m in (item.get("motivos") or []) if m],
    }


def _normalizar_medida_cautelar(item: dict[str, Any]) -> dict[str, Any]:
    """Normaliza una medida cautelar (formato distinto: sin resolución/motivos)."""
    descripcion = item.get("descripcion") or ""
    return {
        "tipo": "MEDIDA CAUTELAR",
        "resolucion": None,
        "periodo": None,
        "fecha_inicio": item.get("fechaIni") or None,
        "fecha_fin": item.get("fechaFin") if item.get("fechaFin") not in (None, "null") else None,
        "vigente": bool(item.get("vigente")),
        "motivos": [descripcion] if descripcion else [],
    }


async def get_rnp_data(ruc: str) -> dict | None:
    """
    Consulta la ficha resumen de un RUC en el RNP (OECE).

    Devuelve None cuando el servicio está deshabilitado, SUNAT no tiene
    datos para el RUC consultado, o la consulta falla.
    """

    settings = cfg()

    if not settings.oece_enabled:
        return None

    url = f"{settings.oece_ficha_url.rstrip('/')}/{ruc}/resumen"

    async with httpx.AsyncClient(timeout=10) as client:
        try:
            response = await client.get(url)
        except httpx.HTTPError:
            return None

    if response.status_code != 200:
        return None

    try:
        payload = response.json()
    except ValueError:
        return None

    datos_sunat = payload.get("datosSunat") or {}
    # Cuando el RUC no existe, "datosSunat.ruc" viene vacío (a diferencia
    # de "conformacion.proveedor", que a veces devuelve un proveedor
    # cualquiera sin relación con el RUC consultado).
    if not datos_sunat.get("ruc") or datos_sunat.get("ruc") != ruc:
        return None

    conformacion = (payload.get("conformacion") or {}).get("proveedor") or {}
    antecedentes = payload.get("antecedentes") or {}

    sanciones = [
        _normalizar_antecedente(x, "SANCIÓN") for x in (antecedentes.get("sanciones") or [])
    ]
    medidas_cautelares = [
        _normalizar_medida_cautelar(x) for x in (antecedentes.get("medidasCautelares") or [])
    ]
    inhabilitaciones_judicial = [
        _normalizar_antecedente(x, "INHABILITACIÓN JUDICIAL")
        for x in (antecedentes.get("inhsJudicial") or [])
    ]
    inhabilitaciones_administrativa = [
        _normalizar_antecedente(x, "INHABILITACIÓN ADMINISTRATIVA")
        for x in (antecedentes.get("inhsAdministrativa") or [])
    ]
    penalidades = [
        _normalizar_antecedente(x, "PENALIDAD") for x in (antecedentes.get("penalidades") or [])
    ]

    # Una sanción/inhabilitación/penalidad vencida ("vigente": false) ya no
    # impide contratar; solo cuentan las vigentes. Las medidas cautelares no
    # se usan para decidir "apto_contratar" porque, en la práctica, suelen
    # SUSPENDER los efectos de una sanción a favor del proveedor (no son en
    # sí mismas una restricción) — se muestran solo como información.
    sanciones_vigentes = [s for s in sanciones if s["vigente"]]
    inhab_judicial_vigentes = [s for s in inhabilitaciones_judicial if s["vigente"]]
    inhab_admin_vigentes = [s for s in inhabilitaciones_administrativa if s["vigente"]]
    penalidades_vigentes = [s for s in penalidades if s["vigente"]]

    registrado_rnp = bool(conformacion.get("codigoRegistro"))
    apto_contratar = registrado_rnp and not (
        sanciones_vigentes or inhab_judicial_vigentes or inhab_admin_vigentes or penalidades_vigentes
    )

    return {
        "ruc": datos_sunat.get("ruc"),
        "razon_social": datos_sunat.get("razon"),
        "estado_sunat": datos_sunat.get("estado"),
        "condicion_sunat": datos_sunat.get("condicion"),
        "departamento": datos_sunat.get("departamento"),
        "provincia": datos_sunat.get("provincia"),
        "distrito": datos_sunat.get("distrito"),
        "representante_principal": (
            _representante_principal(payload.get("conformacion") or {})
            if str(conformacion.get("numeroRuc") or "") == ruc else None
        ),
        "registrado_rnp": registrado_rnp,
        "codigo_registro_rnp": conformacion.get("codigoRegistro"),
        "cantidad_sanciones": len(sanciones_vigentes),
        "cantidad_medidas_cautelares": len(medidas_cautelares),
        "cantidad_inhabilitaciones_judicial": len(inhab_judicial_vigentes),
        "cantidad_inhabilitaciones_administrativa": len(inhab_admin_vigentes),
        "cantidad_penalidades": len(penalidades_vigentes),
        "apto_contratar": apto_contratar,
        "antecedentes": {
            "sanciones": sanciones,
            "medidas_cautelares": medidas_cautelares,
            "inhabilitaciones_judicial": inhabilitaciones_judicial,
            "inhabilitaciones_administrativa": inhabilitaciones_administrativa,
            "penalidades": penalidades,
        },
    }

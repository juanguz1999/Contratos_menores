"""Integración con json.pe para consultar datos de RUC."""

import httpx

from app.config import cfg


async def get_ruc_data(ruc: str) -> dict | None:
    """
    Consulta la razón social y datos básicos de un RUC en json.pe.

    Devuelve None cuando el servicio está deshabilitado, el RUC no
    existe o la consulta falla.
    """

    settings = cfg()

    if not settings.json_pe_enabled or not settings.json_pe_api_key:
        return None

    headers = {"Authorization": f"Bearer {settings.json_pe_api_key}"}

    async with httpx.AsyncClient(timeout=10) as client:
        try:
            response = await client.post(
                settings.json_pe_ruc_url,
                json={"ruc": ruc},
                headers=headers,
            )
        except httpx.HTTPError:
            return None

    if response.status_code != 200:
        return None

    payload = response.json()
    if not payload.get("success"):
        return None

    data = payload.get("data") or {}
    if not data.get("nombre_o_razon_social"):
        return None

    return {
        "ruc": data.get("ruc"),
        "razon_social": data.get("nombre_o_razon_social"),
        "estado": data.get("estado"),
        "condicion": data.get("condicion"),
        "direccion": data.get("direccion_completa") or data.get("direccion"),
    }

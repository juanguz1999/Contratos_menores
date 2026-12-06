"""Clasificación del proveedor según la estructura del RUC peruano."""


def tipo_persona(documento: str | None) -> str:
    numero = (documento or "").strip()
    if len(numero) == 8 and numero.isdigit():
        return "Persona natural"
    if len(numero) != 11 or not numero.isdigit():
        return "Tipo no determinado"
    if numero.startswith(("10", "15", "17")):
        return "Persona natural"
    if numero.startswith("20"):
        return "Persona jurídica"
    return "Tipo no determinado"

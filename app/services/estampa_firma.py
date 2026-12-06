"""Imagen completa de la estampa visible que Firma Perú inserta en el PDF."""

from datetime import datetime
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def _fuente(tamano: int, negrita: bool = False):
    archivo = Path("C:/Windows/Fonts/segoeuib.ttf" if negrita else "C:/Windows/Fonts/segoeui.ttf")
    try:
        return ImageFont.truetype(str(archivo), tamano)
    except OSError:
        return ImageFont.load_default(size=tamano)


def _lineas(draw, texto: str, fuente, ancho: int) -> list[str]:
    resultado = []
    actual = ""
    for palabra in texto.split():
        siguiente = f"{actual} {palabra}".strip()
        if actual and draw.textlength(siguiente, font=fuente) > ancho:
            resultado.append(actual)
            actual = palabra
        else:
            actual = siguiente
    if actual:
        resultado.append(actual)
    return resultado


def generar_estampa(imagen: Path, nombre: str, cargo: str, motivo: str,
                    fecha: datetime | None = None) -> bytes:
    """Compone el mismo PNG que se presenta al usuario y recibe Firma Perú."""
    fecha = fecha or datetime.now()
    ancho = 640
    lienzo = Image.new("RGBA", (ancho, 800), "white")
    draw = ImageDraw.Draw(lienzo)
    x = 151
    tinta = "#111111"
    verde = "#007d70"
    nombre_fuente = _fuente(29)
    dato_fuente = _fuente(21)
    rotulo_fuente = _fuente(20, True)
    nombre_lineas = _lineas(draw, nombre.upper(), nombre_fuente, ancho - x - 18)
    datos = []
    for rotulo, valor in (
        ("Cargo", cargo or "No informado"),
        ("Motivo", motivo),
        ("Fecha", fecha.strftime("%d/%m/%Y %H:%M")),
    ):
        datos.append((rotulo, _lineas(draw, valor, dato_fuente, ancho - x - 92)))

    y_nombre = 54
    y_datos = y_nombre + len(nombre_lineas) * 34 + 15
    alto = max(190, y_datos + sum(max(27, len(lineas) * 26) for _, lineas in datos) + 15)
    draw.line((135, 15, 135, alto - 15), fill=verde, width=4)
    with Image.open(imagen) as sello:
        sello = sello.convert("RGBA")
        sello.thumbnail((100, 100), Image.Resampling.LANCZOS)
        lienzo.alpha_composite(sello, (24 + (100 - sello.width) // 2,
                                      max(18, (alto - sello.height) // 2)))

    draw.text((x, 15), "ACTIVOS MINEROS S.A.C.", fill=tinta, font=_fuente(17, True))
    draw.text((x, 36), "Firmado digitalmente por", fill=tinta, font=_fuente(16))
    y = y_nombre
    for linea in nombre_lineas:
        draw.text((x, y), linea, fill=tinta, font=nombre_fuente)
        y += 34
    y = y_datos
    for rotulo, lineas in datos:
        draw.text((x, y), rotulo, fill=tinta, font=rotulo_fuente)
        for numero, linea in enumerate(lineas):
            draw.text((x + 82, y + numero * 26), linea, fill=tinta, font=dato_fuente)
        y += max(27, len(lineas) * 26)
    salida = BytesIO()
    lienzo.crop((0, 0, ancho, alto)).convert("RGB").save(salida, "PNG", optimize=True)
    return salida.getvalue()

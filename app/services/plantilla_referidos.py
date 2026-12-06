"""Rellena el formato institucional de proveedores sin reconstruir su diseno."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from io import BytesIO
from pathlib import Path
from zoneinfo import ZoneInfo

from docx import Document
from docx.table import Table

PLANTILLA = Path(__file__).resolve().parents[1] / "assets/tdr_templates/FORMATO PROPUESTO O REFERIDO.docx"
_MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")


def _poner(parrafo, texto):
    # Conserva el estilo del parrafo y las propiedades del primer run de texto.
    runs = [run for run in parrafo.runs if run.text]
    if not runs:
        parrafo.add_run(str(texto or ""))
        return
    runs[0].text = str(texto or "")
    for run in runs[1:]:
        run.text = ""


def generar_docx(datos, *, fecha=None):
    if not PLANTILLA.is_file():
        raise ValueError("No se encuentra la plantilla institucional de proveedores propuestos o referidos. Comuniquese con TI.")
    doc = Document(PLANTILLA)
    # El Word incluye datos de ejemplo, ademas de sus marcadores de proveedor.
    parrafos = doc.paragraphs
    if len(parrafos) < 24 or len(doc.tables) != 2 or len(doc.tables[1].rows) != 9:
        raise ValueError("La estructura de la plantilla de proveedores cambio. Comuniquese con TI para actualizar su correspondencia de campos.")
    fecha = fecha or datetime.now(ZoneInfo("America/Lima")).date()
    _poner(parrafos[3], f"Lima, {fecha.day} de {_MESES[fecha.month - 1]} del {fecha.year}")
    objeto = str(datos.get("denominacion") or "")
    area = str(datos.get("area_usuaria") or "")
    _poner(parrafos[5], objeto)
    _poner(parrafos[10], f"El área usuaria y/o área técnica estratégica del {area} de Activos Mineros S.A.C (AMSAC), señala a continuación el proveedor a invitar a cotizar para {objeto}, conforme al siguiente detalle:")

    tabla_base = doc.tables[1]
    modelo = deepcopy(tabla_base._tbl)
    anterior = tabla_base._tbl
    proveedores = datos.get("referidos") or [{}]
    if len(proveedores) > 10:
        raise ValueError("Seleccione entre uno y diez proveedores referidos del directorio.")
    for numero, proveedor in enumerate(proveedores, 1):
        if numero == 1:
            tabla = tabla_base
        else:
            elemento = deepcopy(modelo)
            anterior.addnext(elemento)
            tabla = Table(elemento, tabla_base._parent)
            anterior = elemento
        documento = str(proveedor.get("documento") or "")
        tipo = proveedor.get("tipo") or ("DNI" if len(documento) == 8 else "RUC")
        valores = {
            0: f"DATOS DEL PROVEEDOR {numero:02d}",
            1: proveedor.get("razon_social"),
            2: proveedor.get("ruc") or (documento if tipo == "RUC" else ""),
            3: proveedor.get("dni") or (documento if tipo == "DNI" else ""),
            4: proveedor.get("persona_contacto") or proveedor.get("contacto"),
            5: proveedor.get("correo"),
            6: proveedor.get("telefono"),
            8: proveedor.get("sustento") or datos.get("referidos_motivo"),
        }
        for fila, valor in valores.items():
            celda = tabla.rows[fila].cells[0 if fila in (0, 8) else 1]
            _poner(celda.paragraphs[0], valor)
    buffer = BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def generar_pdf(datos):
    from app.services.docx_pdf import convertir_docx_a_pdf
    return convertir_docx_a_pdf(generar_docx(datos))

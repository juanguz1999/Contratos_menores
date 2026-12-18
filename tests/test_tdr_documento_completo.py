"""Documentos completos, tablas extensas y aislamiento del conversor PDF."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from threading import Lock
import time

import fitz
import pytest
from docx import Document
from docx.oxml.ns import qn

from app.services import docx_pdf, plantillas_tecnicas as pt


def datos_completos(tipo):
    data = {"tipo": tipo}
    labels = []
    for index, campo in enumerate(pt.CLAVES_POR_TIPO[tipo], 1):
        if campo in pt.TABLAS:
            rows = []
            for number in range(1, 25):
                label = f"QAT{index}R{number}"
                row = [str(number) if col == 0 and pt.tabla_numerada(campo, tipo)
                       else "1" if "cantidad" in title.lower() else str(number) if "plazo" in title.lower()
                       else label for col, title in enumerate(pt.columnas(campo, tipo))]
                labels.extend(value for value in row if value.startswith("QAT"))
                rows.append(row)
            data[campo] = rows
        elif campo in pt.NUMERICOS:
            data[campo] = "30"
        else:
            label = f"QACAMPO{index}FIN"
            labels.append(label)
            data[campo] = label if campo in pt.CORTOS else f"[[p:a=justify]]{label} **Contenido de prueba**."
    data["objetivo"] += "\n" + "\n".join(f"[[p:a=left]]{n}. Actividad QA extensa {n}" for n in range(1, 81))
    return data, labels


@pytest.mark.parametrize("tipo", ["TDR", "EETT"])
def test_documento_completo_conserva_campos_y_ultimas_filas_en_pdf(tipo):
    data, labels = datos_completos(tipo)
    word = pt.generar_docx(data, borrador=True)
    document = Document(BytesIO(word))
    output = "".join(t.text or "" for t in document.element.body.iter(qn("w:t")))
    for label in labels:
        assert label in output
    with fitz.open(stream=pt.pdf_desde_docx(word, "QA-COMPLETO", 1), filetype="pdf") as pdf:
        text = "".join("".join(page.get_text().split()) for page in pdf)
        for label in labels:
            assert label in text, f"Falta contenido {label} en {tipo}"
        assert "ActividadQAextensa80" in text
        assert "[[p:" not in text and "eliminarestenumeral" not in text
        assert 1 < len(pdf) < 100
        for page in pdf:
            for word in page.get_text("words"):
                assert word[0] >= -1 and word[2] <= page.rect.width + 1
                assert word[1] >= -1 and word[3] <= page.rect.height + 1


def test_conversion_limita_concurrencia_y_aisla_los_temporales(monkeypatch):
    lock = Lock()
    active = maximum = 0
    folders = []
    with fitz.open() as pdf:
        pdf.new_page()
        raw_pdf = pdf.tobytes()

    def ejecutar(args, timeout):
        nonlocal active, maximum
        directory = Path(args[args.index("--outdir") + 1])
        with lock:
            folders.append(directory)
            active += 1
            maximum = max(maximum, active)
        try:
            time.sleep(0.02)
            (directory / "documento.pdf").write_bytes(raw_pdf)
            return 0, b""
        finally:
            with lock:
                active -= 1

    monkeypatch.setattr(docx_pdf, "_ejecutar", ejecutar)
    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(lambda number: docx_pdf._convertir.__wrapped__(str(number).encode(), "simulado", 15, 0), range(4)))
    assert maximum <= 2
    assert len(set(folders)) == 4
    assert all(not directory.exists() for directory in folders)
    assert all(result.startswith(b"%PDF") for result in results)

"""Los archivos nuevos siguen el año y mes de creación del expediente."""

from datetime import datetime
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import fitz
import pytest
from starlette.datastructures import UploadFile

from app.services import archivos, pdf, storage_paths


@pytest.fixture
def uploads(tmp_path: Path):
    config = SimpleNamespace(upload_dir=tmp_path, max_pdf_mb=25)
    with patch.object(pdf, "cfg", return_value=config), patch.object(
        archivos, "cfg", return_value=config
    ), patch.object(storage_paths, "cfg", return_value=config):
        yield tmp_path


def test_pdf_del_expediente_usa_fecha_de_creacion_y_no_mueve_archivos_previos(uploads: Path):
    antigua = uploads / "EXP-2025-001" / "anterior.pdf"
    antigua.parent.mkdir()
    antigua.write_bytes(b"archivo previamente registrado")
    documento = fitz.open()
    documento.new_page()
    contenido = documento.tobytes()
    documento.close()

    ruta, _, paginas = pdf.save_pdf_bytes(
        contenido, "EXP-2025-001", "ORDEN", fecha_expediente=datetime(2025, 11, 23)
    )

    assert Path(ruta).parent == uploads / "2025" / "11" / "expedientes" / "EXP-2025-001"
    assert Path(ruta).read_bytes() == contenido
    assert paginas == 1
    assert antigua.exists()


def test_adjunto_del_expediente_comparte_la_misma_carpeta(uploads: Path):
    archivo = UploadFile(file=BytesIO(b"%PDF adjunto"), filename="sustento.pdf")

    ruta, _, tamano = archivos.save_archivo(
        archivo, "EXP-2026-002", "POSTOR", fecha_expediente=datetime(2026, 2, 1)
    )

    assert Path(ruta).parent == uploads / "2026" / "02" / "expedientes" / "EXP-2026-002"
    assert tamano == len(b"%PDF adjunto")


def test_codigo_no_puede_salir_de_la_carpeta_del_mes(uploads: Path):
    carpeta = storage_paths.carpeta_expediente("../EXP-2026-003", datetime(2026, 3, 1))
    assert carpeta.parent == uploads / "2026" / "03" / "expedientes"
    assert carpeta.name == "EXP-2026-003"
    assert storage_paths.carpeta_expediente("..", datetime(2026, 3, 1)).parent == carpeta.parent


def test_tdr_y_eett_comparten_categoria_separada(uploads: Path):
    documento = fitz.open()
    documento.new_page()
    contenido = documento.tobytes()
    documento.close()

    ruta, _, _ = pdf.save_pdf_bytes(
        contenido, "EETT-2026-001", "REVISION", fecha_tdr=datetime(2026, 4, 10)
    )

    assert Path(ruta).parent == uploads / "2026" / "04" / "tdr-eett" / "EETT-2026-001"

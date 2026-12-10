"""La migración histórica conserva bytes y reescribe rutas embebidas."""

import json
import os
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.services import storage_paths
from scripts import organizar_archivos_expedientes as migracion


def test_plan_separa_expediente_y_tdr_y_conserva_archivos(tmp_path: Path):
    expediente = SimpleNamespace(codigo="EXP-2026-01", fecha_creacion=datetime(2026, 2, 5))
    tdr = SimpleNamespace(codigo="TDR-2026-01", fecha_creacion=datetime(2026, 1, 31))
    db = Mock()
    db.scalars.side_effect = [[expediente], [tdr]]
    antiguo_exp = tmp_path / expediente.codigo / "orden.pdf"
    antiguo_tdr = tmp_path / tdr.codigo / "version.docx"
    antiguo_exp.parent.mkdir()
    antiguo_tdr.parent.mkdir()
    antiguo_exp.write_bytes(b"orden")
    antiguo_tdr.write_bytes(b"tdr")

    with patch.object(storage_paths, "cfg", return_value=SimpleNamespace(upload_dir=tmp_path)):
        movimientos, origenes = migracion.construir_plan(db, tmp_path.resolve())

    assert movimientos[antiguo_exp.resolve()] == tmp_path / "2026" / "02" / "expedientes" / expediente.codigo / "orden.pdf"
    assert movimientos[antiguo_tdr.resolve()] == tmp_path / "2026" / "01" / "tdr-eett" / tdr.codigo / "version.docx"
    migracion.comprobar_plan(movimientos)
    migracion.copiar_archivos(movimientos)
    assert migracion._reescribir_ruta(str(antiguo_exp), movimientos, origenes) == str(movimientos[antiguo_exp.resolve()])
    datos = {"_docx_url": str(antiguo_tdr), "otro": "sin cambios"}
    assert migracion._reescribir_json(datos, movimientos, origenes)["_docx_url"] == str(movimientos[antiguo_tdr.resolve()])
    migracion.limpiar_originales(movimientos, origenes)
    assert not antiguo_exp.exists() and not antiguo_tdr.exists()
    assert movimientos[antiguo_exp.resolve()].read_bytes() == b"orden"
    assert movimientos[antiguo_tdr.resolve()].read_bytes() == b"tdr"


def test_colision_diferente_detiene_migracion(tmp_path: Path):
    origen = tmp_path / "antiguo.pdf"
    destino = tmp_path / "nuevo.pdf"
    origen.write_bytes(b"original")
    destino.write_bytes(b"distinto")
    try:
        migracion.comprobar_plan({origen.resolve(): destino})
    except ValueError as error:
        assert "contenido diferente" in str(error)
    else:
        raise AssertionError("La colisión debía detener la migración")


def test_json_historico_solo_cambia_rutas_conocidas(tmp_path: Path):
    origen = tmp_path / "EXP-01" / "archivo.pdf"
    destino = tmp_path / "2026" / "01" / "expedientes" / "EXP-01" / "archivo.pdf"
    datos = json.loads(json.dumps({"url": str(origen), "estado": "CONFORME"}))
    nuevo = migracion._reescribir_json(datos, {origen.resolve(): destino}, [origen.parent])
    assert nuevo == {"url": str(destino), "estado": "CONFORME"}


def test_carpeta_qa_sin_registro_usa_fecha_del_directorio(tmp_path: Path):
    origen = tmp_path / "QA-ANTIGUO"
    origen.mkdir()
    archivo = origen / "prueba.pdf"
    archivo.write_bytes(b"prueba")
    fecha = datetime(2024, 8, 1).timestamp()
    os.utime(origen, (fecha, fecha))
    db = Mock()
    db.scalars.side_effect = [[], []]

    with patch.object(storage_paths, "cfg", return_value=SimpleNamespace(upload_dir=tmp_path)):
        movimientos, _ = migracion.construir_plan(db, tmp_path.resolve())

    assert movimientos[archivo.resolve()] == tmp_path / "2024" / "08" / "expedientes" / "QA-ANTIGUO" / "prueba.pdf"

"""La plantilla Word define las columnas y los cuadros editables."""

from io import BytesIO
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch

from docx import Document

from app.services import plantillas_tecnicas as pt


def test_cuadro_de_campos_nuevos_se_registra_y_se_genera():
    original = pt.ruta_plantilla
    with TemporaryDirectory() as folder:
        ruta = Path(folder) / "nueva.docx"
        doc = Document()
        doc.add_paragraph("XIII. OTRAS CONSIDERACIONES PARA LA EJECUCIÓN")
        doc.add_paragraph("Nuevo cuadro")
        tabla = doc.add_table(rows=2, cols=2)
        tabla.cell(0, 0).text = "Código externo"
        tabla.cell(0, 1).text = "Centro nuevo"
        tabla.cell(1, 0).text = "{{codigo_externo}}"
        tabla.cell(1, 1).text = "{{centro_nuevo}}"
        doc.save(ruta)
        try:
            with patch.object(pt, "ruta_plantilla", side_effect=lambda tipo: ruta if tipo == "TDR" else original(tipo)):
                pt._registrar_campos_de_tablas()
                cuadro = pt.tablas_fijas_por_seccion("TDR")["consideraciones"][0]
                assert cuadro["campos"] == ["codigo_externo", "centro_nuevo"]
                assert "codigo_externo" in pt.CLAVES_POR_TIPO["TDR"]
                pt.verificar_cobertura("TDR")
                raw = pt.generar_docx({"tipo": "TDR", "codigo_externo": "ABC", "centro_nuevo": "XYZ"}, borrador=True)
                salida = Document(BytesIO(raw))
                assert [celda.text for celda in salida.tables[0].rows[1].cells] == ["ABC", "XYZ"]
        finally:
            pt._registrar_campos_de_tablas()


def test_tabla_de_varias_filas_nueva_conserva_encabezados_y_filas():
    original = pt.ruta_plantilla
    with TemporaryDirectory() as folder:
        ruta = Path(folder) / "nueva.docx"
        doc = Document()
        doc.add_paragraph("IX. ENTREGABLES")
        tabla = doc.add_table(rows=2, cols=3)
        for celda, titulo in zip(tabla.rows[0].cells, ("Código", "Descripción", "Plazo")):
            celda.text = titulo
        tabla.cell(1, 0).text = "{{FILA_CRONOGRAMA}}"
        doc.save(ruta)
        try:
            with patch.object(pt, "ruta_plantilla", side_effect=lambda tipo: ruta if tipo == "TDR" else original(tipo)):
                pt._registrar_campos_de_tablas()
                assert pt.MARCADORES["FILA_CRONOGRAMA"] == "tabla_cronograma"
                assert pt.columnas("tabla_cronograma", "TDR") == ("Código", "Descripción", "Plazo")
                pt.verificar_cobertura("TDR")
                raw = pt.generar_docx({"tipo": "TDR", "tabla_cronograma": [["A1", "Primera", "10"], ["A2", "Segunda", "20"]]}, borrador=True)
                salida = Document(BytesIO(raw))
                assert len(salida.tables[0].rows) == 3
                assert salida.tables[0].cell(2, 1).text == "Segunda"
        finally:
            pt._registrar_campos_de_tablas()

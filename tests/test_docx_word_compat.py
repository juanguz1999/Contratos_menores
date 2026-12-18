"""Regresión: Word exige que las propiedades de cada run respeten el orden OOXML."""

from io import BytesIO
from unittest import TestCase
from zipfile import ZipFile

from docx import Document
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from lxml import etree

from app.services import plantillas_tecnicas as pt
from app.services.tdr.docx_builder import CAMPOS_RICHTEXT


class WordCompatibilityTests(TestCase):
    def test_formato_explicito_no_inventa_negritas_por_el_contenido(self):
        raw = pt.generar_docx({
            "tipo": "TDR",
            "objetivo": "[[p:a=left]]Responsabilidad: texto normal.\n[[p:a=right]]1.1 Texto sin negrita\n[[p:a=justify]]Texto **elegido** por el usuario.",
        }, borrador=True)
        document = Document(BytesIO(raw))
        paragraphs = [p for table in document.tables for row in table.rows
                      for cell in row.cells for p in cell.paragraphs]
        for text in ("Responsabilidad: texto normal.", "1.1 Texto sin negrita"):
            paragraph = next(p for p in paragraphs if p.text == text)
            self.assertFalse(any(run.bold for run in paragraph.runs if run.text))
        paragraph = next(p for p in paragraphs if p.text == "Texto elegido por el usuario.")
        self.assertEqual([run.text for run in paragraph.runs if run.bold], ["elegido"])

    def test_campos_del_editor_no_imprimen_instrucciones_de_formato(self):
        raw = pt.generar_docx({
            "tipo": "TDR",
            "actividades": "[[p:a=center]]## ACTIVIDADES\n[[p:a=justify]]Primera **actividad**.\n[[p:a=left;i=1]]- Segunda actividad",
            "informacion_disponible": "[[p:a=justify]]Información disponible.",
        }, borrador=True)
        document = Document(BytesIO(raw))
        paragraphs = [paragraph for table in document.tables for row in table.rows
                      for cell in row.cells for paragraph in cell.paragraphs]
        content = [paragraph for paragraph in paragraphs if any(text in paragraph.text for text in
                   ("ACTIVIDADES", "Primera actividad.", "Segunda actividad", "Información disponible."))]
        self.assertTrue(content)
        self.assertFalse(any("[[p:" in paragraph.text or "**" in paragraph.text for paragraph in paragraphs))
        self.assertTrue(any(paragraph.text == "ACTIVIDADES" and paragraph.alignment == WD_ALIGN_PARAGRAPH.CENTER
                            for paragraph in content))

    def test_todos_los_campos_enriquecidos_quedan_limpios_en_word_y_pdf(self):
        import fitz

        for tipo in ("TDR", "EETT"):
            with self.subTest(tipo=tipo):
                datos = {campo: "[[p:a=justify]]Texto **resaltado**.\n[[p:a=left]]- Segundo párrafo"
                         for campo in CAMPOS_RICHTEXT & set(pt.CLAVES_POR_TIPO[tipo])
                         if campo not in pt.TABLAS}
                datos["tipo"] = tipo
                word = pt.generar_docx(datos, borrador=True)
                document = Document(BytesIO(word))
                texto_word = "\n".join(paragraph.text for table in document.tables
                                       for row in table.rows for cell in row.cells
                                       for paragraph in cell.paragraphs)
                self.assertNotIn("[[p:", texto_word)
                self.assertNotIn("**resaltado**", texto_word)
                pdf = fitz.open(stream=pt.pdf_desde_docx(word, "PRUEBA", 1), filetype="pdf")
                texto_pdf = "\n".join(page.get_text() for page in pdf)
                self.assertNotIn("[[p:", texto_pdf)
                self.assertNotIn("**resaltado**", texto_pdf)

    def test_formato_de_editor_no_se_imprime_y_respeta_parrafos(self):
        raw = pt.generar_docx({
            "tipo": "TDR",
            "objetivo": "[[p:a=center]]## OBJETIVO GENERAL\n[[p:a=justify]]Texto de prueba.\n[[p:a=left]]- Primera actividad",
        }, borrador=True)
        document = Document(BytesIO(raw))
        paragraphs = [paragraph for table in document.tables for row in table.rows
                      for cell in row.cells for paragraph in cell.paragraphs]
        content = [paragraph for paragraph in paragraphs if any(text in paragraph.text for text in
                   ("OBJETIVO GENERAL", "Texto de prueba.", "Primera actividad"))]
        self.assertEqual(len(content), 3)
        self.assertEqual([paragraph.alignment for paragraph in content], [
            WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.JUSTIFY, WD_ALIGN_PARAGRAPH.LEFT,
        ])
        self.assertFalse(any("[[p:" in paragraph.text for paragraph in paragraphs))

    def test_rich_text_runs_have_word_compatible_property_order(self):
        for tipo in ("TDR", "EETT"):
            with self.subTest(tipo=tipo):
                raw = pt.generar_docx({
                    "tipo": tipo,
                    "objetivo": "1. **OBJETIVO GENERAL**\nTexto de prueba\n2. **OBJETIVOS ESPECÍFICOS**\n• Actividad",
                    "finalidad_publica": "**Finalidad** con texto normal",
                    "actividades": "Actividad uno\nActividad dos",
                    "perfil_proveedor": "Experiencia técnica",
                    "plazo_ejecucion_detalle": "60",
                }, borrador=True)
                with ZipFile(BytesIO(raw)) as archive:
                    root = etree.fromstring(archive.read("word/document.xml"))
                for text in root.iter(qn("w:t")):
                    self.assertEqual(len(text), 0, "Un texto de Word no puede contener elementos XML")
                for run in root.iter(qn("w:r")):
                    self.assertFalse(any(child.tag == qn("w:p") for child in run))
                for properties in root.iter(qn("w:rPr")):
                    tags = [child.tag for child in properties]
                    for earlier, later in (("rFonts", "b"), ("rFonts", "sz"), ("b", "sz")):
                        first, second = qn(f"w:{earlier}"), qn(f"w:{later}")
                        if first in tags and second in tags:
                            self.assertLess(tags.index(first), tags.index(second))

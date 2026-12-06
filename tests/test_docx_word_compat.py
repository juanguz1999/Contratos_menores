"""Regresión: Word exige que las propiedades de cada run respeten el orden OOXML."""

from io import BytesIO
from unittest import TestCase
from zipfile import ZipFile

from docx.oxml.ns import qn
from lxml import etree

from app.services import plantillas_tecnicas as pt


class WordCompatibilityTests(TestCase):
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

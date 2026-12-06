"""Verifica campos y estructura de la plantilla institucional de proveedores."""
from datetime import date
from io import BytesIO
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import fitz
from docx import Document
from lxml import etree

from app.services import plantilla_referidos as pr


def datos():
    return dict(tipo="TDR", denominacion="Servicio QA & mantenimiento <especial>", area_usuaria="Departamento QA", referidos_motivo="Sustento técnico QA", referidos=[dict(razon_social="Empresa QA & Asociados", documento="20123456789", tipo="RUC", correo="qa@example.com", telefono="999123456", persona_contacto="Contacto QA")])


class PlantillaReferidos(unittest.TestCase):
    def test_campos_y_formato_institucional(self):
        raw = pr.generar_docx(datos(), fecha=date(2026, 11, 6))
        fuente = Document(pr.PLANTILLA)
        doc = Document(BytesIO(raw))
        texto = " ".join(p.text for p in doc.paragraphs) + " ".join(c.text for t in doc.tables for r in t.rows for c in r.cells)
        for valor in ("Servicio QA & mantenimiento <especial>", "Departamento QA", "Empresa QA & Asociados", "20123456789", "qa@example.com", "Contacto QA", "999123456", "Sustento técnico QA", "Lima, 6 de noviembre del 2026", "Firma Digital"):
            self.assertIn(valor, texto)
        self.assertNotIn("SISMAD", texto)
        self.assertNotIn("{{", texto)
        for original, generado in zip(fuente.sections, doc.sections):
            self.assertEqual(etree.tostring(original._sectPr, method="c14n"), etree.tostring(generado._sectPr, method="c14n"))
        self.assertEqual(etree.tostring(fuente.tables[0]._tbl, method="c14n"), etree.tostring(doc.tables[0]._tbl, method="c14n"))
        self.assertEqual([p.style.name for p in fuente.paragraphs], [p.style.name for p in doc.paragraphs])
        with ZipFile(pr.PLANTILLA) as z1, ZipFile(BytesIO(raw)) as z2:
            for nombre in z1.namelist():
                if nombre.startswith("word/media/") or nombre == "word/styles.xml":
                    if nombre.endswith(".xml"):
                        self.assertEqual(etree.tostring(etree.fromstring(z1.read(nombre)), method="c14n"), etree.tostring(etree.fromstring(z2.read(nombre)), method="c14n"))
                    else:
                        self.assertEqual(z1.read(nombre), z2.read(nombre))

    def test_varios_proveedores_y_dni_sin_inventar_contacto(self):
        d = datos()
        d["referidos"].append(dict(razon_social="Persona QA", documento="12345678", tipo="DNI"))
        doc = Document(BytesIO(pr.generar_docx(d)))
        self.assertEqual(len(doc.tables), 3)
        t = doc.tables[2]
        self.assertEqual(t.cell(0, 0).text, "DATOS DEL PROVEEDOR 02")
        self.assertEqual(t.cell(2, 1).text, "")
        self.assertEqual(t.cell(3, 1).text, "12345678")
        self.assertEqual(t.cell(4, 1).text, "")
        self.assertEqual(t.cell(8, 0).text, d["referidos_motivo"])

    def test_borrador_vacio_no_conserva_datos_de_ejemplo(self):
        doc = Document(BytesIO(pr.generar_docx({})))
        texto = " ".join(p.text for p in doc.paragraphs) + " ".join(c.text for r in doc.tables[1].rows for c in r.cells)
        self.assertNotIn("SISMAD", texto)
        self.assertNotIn("{{", texto)
        self.assertNotIn("Departamento de Tecnología", texto)

    def test_exportacion_real_larga_con_diez_proveedores(self):
        d = datos()
        d["referidos"] = [dict(d["referidos"][0], razon_social=f"EMPRESA_QA_{i:02d}") for i in range(1, 11)]
        d["referidos_motivo"] = "Sustento de experiencia técnica. " * 50 + "FIN_SUSTENTO_QA"
        with fitz.open(stream=pr.generar_pdf(d), filetype="pdf") as pdf:
            texto = " ".join(p.get_text() for p in pdf)
            for i in range(1, 11):
                self.assertIn(f"EMPRESA_QA_{i:02d}", texto)
            self.assertEqual(texto.count("FIN_SUSTENTO_QA"), 10)
            self.assertIn("Firma Digital", texto)
            self.assertAlmostEqual(pdf[0].rect.width, 595.3, delta=1)
            self.assertNotIn("{{", texto)


if __name__ == "__main__":
    unittest.main()

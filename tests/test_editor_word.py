"""DOCX real: autorización, guardado firmado, versiones y protección del contenido."""
from io import BytesIO
from unittest.mock import patch
from urllib.parse import urlsplit

from docx import Document
import fitz
import jwt
from sqlalchemy import select

from _qa_datos import BaseQA
from app.config import cfg
from app.integrations.onlyoffice import Onlyoffice
from app.models import TdrDatosVersion, TdrFirmado
from app.services import documentos_tecnicos as dt, editor_word, plantillas_tecnicas as pt, word_archivos


class EditorWordReal(BaseQA):
    def setUp(self):
        super().setUp()
        self.autor = self.usuario("USUARIO")
        self.otro = self.usuario("USUARIO")
        self.datos = dt.recoger({"tipo": "TDR", "denominacion": "Servicio QA Word", "objetivo": "Objetivo original"})
        self.t = self.tdr(self.autor, estado="BORRADOR", datos_json=dt.serializar(self.datos), edicion=1)
        self.cl = self.cliente(self.autor.correo)
        for key, value in (("word_editor_enabled", True), ("onlyoffice_public_url", "https://word.example.invalid"),
                           ("onlyoffice_internal_url", "https://word.example.invalid"), ("onlyoffice_jwt_secret", "synthetic-word-test-signing-key-123456")):
            self.parchar(cfg(), key, value)

    def abrir(self):
        response = self.cl.post(f"/documentos-tecnicos/{self.t.id}/word/abrir", data={"edicion": self.t.edicion})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_plantilla_actualizada_devuelve_conflicto_y_conserva_borrador(self):
        self.datos['_plantilla_sha256'] = '0' * 64
        self.t.datos_json = dt.serializar(self.datos)
        self.db.commit()
        original = self.t.datos_json
        response = self.cl.post(f'/documentos-tecnicos/{self.t.id}/word/abrir', data={'edicion': 1},
                                headers={'Accept': 'application/json'})
        self.assertEqual(response.status_code, 409, response.text)
        self.assertIn('La plantilla cambió', response.json()['detail'])
        self.assertIn('Guarde de nuevo', response.json()['detail'])
        self.db.refresh(self.t)
        self.assertEqual(self.t.edicion, 1)
        self.assertEqual(self.t.datos_json, original)
        self.assertNotIn('_word_sesion', dt.cargar(self.t.datos_json))

    def test_guardar_para_abrir_word_conserva_la_edicion_y_el_paso_de_revision(self):
        response = self.cl.post('/documentos-tecnicos/guardar', data={
            'accion': 'guardar', 'tid': self.t.id, 'edicion': self.t.edicion,
            'tipo': 'TDR', 'denominacion': 'Servicio QA antes de abrir Word',
            'objetivo': '**Objetivo conservado**', 'abrir_word': '1', 'paso_ui': 'envio',
        }, follow_redirects=False)
        self.assertEqual(response.status_code, 303, response.text)
        self.assertEqual(response.headers['location'], f'/documentos-tecnicos/{self.t.id}/editar?word=1#paso-envio')
        page = self.cl.get(response.headers['location'].split('#')[0])
        self.assertEqual(page.status_code, 200)
        config = page.context['editor_vue_config']
        self.assertEqual(config['tid'], self.t.id)
        self.assertGreater(config['edicion'], 1)
        self.assertEqual(config['datos']['objetivo'], '**Objetivo conservado**')
        self.assertTrue(config['word_editor_disponible'])

    def editado(self):
        doc = Document(BytesIO(pt.generar_docx(self.datos)))
        doc.add_paragraph("WORD REAL EDITADO", style="Normal").runs[0].bold = True
        buffer = BytesIO(); doc.save(buffer)
        return buffer.getvalue()

    def test_reintentar_nuevo_borrador_para_word_regresa_al_editor(self):
        data = {'accion': 'guardar', 'tipo': 'TDR', 'denominacion': 'Reintento QA Word',
                'objetivo': 'Contenido conservado del reintento', 'clave': 'reintento-word-sintetico-123456789',
                'abrir_word': '1', 'paso_ui': 'envio'}
        first = self.cl.post('/documentos-tecnicos/guardar', data=data, follow_redirects=False)
        self.assertEqual(first.status_code, 303)
        second = self.cl.post('/documentos-tecnicos/guardar', data=data, follow_redirects=False)
        self.assertEqual(second.status_code, 303)
        self.assertEqual(second.headers['location'], first.headers['location'])
        page = self.cl.get(second.headers['location'].split('#')[0])
        self.assertEqual(page.context['editor_vue_config']['datos']['objetivo'], data['objetivo'])

    def test_cache_de_disposicion_no_omite_integridad_del_archivo(self):
        from pathlib import Path
        bootstrap = self.abrir()
        self.db.expire_all()
        data = dt.cargar(self.db.get(TdrFirmado, self.t.id).datos_json)
        state = editor_word.sesion(data)
        path = Path(state.origen)
        path.write_bytes(path.read_bytes() + b'alteracion-sintetica')
        response = self.cl.post(f'/documentos-tecnicos/{self.t.id}/word/abrir',
                                data={'edicion': bootstrap['edicion']})
        self.assertEqual(response.status_code, 409)
        self.assertIn('integridad', response.text)

    def guardar(self, bootstrap, raw, status=6):
        config = bootstrap["config"]
        url = config["editorConfig"]["callbackUrl"]
        body = {"key": bootstrap["key"], "status": status, "url": "https://word.example.invalid/cache/output.docx"}
        token = editor_word.motor().firmar(body)
        with patch.object(Onlyoffice, "descargar", return_value=raw):
            return self.cliente(None).post(urlsplit(url).path + "?" + urlsplit(url).query, json=body,
                                           headers={"Authorization": f"Bearer {token}"})

    def test_abre_docx_real_y_guarda_una_edicion_sin_modificar_los_campos(self):
        bootstrap = self.abrir()
        config = bootstrap["config"]
        signed = jwt.decode(config["token"], cfg().onlyoffice_jwt_secret, algorithms=["HS256"])
        self.assertEqual(signed["document"]["fileType"], "docx")
        url = config["document"]["url"]
        source = self.cliente(None).get(urlsplit(url).path + "?" + urlsplit(url).query)
        self.assertEqual(source.status_code, 200)
        word_archivos.validar_docx(source.content)
        raw = self.editado()
        self.assertEqual(self.guardar(bootstrap, raw).status_code, 200)
        self.db.expire_all()
        current = self.db.get(TdrFirmado, self.t.id)
        data = dt.cargar(current.datos_json)
        self.assertEqual(data["objetivo"], self.datos["objetivo"])
        self.assertEqual(word_archivos.manual(data), raw)
        self.assertEqual(current.edicion, 3)
        versions = list(self.db.scalars(select(TdrDatosVersion).where(TdrDatosVersion.tdr_id == current.id)))
        self.assertEqual(len(versions), 1)
        self.assertEqual(word_archivos.manual(dt.cargar(versions[0].datos_json)), raw)
        archived = self.cl.get(f"/documentos-tecnicos/{self.t.id}/word?edicion={versions[0].edicion}")
        self.assertEqual(archived.status_code, 200)
        self.assertEqual(archived.content, raw)
        # Repetir el callback no añade versiones ni reemplaza el archivo.
        self.assertEqual(self.guardar(bootstrap, raw).status_code, 200)
        self.db.expire_all()
        self.assertEqual(self.db.get(TdrFirmado, self.t.id).edicion, 3)

    def test_no_permite_editar_documentos_ajenos_ni_ya_en_revision(self):
        url = f"/documentos-tecnicos/{self.t.id}/word/abrir"
        self.assertEqual(self.cliente(self.otro.correo).post(url, data={"edicion": 1}).status_code, 403)
        self.t.estado = "PENDIENTE_VERIFICACION"; self.db.commit()
        self.assertEqual(self.cl.post(url, data={"edicion": 1}).status_code, 409)

    def test_rechaza_firmas_invalidas_enlaces_vencidos_y_callbacks_de_otro_documento(self):
        bootstrap = self.abrir()
        callback = bootstrap["config"]["editorConfig"]["callbackUrl"]
        url = urlsplit(callback)
        response = self.cliente(None).post(url.path + "?" + url.query, json={"key": bootstrap["key"], "status": 6})
        self.assertEqual(response.status_code, 403)
        bad = self.cliente(None).get("/word-editor/archivo?token=invalido")
        self.assertEqual(bad.status_code, 403)
        self.db.refresh(self.t)
        self.t.edicion += 1; self.db.commit()
        self.assertEqual(self.guardar(bootstrap, self.editado()).status_code, 409)

    def test_pdf_usa_el_word_editado_y_los_campos_no_lo_sobrescriben(self):
        bootstrap = self.abrir()
        raw = self.editado()
        self.assertEqual(self.guardar(bootstrap, raw).status_code, 200)
        self.db.expire_all()
        data = dt.cargar(self.db.get(TdrFirmado, self.t.id).datos_json)
        with patch.object(pt, "generar_docx", side_effect=AssertionError("No regenerar el Word manual")):
            pdf = dt.generar_pdf(data, "QA-WORD", 1)
        with fitz.open(stream=pdf, filetype="pdf") as document:
            self.assertIn("WORD REAL EDITADO", " ".join(page.get_text() for page in document))
        changed = dict(self.datos, objetivo="Otro objetivo")
        with self.assertRaises(ValueError):
            word_archivos.preservar(data, changed)
        restored_form = dict(data, objetivo="Objetivo restaurado desde formulario")
        word_archivos.preservar(data, restored_form, descartar=True)
        self.assertNotIn("_word_manual", restored_form)
        self.assertIsNone(word_archivos.manual(restored_form))
        word_archivos.preservar(data, changed, descartar=True)
        self.assertNotIn("_word_manual", changed)
        self.assertEqual(word_archivos.manual(data), raw)

    def test_motor_deshabilitado_no_abre_sesiones(self):
        self.parchar(cfg(), "word_editor_enabled", False)
        response = self.cl.post(f"/documentos-tecnicos/{self.t.id}/word/abrir", data={"edicion": 1})
        self.assertEqual(response.status_code, 503)
        self.db.refresh(self.t)
        self.assertEqual(self.t.edicion, 1)

    def test_cerrar_word_ya_guardado_no_invalida_la_edicion_del_formulario(self):
        bootstrap = self.abrir()
        raw = self.editado()
        self.assertEqual(self.guardar(bootstrap, raw).status_code, 200)
        self.db.refresh(self.t)
        edition_in_form = self.t.edicion
        self.assertEqual(self.guardar(bootstrap, raw, status=2).status_code, 200)
        self.db.refresh(self.t)
        self.assertEqual(self.t.edicion, edition_in_form)
        self.assertTrue(dt.cargar(self.t.datos_json)["_word_sesion"]["cerrada"])
        self.assertEqual(self.guardar(bootstrap, raw, status=2).status_code, 200)
        reopened = self.cl.post(f"/documentos-tecnicos/{self.t.id}/word/abrir", data={"edicion": edition_in_form})
        self.assertEqual(reopened.status_code, 200, reopened.text)
        self.assertNotEqual(reopened.json()["key"], bootstrap["key"])

    def sesion_heredada(self):
        from dataclasses import asdict, replace
        from test_tdr_disposicion_word import documento_heredado
        bootstrap = self.abrir()
        self.db.refresh(self.t)
        data = dt.cargar(self.t.datos_json)
        original = documento_heredado(self.datos)
        stored = word_archivos.conservar(original, self.t, data)
        state = replace(editor_word.sesion(data), origen=stored.archivo, huella=stored.sha256)
        data["_word_sesion"] = asdict(state)
        self.t.datos_json = dt.serializar(data); self.db.commit()
        return bootstrap, stored, original

    def test_renueva_origen_heredado_cerrado_y_conserva_la_copia_anterior(self):
        from docx.oxml.ns import qn
        bootstrap, stored, original = self.sesion_heredada()
        with patch.object(Onlyoffice, "puede_renovar", return_value=True):
            reopened = self.abrir()
        self.assertNotEqual(reopened["key"], bootstrap["key"])
        response = self.cliente(None).get(reopened["config"]["document"]["url"])
        self.assertEqual(response.status_code, 200)
        doc = Document(BytesIO(response.content))
        self.assertIsNone(doc.tables[0]._tbl.tblPr.find(qn("w:tblpPr")))
        self.assertEqual(word_archivos.leer_seguro(stored.archivo, stored.sha256), original)

    def test_no_reemplaza_un_word_heredado_que_sigue_abierto_o_guardando(self):
        bootstrap, stored, original = self.sesion_heredada()
        edition = self.t.edicion
        with patch.object(Onlyoffice, "puede_renovar", return_value=False):
            response = self.cl.post(f"/documentos-tecnicos/{self.t.id}/word/abrir", data={"edicion": edition})
        self.assertEqual(response.status_code, 409)
        self.db.refresh(self.t)
        self.assertEqual(self.t.edicion, edition)
        self.assertEqual(editor_word.sesion(dt.cargar(self.t.datos_json)).clave, bootstrap["key"])
        self.assertEqual(word_archivos.leer_seguro(stored.archivo, stored.sha256), original)

    def test_reparar_copia_manual_conserva_su_texto_y_su_archivo_anterior(self):
        from test_tdr_disposicion_word import documento_heredado
        from docx.oxml.ns import qn
        original = Document(BytesIO(documento_heredado(self.datos)))
        original.add_paragraph("CAMBIO MANUAL QUE DEBE CONSERVARSE").runs[0].bold = True
        buffer = BytesIO(); original.save(buffer)
        raw = buffer.getvalue()
        data = dict(self.datos)
        stored = word_archivos.conservar(raw, self.t, data)
        word_archivos.aplicar_referencia(data, stored)
        self.t.datos_json = dt.serializar(data); self.db.commit()
        self.abrir()
        self.db.refresh(self.t)
        corrected = dt.cargar(self.t.datos_json)
        document = Document(BytesIO(word_archivos.manual(corrected)))
        self.assertIsNone(document.tables[0]._tbl.tblPr.find(qn("w:tblpPr")))
        self.assertEqual(document.paragraphs[-1].text, "CAMBIO MANUAL QUE DEBE CONSERVARSE")
        self.assertTrue(document.paragraphs[-1].runs[0].bold)
        self.assertEqual(corrected["objetivo"], self.datos["objetivo"])
        self.assertNotEqual(corrected["_word_manual"]["archivo"], stored.archivo)
        self.assertEqual(word_archivos.leer_seguro(stored.archivo, stored.sha256), raw)
        self.assertIn("WORD_EDITADO", self.acciones_tdr(self.t.id))

    def test_cierre_sin_cambios_permite_abrir_una_sesion_nueva(self):
        bootstrap = self.abrir()
        body = {"key": bootstrap["key"], "status": 4}
        callback = urlsplit(bootstrap["config"]["editorConfig"]["callbackUrl"])
        response = self.cliente(None).post(callback.path + "?" + callback.query, json=body,
                                           headers={"Authorization": "Bearer " + editor_word.motor().firmar(body)})
        self.assertEqual(response.status_code, 200)
        self.db.refresh(self.t)
        self.assertEqual(self.t.edicion, bootstrap["edicion"])
        self.assertTrue(editor_word.sesion(dt.cargar(self.t.datos_json)).cerrada)
        self.assertNotEqual(self.abrir()["key"], bootstrap["key"])

"""Publicación administrativa sin sobrescribir la vigente, con historia y permisos."""
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from _qa_datos import BaseQA
from _base import PDF_MINIMO
from app.services import plantillas_admin as service, plantillas_tecnicas as pt
from app.repositories import plantillas_admin as repo


def candidato(tipo, text='Cambio institucional de prueba'):
    from docx import Document
    doc = Document(pt.ruta_plantilla(tipo))
    doc.add_paragraph(text)
    output = BytesIO()
    doc.save(output)
    return output.getvalue()


class PlantillasAdmin(BaseQA):
    def setUp(self):
        super().setUp()
        self.admin = self.usuario('ADMINISTRADOR')
        self.cl = self.cliente(self.admin.correo)
        self.cl.headers['Accept'] = 'application/json'
        self.parchar(service, 'convertir_docx_a_pdf', lambda _: PDF_MINIMO)

    def cargar(self, tipo='TDR', raw=None):
        response = self.cl.post(f'/admin/plantillas/{tipo}/versiones',
            files={'archivo': ('actualizada.docx', raw or candidato(tipo))},
            data={'motivo': 'Actualización institucional de prueba'})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def activar(self, version, esperada):
        return self.cl.post(f"/admin/plantillas/{version['tipo']}/versiones/{version['identificador']}/activar",
            json={'esperada': esperada, 'motivo': 'Activación revisada de prueba'})

    def test_cargar_no_activa_y_conserva_original_pdf_y_marcadores(self):
        original = pt.ruta_plantilla('TDR')
        raw = original.read_bytes()
        new = self.cargar()
        self.assertEqual(pt.ruta_plantilla('TDR'), original)
        self.assertEqual(original.read_bytes(), raw)
        state = repo.leer()
        self.assertEqual(len(state.versiones), 2)
        self.assertFalse(state.activaciones)
        self.assertIn('denominacion', new['marcadores'])
        self.assertEqual(new['niveles'], [25, 30, 6])
        response = self.cl.get(f"/admin/plantillas/TDR/versiones/{new['identificador']}/pdf")
        self.assertEqual(response.content, PDF_MINIMO)
        self.assertIn('inline', response.headers['content-disposition'])

    def test_activar_y_restaurar_con_historial_y_conflicto_optimista(self):
        initial = service.pantalla(self.admin)[0].vigente
        original_bytes = pt.ruta_plantilla('TDR').read_bytes()
        new = self.cargar()
        original = next(v for v in repo.leer().versiones if v.sha256 == initial)
        self.assertEqual(self.activar(new, initial).status_code, 200)
        self.assertEqual(pt.ruta_plantilla('TDR').read_bytes(), repo.archivo(service.version(
            self.admin, 'TDR', new['identificador']), 'docx').read_bytes())
        self.assertEqual(self.activar(new, initial).status_code, 409)
        self.assertEqual(self.activar({'tipo': 'TDR', 'identificador': original.identificador}, new['sha256']).status_code, 200)
        self.assertEqual(pt.ruta_plantilla('TDR').read_bytes(), original_bytes)
        self.assertEqual(len(repo.leer().activaciones), 2)
        self.assertNotEqual(pt.ruta_plantilla('EETT'), pt.ruta_plantilla('TDR'))

    def test_rechaza_archivo_invalido_sin_cambiar_estado(self):
        original = pt.ruta_plantilla('TDR')
        response = self.cl.post('/admin/plantillas/TDR/versiones',
            files={'archivo': ('rota.docx', b'no es word')}, data={'motivo': 'Archivo de prueba inválido'})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(pt.ruta_plantilla('TDR'), original)
        self.assertFalse(repo.leer().versiones)

    def test_usuario_normal_no_puede_consultar_subir_descargar_ni_activar(self):
        version = self.cargar()
        cl = self.cliente(self.usuario('USUARIO').correo)
        cl.headers['Accept'] = 'application/json'
        prefix = f"/admin/plantillas/TDR/versiones/{version['identificador']}"
        for response in (cl.get('/admin/plantillas/estado'), cl.get(prefix + '/docx'),
                         cl.post(prefix + '/activar', json={'esperada': '0' * 64, 'motivo': 'Intento sin permisos'}),
                         cl.post('/admin/plantillas/TDR/versiones')):
            self.assertEqual(response.status_code, 403)

    def test_no_se_descarga_una_version_bajo_otro_tipo(self):
        version = self.cargar()
        response = self.cl.get(f"/admin/plantillas/EETT/versiones/{version['identificador']}/docx")
        self.assertEqual(response.status_code, 404)

    def test_integridad_impide_activar_un_archivo_modificado(self):
        initial = service.pantalla(self.admin)[0].vigente
        new = self.cargar()
        version = service.version(self.admin, 'TDR', new['identificador'])
        path = repo.archivo(version, 'docx')
        path.write_bytes(path.read_bytes() + b'alteracion-sintetica')
        self.assertEqual(self.activar(new, initial).status_code, 422)
        self.assertFalse(repo.leer().activaciones)

    def test_fallo_conversion_no_publica_ni_registra_una_version(self):
        with patch.object(service, 'convertir_docx_a_pdf', side_effect=ValueError('Conversor ocupado')):
            response = self.cl.post('/admin/plantillas/TDR/versiones',
                files={'archivo': ('candidata.docx', candidato('TDR'))}, data={'motivo': 'Prueba de fallo de conversión'})
        self.assertEqual(response.status_code, 422)
        self.assertFalse(repo.leer().versiones)

    def test_pagina_vue_solo_disponible_para_administrador(self):
        response = self.cl.get('/admin/plantillas')
        self.assertEqual(response.status_code, 200)
        self.assertIn('plantillas-admin-vue', response.text)
        download = self.cl.get('/admin/plantillas/TDR/vigente')
        self.assertEqual(download.status_code, 200)
        self.assertEqual(download.content, pt.ruta_plantilla('TDR').read_bytes())

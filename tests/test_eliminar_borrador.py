"""El borrado solo afecta documentos propios sin trámite y recupera fallos de disco."""
import json
import os
import time
from unittest.mock import patch

from sqlalchemy import select

from _qa_datos import BaseQA
from app.domain.borradores import ErrorBorrador
from app.integrations import borrador_archivos as archivos
from app.models import Auditoria, FirmaOrden, Notificacion, TdrAviso, TdrDatosVersion, TdrFirmado, TdrFirmadoRevision, TdrRevisionPaso
from app.repositories import borradores as repo
from app.services import borradores
from app.services.storage_paths import carpeta_tdr


class EliminarBorrador(BaseQA):
    def setUp(self):
        super().setUp()
        self.autor = self.usuario('USUARIO')
        self.otro = self.usuario('USUARIO')
        self.admin = self.usuario('ADMINISTRADOR')
        self.t = TdrFirmado(codigo='TDR-QA-DELETE', tipo_documento='TDR', denominacion='Borrador QA',
                            estado='BORRADOR', version=1, edicion=2, datos_json='{}',
                            cargado_por_id=self.autor.id, nombre_archivo='Borrador', url_archivo='')
        self.db.add(self.t); self.db.commit()
        self.tid = self.t.id
        self.folder = carpeta_tdr(self.t.codigo, self.t.fecha_creacion)
        self.folder.mkdir(parents=True)
        self.word = self.folder / 'word_editado.docx'; self.word.write_bytes(b'QA Word')
        (self.folder / 'preview.pdf').write_bytes(b'%PDF QA')
        self.t.datos_json = json.dumps({'tipo': 'TDR', '_docx_url': str(self.word), '_word_manual': {'archivo': str(self.word)}})
        self.db.add(TdrDatosVersion(tdr_id=self.tid, edicion=1, version=1, usuario_id=self.autor.id,
                                   datos_json=self.t.datos_json, cambios_json='[]'))
        self.db.add(TdrFirmadoRevision(tdr_id=self.tid, version=1, accion='WORD_EDITADO', usuario_id=self.autor.id))
        self.db.commit()

    def eliminar(self, actor=None, edition=2):
        return self.cliente((actor or self.autor).correo).post(
            f'/documentos-tecnicos/{self.tid}/eliminar-borrador', data={'edicion': edition})

    def test_elimina_archivos_guardados_anexos_avisos_y_notificaciones_sin_afectar_otro_documento(self):
        self.db.add(Auditoria(evento='DOCUMENTO_GUARDADO', entidad='TDR_FIRMADO', entidad_id=str(self.tid)))
        self.db.add(Notificacion(usuario_id=self.autor.id, titulo='QA', url=f'/documentos-tecnicos/{self.tid}#historial'))
        self.db.add(TdrAviso(clave='qa-delete', tdr_id=self.tid, destinatarios='[]', asunto='QA', cuerpo='{}'))
        self.db.commit()
        response = self.eliminar()
        self.assertEqual(response.status_code, 200, response.text)
        self.assertFalse(response.json()['limpieza_pendiente'])
        self.assertFalse(self.folder.exists())
        self.db.expire_all()
        self.assertIsNone(self.db.get(TdrFirmado, self.tid))
        for model in (TdrDatosVersion, TdrFirmadoRevision, TdrRevisionPaso, TdrAviso):
            self.assertFalse(list(self.db.scalars(select(model.id).where(model.tdr_id == self.tid))))
        self.assertFalse(list(self.db.scalars(select(Notificacion.id).where(Notificacion.url == f'/documentos-tecnicos/{self.tid}#historial'))))
        audits = list(self.db.scalars(select(Auditoria).where(Auditoria.entidad_id == str(self.tid))))
        self.assertEqual([row.evento for row in audits], ['BORRADOR_ELIMINADO'])
        self.assertEqual(self.db.get(type(self.otro), self.otro.id).id, self.otro.id)

    def test_otro_usuario_no_puede_eliminar_un_borrador_ajeno(self):
        self.assertEqual(self.eliminar(self.otro).status_code, 403)
        self.assertTrue(self.word.exists())

    def test_borrador_migrado_con_propuesta_no_bloquea_el_borrado(self):
        from app.services import proveedores_propuestos
        from app.models import TdrPropuestaProveedores
        proveedores_propuestos.guardar(self.db, self.t, self.autor, 'ninguno', ())
        self.db.commit()
        self.assertEqual(self.eliminar().status_code, 200)
        self.assertFalse(list(self.db.scalars(select(TdrPropuestaProveedores.id).where(
            TdrPropuestaProveedores.tdr_id == self.tid))))

    def test_administrador_puede_eliminar_un_borrador_sin_tramite(self):
        self.assertEqual(self.eliminar(self.admin).status_code, 200)
        self.assertFalse(self.folder.exists())

    def test_una_edicion_obsoleta_no_elimina_registros_ni_archivos(self):
        self.assertEqual(self.eliminar(edition=1).status_code, 409)
        self.assertTrue(self.word.exists())
        self.assertIsNotNone(self.db.get(TdrFirmado, self.tid))

    def test_documentos_en_revision_observados_firmados_o_vinculados_no_se_eliminan(self):
        for state in ('PENDIENTE_VERIFICACION', 'OBSERVADO', 'PENDIENTE_FIRMA', 'CONFORME'):
            self.t.estado = state; self.db.commit()
            self.assertEqual(self.eliminar().status_code, 409)
            self.assertTrue(self.word.exists())
        self.t.estado = 'BORRADOR'; self.t.expediente_id = self.expediente(self.autor).id; self.db.commit()
        self.assertEqual(self.eliminar().status_code, 409)

    def test_un_borrador_con_envio_anterior_no_se_elimina_aunque_se_cambie_su_estado(self):
        version = self.db.scalar(select(TdrDatosVersion).where(TdrDatosVersion.tdr_id == self.tid))
        version.datos_json = '{"_envio": true}'; self.db.commit()
        self.assertEqual(self.eliminar().status_code, 409)
        self.assertTrue(self.word.exists())

    def test_un_borrador_con_revision_o_historial_de_tramite_no_se_elimina(self):
        self.db.add(TdrFirmadoRevision(tdr_id=self.tid, version=1, accion='CARGA', usuario_id=self.autor.id))
        self.db.commit()
        self.assertEqual(self.eliminar().status_code, 409)

    def test_si_word_tiene_editores_no_se_retira_su_carpeta(self):
        data = json.loads(self.t.datos_json)
        data['_word_sesion'] = {'clave': 'qa', 'vence': int(time.time()) + 300, 'cerrada': False}
        self.t.datos_json = json.dumps(data); self.db.commit()
        with patch('app.services.borradores.editor_word.motor') as motor:
            motor.return_value.puede_renovar.return_value = False
            response = self.eliminar()
        self.assertEqual(response.status_code, 409)
        self.assertTrue(self.word.exists())

    def test_un_fallo_de_base_de_datos_restaura_la_carpeta_retirada(self):
        with patch.object(repo, 'borrar', side_effect=RuntimeError('fallo QA')):
            with self.assertRaises(RuntimeError):
                borradores.eliminar(self.db, self.tid, self.autor, 2)
        self.assertEqual(self.word.read_bytes(), b'QA Word')
        self.assertIsNotNone(self.db.get(TdrFirmado, self.tid))

    def test_un_archivo_compartido_no_se_elimina(self):
        other = self.tdr(self.otro, estado='BORRADOR', datos_json=json.dumps({'_docx_url': str(self.word)}))
        self.assertEqual(self.eliminar().status_code, 409)
        self.assertTrue(self.word.exists())
        self.assertIsNotNone(self.db.get(TdrFirmado, other.id))

    def test_rechaza_archivos_fuera_de_la_carpeta_propia(self):
        outside = self.carpeta_subidas / 'otro.pdf'; outside.write_bytes(b'QA exterior')
        self.t.url_archivo = str(outside); self.db.commit()
        self.assertEqual(self.eliminar().status_code, 409)
        self.assertEqual(outside.read_bytes(), b'QA exterior')
        self.assertTrue(self.word.exists())

    def test_una_limpieza_fallida_se_recupera_desde_la_cola_persistente(self):
        with patch.object(archivos.shutil, 'rmtree', side_effect=PermissionError('QA')):
            response = self.eliminar()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['limpieza_pendiente'])
        manifest = next((self.carpeta_subidas / '.draft-delete').glob('*/manifest.json'))
        self.assertTrue(manifest.exists())
        os.utime(manifest, (time.time() - 120, time.time() - 120))
        borradores.procesar_limpiezas()
        self.assertFalse(manifest.parent.exists())

    def test_reiniciar_antes_del_commit_restaura_archivos_de_un_borrador_existente(self):
        job = archivos.preparar(self.tid, self.folder)
        manifest = job.trabajo / 'manifest.json'
        os.utime(manifest, (time.time() - 120, time.time() - 120))
        borradores.procesar_limpiezas()
        self.assertTrue(self.word.exists())
        self.assertFalse(job.trabajo.exists())

    def test_capacidades_del_listado_solo_incluyen_borradores_autorizados(self):
        self.assertEqual(borradores.eliminables(self.db, self.autor, [self.tid]), {self.tid})
        self.assertEqual(borradores.eliminables(self.db, self.otro, [self.tid]), set())
        self.assertEqual(borradores.eliminables(self.db, self.admin, [self.tid]), {self.tid})
        self.t.estado = 'CONFORME'; self.db.commit()
        self.assertEqual(borradores.eliminables(self.db, self.admin, [self.tid]), set())

    def test_no_se_admite_una_peticion_get_para_borrar(self):
        response = self.cliente(self.autor.correo).get(f'/documentos-tecnicos/{self.tid}/eliminar-borrador')
        self.assertEqual(response.status_code, 405)
        self.assertTrue(self.word.exists())

    def test_no_elimina_un_documento_con_pasos_de_firma_aunque_diga_borrador(self):
        self.db.add(FirmaOrden(tdr_id=self.tid, paso=1, rol='AREA_USUARIA', estado='PENDIENTE'))
        self.db.commit()
        self.assertEqual(self.eliminar().status_code, 409)
        self.assertTrue(self.word.exists())

    def test_no_elimina_el_original_si_otro_documento_lo_corrige(self):
        self.tdr(self.otro, estado='OBSERVADO', correccion_de_id=self.tid)
        self.assertEqual(self.eliminar().status_code, 409)
        self.assertTrue(self.word.exists())

    def test_sin_sesion_no_se_puede_eliminar(self):
        response = self.cliente(None).post(f'/documentos-tecnicos/{self.tid}/eliminar-borrador',
                                           data={'edicion': 2}, headers={'Accept': 'application/json'})
        self.assertEqual(response.status_code, 401)
        self.assertTrue(self.word.exists())

    def test_listado_publica_la_capacidad_de_eliminar_desde_el_servidor(self):
        page = self.cliente(self.autor.correo).get('/tdr-eett')
        self.assertEqual(page.status_code, 200)
        card = next(item for item in page.context['vue_state']['lists']['mis'] if item['id'] == self.tid)
        self.assertTrue(card['canDelete'])
        self.assertEqual(card['edition'], 2)
        self.assertIn('/static/vue/tdr_page.css?v=', page.text)

    def test_un_listado_extenso_no_supera_el_limite_de_parametros_sql(self):
        ids = [self.tid, *range(1_000_000_000, 1_000_002_200)]
        self.assertEqual(borradores.eliminables(self.db, self.autor, ids), {self.tid})

    def test_elimina_un_borrador_creado_desde_el_formulario_sin_archivos(self):
        client = self.cliente(self.autor.correo)
        response = client.post('/documentos-tecnicos/guardar', data={
            'accion': 'guardar', 'tipo': 'EETT', 'denominacion': 'Borrador EETT de prueba',
            'clave': 'synthetic-create-delete-qa',
        }, follow_redirects=False)
        self.assertEqual(response.status_code, 303, response.text)
        draft = self.db.scalar(select(TdrFirmado).where(TdrFirmado.denominacion == 'Borrador EETT de prueba'))
        self.assertIsNotNone(draft)
        folder = carpeta_tdr(draft.codigo, draft.fecha_creacion)
        self.assertFalse(folder.exists())
        result = client.post(f'/documentos-tecnicos/{draft.id}/eliminar-borrador', data={'edicion': draft.edicion})
        self.assertEqual(result.status_code, 200, result.text)
        self.assertFalse(folder.exists())

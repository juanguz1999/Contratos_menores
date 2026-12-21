"""Configuración real en BD sintética; vistas previas sin envíos ni recursos externos."""
from unittest.mock import AsyncMock, patch
import asyncio
import unittest
from _qa_datos import BaseQA
from app.domain.plantilla_correo import ConfiguracionCorreo, validar
from app.services import configuracion_correos as servicio
from app.repositories import correos_config as repo
from app.models import Auditoria, VersionCorreoSistema, TdrAviso


class HtmlCorreo(unittest.TestCase):
    def test_original_y_vista_previa_validas(self):
        validar(servicio.PREDETERMINADA)
        html = servicio.previsualizar(servicio.PREDETERMINADA)
        self.assertIn("Documento de ejemplo", html)
        self.assertNotIn("__PARRAFOS__", html)
        self.assertIn('href="#"', html)

    def test_rechaza_scripts_formularios_enlaces_y_css_externo(self):
        fragmentos = ('<script>alert(1)</script>', '<img src="https://example.invalid/tracker">',
            '<div onclick="alert(1)">x</div>', '<iframe src="__BOTON_URL__"></iframe>',
            '<style>@import "https://example.invalid";</style>',
            '<div style="background:url(https://example.invalid)">x</div>',
            '<meta http-equiv="refresh" content="0;url=https://example.invalid">',
            '<!--[if mso]><script>alert(1)</script><![endif]-->', '{{ settings }}')
        for fragmento in fragmentos:
            with self.subTest(fragmento=fragmento), self.assertRaises(ValueError):
                validar(servicio.PREDETERMINADA.replace('</body>', fragmento+'</body>'))

    def test_exige_marcadores_y_rechaza_variables_desconocidas(self):
        for html in (servicio.PREDETERMINADA.replace('__BOTON_URL__', ''),
                     servicio.PREDETERMINADA+'__NO_EXISTE__'):
            with self.assertRaises(ValueError):
                validar(html)

    def test_marcadores_en_comentarios_no_ocultan_el_contenido_del_correo(self):
        for marcador in ('PARRAFOS', 'BOTON_TEXTO', 'PIE', 'FIRMA'):
            html = servicio.PREDETERMINADA.replace(f'__{marcador}__', f'<!-- __{marcador}__ -->')
            with self.subTest(marcador=marcador), self.assertRaises(ValueError):
                validar(html)


class ConfiguracionCorreos(BaseQA):
    def setUp(self):
        super().setUp()
        self.admin = self.usuario("ADMINISTRADOR")
        self.normal = self.usuario("USUARIO")
        self.client = self.cliente(self.admin.correo)

    def datos(self, **extras):
        datos = dict(html=servicio.PREDETERMINADA, habilitado=True,
                     version=repo.leer(self.db).version, motivo="Ajuste institucional de la plantilla")
        datos.update(extras)
        return datos

    def test_guardar_version_auditoria_y_no_enviar(self):
        respuesta = self.client.post('/admin/correos', json=self.datos())
        self.assertEqual(respuesta.status_code, 200, respuesta.text)
        self.assertEqual(respuesta.json()['version'], 1)
        self.assertEqual(len(respuesta.json()['historial']), 1)
        self.assertNotIn('html', respuesta.json()['historial'][0])
        self.assertEqual(self.db.query(VersionCorreoSistema).count(), 1)
        self.assertEqual(self.db.query(Auditoria).filter_by(evento='CORREOS_CONFIGURADOS').count(), 1)
        self.assertEqual(self.correos, [])

    def test_guardado_publica_la_version_confirmada_sin_otra_consulta_de_cache(self):
        with patch.object(repo, 'publicar') as publicar:
            respuesta = self.client.post('/admin/correos', json=self.datos())
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(publicar.call_args.args[0].version, 1)
        self.assertEqual(publicar.call_args.args[0].html, servicio.PREDETERMINADA)

    def test_pantalla_admin_carga_vue_sin_datos_tecnicos_secretos(self):
        respuesta = self.client.get('/admin/correos')
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('correos-admin-vue', respuesta.text)
        estado = respuesta.context['estado']
        self.assertEqual(set(estado), {'habilitado', 'html', 'version', 'transporte_habilitado',
                                    'predeterminada', 'marcadores', 'historial', 'tipos'})

    def test_no_administrador_no_puede_leer_previsualizar_ni_guardar(self):
        client = self.cliente(self.normal.correo)
        self.assertEqual(client.get('/admin/correos').status_code, 403)
        self.assertEqual(client.post('/admin/correos', json=self.datos()).status_code, 403)
        self.assertEqual(client.post('/admin/correos/previsualizar', json={'html': servicio.PREDETERMINADA}).status_code, 403)
        self.assertEqual(client.get('/admin/correos/versiones/1').status_code, 403)

    def test_previsualizar_no_guarda_ni_envia(self):
        respuesta = self.client.post('/admin/correos/previsualizar', json={'html': servicio.PREDETERMINADA})
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('Documento de ejemplo', respuesta.json()['html'])
        self.assertEqual(repo.leer(self.db).version, 0)
        self.assertEqual(self.correos, [])

    def test_html_invalido_no_modifica_configuracion(self):
        respuesta = self.client.post('/admin/correos', json=self.datos(html=servicio.PREDETERMINADA+'<script>x</script>'))
        self.assertEqual(respuesta.status_code, 422)
        self.assertEqual(repo.leer(self.db).version, 0)

    def test_conflicto_no_sobrescribe_otro_cambio(self):
        datos = self.datos()
        self.assertEqual(self.client.post('/admin/correos', json=datos).status_code, 200)
        self.assertEqual(self.client.post('/admin/correos', json=datos).status_code, 409)
        self.assertEqual(self.db.query(VersionCorreoSistema).count(), 1)

    def test_restauracion_crea_nueva_version_y_conserva_historial(self):
        uno = self.client.post('/admin/correos', json=self.datos()).json()
        html = servicio.PREDETERMINADA.replace('Activos Mineros S.A.C.', 'Identidad QA')
        self.assertEqual(self.client.post('/admin/correos', json=self.datos(html=html)).status_code, 200)
        version = self.client.get(f"/admin/correos/versiones/{uno['historial'][0]['version']}")
        self.assertEqual(version.status_code, 200)
        restaurar = self.datos(html=version.json()['html'])
        resultado = self.client.post('/admin/correos', json=restaurar)
        self.assertEqual(resultado.status_code, 200)
        self.assertEqual(resultado.json()['version'], 3)
        self.assertEqual(self.db.query(VersionCorreoSistema).count(), 3)

    def test_version_inexistente_devuelve_404(self):
        self.assertEqual(self.client.get('/admin/correos/versiones/9999').status_code, 404)
        for numero in (-1, 0, 2**63):
            self.assertEqual(self.client.get(f'/admin/correos/versiones/{numero}',
                                            headers={'Accept': 'application/json'}).status_code, 422)
        respuesta = self.client.post('/admin/correos', json=self.datos(version=2**63),
                                     headers={'Accept': 'application/json'})
        self.assertEqual(respuesta.status_code, 422)

    def test_fallo_al_confirmar_no_publica_configuracion_parcial(self):
        from sqlalchemy.exc import SQLAlchemyError
        with patch.object(self.db, 'commit', side_effect=SQLAlchemyError('Fallo sintético')):
            with self.assertRaises(servicio.GuardadoNoConfirmado):
                servicio.guardar(self.db, self.admin, servicio.PREDETERMINADA, False, 0,
                                 'Cambio de configuración de prueba')
        self.assertEqual(repo.leer(self.db).version, 0)
        self.assertEqual(self.db.query(VersionCorreoSistema).count(), 0)

    def test_plantilla_editada_se_usa_en_correo_real_con_metadatos(self):
        from app.routes.web.evaluacion import _correo_aviso_html
        html = servicio.PREDETERMINADA.replace('Activos Mineros S.A.C.', 'Identidad QA')
        with patch.object(repo, 'instantanea', return_value=ConfiguracionCorreo(True, html, 1)):
            correo = _correo_aviso_html('Revisión QA', ['Contenido conservado'], 'Abrir',
                'https://example.invalid/documento', contacto=('QA', 'qa@example.invalid'))
        self.assertIn('Identidad QA', correo)
        self.assertIn('Contenido conservado', correo)
        self.assertEqual(correo.responder_a, ['qa@example.invalid'])
        self.assertTrue(correo.adjuntos_en_linea)

    def test_pausa_no_consume_intentos_de_cola(self):
        from app.services import documentos_tecnicos as dt
        tdr = self.tdr(self.normal)
        dt.encolar_aviso(self.db, tdr, 'qa-pausa', 'Pendiente QA', usuario_id=self.normal.id)
        self.db.commit()
        with patch.object(repo, 'vigente', return_value=ConfiguracionCorreo(False)):
            dt.procesar_avisos()
        aviso = self.db.query(TdrAviso).filter_by(tdr_id=tdr.id).one()
        self.assertEqual(aviso.intentos, 0)
        self.assertEqual(aviso.estado, 'PENDIENTE')

    def test_pausa_bloquea_graph_antes_de_autenticar(self):
        # _base sustituye send_mail para todas las pruebas; cargar su función original desde el parche.
        from app.integrations import graph_mail
        original = next(valor for obj, nombre, valor in self._parches if obj is graph_mail and nombre == 'send_mail')
        with patch.object(repo, 'vigente', return_value=ConfiguracionCorreo(False)), \
             patch.object(graph_mail.cfg(), 'graph_mail_enabled', True), \
             patch.object(graph_mail, 'acquire_app_token', new_callable=AsyncMock) as token:
            self.assertFalse(asyncio.run(original(['qa@example.invalid'], 'QA', '<p>QA</p>')))
        token.assert_not_called()

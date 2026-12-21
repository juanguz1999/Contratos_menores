"""Cada tipo gobierna la entrega real del adaptador; HTTP y credenciales son ficticios."""
import asyncio
from contextlib import contextmanager
from unittest.mock import AsyncMock, patch
import anyio
import httpx
from _qa_datos import BaseQA
from app.domain.plantilla_correo import ConfiguracionCorreo
from app.domain.tipos_correo import TIPOS, ConfiguracionTipoCorreo
from app.integrations import graph_mail
from app.models import TdrAviso
from app.repositories import correos_config, tipos_correo
from app.routes.web.evaluacion import _correo_aviso_html
from app.services import documentos_tecnicos as dt
from app.services.configuracion_correos import PREDETERMINADA


class EntregaPorTipo(BaseQA):
    @contextmanager
    def transporte(self, evento, general=None):
        original = next(valor for obj, nombre, valor in self._parches if obj is graph_mail and nombre == 'send_mail')
        cliente = AsyncMock()
        cliente.__aenter__.return_value = cliente
        cliente.post.return_value = httpx.Response(202)
        with patch.object(graph_mail, 'send_mail', original), \
             patch.object(correos_config, 'vigente', return_value=general or ConfiguracionCorreo()), \
             patch.object(tipos_correo, 'vigente', return_value=evento) as tipo, \
             patch.object(graph_mail.cfg(), 'graph_mail_enabled', True), \
             patch.object(graph_mail.cfg(), 'graph_mail_sender_email', 'sistema@example.invalid'), \
             patch.object(graph_mail, 'acquire_app_token', new_callable=AsyncMock, return_value='token-qa') as token, \
             patch.object(graph_mail.httpx, 'AsyncClient', return_value=cliente):
            yield cliente, token, tipo

    def test_cada_uno_de_los_38_tipos_aplica_su_html_y_su_asunto(self):
        for tipo in TIPOS:
            with self.subTest(tipo=tipo.codigo):
                cuerpo = _correo_aviso_html('Datos dinámicos QA', ['Código de ejemplo <b>123456</b>; plazo conservado.'],
                    'Abrir', 'https://example.invalid/documento', tipo_correo=tipo.codigo)
                html = PREDETERMINADA.replace('Activos Mineros S.A.C.', f'Evento QA {tipo.codigo}')
                config = ConfiguracionTipoCorreo(tipo.codigo, True, html, f'{tipo.codigo}: __ASUNTO__', 1)
                with self.transporte(config) as (cliente, token, consulta):
                    self.assertTrue(asyncio.run(graph_mail.send_mail(['qa@example.invalid'], 'Asunto original QA', cuerpo)))
                mensaje = cliente.post.call_args.kwargs['json']['message']
                self.assertEqual(mensaje['subject'], f'{tipo.codigo}: Asunto original QA')
                self.assertIn(f'Evento QA {tipo.codigo}', mensaje['body']['content'])
                self.assertIn('123456', mensaje['body']['content'])
                self.assertEqual(consulta.call_args.args[0], tipo.codigo)

    def test_tipo_desactivado_no_autentica_ni_envia(self):
        cuerpo = _correo_aviso_html('QA', ['QA'], 'Abrir', 'https://example.invalid', tipo_correo='portal_codigo')
        with self.transporte(ConfiguracionTipoCorreo('portal_codigo', habilitado=False)) as (cliente, token, _):
            self.assertFalse(asyncio.run(graph_mail.send_mail(['qa@example.invalid'], 'QA', cuerpo)))
        token.assert_not_called()
        cliente.post.assert_not_called()

    def test_html_completo_heredado_tambien_admite_configuracion_individual(self):
        cuerpo = '<!doctype html><html><body><p>Contenido heredado 123456</p><a href="https://example.invalid/orden">Abrir orden</a></body></html>'
        html = PREDETERMINADA.replace('Activos Mineros S.A.C.', 'Diseño específico QA')
        with self.transporte(ConfiguracionTipoCorreo('orden_proveedor', True, html, 'QA __ASUNTO__')) as (cliente, _, _):
            self.assertTrue(asyncio.run(graph_mail.send_mail(['qa@example.invalid'], 'Orden original', cuerpo,
                                                           tipo_correo='orden_proveedor')))
        mensaje = cliente.post.call_args.kwargs['json']['message']
        self.assertEqual(mensaje['subject'], 'QA Orden original')
        self.assertIn('Contenido heredado 123456', mensaje['body']['content'])
        self.assertIn('Diseño específico QA', mensaje['body']['content'])
        self.assertEqual(mensaje['body']['content'].lower().count('<html'), 1)

    def test_hereda_el_diseno_global_en_la_entrega(self):
        cuerpo = _correo_aviso_html('QA', ['Contenido QA'], 'Abrir', 'https://example.invalid', tipo_correo='tdr_revision')
        general = ConfiguracionCorreo(True, PREDETERMINADA.replace('Activos Mineros S.A.C.', 'Global QA'), 2)
        with self.transporte(ConfiguracionTipoCorreo('tdr_revision'), general) as (cliente, _, _):
            self.assertTrue(asyncio.run(graph_mail.send_mail(['qa@example.invalid'], 'QA', cuerpo)))
        self.assertIn('Global QA', cliente.post.call_args.kwargs['json']['message']['body']['content'])

    def test_cola_conserva_valores_y_aplica_configuracion_del_evento(self):
        autor = self.usuario('USUARIO')
        tdr = self.tdr(autor)
        cuerpo = _correo_aviso_html('Revisión QA', ['Información que se conserva 123456'], 'Abrir',
            'https://example.invalid/documento', contacto=('Persona QA', 'contacto@example.invalid'), tipo_correo='tdr_revision')
        dt.encolar_aviso(self.db, tdr, 'revision-USUARIO', 'Revisión QA', usuario_id=autor.id, cuerpo_html=cuerpo)
        self.db.commit()
        config = ConfiguracionTipoCorreo('tdr_revision', True, PREDETERMINADA.replace('Activos Mineros S.A.C.', 'Evento en cola QA'))
        with self.transporte(config) as (cliente, _, _):
            anyio.run(anyio.to_thread.run_sync, dt.procesar_avisos)
        mensaje = cliente.post.call_args.kwargs['json']['message']
        self.assertIn('Información que se conserva 123456', mensaje['body']['content'])
        self.assertIn('Evento en cola QA', mensaje['body']['content'])
        self.assertEqual(mensaje['replyTo'][0]['emailAddress']['address'], 'contacto@example.invalid')
        self.assertTrue(mensaje['attachments'])
        self.assertEqual(self.db.query(TdrAviso).filter_by(tdr_id=tdr.id).one().estado, 'ENVIADO')

    def test_cola_omite_tipo_desactivado_sin_consumir_reintentos(self):
        autor = self.usuario('USUARIO')
        tdr = self.tdr(autor)
        dt.encolar_aviso(self.db, tdr, 'observado', 'Corrección QA', usuario_id=autor.id)
        self.db.commit()
        with self.transporte(ConfiguracionTipoCorreo('tdr_observado', habilitado=False)) as (cliente, _, _):
            dt.procesar_avisos()
        self.db.expire_all()
        aviso = self.db.query(TdrAviso).filter_by(tdr_id=tdr.id).one()
        self.assertEqual((aviso.estado, aviso.intentos), ('OMITIDO', 0))
        cliente.post.assert_not_called()

    def test_fallo_de_lectura_de_configuracion_no_omite_definitivamente_el_aviso(self):
        autor = self.usuario('USUARIO')
        tdr = self.tdr(autor)
        dt.encolar_aviso(self.db, tdr, 'observado', 'Corrección QA', usuario_id=autor.id)
        self.db.commit()
        config = ConfiguracionTipoCorreo('tdr_observado', habilitado=False, disponible=False)
        with self.transporte(config):
            dt.procesar_avisos()
        self.db.expire_all()
        aviso = self.db.query(TdrAviso).filter_by(tdr_id=tdr.id).one()
        self.assertEqual((aviso.estado, aviso.intentos), ('PENDIENTE', 0))

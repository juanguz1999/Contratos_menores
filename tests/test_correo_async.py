"""La generación de HTML no consulta SQL; Graph aplica la versión vigente fuera del event loop."""
import asyncio
from unittest.mock import AsyncMock, patch
import httpx
from _qa_datos import BaseQA
from app.domain.plantilla_correo import ConfiguracionCorreo
from app.repositories import correos_config as repo
from app.routes.web.evaluacion import _correo_aviso_html
from app.services.configuracion_correos import PREDETERMINADA


class CorreoAsincrono(BaseQA):
    def test_generar_html_en_ruta_async_no_consulta_la_base_con_cache_fria(self):
        async def generar():
            return _correo_aviso_html('Aviso QA', ['Contenido QA'], 'Abrir', 'https://example.invalid/qa')

        with patch.object(repo, '_cache', None), \
             patch.object(repo, 'vigente', side_effect=AssertionError('No debe consultar SQL')) as consulta:
            aviso = asyncio.run(generar())
        self.assertIn('Contenido QA', aviso)
        self.assertTrue(aviso.valores_plantilla)
        consulta.assert_not_called()

    def test_graph_aplica_plantilla_actual_y_conserva_reply_to_y_logo(self):
        from app.integrations import graph_mail
        original = next(valor for obj, nombre, valor in self._parches if obj is graph_mail and nombre == 'send_mail')
        with patch.object(repo, '_cache', None):
            cuerpo = _correo_aviso_html('Aviso QA', ['Contenido conservado'], 'Abrir',
                'https://example.invalid/qa', contacto=('Persona QA', 'qa@example.invalid'))
        cliente = AsyncMock()
        cliente.__aenter__.return_value = cliente
        cliente.post.return_value = httpx.Response(202)
        html = PREDETERMINADA.replace('Activos Mineros S.A.C.', 'Identidad actualizada QA')
        with patch.object(repo, 'vigente', return_value=ConfiguracionCorreo(True, html, 3)), \
             patch.object(graph_mail.cfg(), 'graph_mail_enabled', True), \
             patch.object(graph_mail.cfg(), 'graph_mail_sender_email', 'sistema@example.invalid'), \
             patch.object(graph_mail, 'acquire_app_token', new_callable=AsyncMock, return_value='qa-token-sintetico'), \
             patch.object(graph_mail.httpx, 'AsyncClient', return_value=cliente):
            self.assertTrue(asyncio.run(original(['destino@example.invalid'], 'Aviso QA', cuerpo,
                                                 copias=['copia@example.invalid'])))
        mensaje = cliente.post.call_args.kwargs['json']['message']
        self.assertIn('Identidad actualizada QA', mensaje['body']['content'])
        self.assertIn('Contenido conservado', mensaje['body']['content'])
        self.assertEqual(mensaje['replyTo'], [{'emailAddress': {'address': 'qa@example.invalid'}}])
        self.assertEqual(mensaje['ccRecipients'], [{'emailAddress': {'address': 'copia@example.invalid'}}])
        self.assertTrue(mensaje['attachments'])

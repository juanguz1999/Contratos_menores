"""Un código desactivado o no entregado no debe anunciarse como enviado ni bloquear el reintento."""
from unittest.mock import AsyncMock, patch
from uuid import uuid4
from _qa_datos import BaseQA
from app.models import ParticipanteExpediente, Proveedor
from app.integrations import graph_mail


class CorreoPortal(BaseQA):
    def test_guardar_borrador_con_monto_y_pdf(self):
        from _base import PDF_MINIMO
        from app.routes import portal

        autor = self.usuario('USUARIO')
        expediente = self.expediente(autor, estado='PENDIENTE_EVALUACION')
        proveedor = Proveedor(razon_social='Proveedor QA', numero_documento=uuid4().hex[:20],
                              correo='proveedor@example.invalid')
        self.db.add(proveedor)
        self.db.flush()
        participacion = ParticipanteExpediente(
            expediente_id=expediente.id, proveedor_id=proveedor.id,
            registrado_por_id=autor.id, estado='INVITADO', token_portal=uuid4().hex,
        )
        self.db.add(participacion)
        self.db.commit()
        client = self.cliente(autor.correo)
        with patch.object(portal, '_sesion', return_value=True), \
             patch.object(portal, 'get_requirement_detail', return_value={}):
            respuesta = client.post(
                f'/postor/{participacion.token_portal}/cotizacion',
                data={'monto_cotizado': '29800', 'moneda': 'PEN'},
                files={'file': ('cotizacion-prueba.pdf', PDF_MINIMO, 'application/pdf')},
                follow_redirects=False,
            )
            pagina = client.get(f'/postor/{participacion.token_portal}')
        self.assertEqual(respuesta.status_code, 303)
        self.assertEqual(respuesta.headers['location'], f'/postor/{participacion.token_portal}#cotizacion')
        self.assertIn('>Guardar cotización</button>', pagina.text)
        self.assertNotIn('Guardar borrador', pagina.text)
        self.assertGreater(pagina.text.index('cotizacion-prueba.pdf'), pagina.text.index('id="portal-pdf"'))
        self.db.refresh(participacion)
        self.assertEqual(participacion.monto_cotizado, 29800)
        self.assertEqual(participacion.moneda_cotizacion, 'PEN')

    def test_formatos_referenciales_se_descargan_solo_con_sesion_portal(self):
        from app.routes import portal

        autor = self.usuario('USUARIO')
        expediente = self.expediente(autor, estado='PENDIENTE_EVALUACION')
        proveedor = Proveedor(razon_social='Proveedor QA', numero_documento=uuid4().hex[:20],
                              correo='proveedor@example.invalid')
        self.db.add(proveedor)
        self.db.flush()
        participacion = ParticipanteExpediente(
            expediente_id=expediente.id, proveedor_id=proveedor.id,
            registrado_por_id=autor.id, estado='INVITADO', token_portal=uuid4().hex,
        )
        self.db.add(participacion)
        self.db.commit()
        client = self.cliente(autor.correo)
        ruta = f'/postor/{participacion.token_portal}/formatos/modelo-cotizacion'

        sin_sesion = client.get(ruta, follow_redirects=False)
        self.assertEqual(sin_sesion.status_code, 303)
        self.assertEqual(sin_sesion.headers['location'], f'/postor/{participacion.token_portal}')

        with patch.object(portal, '_sesion', return_value=True), \
             patch.object(portal, 'get_requirement_detail', return_value={}):
            pagina = client.get(f'/postor/{participacion.token_portal}')
            self.assertEqual(pagina.status_code, 200)
            for formato_id in portal._FORMATOS_COTIZACION:
                self.assertIn(f'/postor/{participacion.token_portal}/formatos/{formato_id}', pagina.text)
                descarga = client.get(
                    f'/postor/{participacion.token_portal}/formatos/{formato_id}'
                )
                self.assertEqual(descarga.status_code, 200)
                self.assertIn('attachment', descarga.headers['content-disposition'].lower())
                self.assertTrue(descarga.content.startswith(b'PK'))

    def test_fallo_no_anuncia_envio_y_permite_solicitar_otro_codigo(self):
        autor = self.usuario('USUARIO')
        expediente = self.expediente(autor, estado='COTIZANDO')
        proveedor = Proveedor(razon_social='Proveedor QA', numero_documento=uuid4().hex[:20],
                              correo='proveedor@example.invalid')
        self.db.add(proveedor)
        self.db.flush()
        participacion = ParticipanteExpediente(expediente_id=expediente.id, proveedor_id=proveedor.id,
            registrado_por_id=autor.id, estado='INVITADO', token_portal=uuid4().hex)
        self.db.add(participacion)
        self.db.commit()
        client = self.cliente(autor.correo)
        ruta = f'/postor/{participacion.token_portal}/codigo'
        with patch.object(graph_mail, 'send_mail', new_callable=AsyncMock, return_value=False):
            respuesta = client.post(ruta, data={'correo': proveedor.correo})
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('No se pudo enviar el código', respuesta.text)
        self.assertNotIn('Le enviamos un código de 6 dígitos', respuesta.text)
        self.db.refresh(participacion)
        self.assertIsNone(participacion.codigo_portal_enviado_en)
        self.assertIsNone(participacion.codigo_portal_hash)
        with patch.object(graph_mail, 'send_mail', new_callable=AsyncMock, return_value=True) as enviar:
            segundo = client.post(ruta, data={'correo': proveedor.correo})
        self.assertEqual(segundo.status_code, 200)
        enviar.assert_awaited_once()
        self.assertIn('Le enviamos un código de 6 dígitos', segundo.text)

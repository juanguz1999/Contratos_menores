"""Un código desactivado o no entregado no debe anunciarse como enviado ni bloquear el reintento."""
from unittest.mock import AsyncMock, patch
from uuid import uuid4
from _qa_datos import BaseQA
from app.models import ParticipanteExpediente, Proveedor
from app.integrations import graph_mail


class CorreoPortal(BaseQA):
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

"""La comprobación previa distingue directorio y participación sin modificar datos."""
from unittest.mock import patch

from _qa_datos import BaseQA
from app.models import ParticipanteExpediente, Proveedor


class AvisoProveedor(BaseQA):
    def setUp(self):
        super().setUp()
        self.analista = self.usuario('ANALISTA_COMPRAS')
        self.otro = self.usuario('ANALISTA_COMPRAS')
        self.admin = self.usuario('ADMINISTRADOR')
        self.expediente_actual = self.expediente(self.analista, analista=self.analista)
        self.proveedor = Proveedor(razon_social='Empresa existente QA', numero_documento='20987654321',
            tipo_documento='RUC', correo='contacto@example.com', activo=True)
        self.db.add(self.proveedor)
        self.db.commit()
        self.url = f'/api/expedientes/{self.expediente_actual.id}/proveedores/coincidencia'

    def test_ruc_nuevo_y_directorio_sin_exponer_contactos(self):
        cliente = self.cliente(self.analista.correo)
        with patch('app.routes.web.expediente._consultar_ruc', side_effect=AssertionError('No debe consultar servicios externos')):
            nuevo = cliente.post(self.url, json={'ruc': '20888888888'})
            existente = cliente.post(self.url, json={'ruc': self.proveedor.numero_documento})
        self.assertEqual(nuevo.status_code, 200)
        self.assertEqual(nuevo.json()['estado'], 'NUEVO')
        self.assertEqual(existente.status_code, 200)
        self.assertEqual(existente.json(), {'estado': 'DIRECTORIO', 'razon_social': 'Empresa existente QA',
            'participante_id': None, 'activo': True})
        self.assertEqual(existente.headers['cache-control'], 'no-store')
        self.assertEqual(self.sql('SELECT COUNT(*) FROM cm.ParticipanteExpediente WHERE ExpedienteId=:id',
            id=self.expediente_actual.id).scalar(), 0)

    def test_proveedor_del_expediente_y_administrador(self):
        participante = ParticipanteExpediente(expediente_id=self.expediente_actual.id,
            proveedor_id=self.proveedor.id, estado='REGISTRADO', registrado_por_id=self.analista.id)
        self.db.add(participante)
        self.db.commit()
        for actor in (self.analista, self.admin):
            respuesta = self.cliente(actor.correo).post(self.url, json={'ruc': self.proveedor.numero_documento})
            self.assertEqual(respuesta.status_code, 200)
            self.assertEqual(respuesta.json()['estado'], 'EXPEDIENTE')
            self.assertEqual(respuesta.json()['participante_id'], participante.id)

    def test_no_confunde_participacion_en_otro_expediente(self):
        otro_expediente = self.expediente(self.otro, analista=self.otro)
        self.db.add(ParticipanteExpediente(expediente_id=otro_expediente.id, proveedor_id=self.proveedor.id,
            estado='REGISTRADO', registrado_por_id=self.otro.id))
        self.db.commit()
        respuesta = self.cliente(self.analista.correo).post(self.url, json={'ruc': self.proveedor.numero_documento})
        self.assertEqual(respuesta.json()['estado'], 'DIRECTORIO')
        self.assertIsNone(respuesta.json()['participante_id'])

    def test_autorizacion_validacion_y_expediente_inexistente(self):
        self.assertEqual(self.cliente(self.otro.correo).post(self.url,
            json={'ruc': self.proveedor.numero_documento}).status_code, 403)
        cliente = self.cliente(self.analista.correo)
        for ruc in ('123', 'abcdefghi12', '２０９８７６５４３２１'):
            self.assertEqual(cliente.post(self.url, json={'ruc': ruc}).status_code, 422)
        self.assertEqual(cliente.post('/api/expedientes/9223372036854775807/proveedores/coincidencia',
            json={'ruc': self.proveedor.numero_documento}).status_code, 404)

    def test_inactivo_se_informa_sin_reactivar(self):
        self.proveedor.activo = False
        self.db.commit()
        respuesta = self.cliente(self.analista.correo).post(self.url, json={'ruc': self.proveedor.numero_documento})
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(respuesta.json()['activo'])
        self.db.refresh(self.proveedor)
        self.assertFalse(self.proveedor.activo)

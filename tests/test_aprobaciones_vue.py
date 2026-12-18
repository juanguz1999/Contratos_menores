"""La bandeja Vue recibe únicamente las decisiones autorizadas del servidor."""
import html
import json
import re
from urllib.parse import parse_qs, urlsplit

from _qa_datos import BaseQA
from app.models import ConfiguracionAprobacionPaso


class AprobacionesVue(BaseQA):
    def setUp(self):
        super().setUp()
        self.aprobador = self.usuario(['GERENTE_GENERAL', 'ANALISTA_COMPRAS'], 'Aprobador QA')
        self.analista = self.usuario('ANALISTA_COMPRAS', 'Analista QA')
        self.autor = self.usuario('USUARIO', 'Autor QA')
        self.db.query(ConfiguracionAprobacionPaso).delete(synchronize_session=False)
        self.db.add_all([ConfiguracionAprobacionPaso(orden=1, rol='GERENTE_GENERAL'),
                         ConfiguracionAprobacionPaso(orden=2, rol='CONTABILIDAD')])
        self.db.commit()
        self.pendiente = self.expediente(self.autor, 'PENDIENTE_APROBACION', self.analista)
        self.propio = self.expediente(self.autor, 'PENDIENTE_APROBACION', self.aprobador)
        self.cerrado = self.expediente(self.autor, 'CANCELADO', self.analista)

    def state(self, usuario):
        pagina = self.cliente(usuario.correo).get('/aprobaciones')
        self.assertEqual(pagina.status_code, 200)
        nodo = re.search(r'id="ap-vue-root" data-state=\'([^\']+)\'', pagina.text)
        self.assertIsNotNone(nodo)
        return pagina, json.loads(html.unescape(nodo.group(1)))

    def test_vista_unica_vue_conserva_permiso_y_aviso_de_expedientes_propios(self):
        pagina, state = self.state(self.aprobador)
        ids = {item['id'] for item in state['items']}
        self.assertIn(self.pendiente.id, ids)
        self.assertNotIn(self.propio.id, ids)
        self.assertNotIn(self.cerrado.id, ids)
        self.assertIn(self.propio.id, {item['id'] for item in state['propios']})
        item = next(item for item in state['items'] if item['id'] == self.pendiente.id)
        self.assertEqual(item['nivel'], 1)
        self.assertEqual(item['niveles'], 2)
        self.assertEqual(item['analista'], self.analista.nombre_completo)
        self.assertIn('/static/vue/aprobaciones.css?', pagina.text)
        self.assertIn('aria-busy="true"', pagina.text)
        self.assertNotIn('ap-jinja-fallback', pagina.text)
        self.assertNotIn('id="ap-vue-root" hidden', pagina.text)

    def test_usuario_sin_turno_no_recibe_expedientes_pendientes_de_otro_aprobador(self):
        _, state = self.state(self.autor)
        self.assertNotIn(self.pendiente.id, {item['id'] for item in state['items']})
        self.assertNotIn(self.propio.id, {item['id'] for item in state['items']})

    def test_sin_sesion_redirige_al_inicio_de_sesion(self):
        response = self.cliente(None).get('/aprobaciones', follow_redirects=False)
        self.assertEqual(response.status_code, 303)
        location = urlsplit(response.headers['location'])
        self.assertEqual(location.path, '/login')
        self.assertEqual(parse_qs(location.query).get('next'), ['/aprobaciones'])

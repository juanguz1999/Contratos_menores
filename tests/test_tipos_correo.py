"""Cobertura por evento, aislamiento de configuraciones y entrega sin correo real."""
import ast
import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, patch
import httpx
from _qa_datos import BaseQA
from app.domain.tipos_correo import TIPOS, POR_CODIGO, ConfiguracionTipoCorreo, desde_clave
from app.models import VersionTipoCorreoSistema
from app.repositories import tipos_correo as repo
from app.services.configuracion_correos import PREDETERMINADA
from app.routes.web.evaluacion import _correo_aviso_html


class TiposCorreo(BaseQA):
    def setUp(self):
        super().setUp()
        self.admin = self.usuario('ADMINISTRADOR')
        self.normal = self.usuario('USUARIO')
        self.client = self.cliente(self.admin.correo)

    def datos(self, **extra):
        datos = dict(html=PREDETERMINADA.replace('Activos Mineros S.A.C.', 'Identidad por evento QA'),
            asunto='AMSAC QA · __ASUNTO__', habilitado=True, hereda=False,
            version=0, motivo='Configuración individual de prueba')
        datos.update(extra)
        return datos

    def test_catalogo_y_todas_las_pantallas_por_tipo(self):
        pagina = self.client.get('/admin/correos')
        self.assertEqual({t['codigo'] for t in pagina.context['estado']['tipos']}, set(POR_CODIGO))
        self.assertEqual(len(TIPOS), len(POR_CODIGO))
        for tipo in TIPOS:
            with self.subTest(tipo=tipo.codigo):
                respuesta = self.client.get(f'/admin/correos/tipos/{tipo.codigo}')
                self.assertEqual(respuesta.status_code, 200, respuesta.text)
                self.assertEqual(respuesta.json()['codigo'], tipo.codigo)
                self.assertTrue(respuesta.json()['hereda'])
                self.assertEqual(respuesta.json()['asunto'], '__ASUNTO__')

    def test_cambiar_un_evento_no_modifica_otro_ni_el_global(self):
        guardar = self.client.post('/admin/correos/tipos/portal_codigo', json=self.datos(habilitado=False))
        self.assertEqual(guardar.status_code, 200, guardar.text)
        self.assertFalse(guardar.json()['habilitado'])
        self.assertEqual(guardar.json()['version'], 1)
        otro = self.client.get('/admin/correos/tipos/tdr_revision').json()
        general = self.client.get('/admin/correos/configuracion').json()
        self.assertTrue(otro['habilitado'])
        self.assertEqual(otro['version'], 0)
        self.assertEqual(general['version'], 0)
        self.assertTrue(general['habilitado'])

    def test_versiones_independientes_y_conflictos_por_evento(self):
        datos = self.datos()
        uno = self.client.post('/admin/correos/tipos/tdr_revision', json=datos)
        self.assertEqual(uno.status_code, 200)
        self.assertEqual(self.client.post('/admin/correos/tipos/tdr_revision', json=datos).status_code, 409)
        self.assertEqual(self.client.post('/admin/correos/tipos/portal_codigo', json=datos).status_code, 200)
        version = self.client.get('/admin/correos/tipos/tdr_revision/versiones/1')
        self.assertEqual(version.json()['codigo'], 'tdr_revision')
        self.assertEqual(self.client.get('/admin/correos/tipos/orden_firma/versiones/1').status_code, 404)
        self.assertEqual(self.db.query(VersionTipoCorreoSistema).count(), 2)

    def test_solo_admin_puede_configurar_cada_tipo(self):
        client = self.cliente(self.normal.correo)
        for ruta in ('/admin/correos/tipos/portal_codigo', '/admin/correos/tipos/portal_codigo/versiones/1'):
            self.assertEqual(client.get(ruta).status_code, 403)
        self.assertEqual(client.post('/admin/correos/tipos/portal_codigo', json=self.datos()).status_code, 403)
        self.assertEqual(client.post('/admin/correos/tipos/portal_codigo/previsualizar', json={
            'html': PREDETERMINADA, 'asunto': '__ASUNTO__'}).status_code, 403)

    def test_herencia_y_previsualizacion_con_codigo_ficticio(self):
        respuesta = self.client.post('/admin/correos/tipos/portal_codigo', json=self.datos(hereda=True))
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.json()['hereda'])
        self.assertEqual(repo.leer(self.db, 'portal_codigo').html, '')
        vista = self.client.post('/admin/correos/tipos/portal_codigo/previsualizar', json={
            'html': PREDETERMINADA, 'asunto': 'QA __ASUNTO__'})
        self.assertEqual(vista.status_code, 200)
        self.assertIn('123456', vista.json()['html'])
        self.assertIn('Código de acceso', vista.json()['asunto'])
        self.assertEqual(self.correos, [])

    def test_no_acepta_asuntos_sin_datos_ni_html_ejecutable(self):
        for datos in (self.datos(asunto='Sin el marcador'), self.datos(asunto='QA\r\n__ASUNTO__'),
                      self.datos(html=PREDETERMINADA+'<script>x</script>'), self.datos(html='')):
            self.assertEqual(self.client.post('/admin/correos/tipos/portal_codigo', json=datos,
                                             headers={'Accept': 'application/json'}).status_code, 422)
        self.assertEqual(repo.leer(self.db, 'portal_codigo').version, 0)

    def test_global_desactivado_es_visible_en_la_configuracion_individual(self):
        from app.services import configuracion_correos
        configuracion_correos.guardar(self.db, self.admin, PREDETERMINADA, False, 0, 'Pausa global de prueba')
        tipo = self.client.get('/admin/correos/tipos/tdr_revision').json()
        self.assertFalse(tipo['global_habilitado'])
        self.assertTrue(tipo['habilitado'])


class InventarioCorreos(BaseQA):
    def test_todos_los_productores_html_declaran_un_tipo_valido(self):
        raiz = Path(__file__).resolve().parents[1] / 'app'
        productores = []
        for ruta in raiz.rglob('*.py'):
            if any('backup' in parte.lower() or 'respaldo' in parte.lower() for parte in ruta.parts):
                continue
            arbol = ast.parse(ruta.read_text(encoding='utf-8-sig'))
            for nodo in ast.walk(arbol):
                if not isinstance(nodo, ast.Call):
                    continue
                nombre = getattr(nodo.func, 'id', getattr(nodo.func, 'attr', ''))
                if nombre != '_correo_aviso_html':
                    continue
                argumento = next((k.value for k in nodo.keywords if k.arg == 'tipo_correo'), None)
                self.assertIsNotNone(argumento, f'{ruta.name}:{nodo.lineno} no identifica el correo')
                for valor in ast.walk(argumento):
                    if isinstance(valor, ast.Constant) and isinstance(valor.value, str):
                        self.assertIn(valor.value, POR_CODIGO)
                productores.append((ruta.name, nodo.lineno))
        self.assertGreaterEqual(len(productores), 28)

    def test_avisos_en_cola_anteriores_tambien_se_clasifican(self):
        ejemplos = {'tdr:1:v1:e1:revision-SSOMA': 'tdr_revision', 'tdr:1:v1:e1:observado': 'tdr_observado',
            'tdr:1:v1:e1:firma': 'tdr_firma', 'ssoma:os:1': 'orden_ssoma',
            'tdr:1:v1:e1:ruta-2-SSOMA': 'tdr_ruta', 'tdr:1:v1:e1:jefe-admin-2-4': 'tdr_jefe',
            'tdr:1:v1:e1:anexos-confirmados': 'tdr_anexos_confirmados',
            'tdr:1:v1:e1:documentos-opcionales-pendientes': 'tdr_documentos_pendientes'}
        for clave, esperado in ejemplos.items():
            self.assertEqual(desde_clave(clave), esperado)

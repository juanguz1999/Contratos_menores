"""IA del editor: HTTP y proveedor simulados, sin PDF ni correo."""
import json
import unittest
from unittest.mock import patch, AsyncMock
from types import SimpleNamespace
import test_documentos_tecnicos as fixture
from app.services import editor_documentos_ia as ai

class EditorIA(unittest.TestCase):
    def setUp(self):
        self.f=fixture.FlujoHTTP();self.f.setUp()
        self.settings=patch.object(ai,'cfg',return_value=SimpleNamespace(groq_enabled=True,groq_api_key='solo-prueba',tdr_ia_max_tokens=4096));self.settings.start()
        self.proveedor=patch.object(ai.groq_ai,'generar_contenido_json',new_callable=AsyncMock);self.mock=self.proveedor.start()
    def tearDown(self):
        self.proveedor.stop();self.settings.stop();self.f.tearDown()
    def payload(self,tipo='TDR',paso='objeto'):
        datos={k:'Contenido de prueba '+k for k in ai.GENERALES}
        datos[ai.pt.campo_plazo_total(tipo)]='30'
        return {'tipo':tipo,'paso':paso,'datos':datos}
    def pedir(self,p):return self.f.client.post('/documentos-tecnicos/ia/completar',json=p,headers={'Accept':'application/json'})
    def test_datos_generales_solo_requeridos_para_ia(self):
        p=self.payload();p['datos']['objetivo']='';r=self.pedir(p)
        self.assertEqual(r.status_code,422);self.assertIn('objetivo',r.json()['campos']);self.mock.assert_not_awaited()
        p=self.payload('EETT');p['datos']['plazo']='';r=self.pedir(p)
        self.assertEqual(r.status_code,422);self.assertIn('plazo',r.json()['campos']);self.mock.assert_not_awaited()
    def test_tipos_y_pasos_y_conservacion(self):
        for tipo in ('TDR','EETT'):
            for paso in ai.PASOS:
                with self.subTest(tipo=tipo,paso=paso):
                    claves=ai.claves_paso(tipo,paso);texto=next(k for k in claves if k not in ai.pt.TABLAS and k not in ai.pt.NUMERICOS)
                    self.mock.return_value={'resultado':{texto:'Propuesta técnica', 'denominacion':'NO CAMBIAR','referidos_motivo':'NO TOCAR','fuente_financiamiento':'NO INVENTAR'}}
                    p=self.payload(tipo,paso);r=self.pedir(p);self.assertEqual(r.status_code,200,r.text)
                    self.assertEqual(r.json()['campos'],{texto:'Propuesta técnica'})
                    p['datos'][texto]='Redacción del usuario';r=self.pedir(p);self.assertNotIn(texto,r.json()['campos'])
    def test_tablas_se_validan(self):
        self.mock.return_value={'resultado':{'descripcion_servicio_items':[['1','2','Mantenimiento']], 'actividades':'Inspeccionar los componentes'}}
        r=self.pedir(self.payload());self.assertEqual(r.json()['campos']['descripcion_servicio_items'],[['1','2','Mantenimiento']])
        self.mock.return_value={'resultado':{'descripcion_servicio_items':[['1','-2','Invalido']]}}
        self.assertEqual(self.pedir(self.payload()).json()['campos'],{})
    def test_entregables_respetan_plazo_total(self):
        self.mock.return_value={'resultado':{'entregables_descripcion':[['1','Informe','Resultados','30']]}}
        r=self.pedir(self.payload('TDR','entrega'));self.assertIn('entregables_descripcion',r.json()['campos'])
        self.mock.return_value={'resultado':{'entregables_descripcion':[['1','Informe','Resultados','31']]}}
        r=self.pedir(self.payload('TDR','entrega'));self.assertNotIn('entregables_descripcion',r.json()['campos'])
    def test_no_ia_en_referidos_ni_paso_invalido(self):
        for paso in ('inicio','expediente','envio','otro'):
            self.assertEqual(self.pedir(self.payload(paso=paso)).status_code,422)
        self.mock.assert_not_awaited()
    def test_error_del_proveedor_no_expone_secretos(self):
        self.mock.side_effect=RuntimeError('secreto-de-prueba')
        r=self.pedir(self.payload());self.assertEqual(r.status_code,503);self.assertNotIn('secreto',r.text)
    def test_permiso_requerido(self):
        with patch('app.routes.documentos_tecnicos.puede_editar',return_value=False):
            self.assertEqual(self.pedir(self.payload()).status_code,403)
        self.mock.assert_not_awaited()
    def test_contexto_y_limite_de_tamano(self):
        p=self.payload();p['datos']['denominacion']='x'*501
        self.assertEqual(self.pedir(p).status_code,422)
        p=self.payload();p['extra']='x'*180001
        self.assertEqual(self.pedir(p).status_code,413)
    def test_no_guarda_documentos(self):
        from sqlalchemy import select,func
        from app.models import TdrFirmado
        self.mock.return_value={'resultado':{'actividades':'Propuesta editable'}}
        self.assertEqual(self.pedir(self.payload()).status_code,200)
        self.assertEqual(self.f.db.scalar(select(func.count()).select_from(TdrFirmado)),0)
    def test_numerico_y_eett(self):
        self.mock.return_value={'resultado':{'plazo_conformidad':30,'actividades':'Solo TDR'}}
        r=self.pedir(self.payload('EETT','entrega'));self.assertEqual(r.json()['campos'],{'plazo_conformidad':'30'})

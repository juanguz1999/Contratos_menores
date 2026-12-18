"""Las vistas entregan el origen guardado, sin consultar ni inferir otro actual."""

import html
import json
import re

from _qa_datos import BaseQA
from app.integrations import graph_directory


class OrganizacionCreadoresVista(BaseQA):
    def setUp(self):
        super().setUp()
        self.autor = self.usuario("USUARIO", "Creador original QA")
        self.admin = self.usuario("ADMINISTRADOR", "Administrador visitante QA")
        self.cliente_admin = self.cliente(self.admin.correo)

    def _estado(self, pagina, identificador):
        self.assertEqual(pagina.status_code, 200)
        nodo = re.search(rf'id="{identificador}" data-state=([\'\"])(.*?)\1', pagina.text, re.S)
        self.assertIsNotNone(nodo, f"Falta el bloque visible {identificador}")
        return json.loads(html.unescape(nodo.group(2)))

    def _guardar_origen(self, documento):
        documento.creador_gerencia = "Gerencia de Ingeniería QA"
        documento.creador_area = "Departamento de Proyectos QA"
        self.db.commit()

    def test_cabecera_expediente_muestra_creador_y_su_organizacion_historica(self):
        expediente = self.expediente(self.autor)
        self._guardar_origen(expediente)

        def no_consultar(correo):
            raise AssertionError("Mostrar el origen no debe consultar Graph")

        self.parchar(graph_directory, "perfil_de", no_consultar)
        pagina = self.cliente_admin.get(f"/expedientes/{expediente.id}")
        origen = self._estado(pagina, "expediente-creador-vue")
        cabecera = self._estado(pagina, "expediente-cabecera-vue")
        self.assertEqual(cabecera["code"], expediente.codigo)
        self.assertEqual(cabecera["number"], expediente.requisicion_numero)
        self.assertTrue(cabecera["statusLabel"])
        self.assertTrue(cabecera["area"])
        self.assertLess(pagina.text.index('id="expediente-cabecera-vue"'),
                        pagina.text.index('id="expediente-creador-vue"'))
        self.assertIn('/static/vue/OrganizacionCreador.css?', pagina.text)
        self.assertEqual(origen, {"nombre": self.autor.nombre_completo,
                                  "gerencia": "Gerencia de Ingeniería QA", "area": "Departamento de Proyectos QA"})
        self.assertLess(pagina.text.index('id="expediente-creador-vue"'),
                        pagina.text.index('id="expediente-tabs-vue"'))

    def test_tdr_eett_elaborados_y_subidos_entregan_el_mismo_origen(self):
        for tipo in ("TDR", "EETT"):
            for elaborado in (False, True):
                with self.subTest(tipo=tipo, elaborado=elaborado):
                    tdr = self.tdr(self.autor)
                    tdr.tipo_documento = tipo
                    tdr.datos_json = "{}" if elaborado else None
                    self._guardar_origen(tdr)
                    ruta = f"/documentos-tecnicos/{tdr.id}" if elaborado else f"/tdr-eett/{tdr.id}"
                    pagina = self.cliente_admin.get(ruta)
                    self.assertIn('/static/vue/OrganizacionCreador.css?', pagina.text)
                    if elaborado:
                        origen = self._estado(pagina, "documento-detalle-vue")["creador"]
                    else:
                        origen = self._estado(pagina, "tdr-creador-vue")
                    self.assertEqual(origen["nombre"], self.autor.nombre_completo)
                    self.assertEqual(origen["gerencia"], "Gerencia de Ingeniería QA")
                    self.assertEqual(origen["area"], "Departamento de Proyectos QA")

    def test_sin_origen_historico_no_se_muestra_el_area_del_tramite_como_del_creador(self):
        expediente = self.expediente(self.autor)
        tdr = self.tdr(self.autor)
        tdr.area_usuaria = "Gerencia General"
        self.db.commit()
        pagina = self.cliente_admin.get(f"/expedientes/{expediente.id}")
        origen = self._estado(pagina, "expediente-creador-vue")
        self.assertIsNone(origen["gerencia"])
        self.assertIsNone(origen["area"])
        pagina = self.cliente_admin.get(f"/tdr-eett/{tdr.id}")
        origen = self._estado(pagina, "tdr-creador-vue")
        self.assertIsNone(origen["gerencia"])
        self.assertIsNone(origen["area"])

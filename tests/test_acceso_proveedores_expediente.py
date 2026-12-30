"""El apartado y sus operaciones usan rol y asignación del expediente."""
import html
import json
import re
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch

from _qa_datos import BaseQA
from app.services import expedientes_area, organizacion_creadores


class AccesoProveedores(BaseQA):
    def setUp(self):
        super().setUp()
        self.admin = self.usuario('ADMINISTRADOR')
        self.analista = self.usuario('ANALISTA_COMPRAS')
        self.otro = self.usuario('ANALISTA_COMPRAS')
        self.area = self.usuario('USUARIO')
        self.gerente = self.usuario('GERENTE_GENERAL')
        self.expediente_actual = self.expediente(self.area, analista=self.analista)
        self.expediente_actual.creador_area = 'DTIC'
        self.db.commit()
        self.parchar(organizacion_creadores, 'consultar',
            lambda usuario: organizacion_creadores.OrganizacionCreador('GAF', 'DTIC'))

    def test_solo_administrador_y_analista_asignado_ven_la_pestana(self):
        for actor, permitido in ((self.admin, True), (self.analista, True),
                                  (self.otro, False), (self.area, False), (self.gerente, False)):
            with self.subTest(permitido=permitido, usuario=actor.id):
                respuesta = self.cliente(actor.correo).get(f'/expedientes/{self.expediente_actual.id}')
                self.assertEqual(respuesta.status_code, 200)
                self.assertEqual('id="tab-proveedores"' in respuesta.text, permitido)
                self.assertEqual('id="tab-cotizacion"' in respuesta.text, permitido)
                self.assertEqual('id="seccion-proveedores"' in respuesta.text, permitido)
                self.assertEqual('id="seccion-cotizacion"' in respuesta.text, permitido)
                estado = re.search(r'id="expediente-tabs-vue" data-state="([^"]+)"', respuesta.text)
                datos = json.loads(html.unescape(estado.group(1)))
                self.assertEqual(any(t['key'] == 'proveedores' for t in datos['tabs']), permitido)
                self.assertEqual(any(t['key'] == 'cotizacion' for t in datos['tabs']), permitido)
                if permitido:
                    claves = [tab['key'] for tab in datos['tabs']]
                    self.assertLess(claves.index('proveedores'), claves.index('cotizacion'))
                    self.assertLess(claves.index('cotizacion'), claves.index('seleccion'))
                if not permitido:
                    self.assertNotEqual(datos['initial'], 'proveedores')
                    self.assertNotIn('data-ir-tab="proveedores"', respuesta.text)
                    self.assertNotIn('data-ir-tab="cotizacion"', respuesta.text)
                    self.assertNotIn('href="#seccion-proveedores"', respuesta.text)

    def test_otros_roles_no_pueden_operar_por_url_directa(self):
        eid = self.expediente_actual.id
        rutas = (f'/expedientes/{eid}/postulantes', f'/expedientes/{eid}/postulantes/123/editar',
            f'/expedientes/{eid}/postulantes/123/cotizacion', f'/expedientes/{eid}/cotizaciones/cerrar',
            f'/expedientes/{eid}/postulantes/123/invitar', f'/expedientes/{eid}/postulantes/123/analizar',
            f'/api/expedientes/{eid}/sugerencias-seace/buscar')
        for actor in (self.otro, self.area, self.gerente):
            cliente = self.cliente(actor.correo)
            for ruta in rutas:
                with self.subTest(ruta=ruta, usuario=actor.id):
                    self.assertEqual(cliente.post(ruta).status_code, 403)
            self.assertEqual(cliente.get(f'/api/expedientes/{eid}/sugerencias-seace').status_code, 403)

    def test_administrador_y_asignado_pueden_registrar(self):
        for indice, actor in enumerate((self.admin, self.analista)):
            respuesta = self.cliente(actor.correo).post(f'/expedientes/{self.expediente_actual.id}/postulantes',
                data={'nombre': 'Proveedor QA', 'documento': f'1234500{indice}'})
            self.assertEqual(respuesta.status_code, 303)
            self.assertEqual(self.sql('SELECT COUNT(*) FROM cm.ParticipanteExpediente WHERE ExpedienteId=:id',
                id=self.expediente_actual.id).scalar(), indice + 1)

    def test_proveedores_registrados_se_muestran_en_la_pestana_proveedores(self):
        cliente = self.cliente(self.analista.correo)
        respuesta = cliente.post(f'/expedientes/{self.expediente_actual.id}/postulantes',
            data={'nombre': 'Proveedor visible QA', 'documento': '12345678901'})
        self.assertEqual(respuesta.status_code, 303)
        self.assertTrue(respuesta.headers['location'].endswith('#seccion-proveedores'))
        detalle = cliente.get(f'/expedientes/{self.expediente_actual.id}#tab-proveedores')
        self.assertEqual(detalle.status_code, 200)
        estado = re.search(
            r'id="expediente-proveedores-registro-vue" data-state="([^"]+)"', detalle.text
        )
        self.assertIsNotNone(estado)
        proveedores = json.loads(html.unescape(estado.group(1)))['providers']
        self.assertIn('Proveedor visible QA', [proveedor['name'] for proveedor in proveedores])

    def test_ampliar_plazo_exige_justificacion_y_la_registra(self):
        eid = self.expediente_actual.id
        cliente = self.cliente(self.analista.correo)
        plazo_actual = datetime.now() + timedelta(days=5)
        self.expediente_actual.fecha_limite_cotizacion = plazo_actual
        self.db.commit()

        fecha_nueva = (datetime.now() + timedelta(days=10)).strftime('%Y-%m-%dT%H:%M')
        with patch('app.routes.web.cotizaciones._redirigir_si_no_aprobado', return_value=None), patch(
            'app.routes.web.cotizaciones._avisar_plazo_a_invitados', new_callable=AsyncMock
        ):
            sin_justificacion = cliente.post(
                f'/expedientes/{eid}/cotizaciones/plazo',
                data={'fecha_limite': fecha_nueva, 'justificacion': ''},
            )
            self.assertEqual(sin_justificacion.status_code, 303)
            pagina_rechazo = cliente.get(f'/expedientes/{eid}')
            self.assertEqual(pagina_rechazo.status_code, 200)

            ampliado = cliente.post(
                f'/expedientes/{eid}/cotizaciones/plazo',
                data={
                    'fecha_limite': fecha_nueva,
                    'justificacion': 'Se amplía el plazo para completar la evaluación económica de las ofertas.',
                },
            )
            self.assertEqual(ampliado.status_code, 303)

        registro = self.sql(
            "SELECT TOP 1 Detalle FROM cm.Auditoria WHERE ExpedienteId=:eid AND Evento='PLAZO_COTIZACION' ORDER BY AuditoriaId DESC",
            eid=eid,
        ).scalar()
        self.assertIn('Justificación:', registro)
        self.assertIn('completar la evaluación económica', registro)

    def test_permiso_cambia_con_la_asignacion_y_exige_rol_activo(self):
        self.assertTrue(expedientes_area.puede_gestionar_proveedores(self.analista, self.expediente_actual))
        self.expediente_actual.analista_responsable_id = self.otro.id
        self.assertFalse(expedientes_area.puede_gestionar_proveedores(self.analista, self.expediente_actual))
        self.assertTrue(expedientes_area.puede_gestionar_proveedores(self.otro, self.expediente_actual))
        self.expediente_actual.analista_responsable_id = self.area.id
        self.assertFalse(expedientes_area.puede_gestionar_proveedores(self.area, self.expediente_actual))
        self.admin.activo = False
        self.assertFalse(expedientes_area.puede_gestionar_proveedores(self.admin, self.expediente_actual))

    def test_registro_antes_de_oece_y_exploracion_bajo_demanda(self):
        from pathlib import Path
        from app.models import Documento
        from app.domain.proveedores_propuestos import ProveedorPropuesto
        from app.services import proveedores_propuestos
        tdr = self.tdr(self.area, estado="CONFORME")
        tdr.expediente_id = self.expediente_actual.id
        proveedores_propuestos.guardar(self.db, tdr, self.area, "generar", (
            ProveedorPropuesto("Proveedor propuesto QA", "20987654321", "RUC", sustento="Experiencia"),))
        self.db.add(Documento(expediente_id=self.expediente_actual.id, tipo_documento="PROVEEDORES_PROPUESTOS",
            nombre_archivo="propuesta-qa.pdf", url_archivo="propuesta-qa.pdf", cargado_por_id=self.area.id))
        self.db.commit()
        respuesta = self.cliente(self.analista.correo).get(f"/expedientes/{self.expediente_actual.id}")
        self.assertEqual(respuesta.status_code, 200)
        self.assertLess(respuesta.text.index('id="expediente-proveedor-registro-vue"'), respuesta.text.index('id="explorar-oece"'))
        self.assertLess(respuesta.text.index('id="explorar-oece"'), respuesta.text.index('id="expediente-proveedores-participantes-vue"'))
        self.assertIn('<details class="exp-oece-disclosure" id="explorar-oece">', respuesta.text)
        self.assertIn('<details class="exp-proposed-disclosure" open>', respuesta.text)
        destino = Path("tmp/proveedores-workspace")
        destino.mkdir(parents=True, exist_ok=True)
        (destino / "fixture.html").write_text(respuesta.text, encoding="utf-8")

    def test_varios_propuestos_conservan_identidad_y_acciones(self):
        from pathlib import Path
        from app.models import Documento
        from app.domain.proveedores_propuestos import ProveedorPropuesto
        from app.services import proveedores_propuestos
        destino = Path("tmp/proveedores-workspace")
        destino.mkdir(parents=True, exist_ok=True)
        for cantidad in (3, 6, 10):
            with self.subTest(cantidad=cantidad):
                expediente = self.expediente(self.area, analista=self.analista)
                tdr = self.tdr(self.area, estado="CONFORME")
                tdr.expediente_id = expediente.id
                propuestos = tuple(ProveedorPropuesto(
                    (f"Proveedor QA {indice}: " + ("Servicios especializados " * 9 if indice % 2 else "Servicios generales"))[:240],
                    f"2087654{cantidad:02d}{indice:02d}", "RUC", sustento="Experiencia pertinente")
                    for indice in range(cantidad))
                proveedores_propuestos.guardar(self.db, tdr, self.area, "generar", propuestos)
                self.db.add(Documento(expediente_id=expediente.id, tipo_documento="PROVEEDORES_PROPUESTOS",
                    nombre_archivo="propuesta-qa.pdf", url_archivo="propuesta-qa.pdf", cargado_por_id=self.area.id))
                self.db.commit()
                respuesta = self.cliente(self.analista.correo).get(f"/expedientes/{expediente.id}")
                self.assertEqual(respuesta.status_code, 200)
                self.assertEqual(respuesta.text.count('class="exp-referido-item"'), cantidad)
                for propuesto in propuestos:
                    self.assertIn(f'data-referido-documento="{propuesto.documento}"', respuesta.text)
                    self.assertIn(propuesto.razon_social, respuesta.text)
                (destino / f"fixture-{cantidad}.html").write_text(respuesta.text, encoding="utf-8")

    def test_guardar_y_actualizar_regresan_al_proveedor(self):
        from pathlib import Path
        cliente = self.cliente(self.analista.correo)
        destino = Path("tmp/proveedores-workspace")
        destino.mkdir(parents=True, exist_ok=True)
        for operacion in ("nuevo", "actualizado"):
            respuesta = cliente.post(f"/expedientes/{self.expediente_actual.id}/postulantes",
                data={"nombre": "Proveedor de navegacion QA", "documento": "12345678"})
            self.assertEqual(respuesta.status_code, 303)
            self.assertEqual(
                respuesta.headers["location"],
                f"/expedientes/{self.expediente_actual.id}#seccion-proveedores",
            )
            pagina = cliente.get(respuesta.headers["location"].split("#")[0])
            self.assertEqual(pagina.status_code, 200)
            self.assertEqual(self.sql("SELECT COUNT(*) FROM cm.ParticipanteExpediente WHERE ExpedienteId=:id",
                id=self.expediente_actual.id).scalar(), 1)
            (destino / f"navegacion-{operacion}.html").write_text(pagina.text, encoding="utf-8")
            (destino / f"navegacion-{operacion}.json").write_text(json.dumps({"url": respuesta.headers["location"]}), encoding="utf-8")

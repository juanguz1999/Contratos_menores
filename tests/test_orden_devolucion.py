"""Reglas críticas de la devolución de la orden, sin acceso a datos reales."""

import unittest
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import Mock

from fastapi import HTTPException

from app.routes.portal import _plazo_orden_vencido, templates
from app.routes.web.orden import _fecha_devolucion
from app.models import Notificacion, TdrAviso
from app.services.avisos_orden_devuelta import encolar


class PlazoDevolucionOrden(unittest.TestCase):
    def test_devolucion_encola_campana_y_correo_para_analista(self):
        db = Mock()
        db.scalar.return_value = None
        analista = SimpleNamespace(id=19, correo='analista@example.test')
        expediente = SimpleNamespace(id=7, codigo='EXP-PRUEBA', analista_responsable=analista,
                                     tdr_firmado=SimpleNamespace(id=8))
        orden = SimpleNamespace(numero_orden='OS-PRUEBA')

        self.assertTrue(encolar(db, expediente, orden, SimpleNamespace(id=33)))

        registros = [llamada.args[0] for llamada in db.add.call_args_list]
        campana = next(item for item in registros if isinstance(item, Notificacion))
        correo = next(item for item in registros if isinstance(item, TdrAviso))
        self.assertEqual(campana.usuario_id, analista.id)
        self.assertEqual(campana.url, '/expedientes/7#seccion-orden')
        self.assertEqual(correo.estado, 'PENDIENTE')
        self.assertIn('"tipo_correo": "orden_devuelta"', correo.destinatarios)

    def setUp(self):
        from app.template_filters import registrar
        registrar(templates.env)

    def test_acepta_hoy_y_futuro(self):
        hoy = date.today()
        self.assertEqual(_fecha_devolucion(hoy.isoformat()), hoy)
        self.assertEqual(_fecha_devolucion((hoy + timedelta(days=1)).isoformat()), hoy + timedelta(days=1))

    def test_rechaza_fecha_pasada_o_invalida(self):
        for valor in ((date.today() - timedelta(days=1)).isoformat(), "", "2026-99-99"):
            with self.subTest(valor=valor), self.assertRaises(HTTPException) as error:
                _fecha_devolucion(valor)
            self.assertEqual(error.exception.status_code, 422)

    def test_la_devolucion_sigue_abierta_el_dia_limite(self):
        limite = date(2026, 12, 8)
        self.assertFalse(_plazo_orden_vencido(None, date(2026, 12, 9)))
        self.assertFalse(_plazo_orden_vencido(limite, limite))
        self.assertTrue(_plazo_orden_vencido(limite, limite + timedelta(days=1)))

    def test_portal_orden_adapta_tarjetas_y_campos_al_tema(self):
        fuente = templates.env.loader.get_source(templates.env, "portal_orden.html")[0]
        self.assertIn("background:var(--c-surface);color:var(--c-text)", fuente)
        self.assertIn("background:var(--c-surface-2)", fuente)
        self.assertNotIn("background:#fff", fuente)

    def test_portal_orden_no_muestra_cotizacion(self):
        plantilla = templates.env.get_template("portal_orden.html")
        fuente = plantilla.render(
            e={"codigo": "EXP-PRUEBA"}, paso="correo", token="token-prueba",
            orden_para_firmar={"numero_orden": "OS-PRUEBA"}, proveedor={},
            codigo_minutos=10, flashes=[], correo="", static_version=lambda _: "1",
        )
        self.assertIn("Firma de orden de servicio", fuente)
        self.assertIn("/orden-proveedor/token-prueba/codigo", fuente)
        self.assertNotIn("cotización", fuente.lower())

    def test_portal_solo_permite_subir_antes_del_vencimiento(self):
        plantilla = templates.env.get_template("portal_orden.html")
        base = dict(
            e={"codigo": "EXP-PRUEBA"}, paso="portal", token="token-prueba",
            proveedor={"razon_social": "Proveedor de prueba"}, flashes=[],
            static_version=lambda _: "1", orden_devuelta=None, hoy=date(2026, 12, 9),
            fecha=lambda valor: valor.strftime("%d/%m/%Y"),
        )
        vigente = plantilla.render(**base, orden_para_firmar=SimpleNamespace(
            numero_orden="OS-PRUEBA", fecha_limite_devolucion=date(2026, 12, 9)))
        vencida = plantilla.render(**base, orden_para_firmar=SimpleNamespace(
            numero_orden="OS-PRUEBA", fecha_limite_devolucion=date(2026, 12, 8)))
        self.assertIn('/orden-proveedor/token-prueba/devolver', vigente)
        self.assertNotIn('/orden-proveedor/token-prueba/devolver', vencida)
        self.assertIn("El plazo terminó", vencida)


if __name__ == "__main__":
    unittest.main()

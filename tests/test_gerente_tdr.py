import unittest
from unittest.mock import Mock, patch

from app.services import gerente_tdr
from app.services import firma_orden
from app import permissions


class GerenteTdrTest(unittest.TestCase):
    def setUp(self):
        self.elaborador = Mock(id=10, correo="autor@amsac.pe")
        self.gerente = Mock(id=20, correo="gerente@amsac.pe")
        self.db = Mock()
        self.db.scalars.return_value.all.return_value = [self.gerente]

    def test_resuelve_por_rol_de_la_aplicacion(self):
        persona, aviso = gerente_tdr.resolver(self.db, self.elaborador)
        self.assertIs(persona, self.gerente)
        self.assertEqual(aviso, "")
        query = self.db.scalars.call_args.args[0]
        self.assertIn(permissions.GERENTE, query.compile().params.values())
        self.assertEqual(gerente_tdr.rol_del_elaborador(self.elaborador), permissions.GERENTE)

    def test_exige_un_solo_gerente_activo(self):
        self.db.scalars.return_value.all.return_value = [self.gerente, Mock(id=21)]
        persona, aviso = gerente_tdr.resolver(self.db, self.elaborador)
        self.assertIsNone(persona)
        self.assertIn("exactamente un usuario", aviso)

    def test_ruta_tdr_usa_los_firmantes_configurados(self):
        tdr = Mock(id=17, cargado_por=self.elaborador)
        ruta = [(1, firma_orden.FIRMA_AREA, "Elaborador", "Elaborador"),
                (2, firma_orden.FIRMA_JEFE_AREA, "Jefe", "Jefe")]
        with patch.object(firma_orden, "borrar_pasos_tdr"), patch.object(
            firma_orden, "plantilla_firma", return_value=ruta
        ):
            firma_orden.crear_pasos_tdr(self.db, tdr)
        filas = [llamada.args[0] for llamada in self.db.add.call_args_list]
        self.assertEqual([(fila.paso, fila.rol) for fila in filas], [
            (1, firma_orden.FIRMA_AREA),
            (2, firma_orden.FIRMA_JEFE_AREA),
        ])

    def test_configuracion_tdr_puede_quitar_un_firmante(self):
        self.db.scalars.return_value = iter([Mock(rol=firma_orden.FIRMA_AREA), Mock(rol=firma_orden.FIRMA_JEFE_AREA)])
        ruta = firma_orden.plantilla_firma(self.db, "TDR")
        self.assertEqual([rol for _, rol, _, _ in ruta], [firma_orden.FIRMA_AREA, firma_orden.FIRMA_JEFE_AREA])

    def test_firma_del_jefe_no_cierra_el_tdr(self):
        pasos = [Mock(paso=1, estado="FIRMADA"), Mock(paso=2, estado="FIRMADA"),
                 Mock(paso=3, estado="PENDIENTE")]
        self.assertIs(firma_orden.paso_actual(pasos), pasos[2])

    def test_cambio_de_ruta_actualiza_tdr_sin_firmas(self):
        tdr = Mock(id=649)
        pasos = [Mock(paso=1, rol=firma_orden.FIRMA_AREA, estado="PENDIENTE", token_hash=None),
                 Mock(paso=2, rol=firma_orden.FIRMA_JEFE_AREA, estado="PENDIENTE", token_hash=None)]
        ruta = [(1, firma_orden.FIRMA_AREA, "Elaborador", "Elaborador")]
        self.db.scalars.return_value = [tdr]
        with patch.object(firma_orden, "plantilla_firma", return_value=ruta), patch.object(
            firma_orden, "pasos_tdr", return_value=pasos
        ), patch.object(firma_orden, "crear_pasos_tdr") as crear:
            self.assertEqual(firma_orden.actualizar_pasos_tdr_sin_firmas(self.db), 1)
        crear.assert_called_once_with(self.db, tdr)

    def test_cambio_de_ruta_conserva_tdr_ya_firmado(self):
        tdr = Mock(id=649)
        pasos = [Mock(paso=1, rol=firma_orden.FIRMA_AREA, estado="FIRMADA", token_hash=None)]
        ruta = [(1, firma_orden.FIRMA_AREA, "Elaborador", "Elaborador")]
        self.db.scalars.return_value = [tdr]
        with patch.object(firma_orden, "plantilla_firma", return_value=ruta), patch.object(
            firma_orden, "pasos_tdr", return_value=pasos
        ), patch.object(firma_orden, "crear_pasos_tdr") as crear:
            self.assertEqual(firma_orden.actualizar_pasos_tdr_sin_firmas(self.db), 0)
        crear.assert_not_called()

    def test_jefe_que_tambien_es_gerente_puede_firmar_ambos_pasos(self):
        usuario = Mock(id=20, activo=True)
        tdr = Mock(estado=firma_orden.ESTADO_TDR_EN_FIRMA,
                   jefe_area_id=20, cargado_por=self.elaborador)
        paso_jefe = Mock(es_tdr=True, rol=firma_orden.FIRMA_JEFE_AREA,
                         estado="PENDIENTE", tdr=tdr, paso=2)
        self.assertTrue(firma_orden.puede_firmar(usuario, None, paso_jefe))
        paso_gerente = Mock(es_tdr=True, rol=permissions.GERENTE,
                            estado="PENDIENTE", tdr=tdr, paso=3)
        with patch("sqlalchemy.orm.object_session", return_value=self.db), patch.object(
            gerente_tdr, "resolver", return_value=(usuario, "")
        ):
            self.assertTrue(firma_orden.puede_firmar(usuario, None, paso_gerente))


if __name__ == "__main__":
    unittest.main()

"""Contrato observado al modificar pasos de aprobación de expedientes en curso."""

from _qa_datos import BaseQA

from app.models import ConfiguracionAprobacionPaso
from app.routes.web import comun


class CambiosFlujoEnCurso(BaseQA):
    def setUp(self):
        super().setUp()
        self.sql("DELETE FROM cm.ConfiguracionAprobacionPaso")
        self.autor = self.usuario("USUARIO")
        self.primero = self.usuario("CONTABILIDAD")
        self.segundo = self.usuario("GERENTE_GENERAL")
        self.expediente_pendiente = self.expediente(self.autor, "PENDIENTE_APROBACION")
        self.db.add_all([
            ConfiguracionAprobacionPaso(orden=1, rol="CONTABILIDAD"),
            ConfiguracionAprobacionPaso(orden=2, rol="GERENTE_GENERAL"),
        ])
        self.db.commit()

    def estado(self):
        return comun._estados_aprobacion(self.db, [self.expediente_pendiente.id])[
            self.expediente_pendiente.id]

    def test_eliminar_paso_pendiente_usa_ruta_nueva(self):
        self.assertEqual(self.estado()["nivel_actual"], 1)
        self.sql("DELETE FROM cm.ConfiguracionAprobacionPaso WHERE Rol='CONTABILIDAD'")
        self.assertEqual(self.estado()["nivel_actual"], 2)
        self.assertEqual(self.expediente_pendiente.estado, "PENDIENTE_APROBACION")

    def test_mover_paso_pendiente_cambia_turno(self):
        self.assertEqual(self.estado()["nivel_actual"], 1)
        self.sql("UPDATE cm.ConfiguracionAprobacionPaso SET Orden=3 WHERE Rol='CONTABILIDAD'")
        self.sql("UPDATE cm.ConfiguracionAprobacionPaso SET Orden=1 WHERE Rol='GERENTE_GENERAL'")
        self.assertEqual(self.estado()["nivel_actual"], 1)
        self.assertIn(self.segundo.id,
                      [item["aprobador"].id for item in self.estado()["niveles"][0]["detalle"]])

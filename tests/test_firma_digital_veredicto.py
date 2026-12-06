"""El veredicto oficial resuelve falsos positivos del análisis local."""

from unittest.mock import patch
import unittest

from app.services import firma_digital


class VeredictoFirma(unittest.TestCase):
    def test_acepta_validacion_oficial_si_local_marca_modificacion(self):
        local = firma_digital._resultado("NO_VALIDA", "LOCAL", "Cambio sospechoso")
        oficial = firma_digital._resultado("VALIDA", "FIRMA_PERU_WEB", "Tres firmas válidas")
        with patch.object(firma_digital, "_validar_local", return_value=local), patch.object(
            firma_digital, "_validar_firma_peru_web", return_value=oficial
        ):
            self.assertEqual(firma_digital.validar_pdf(b"%PDF prueba")["estado"], "VALIDA")


    def test_no_acepta_estado_incierto_si_local_marca_modificacion(self):
        local = firma_digital._resultado("NO_VALIDA", "LOCAL", "Cambio sospechoso")
        oficial = firma_digital._resultado("INDETERMINADA", "FIRMA_PERU_WEB", "Sin confirmar")
        with patch.object(firma_digital, "_validar_local", return_value=local), patch.object(
            firma_digital, "_validar_firma_peru_web", return_value=oficial
        ):
            self.assertEqual(firma_digital.validar_pdf(b"%PDF prueba")["estado"], "NO_VALIDA")

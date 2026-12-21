"""Verifica la presentación común sin enviar mensajes reales."""

import unittest
from unittest.mock import patch

from app.integrations.graph_mail import _cuerpo_con_plantilla
from app.routes.web.evaluacion import _correo_aviso_html
from app.services.notificaciones import CorreoAviso


class PlantillaCorreosTests(unittest.TestCase):
    def setUp(self):
        from app.domain.plantilla_correo import ConfiguracionCorreo
        self.parche = patch("app.repositories.correos_config.instantanea", return_value=ConfiguracionCorreo())
        self.parche.start()
        self.addCleanup(self.parche.stop)

    def test_aviso_comun_conserva_enlace_contacto_y_logo(self):
        aviso = _correo_aviso_html(
            "Solicitud de cotización",
            ["Revise el expediente."],
            "Abrir portal",
            "https://cm.amsac.pe/postor/123",
            contacto=("Ana Pérez", "ana@example.org"),
        )
        self.assertIsInstance(aviso, CorreoAviso)
        self.assertIn("Solicitud de cotización", aviso)
        self.assertIn("Abrir portal", aviso)
        self.assertIn("ana@example.org", aviso)
        self.assertEqual(aviso.responder_a, ["ana@example.org"])
        self.assertEqual(aviso.adjuntos_en_linea[0]["content_id"], "logo-amsac")
        self.assertNotIn("__TITULO__", aviso)

    def test_aviso_tecnico_heredado_separa_parrafos_y_accion(self):
        aviso = _cuerpo_con_plantilla(
            "TDR-2026-000005: Documento enviado a revisión",
            '<p>Documento enviado a revisión</p><p>Servicio de materiales</p>'
            '<p><a href="https://cm.amsac.pe/documentos-tecnicos/649">Ver documento</a></p>',
        )
        self.assertEqual(aviso.parrafos, ("Documento enviado a revisión", "Servicio de materiales"))
        self.assertEqual(aviso.url, "https://cm.amsac.pe/documentos-tecnicos/649")
        self.assertIn("Revisión técnica", aviso)

    def test_texto_no_confiable_no_modifica_estructura(self):
        aviso = _cuerpo_con_plantilla("Observación", "<p>Corrija &lt;script&gt;este campo&lt;/script&gt;</p>")
        self.assertIn("&lt;script&gt;", aviso)
        self.assertNotIn("<script>", aviso)


if __name__ == "__main__":
    unittest.main()

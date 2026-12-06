"""Cada tipo recibe los criterios de su propia guía de elaboración."""
import asyncio
import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.services import editor_documentos_ia as ai


class GuiaDocumentosIA(unittest.TestCase):
    def test_criterios_especificos_por_tipo(self):
        settings = SimpleNamespace(groq_enabled=True, groq_api_key="prueba", tdr_ia_max_tokens=4096)
        datos = {key: "Dato de prueba" for key in ai.GENERALES}
        datos["plazo_ejecucion_detalle"] = "30"
        datos["plazo"] = "30"
        proveedor = AsyncMock(return_value={"resultado": {}})
        with patch.object(ai, "cfg", return_value=settings), patch.object(ai.groq_ai, "generar_contenido_json", proveedor):
            asyncio.run(ai.completar({"tipo": "TDR", "paso": "objeto", "datos": datos}))
            solicitud = json.loads(proveedor.await_args.args[1])
            self.assertIn("secuencia", solicitud["campos_solicitados"]["actividades"]["criterio"])
            self.assertIn("proveedor", solicitud["campos_solicitados"]["perfil_proveedor"]["criterio"])
            asyncio.run(ai.completar({"tipo": "EETT", "paso": "objeto", "datos": datos}))
            solicitud = json.loads(proveedor.await_args.args[1])
            self.assertIn("funcionalidad", solicitud["campos_solicitados"]["caracteristicas_tecnicas"]["criterio"])
            self.assertIn("prestación principal", solicitud["campos_solicitados"]["acondicionamiento"]["criterio"])
            self.assertNotIn("actividades", solicitud["campos_solicitados"])


if __name__ == "__main__":
    unittest.main()

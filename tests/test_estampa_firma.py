import base64
import json
import unittest
from datetime import datetime
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from app.services import firma_orden
from app.services.estampa_firma import generar_estampa


class EstampaFirmaTests(unittest.TestCase):
    def test_estampa_es_un_png_completo_y_estable(self):
        with TemporaryDirectory() as carpeta:
            logo = Path(carpeta) / "logo.png"
            Image.new("RGBA", (120, 120), "green").save(logo)
            fecha = datetime(2026, 12, 3, 15, 30)
            primera = generar_estampa(logo, "Juan Guzmán", "Analista", "Doy V° B°", fecha)
            segunda = generar_estampa(logo, "Juan Guzmán", "Analista", "Doy V° B°", fecha)
        self.assertEqual(primera, segunda)
        with Image.open(BytesIO(primera)) as imagen:
            self.assertEqual(imagen.size, (640, 199))
            self.assertEqual(imagen.format, "PNG")

    def test_firma_usa_el_formato_estandar_de_firma_peru(self):
        paso = SimpleNamespace(paso=1, es_tdr=True, es_ficha=False, tdr_id=649,
                               rol=firma_orden.FIRMA_AREA, firmante="Juan Guzmán")
        with patch.object(firma_orden, "token_firmaperu", return_value="mock-token"):
            datos = json.loads(base64.b64decode(firma_orden.parametros_firma(paso, "fpautor_token", 1)))
        self.assertEqual(datos["signatureStyle"], 1)
        self.assertIn("/firmaperu/orden/sello/fpautor_token.png", datos["imageToStamp"])

    def test_nombre_procede_de_cuenta_en_sesion(self):
        paso = SimpleNamespace(token_hash=None, token_usuario_id=None, token_expira=None, firmante=None)
        usuario = SimpleNamespace(id=8, nombre_completo="Juan José Guzmán Mayanga")
        firma_orden.emitir_token(paso, usuario, "Doy V° B°")
        self.assertEqual(paso.firmante, usuario.nombre_completo)

    def test_nombre_editado_se_usa_en_la_estampa(self):
        paso = SimpleNamespace(token_hash=None, token_usuario_id=None, token_expira=None, firmante=None)
        usuario = SimpleNamespace(id=8, nombre_completo="Gobierno TIC")
        firma_orden.emitir_token(paso, usuario, "Soy autor del documento", "Juan José Guzmán Mayanga")
        self.assertEqual(paso.firmante, "Juan José Guzmán Mayanga")

    def test_preferencias_guardadas_tienen_prioridad_sobre_entra(self):
        usuario = SimpleNamespace(id=8, nombre_completo="Gobierno TIC")
        sello = SimpleNamespace(nombre="Juan José Guzmán Mayanga", cargo="Analista de compras")
        db = SimpleNamespace(get=lambda modelo, clave: sello)
        self.assertEqual(firma_orden.nombre_sello(db, usuario), sello.nombre)
        self.assertEqual(firma_orden.cargo_sello(db, usuario.id, 1), sello.cargo)

    def test_estampa_coincide_con_titular_del_certificado(self):
        resultado = {"firma_nueva": {"firmante": "GUZMAN MAYANGA JUAN JOSE FAU 123456789"}}
        firma_orden.validar_nombre_estampa("Juan José Guzmán Mayanga", resultado)
        with self.assertRaisesRegex(firma_orden.FirmaError, "Gobierno TIC.*GUZMAN MAYANGA JUAN JOSE"):
            firma_orden.validar_nombre_estampa("Gobierno TIC", resultado)

if __name__ == "__main__":
    unittest.main()

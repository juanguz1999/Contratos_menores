import unittest

from app.integrations.oece import _representante_principal
from app.routes.web.postulantes import _telefono_valido


class ProveedorAutocompletado(unittest.TestCase):
    def test_telefono_solo_nueve_digitos_o_vacio(self):
        self.assertTrue(_telefono_valido("947116784"))
        self.assertTrue(_telefono_valido(None))
        for invalido in ("94711678", "9471167840", "947 116 784", "+51947116784", "94711678a"):
            self.assertFalse(_telefono_valido(invalido))

    def test_representante_unico_del_oece(self):
        elegido = _representante_principal({"representantes": [
            {"razonSocial": "ANA PÉREZ", "nroDocumento": "12345678", "descCargo": "Gerente"},
        ]})
        self.assertEqual(elegido, {"nombre": "ANA PÉREZ", "documento": "12345678"})

    def test_no_inventa_representante_si_hay_varios_sin_cargo_claro(self):
        self.assertIsNone(_representante_principal({"representantes": [
            {"razonSocial": "ANA PÉREZ", "descCargo": "Gerente"},
            {"razonSocial": "JUAN LÓPEZ", "descCargo": "Apoderado"},
        ]}))

    def test_prefiere_un_representante_legal_explicito(self):
        elegido = _representante_principal({"representantes": [
            {"razonSocial": "ANA PÉREZ", "descCargo": "Gerente"},
            {"razonSocial": "JUAN LÓPEZ", "nroDocumento": "87654321", "descCargo": "Representante legal"},
        ]})
        self.assertEqual(elegido["nombre"], "JUAN LÓPEZ")


if __name__ == "__main__":
    unittest.main()

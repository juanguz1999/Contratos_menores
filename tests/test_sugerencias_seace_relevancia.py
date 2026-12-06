import unittest

from app.services.sugerencias_seace import (
    SIMILAR, _agrupar_por_proveedor, _coincidencias, _consultas_busqueda,
    _contratos_firmados,
    _criterio, normalizar,
)


class RelevanciaSeace(unittest.TestCase):
    def setUp(self):
        self.criterio = _criterio(
            ["operacion sistema", "tratamiento aguas acidas"],
            ["tratamiento de aguas", "servicios mineros"],
            True,
            "Servicio de Operación del Sistema Semimecanizado de Tratamiento "
            "de Aguas Ácidas de las bocaminas de Azalia, Pasco",
        )

    def test_descarta_sistema_de_vapor_ajeno_al_objeto(self):
        nivel, _ = _coincidencias(normalizar(
            "Servicio de operación y mantenimiento del sistema de generación "
            "y distribución de vapor de hospitales"
        ), self.criterio)
        self.assertEqual(nivel, 0)

    def test_conserva_antecedente_del_mismo_objeto(self):
        nivel, _ = _coincidencias(normalizar(
            "Operación del sistema de tratamiento de aguas ácidas de Azalia"
        ), self.criterio)
        self.assertEqual(nivel, SIMILAR)

    def test_descarta_rubro_amplio_sin_afinidad_suficiente(self):
        nivel, _ = _coincidencias(normalizar(
            "Tratamiento de aguas residuales de un hospital"
        ), self.criterio)
        self.assertEqual(nivel, 0)

    def test_acepta_termino_distintivo_aunque_sea_una_sola_coincidencia(self):
        criterio = _criterio(
            ["antispam", "licencias microsoft"], ["seguridad informática"],
            True, "Licenciamiento de software antispam",
        )
        nivel, _ = _coincidencias(normalizar("Adquisición de licencia antispam"), criterio)
        self.assertEqual(nivel, SIMILAR)

    def test_consulta_objeto_y_rubro_sin_duplicados(self):
        consultas = _consultas_busqueda(
            ["tratamiento aguas acidas", "operacion sistema"],
            ["tratamiento de aguas"], {"tratamiento", "aguas", "acidas", "azalia"},
            "Tratamiento de aguas acidas de Azalia",
        )
        self.assertIn("tratamiento aguas acidas", consultas)
        self.assertIn("tratamiento de aguas", consultas)
        self.assertEqual(len(consultas), len(set(consultas)))
        self.assertLessEqual(len(consultas), 7)

    def test_prioriza_contrato_reciente_y_conserva_consorcio(self):
        base = {"ocid": "ocds-1", "entidad": "Entidad", "descripcion": "Objeto",
                "nomenclatura": "Objeto", "fecha": "2026-01-01", "monto": 100,
                "moneda": "PEN", "nivel": 2, "terminos": ["objeto"]}
        hallazgos = {
            ("ocds-1", "1"): {**base, "fecha": "2026-02-01", "proveedores": [
                {"id": "PE-RUC-1234567", "nombre": "Consorcio", "ruc": None}]},
            ("ocds-1", "2"): {**base, "nivel": 1, "proveedores": [
                {"id": "PE-RUC-20101902740", "nombre": "Empresa", "ruc": "20101902740"}]},
        }
        resultado = _agrupar_por_proveedor(hallazgos)
        self.assertEqual([p["nombre"] for p in resultado], ["Consorcio", "Empresa"])
        self.assertEqual(resultado[0]["fecha_ultimo_contrato"], "2026-02-01")
        self.assertEqual(resultado[0]["codigo_oece"], "PE-RUC-1234567")

    def test_solo_contratos_firmados_vinculados_a_la_adjudicacion(self):
        entrega = {"contracts": [
            {"id": "a", "awardID": "1", "status": "pending"},
            {"id": "b", "awardID": "2", "status": "active"},
            {"id": "c", "awardID": "3", "status": "terminated"},
            {"id": "d", "awardID": "4", "status": "cancelled", "dateSigned": "2026-01-01"},
            {"id": "e", "awardID": "5", "dateSigned": "2026-01-01"},
        ]}
        self.assertEqual(set(_contratos_firmados(entrega)), {"2", "3", "5"})
        self.assertEqual(_contratos_firmados({"awards": [{"id": "2"}]}), {})


if __name__ == "__main__":
    unittest.main()

"""Emparejamiento requerimiento ↔ TDR/EETT conforme (app/services/emparejar_tdr.py)."""

import unittest
from datetime import datetime
from types import SimpleNamespace

from app.services import emparejar_tdr as em


def tdr(id_, denominacion, area="Departamento de Tecnologías de la Información y Comunicaciones",
        tipo="TDR", fecha=datetime(2026, 10, 12)):
    return SimpleNamespace(id=id_, denominacion=denominacion, area_usuaria=area,
                           tipo_documento=tipo, fecha_verificacion=fecha, fecha_carga=fecha)


def req(objeto, area="Departamento de Tecnologías de la Información y Comunicaciones",
        tipo="TDR", fecha="2026-10-15T10:00:00"):
    return {"numero": "R1", "observacion": objeto, "area": area,
            "tipo_documento_tecnico": tipo, "fecha_aprobacion": fecha}


class Emparejar(unittest.TestCase):
    def test_coincidencia_clara(self):
        copilot = tdr(1, "Servicio de Licenciamiento de Microsoft 365 Copilot")
        otro = tdr(2, "Mantenimiento de aire acondicionado")
        r = req("SUSCRIPCION DE LICENCIAS MICROSOFT 365 COPILOT")
        self.assertGreaterEqual(em.puntaje(copilot, r), em.UMBRAL_SUGERIDO)
        self.assertIs(em.sugerido(r, [otro, copilot]), copilot)

    def test_sin_sugerencia_si_dos_se_parecen_igual(self):
        a = tdr(1, "Licencias Microsoft 365 Copilot")
        b = tdr(2, "Licencias Microsoft 365 Copilot")
        self.assertIsNone(em.sugerido(req("Licencias Microsoft 365 Copilot"), [a, b]))

    def test_sin_sugerencia_si_no_se_parece(self):
        r = req("Servicio de vigilancia", area="Gerencia General")
        self.assertIsNone(em.sugerido(r, [tdr(1, "Licencias Microsoft 365 Copilot")]))

    def test_area_y_fecha_no_afectan_la_afinidad(self):
        documento = tdr(1, "Licencias Microsoft 365 Copilot")
        base = req("Licencias Microsoft 365 Copilot")
        otra_area = req("Licencias Microsoft 365 Copilot", area="Gerencia General", fecha="2024-01-01")
        self.assertEqual(em.puntaje(documento, base), 100)
        self.assertEqual(em.puntaje(documento, otra_area), 100)
        self.assertEqual(em.diferencias(documento, otra_area), [])

    def test_calificativo_distinto_no_es_coincidencia_perfecta(self):
        nombre = "Servicio de Operación del Sistema Semimecanizado de Tratamiento de Aguas Ácidas de las bocaminas de Azalia, Pasco"
        temporal = "Servicio temporal de operación del sistema semimecanizado de tratamiento de aguas ácidas de las bocaminas Azalia, Pasco"
        documento = tdr(1, nombre)
        self.assertEqual(em.puntaje(documento, req(nombre)), 100)
        self.assertLess(em.puntaje(documento, req(temporal)), 100)
        self.assertGreater(em.puntaje(documento, req(nombre)), em.puntaje(documento, req(temporal)))

    def test_candidatos_ordenados_y_limitados(self):
        t = tdr(1, "Licencias Microsoft 365 Copilot")
        reqs = [req("Servicio de limpieza")] * 7 + [req("Licencias Microsoft 365 Copilot")]
        lista = em.candidatos(t, reqs)
        self.assertLessEqual(len(lista), em.MAX_CANDIDATOS)
        self.assertEqual(lista[0][0]["observacion"], "Licencias Microsoft 365 Copilot")
        # De otra área y sin parecido: no aparece.
        self.assertEqual(em.candidatos(t, [req("Servicio de limpieza", area="Gerencia General")]), [])

    def test_objeto_coincidente_de_otra_area_supera_objeto_distinto_de_misma_area(self):
        documento = tdr(1, "Servicio de preparación de materiales, soporte logístico y encuesta de opinión para la implementación de los programas sociales de los proyectos Caudalosa 1 y Delta Upamayo", area="Departamento de TI y Comunicaciones")
        correcto = req(documento.denominacion, area="Supervisor de Relaciones Comunitarias")
        correcto["numero"] = "2026000602"
        distinto = req("Servicio de desarrollo del sistema de Contratos Menores y apoyo técnico para SISMAD 2026", area="Departamento de TI y Comunicaciones")
        distinto["numero"] = "2026000626"
        ordenados = em.candidatos(documento, [distinto, correcto])
        self.assertEqual(ordenados[0][0]["numero"], "2026000602")
        self.assertEqual(len(ordenados), 1)
        self.assertEqual(em.puntaje(documento, correcto), 100)
        self.assertTrue(any(m.startswith("Denominación diferente") for m in em.diferencias(documento, distinto)))

    def test_no_muestra_coincidencia_parcial(self):
        documento = tdr(1, "Servicio de preparación de materiales y soporte logístico")
        parecido = req("Servicio de preparación de materiales y apoyo logístico")
        self.assertLess(em.puntaje(documento, parecido), 100)
        self.assertEqual(em.candidatos(documento, [parecido]), [])


if __name__ == "__main__":
    unittest.main()

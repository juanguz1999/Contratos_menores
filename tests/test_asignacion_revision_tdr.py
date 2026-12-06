import unittest
from types import SimpleNamespace

from app.services.documentos_tecnicos import puede_revisar, encolar_aviso, cargar
from app.models import Notificacion, TdrAviso


class AsignacionRevisionTdr(unittest.TestCase):
    def test_solo_analista_asignado_puede_revisar(self):
        paso = SimpleNamespace(version=1, ruta_version=1, orden=1,
                               rol="ANALISTA_COMPRAS", estado="PENDIENTE")
        tdr = SimpleNamespace(estado="PENDIENTE_VERIFICACION", version=1,
                              cargado_por_id=3, analista_revisor_id=10,
                              revision_pasos=[paso])
        def analista(identificador):
            return SimpleNamespace(id=identificador, activo=True,
                roles=[SimpleNamespace(rol="ANALISTA_COMPRAS")])
        self.assertTrue(puede_revisar(tdr, analista(10)))
        self.assertFalse(puede_revisar(tdr, analista(11)))
        self.assertFalse(puede_revisar(tdr, analista(3)))
        tdr.analista_revisor_id = None
        self.assertTrue(puede_revisar(tdr, analista(11)))

    def test_aviso_de_revision_coincide_con_el_turno(self):
        paso = SimpleNamespace(version=1, ruta_version=1, orden=1,
                               rol="ANALISTA_COMPRAS", estado="PENDIENTE")
        tdr = SimpleNamespace(id=9, codigo="TDR-9", denominacion="Prueba",
                              estado="PENDIENTE_VERIFICACION", version=1, edicion=1,
                              cargado_por_id=3, analista_revisor_id=10,
                              revision_pasos=[paso])
        usuarios = [SimpleNamespace(id=i, activo=True,
                    roles=[SimpleNamespace(rol="ANALISTA_COMPRAS")]) for i in (3, 10, 11)]

        class Sesion:
            agregados = []
            def scalar(self, _consulta):
                return None
            def scalars(self, _consulta):
                return usuarios
            def add(self, objeto):
                self.agregados.append(objeto)

        sesion = Sesion()
        encolar_aviso(sesion, tdr, "revision", "Le corresponde revisar", rol="ANALISTA_COMPRAS")
        self.assertEqual([n.usuario_id for n in sesion.agregados if isinstance(n, Notificacion)], [10])
        aviso = next(n for n in sesion.agregados if isinstance(n, TdrAviso))
        self.assertEqual(cargar(aviso.destinatarios)["usuario_ids"], [10])

    def test_enlace_del_aviso_es_el_mismo_en_campana_y_correo(self):
        tdr = SimpleNamespace(id=9, codigo="TDR-9", denominacion="Prueba",
                              estado="CONFORME", version=1, edicion=1,
                              cargado_por_id=3)
        usuario = SimpleNamespace(id=10, activo=True,
                                  roles=[SimpleNamespace(rol="SSOMA")])

        class Sesion:
            agregados = []
            def scalar(self, _consulta):
                return None
            def scalars(self, _consulta):
                return [usuario]
            def add(self, objeto):
                self.agregados.append(objeto)

        sesion = Sesion()
        encolar_aviso(sesion, tdr, "os:5", "Copia de orden", rol="SSOMA",
                     url="/expedientes/7")
        campana = next(n for n in sesion.agregados if isinstance(n, Notificacion))
        aviso = next(n for n in sesion.agregados if isinstance(n, TdrAviso))
        self.assertEqual(campana.url, "/expedientes/7")
        self.assertEqual(cargar(aviso.destinatarios)["url"], campana.url)


if __name__ == "__main__":
    unittest.main()

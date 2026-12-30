"""Los requisitos manuales pueden prepararse antes de la primera evaluación."""

from _qa_datos import BaseQA
from app.services import requisitos_evaluacion


class RequisitosManuales(BaseQA):
    def test_analista_elimina_requisito_solo_de_su_expediente(self):
        analista = self.usuario('ANALISTA_COMPRAS')
        area = self.usuario('USUARIO')
        primero = self.expediente(area, analista=analista)
        segundo = self.expediente(area, analista=analista)
        for expediente in (primero, segundo):
            requisitos_evaluacion.agregar(
                self.db, expediente.id, 'Experiencia mínima de tres años',
                requisitos_evaluacion.FUENTE_MANUAL, analista.id,
            )
        self.db.commit()

        respuesta = self.cliente(analista.correo).post(
            f'/expedientes/{primero.id}/requisitos-evaluacion/eliminar',
            data={'requisito': 'Experiencia mínima de tres años'},
            follow_redirects=False,
        )

        self.assertEqual(respuesta.status_code, 303)
        self.assertEqual(requisitos_evaluacion.listar(self.db, primero.id), [])
        self.assertEqual(
            requisitos_evaluacion.listar(self.db, segundo.id),
            ['Experiencia mínima de tres años'],
        )

    def test_area_usuaria_no_elimina_requisito_por_url_directa(self):
        analista = self.usuario('ANALISTA_COMPRAS')
        area = self.usuario('USUARIO')
        expediente = self.expediente(area, analista=analista)
        requisitos_evaluacion.agregar(
            self.db, expediente.id, 'Plazo mínimo de doce meses',
            requisitos_evaluacion.FUENTE_MANUAL, analista.id,
        )
        self.db.commit()

        respuesta = self.cliente(area.correo).post(
            f'/expedientes/{expediente.id}/requisitos-evaluacion/eliminar',
            data={'requisito': 'Plazo mínimo de doce meses'},
        )

        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(requisitos_evaluacion.listar(self.db, expediente.id),
                         ['Plazo mínimo de doce meses'])

    def test_analista_elimina_requisito_extraido_del_tdr(self):
        analista = self.usuario('ANALISTA_COMPRAS')
        area = self.usuario('USUARIO')
        expediente = self.expediente(area, analista=analista)
        requisitos_evaluacion.agregar(
            self.db, expediente.id, 'Doce licencias activas',
            requisitos_evaluacion.FUENTE_BASE, analista.id,
        )
        self.db.commit()

        respuesta = self.cliente(analista.correo).post(
            f'/expedientes/{expediente.id}/requisitos-evaluacion/eliminar',
            data={'requisito': 'Doce licencias activas'},
            follow_redirects=False,
        )

        self.assertEqual(respuesta.status_code, 303)
        self.assertEqual(requisitos_evaluacion.listar(self.db, expediente.id), [])

    def test_analista_agrega_requisito_antes_de_extraer_el_tdr(self):
        analista = self.usuario('ANALISTA_COMPRAS')
        area = self.usuario('USUARIO')
        expediente = self.expediente(area, analista=analista)
        respuesta = self.cliente(analista.correo).post(
            f'/expedientes/{expediente.id}/requisitos-evaluacion',
            data={'requisito': 'Experiencia facturada de S/ 40 000'},
            follow_redirects=False,
        )

        self.assertEqual(respuesta.status_code, 303)
        self.assertEqual(
            requisitos_evaluacion.listar(self.db, expediente.id),
            ['Experiencia facturada de S/ 40 000'],
        )
        self.assertFalse(requisitos_evaluacion.tiene_base_tdr(self.db, expediente.id))
        requisitos_evaluacion.agregar(
            self.db, expediente.id, 'Experiencia facturada de S/ 40 000',
            requisitos_evaluacion.FUENTE_BASE, analista.id,
        )
        self.assertTrue(requisitos_evaluacion.tiene_base_tdr(self.db, expediente.id))
        self.assertEqual(len(requisitos_evaluacion.listar(self.db, expediente.id)), 1)

    def test_area_usuaria_no_agrega_requisito_por_url_directa(self):
        analista = self.usuario('ANALISTA_COMPRAS')
        area = self.usuario('USUARIO')
        expediente = self.expediente(area, analista=analista)
        respuesta = self.cliente(area.correo).post(
            f'/expedientes/{expediente.id}/requisitos-evaluacion',
            data={'requisito': 'Requisito nuevo'},
        )
        self.assertEqual(respuesta.status_code, 403)

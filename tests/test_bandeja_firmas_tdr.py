from _qa_datos import BaseQA
from app.models import FirmaOrden
from app.services import firma_orden as firmas


class BandejaTdr(BaseQA):
    def test_elaborador_designado_ve_su_firma_y_acceso_en_menu(self):
        cargador = self.usuario("USUARIO")
        elaborador = self.usuario("USUARIO")
        otro = self.usuario("USUARIO")
        tdr = self.tdr(cargador, estado=firmas.ESTADO_TDR_EN_FIRMA,
                       elaborador_id=elaborador.id, jefe_area_id=cargador.id)
        self.db.add(FirmaOrden(tdr_id=tdr.id, paso=1, rol=firmas.FIRMA_AREA, estado="PENDIENTE"))
        self.db.add(FirmaOrden(tdr_id=tdr.id, paso=2, rol=firmas.FIRMA_JEFE_AREA, estado="PENDIENTE"))
        self.db.commit()
        page = self.cliente(elaborador.correo).get("/firmas")
        self.assertEqual(page.status_code, 200)
        self.assertTrue(page.context["nav_firmas"])
        pendientes = page.context["vue_state"]["pendingTdr"]
        self.assertEqual([p["id"] for p in pendientes], [tdr.id])
        self.assertEqual(pendientes[0]["url"], f"/tdr-eett/{tdr.id}#firma-tdr")
        self.assertEqual(self.cliente(otro.correo).get("/firmas").status_code, 403)

    def test_jefe_aparece_solo_despues_de_la_firma_del_elaborador(self):
        persona = self.usuario("USUARIO")
        tdr = self.tdr(persona, estado=firmas.ESTADO_TDR_EN_FIRMA, jefe_area_id=persona.id)
        self.db.add(FirmaOrden(tdr_id=tdr.id, paso=1, rol=firmas.FIRMA_AREA,
                               estado="FIRMADA", usuario_id=persona.id))
        self.db.add(FirmaOrden(tdr_id=tdr.id, paso=2, rol=firmas.FIRMA_JEFE_AREA, estado="PENDIENTE"))
        self.db.commit()
        page = self.cliente(persona.correo).get("/firmas")
        self.assertEqual(page.status_code, 200)
        self.assertEqual(len(page.context["vue_state"]["pendingTdr"]), 1)

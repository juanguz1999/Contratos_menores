"""El área usuaria crea y consulta únicamente expedientes de su centro Spring."""

import secrets
import time
import json

from _qa_datos import BaseQA
from app import areas
from app.routes.web import requerimientos
from app.services import expedientes_area, sugerencias_seace
from app.services import catalogo_areas_spring


class ExpedientesArea(BaseQA):
    def setUp(self):
        super().setUp()
        self.area = self.usuario("USUARIO")
        self.otra = self.usuario("USUARIO")
        self.analista = self.usuario("ANALISTA_COMPRAS")
        self.parchar(expedientes_area, "area_activa", lambda u: "Gerencia General" if u.id == self.area.id else "Gerencia Legal")
        self.parchar(areas, "_vigentes", lambda: [("Gerencia General", "GG"), ("Gerencia Legal", "GL")])
        self.parchar(sugerencias_seace, "lanzar", lambda *a: None)

    def _expediente_con_tdr(self, area):
        expediente = self.expediente(self.analista, analista=self.analista)
        tdr = self.tdr(self.area, estado="CONFORME")
        tdr.area_usuaria = area
        tdr.expediente_id = expediente.id
        self.db.commit()
        return expediente

    def test_instrucciones_de_generacion_segun_permisos(self):
        self.assertFalse(expedientes_area.permite_vinculacion_manual(self.area))
        self.assertTrue(expedientes_area.permite_vinculacion_manual(self.analista))
        tdr = self.tdr(self.area, estado="CONFORME")
        tdr.anexos_confirmados = True
        self.db.commit()
        from unittest.mock import patch
        with patch("app.routes.tdr_firmado._requerimientos_candidatos", return_value=(None, None)):
            page = self.cliente(self.area.correo).get(f"/tdr-eett/{tdr.id}")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Vinculación automática", page.text)
        self.assertNotIn("Responsable: analista de compras", page.text)
        self.assertIn("el sistema lo vinculará automáticamente", page.text)

    def test_area_puede_enviar_su_expediente_y_otro_departamento_no(self):
        from unittest.mock import patch
        from app.routes.web import revision
        expediente = self._expediente_con_tdr("Gerencia General")
        expediente.estado = "PENDIENTE_ENVIO_APROBACION"
        self.db.commit()
        self.assertTrue(expedientes_area.puede_enviar_aprobacion(self.area, expediente))
        self.assertFalse(expedientes_area.puede_enviar_aprobacion(self.otra, expediente))
        self.assertTrue(expedientes_area.puede_enviar_aprobacion(self.analista, expediente))
        page = self.cliente(self.area.correo).get(f"/expedientes/{expediente.id}")
        self.assertEqual(page.status_code, 200)
        self.assertTrue(page.context["puede_enviar_aprobacion"])
        requisitos = [{"codigo": "formato_requerimiento", "cumple": False,
                       "aviso": "Formato pendiente de verificación QA"}]
        with patch.object(revision, "_requisitos_envio_aprobacion_db", return_value=requisitos):
            response = self.cliente(self.area.correo).post(f"/expedientes/{expediente.id}/enviar-aprobacion")
        self.assertEqual(response.status_code, 303)
        self.assertEqual(self.cliente(self.otra.correo).post(
            f"/expedientes/{expediente.id}/enviar-aprobacion").status_code, 403)

    def test_listado_y_detalle_solo_muestran_expedientes_del_area(self):
        propio = self._expediente_con_tdr("Gerencia General")
        ajeno = self._expediente_con_tdr("Gerencia Legal")
        cliente = self.cliente(self.area.correo)
        pagina = cliente.get("/expedientes?anio=todos")
        self.assertEqual(pagina.status_code, 200)
        self.assertIn(propio.codigo, pagina.text)
        self.assertNotIn(ajeno.codigo, pagina.text)
        self.assertEqual(cliente.get(f"/expedientes/{ajeno.id}").status_code, 403)
        self.assertEqual(cliente.get(f"/expedientes/{ajeno.id}/formato-requerimiento").status_code, 403)
        self.assertEqual(cliente.get(f"/expedientes/{ajeno.id}/documentos/1/archivo").status_code, 403)
        self.assertEqual(self.cliente(self.otra.correo).get(f"/expedientes/{propio.id}").status_code, 403)

    def test_area_crea_su_expediente_y_no_puede_usar_otro_tdr(self):
        sufijo = secrets.token_hex(3).upper()
        tdr = self.tdr(self.area, estado="CONFORME")
        tdr.anexos_confirmados = True
        self.db.commit()
        requerimiento = {"numero": f"QA{sufijo}", "compania": "QA", "estado": "AP",
                         "area": "Gerencia General", "tipo_documento_tecnico": "TDR",
                         "observacion": tdr.denominacion}
        self.parchar(requerimientos, "_find_erp_requirement", lambda *a: requerimiento)
        cliente = self.cliente(self.area.correo)
        datos = {"compania": "QA", "tdr_firmado_id": str(tdr.id)}
        respuesta = cliente.post(f"/requerimientos/{requerimiento['numero']}/crear-expediente", data=datos)
        self.assertEqual(respuesta.status_code, 303)
        expediente = self.sql("SELECT ExpedienteId, AnalistaResponsableId FROM cm.Expediente "
                              "WHERE RequisicionNumero=:numero", numero=requerimiento["numero"]).first()
        self.assertIsNotNone(expediente)
        self.assertIsNone(expediente[1])
        self.assertEqual(cliente.get(f"/expedientes/{expediente[0]}").status_code, 200)

        otro_tdr = self.tdr(self.otra, estado="CONFORME")
        otro_tdr.area_usuaria = "Gerencia Legal"
        otro_tdr.anexos_confirmados = True
        self.db.commit()
        requerimiento["numero"] = f"QA{sufijo}2"
        denegado = cliente.post(f"/requerimientos/{requerimiento['numero']}/crear-expediente",
                                data={"compania": "QA", "tdr_firmado_id": str(otro_tdr.id)})
        self.assertEqual(denegado.status_code, 403)
        nuevo_tdr = self.tdr(self.area, estado="CONFORME")
        nuevo_tdr.anexos_confirmados = True
        self.db.commit()
        requerimiento["numero"] = f"QA{sufijo}3"
        requerimiento["area"] = "Gerencia Legal"
        denegado = cliente.post(f"/requerimientos/{requerimiento['numero']}/crear-expediente",
                                data={"compania": "QA", "tdr_firmado_id": str(nuevo_tdr.id)})
        self.assertEqual(denegado.status_code, 403)

    def test_area_genera_desde_tdr_exacto_aunque_otro_tenga_el_mismo_nombre(self):
        nombre = "Servicio sintético de conectividad para sedes remotas QA"
        tdrs = [self.tdr(self.area, estado="CONFORME") for _ in range(2)]
        for tdr in tdrs:
            tdr.denominacion = nombre
            tdr.area_usuaria = "Gerencia General"
            tdr.anexos_confirmados = True
        self.db.commit()
        req = {"numero": "QA" + secrets.token_hex(4).upper(), "compania": "QA", "estado": "AP",
               "area": "Gerencia General", "tipo_documento_tecnico": "TDR", "observacion": nombre}
        self.parchar(requerimientos, "_find_erp_requirement", lambda *a: req)
        seleccionado = tdrs[1]
        self.assertTrue(expedientes_area.evaluar_vinculacion(self.area, req, seleccionado, tdrs).permitida)
        self.assertFalse(expedientes_area.evaluar_vinculacion(self.area, req, seleccionado, []).permitida)
        respuesta = self.cliente(self.area.correo).post(
            f"/requerimientos/{req['numero']}/crear-expediente",
            data={"compania": "QA", "tdr_firmado_id": str(seleccionado.id)},
        )
        self.assertEqual(respuesta.status_code, 303)
        self.db.refresh(seleccionado)
        self.db.refresh(tdrs[0])
        self.assertIsNotNone(seleccionado.expediente_id)
        self.assertIsNone(tdrs[0].expediente_id)

    def test_area_no_puede_vincular_manualmente_pero_analista_si(self):
        sufijo = secrets.token_hex(3).upper()
        tdr = self.tdr(self.area, estado="CONFORME")
        tdr.anexos_confirmados = True
        self.db.commit()
        requerimiento = {
            "numero": f"QA{sufijo}", "compania": "QA", "estado": "AP",
            "area": "Gerencia General", "tipo_documento_tecnico": "TDR",
            "observacion": "Compra de equipos geológicos para exploración minera",
        }
        self.parchar(requerimientos, "_find_erp_requirement", lambda *a: requerimiento)
        datos = {"compania": "QA", "tdr_firmado_id": str(tdr.id),
                 "motivo_vinculacion": "El objeto se detalla en los anexos técnicos."}

        respuesta_area = self.cliente(self.area.correo).post(
            f"/requerimientos/{requerimiento['numero']}/crear-expediente", data=datos
        )
        self.assertEqual(respuesta_area.status_code, 403)

        respuesta_analista = self.cliente(self.analista.correo).post(
            f"/requerimientos/{requerimiento['numero']}/crear-expediente", data=datos
        )
        self.assertEqual(respuesta_analista.status_code, 303)
        self.assertIsNotNone(self.sql(
            "SELECT ExpedienteId FROM cm.Expediente WHERE RequisicionNumero=:numero",
            numero=requerimiento["numero"],
        ).first())
    def test_sin_area_spring_no_hay_acceso(self):
        self.parchar(expedientes_area, "area_activa", lambda _u: None)
        cliente = self.cliente(self.area.correo)
        self.assertEqual(cliente.get("/expedientes").status_code, 403)
        self.assertEqual(cliente.get("/requerimientos").status_code, 403)

    def test_resuelve_correo_activo_desde_spring(self):
        area = ("Gerencia General", "GG")
        self.parchar(catalogo_areas_spring, "_usuarios_cache",
                     (time.monotonic(), {self.area.correo.lower(): area}, False))
        self.assertEqual(catalogo_areas_spring.area_de_usuario(self.area.correo), area)

    def test_bandeja_erp_solo_muestra_requerimientos_del_area(self):
        tdr = self.tdr(self.area, estado="CONFORME")
        tdr.anexos_confirmados = True
        self.db.commit()
        sufijo = secrets.token_hex(3).upper()
        base = {"compania": "QA", "estado": "AP", "tipo_documento_tecnico": "TDR",
                "observacion": tdr.denominacion, "fecha_aprobacion": "2026-12-01"}
        propio = {**base, "numero": f"QA{sufijo}1", "area": "Gerencia General"}
        propio_sin_coincidencia = {
            **base, "numero": f"QA{sufijo}3", "area": "Gerencia General",
            "observacion": "Compra de equipos geológicos para exploración minera",
        }
        ajeno = {**base, "numero": f"QA{sufijo}2", "area": "Gerencia Legal"}
        self.parchar(requerimientos, "_requerimientos_filtrados",
                     lambda _f: ([propio, ajeno, propio_sin_coincidencia], False))
        self.parchar(requerimientos.settings, "erp_enabled", True)
        pagina = self.cliente(self.area.correo).get("/requerimientos?year=todos")
        self.assertEqual(pagina.status_code, 200)
        self.assertIn(propio["numero"], pagina.text)
        self.assertNotIn(ajeno["numero"], pagina.text)
        estado = json.loads(pagina.text.split("data-state='", 1)[1].split("'", 1)[0])
        self.assertEqual(len(estado["items"]), 2)
        sin_coincidencia = next(item for item in estado["items"]
                                if item["numero"] == propio_sin_coincidencia["numero"])
        self.assertEqual(sin_coincidencia["tdrsArea"], [])
        self.assertFalse(sin_coincidencia["manualAllowed"])
        sugerido = next(item for item in estado["items"] if item["numero"] == propio["numero"])
        self.assertIn(tdr.id, [opcion["id"] for opcion in sugerido["tdrsArea"]])
        self.assertTrue(sugerido["tdrsArea"][0]["sugerido"])

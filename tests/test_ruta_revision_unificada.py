"""La misma ruta por especialidades rige los PDF subidos y los documentos elaborados."""

import json

from _qa_datos import BaseQA, firma_falsa

from app.models import ConfiguracionRevisionPaso, Notificacion, TdrAviso, TdrFirmado, UsuarioRol
from app.services import documentos_tecnicos as dt, firma_digital


class RutaRevisionUnificada(BaseQA):
    def setUp(self):
        super().setUp()
        self.parchar(firma_digital, "validar_pdf", firma_falsa("SIN_FIRMA"))
        self.autor = self.usuario("USUARIO", "Autor QA")
        self.jefe = self.usuario("USUARIO", "Jefe QA")
        self.compras = self.usuario("ANALISTA_COMPRAS", "Compras QA")
        self.presupuesto = self.usuario("PRESUPUESTO", "Presupuesto QA")
        self.db.query(ConfiguracionRevisionPaso).filter(
            ConfiguracionRevisionPaso.tipo == "TDR"
        ).delete(synchronize_session=False)
        self.db.add_all([
            ConfiguracionRevisionPaso(tipo="TDR", orden=1, rol="ANALISTA_COMPRAS", dias=2),
            ConfiguracionRevisionPaso(tipo="TDR", orden=2, rol="PRESUPUESTO", dias=3),
        ])
        self.db.commit()
        self.autor_cl = self.cliente(self.autor.correo)
        self.compras_cl = self.cliente(self.compras.correo)
        self.presupuesto_cl = self.cliente(self.presupuesto.correo)

    def _subir(self):
        respuesta = self.autor_cl.post(
            "/tdr-eett/subir",
            data={
                "tipo_documento": "TDR", "denominacion": "Servicio QA ruta unificada",
                "area_usuaria": "GG", "jefe_area_id": str(self.jefe.id),
            },
            files={"file": self.pdf("tdr.pdf"), "proveedores": self.pdf("proveedores.pdf")},
        )
        self.assertEqual(respuesta.status_code, 303)
        self.assertRegex(respuesta.headers["location"], r"^/tdr-eett/\d+$")
        return int(respuesta.headers["location"].rsplit("/", 1)[1])

    def test_pdf_subido_sigue_ruta_por_especialidades_y_pasa_a_firma(self):
        tid = self._subir()
        pasos = list(self.sql(
            "SELECT Rol, Dias FROM cm.TdrRevisionPaso WHERE TdrFirmadoId=:id "
            "AND Version=1 ORDER BY Orden", id=tid,
        ))
        self.assertEqual(pasos, [("ANALISTA_COMPRAS", 2), ("PRESUPUESTO", 3)])
        self.assertEqual(self.correos, [])
        import anyio
        anyio.run(anyio.to_thread.run_sync, dt.procesar_avisos)
        destinatarios = {correo for aviso in self.correos for correo in aviso["para"]}
        self.assertIn(self.compras.correo, destinatarios)
        self.assertIn(self.presupuesto.correo, destinatarios)

        presupuesto_primero = self.presupuesto_cl.post(
            f"/tdr-eett/{tid}/verificar", data={"decision": "CONFORME"}
        )
        self.assertEqual(presupuesto_primero.status_code, 303)
        self.assertEqual(self.leer_tdr(tid)["Estado"], "PENDIENTE_VERIFICACION")

        self.compras_cl.post(f"/tdr-eett/{tid}/verificar", data={"decision": "CONFORME"})
        self.assertEqual(self.leer_tdr(tid)["Estado"], "PENDIENTE_FIRMA")

    def test_avisa_a_ssoma_y_compras_y_pdf_abre_desde_enlace_estructurado_antiguo(self):
        self.autor.roles.append(UsuarioRol(rol="SSOMA"))
        self.db.commit()
        self.autor_cl = self.cliente(self.autor.correo)
        self.db.query(ConfiguracionRevisionPaso).filter(
            ConfiguracionRevisionPaso.tipo == "TDR"
        ).delete(synchronize_session=False)
        self.db.add_all([
            ConfiguracionRevisionPaso(tipo="TDR", orden=1, rol="SSOMA", dias=2),
            ConfiguracionRevisionPaso(tipo="TDR", orden=2, rol="ANALISTA_COMPRAS", dias=2),
        ])
        self.db.commit()

        tid = self._subir()
        self.db.expire_all()
        avisos = self.db.query(Notificacion).filter(
            Notificacion.usuario_id.in_((self.autor.id, self.compras.id)),
            Notificacion.url == f"/tdr-eett/{tid}",
        ).all()
        self.assertEqual({aviso.usuario_id for aviso in avisos}, {self.autor.id, self.compras.id})
        aviso_correo = self.db.query(TdrAviso).filter(
            TdrAviso.tdr_id == tid, TdrAviso.clave.like("%revision-SSOMA")
        ).one()
        self.assertIn(self.autor.id, json.loads(aviso_correo.destinatarios)["usuario_ids"])

        enlace_antiguo = self.compras_cl.get(f"/documentos-tecnicos/{tid}", follow_redirects=False)
        self.assertEqual(enlace_antiguo.status_code, 303)
        self.assertEqual(enlace_antiguo.headers["location"], f"/tdr-eett/{tid}")
        detalle = self.compras_cl.get(enlace_antiguo.headers["location"])
        self.assertEqual(detalle.status_code, 200)

        respuesta = self.autor_cl.post(
            f"/tdr-eett/{tid}/verificar", data={"decision": "CONFORME"}
        )
        self.assertEqual(respuesta.status_code, 303)
        self.db.expire_all()
        tdr = self.db.get(TdrFirmado, tid)
        self.assertEqual([paso.estado for paso in dt.pasos_vigentes(tdr)], ["CONFORME", "PENDIENTE"])
        self.compras_cl.post(f"/tdr-eett/{tid}/verificar", data={"decision": "CONFORME"})
        self.assertEqual(self.leer_tdr(tid)["Estado"], "PENDIENTE_FIRMA")

    def test_pdf_observado_reinicia_la_misma_ruta_en_nueva_version(self):
        tid = self._subir()
        self.compras_cl.post(
            f"/tdr-eett/{tid}/verificar",
            data={"decision": "OBSERVADO", "observacion": "Corregir presupuesto"},
        )
        self.assertEqual(self.leer_tdr(tid)["Estado"], "PENDIENTE_VERIFICACION")
        self.presupuesto_cl.post(f"/tdr-eett/{tid}/verificar", data={"decision": "CONFORME"})
        self.assertEqual(self.leer_tdr(tid)["Estado"], "OBSERVADO")
        respuesta = self.autor_cl.post(
            f"/tdr-eett/{tid}/nueva-version", files={"file": self.pdf("v2.pdf")}
        )
        self.assertEqual(respuesta.status_code, 303)
        self.assertEqual((self.leer_tdr(tid)["Estado"], self.leer_tdr(tid)["Version"]),
                         ("PENDIENTE_VERIFICACION", 2))
        self.assertIn(self.compras.correo, self.correos[-1]["para"])

    def test_documento_elaborado_usa_los_mismos_pasos(self):
        tdr = self.tdr(self.autor)
        dt.preparar_pasos(self.db, tdr, {})
        self.db.commit()
        pasos = [(p.rol, p.dias) for p in dt.pasos_vigentes(tdr)]
        self.assertEqual(pasos, [("ANALISTA_COMPRAS", 2), ("PRESUPUESTO", 3)])

    def test_administracion_muestra_una_sola_ruta_de_revision(self):
        administrador = self.usuario("ADMINISTRADOR", "Administrador QA")
        pagina = self.cliente(administrador.correo).get("/admin/flujos")
        self.assertEqual(pagina.status_code, 200)
        self.assertIn("Se aplica por igual a TDR/EETT elaborados", pagina.text)
        self.assertNotIn("Validación de los documentos del requerimiento", pagina.text)
        self.assertIn("Aprobación del expediente", pagina.text)
        self.assertIn('id="flujo-expediente"', pagina.text)
        self.assertNotIn('class="fl-otros"', pagina.text)
        self.assertNotIn('id="firmas-cargos"', pagina.text)
        usuarios = self.cliente(administrador.correo).get("/admin/usuarios")
        self.assertEqual(usuarios.status_code, 200)
        self.assertNotIn('id="firmantes-cargos"', usuarios.text)

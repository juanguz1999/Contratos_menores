"""Reintentos, avisos durables y recuperación de fallos de la carga PDF."""
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from fastapi import UploadFile
from sqlalchemy.exc import SQLAlchemyError

from _qa_datos import BaseQA, PDF_MINIMO, firma_falsa
from app.models import ConfiguracionFirmaPaso, TdrFirmado, TdrAviso
from app.services import carga_tdr, firma_digital


class CargaRobusta(BaseQA):
    def setUp(self):
        super().setUp()
        self.parchar(firma_digital, "validar_pdf", firma_falsa("SIN_FIRMA"))
        self.autor = self.usuario("USUARIO")
        self.jefe = self.usuario("USUARIO")
        self.usuario("ANALISTA_COMPRAS")
        self.client = self.cliente(self.autor.correo)
        self.clave = "solicitud-pdf-qa-00001"

    def datos(self):
        return dict(tipo_documento="TDR", denominacion="Servicio QA de carga",
                    area_usuaria="GG", jefe_area_id=str(self.jefe.id), clave=self.clave)

    def enviar(self, datos=None):
        return self.client.post("/tdr-eett/subir", data=datos or self.datos(),
                                files={"file": self.pdf("tdr.pdf")})

    def entrada(self):
        return carga_tdr.EntradaCarga("TDR", "Servicio QA de carga", "GG",
                                     str(self.jefe.id), self.clave)

    def archivo(self):
        return UploadFile(BytesIO(PDF_MINIMO), filename="tdr.pdf")

    def test_repetir_solicitud_recupera_documento_y_no_duplica_avisos(self):
        uno = self.enviar()
        self.assertEqual(uno.status_code, 303)
        avisos = self.db.query(TdrAviso).count()
        dos = self.enviar()
        self.assertEqual(dos.headers["location"], uno.headers["location"])
        self.assertEqual(self.db.query(TdrFirmado).filter_by(cargado_por_id=self.autor.id).count(), 1)
        self.assertEqual(self.db.query(TdrAviso).count(), avisos)
        self.assertGreater(avisos, 0)
        self.assertEqual(self.correos, [])

    def test_nueva_clave_permite_otra_carga_del_mismo_pdf(self):
        uno = self.enviar()
        datos = self.datos()
        datos["clave"] = "otra-solicitud-pdf-00002"
        dos = self.enviar(datos)
        self.assertNotEqual(uno.headers["location"], dos.headers["location"])
        self.assertEqual(dos.status_code, 303)

    def test_reintento_con_datos_modificados_rechazado(self):
        self.enviar()
        datos = self.datos()
        datos["denominacion"] = "Otra contratación"
        self.assertEqual(self.enviar(datos).status_code, 409)
        self.assertEqual(self.db.query(TdrFirmado).filter_by(cargado_por_id=self.autor.id).count(), 1)

    def test_fallo_antes_del_commit_revierte_datos_y_borra_pdf(self):
        antes = set(self.carpeta_subidas.rglob("*.pdf"))
        with patch.object(self.db, "commit", side_effect=SQLAlchemyError("Fallo simulado")):
            with self.assertRaises(carga_tdr.ErrorCarga) as error:
                carga_tdr.registrar(self.db, self.autor, self.entrada(), self.archivo())
        self.assertEqual(error.exception.status, 503)
        self.assertEqual(set(self.carpeta_subidas.rglob("*.pdf")), antes)
        self.assertEqual(self.db.query(TdrFirmado).filter_by(cargado_por_id=self.autor.id).count(), 0)
        self.assertEqual(self.db.query(TdrAviso).count(), 0)

    def test_confirmacion_perdida_conserva_pdf_y_reintento_recupera_registro(self):
        confirmar = self.db.commit

        def fallo_tras_confirmar():
            confirmar()
            raise SQLAlchemyError("Respuesta de confirmación perdida")

        with patch.object(self.db, "commit", side_effect=fallo_tras_confirmar):
            with self.assertRaises(carga_tdr.ErrorCarga) as error:
                carga_tdr.registrar(self.db, self.autor, self.entrada(), self.archivo())
        self.assertEqual(error.exception.status, 503)
        tdr = self.db.query(TdrFirmado).filter_by(cargado_por_id=self.autor.id).one()
        self.assertTrue(Path(tdr.url_archivo).is_file())
        repetido = carga_tdr.registrar(self.db, self.autor, self.entrada(), self.archivo())
        self.assertEqual(repetido.id, tdr.id)
        self.assertTrue(repetido.reintento)

    def test_jefe_opcional_se_refleja_en_formulario_y_servidor(self):
        self.db.query(ConfiguracionFirmaPaso).filter_by(tipo="TDR").delete()
        self.db.add(ConfiguracionFirmaPaso(tipo="TDR", orden=1, rol="AREA_USUARIA"))
        self.db.commit()
        pagina = self.client.get("/tdr-eett/subir")
        self.assertFalse(pagina.context["vue_state"]["supervisorRequired"])
        self.assertTrue(pagina.context["vue_state"]["uploadKey"])
        datos = self.datos()
        datos["jefe_area_id"] = ""
        respuesta = self.enviar(datos)
        self.assertRegex(respuesta.headers["location"], r"^/tdr-eett/\d+$")

    def test_id_jefe_invalido_no_produce_error_interno(self):
        for valor in ("²", "9"*30, "-1"):
            with self.subTest(valor=valor):
                datos = self.datos()
                datos["jefe_area_id"] = valor
                respuesta = self.enviar(datos)
                self.assertEqual(respuesta.status_code, 303)
                self.assertEqual(respuesta.headers["location"], "/tdr-eett/subir")

    def test_archivo_parcial_se_borra_si_falla_la_escritura(self):
        escribir = Path.write_bytes

        def fallo(archivo, raw):
            escribir(archivo, raw[:16])
            raise OSError("Escritura interrumpida")

        with patch.object(Path, "write_bytes", fallo):
            with self.assertRaises(OSError):
                carga_tdr.registrar(self.db, self.autor, self.entrada(), self.archivo())
        self.assertEqual(list(self.carpeta_subidas.rglob("*.pdf")), [])
        self.assertEqual(self.db.query(TdrFirmado).filter_by(cargado_por_id=self.autor.id).count(), 0)

    def test_misma_clave_de_otro_usuario_no_recupera_documento_ajeno(self):
        primera = self.enviar()
        otro = self.usuario("USUARIO")
        cliente = self.cliente(otro.correo)
        segunda = cliente.post("/tdr-eett/subir", data=self.datos(),
                               files={"file": self.pdf("tdr.pdf")})
        self.assertEqual(segunda.status_code, 303)
        self.assertNotEqual(segunda.headers["location"], primera.headers["location"])
        propio = self.enviar()
        self.assertEqual(propio.headers["location"], primera.headers["location"])

    def test_reintento_tras_avanzar_el_flujo_conserva_documento_existente(self):
        primera = self.enviar()
        tdr = self.db.query(TdrFirmado).filter_by(cargado_por_id=self.autor.id).one()
        tdr.hash_sha256 = "f"*64
        tdr.estado = "CONFORME"
        self.db.commit()
        segunda = self.enviar()
        self.assertEqual(segunda.headers["location"], primera.headers["location"])
        self.db.refresh(tdr)
        self.assertEqual(tdr.estado, "CONFORME")
        self.assertEqual(self.db.query(TdrFirmado).filter_by(cargado_por_id=self.autor.id).count(), 1)

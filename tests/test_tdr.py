"""Generador de TDR / EETT (/tdr/generar)."""

import io
import json
import secrets
import unittest
from unittest.mock import patch
from datetime import datetime
import zipfile
from urllib.parse import unquote
from pathlib import Path

from _base import PruebaIntegracion, PDF_MINIMO

from app.services.tdr import config_bienes, config_servicios, ia

AREA = "Gerencia General"


def formulario(**extra):
    datos = {
        "tipo_documento": "servicios",
        "area_usuaria": AREA,
        "denominacion": "Servicio de mantenimiento de equipos de prueba",
        "plazo": "30 días calendario",
        "monto": "35,000.00",
        "forma_pago": "Pago único",
        "area_conformidad": "Gerencia General",
        "admin_titular": "Juan Pérez",
        "admin_suplente": "Ana Díaz",
        "area_recepcion": "Almacén",
    }
    datos.update(extra)
    return datos


class GenerarTdr(PruebaIntegracion):
    def setUp(self):
        super().setUp()
        self.correo = self.correo_con_rol("USUARIO") or self.correo_con_rol("ADMINISTRADOR")
        self.cl = self.cliente(self.correo)
        self.llamadas_ia = 0

    def _ia(self, respuesta):
        async def falso(prompt):
            self.llamadas_ia += 1
            return respuesta(prompt) if callable(respuesta) else respuesta
        self.parchar(ia, "consultar_ia_json", falso)

    def _abrir_docx(self, contenido: bytes) -> str:
        try:
            import docx  # python-docx
            documento = docx.Document(io.BytesIO(contenido))
            texto = "\n".join(p.text for p in documento.paragraphs)
            for tabla in documento.tables:
                for fila in tabla.rows:
                    for celda in fila.cells:
                        texto += "\n" + celda.text
            return texto
        except ImportError:
            with zipfile.ZipFile(io.BytesIO(contenido)) as z:
                self.assertIsNone(z.testzip())
                return z.read("word/document.xml").decode("utf-8", "ignore")

    # -- validaciones ----------------------------------------------------
    def test_sin_sesion(self):
        r = self.cliente(None).post("/tdr/generar", data=formulario())
        self.assertIn(r.status_code, (401, 303))

    def test_formulario_carga(self):
        r = self.cl.get("/tdr")
        self.assertEqual(r.status_code, 200)

    def test_tipo_invalido(self):
        r = self.cl.post("/tdr/generar", data=formulario(tipo_documento="obras"))
        self.assertEqual(r.status_code, 422)

    def test_area_fuera_de_catalogo(self):
        r = self.cl.post("/tdr/generar", data=formulario(area_usuaria="Área inventada"))
        self.assertEqual(r.status_code, 422)
        self.assertEqual(r.json()["campos"], ["area_usuaria"])

    def test_cada_obligatorio(self):
        for campo in ("denominacion", "plazo", "monto", "forma_pago", "area_conformidad",
                      "admin_titular", "admin_suplente"):
            with self.subTest(campo=campo):
                r = self.cl.post("/tdr/generar", data=formulario(**{campo: "   "}))
                self.assertEqual(r.status_code, 422)
                cuerpo = r.json()
                self.assertIn(campo, cuerpo["campos"])
                self.assertIn(campo, cuerpo["errores"])
                self.assertTrue(cuerpo["detail"].startswith("Revise los datos"))

    def test_area_recepcion_solo_bienes(self):
        r = self.cl.post("/tdr/generar", data=formulario(tipo_documento="bienes", area_recepcion=""))
        self.assertEqual(r.status_code, 422)
        self.assertIn("area_recepcion", r.json()["campos"])
        self._ia({"error": "x"})
        r = self.cl.post("/tdr/generar", data=formulario(area_recepcion=""))
        self.assertEqual(r.status_code, 200, r.text[:300])

    def test_monto(self):
        for malo in ("35.000,00", "S/ 100", "1,00,000", "12.345", "abc", "-5"):
            with self.subTest(monto=malo):
                r = self.cl.post("/tdr/generar", data=formulario(monto=malo))
                self.assertEqual(r.status_code, 422)
                self.assertIn("monto", r.json()["campos"])
        for bueno in ("35000", "35,000", "35,000.5", "999.99"):
            with self.subTest(monto=bueno):
                r = self.cl.post("/tdr/generar", data=formulario(monto=bueno))
                self.assertEqual(r.status_code, 200, r.text[:300])

    # -- generación --------------------------------------------------------
    def test_sin_ia(self):
        self._ia({"error": "no debe llamarse"})
        r = self.cl.post("/tdr/generar", data=formulario())
        self.assertEqual(r.status_code, 200, r.text[:300])
        self.assertEqual(self.llamadas_ia, 0)
        self.assertEqual(r.headers["X-TDR-Usa-IA"], "0")
        self.assertEqual(r.headers["X-TDR-IA-Fallida"], "0")
        pendientes = json.loads(unquote(r.headers["X-TDR-Campos-Pendientes-Lista"]))
        self.assertEqual(int(r.headers["X-TDR-Campos-Pendientes"]), len(pendientes))
        self.assertGreater(len(pendientes), 0)
        self.assertIn("attachment", r.headers["Content-Disposition"])
        texto = self._abrir_docx(r.content)
        self.assertIn("mantenimiento de equipos", texto)

    def test_ia_fallida(self):
        self._ia({"error": "Ambos proveedores de IA fallaron"})
        r = self.cl.post("/tdr/generar", data=formulario(usar_ia="on"))
        self.assertEqual(r.status_code, 200, r.text[:300])
        self.assertEqual(r.headers["X-TDR-Usa-IA"], "1")
        self.assertEqual(r.headers["X-TDR-IA-Fallida"], "1")
        self.assertEqual(int(r.headers["X-TDR-IA-Lotes-Fallidos"]), self.llamadas_ia)
        self.assertGreaterEqual(self.llamadas_ia, 2)
        pendientes = json.loads(unquote(r.headers["X-TDR-Campos-Pendientes-Lista"]))
        self.assertIn("Finalidad pública", pendientes)
        # Cabeceras solo ASCII
        r.headers["X-TDR-Campos-Pendientes-Lista"].encode("ascii")
        self._abrir_docx(r.content)

    def test_ia_correcta(self):
        for tipo, config in (("servicios", config_servicios), ("bienes", config_bienes)):
            with self.subTest(tipo=tipo):
                respuesta = {c: f"Texto generado para {c} con suficiente detalle." for c in config.CAMPOS_IA}
                self._ia(respuesta)
                r = self.cl.post("/tdr/generar", data=formulario(usar_ia="on", tipo_documento=tipo))
                self.assertEqual(r.status_code, 200, r.text[:300])
                self.assertEqual(r.headers["X-TDR-IA-Fallida"], "0")
                self.assertEqual(r.headers["X-TDR-Campos-Pendientes"], "0")
                texto = self._abrir_docx(r.content)
                self.assertNotIn("[COMPLETAR MANUALMENTE]", texto)
                self.assertIn("Texto generado para finalidad_publica", texto)

    def test_ia_parcial(self):
        self._ia({"finalidad_publica": "Una finalidad pública suficientemente larga.", "objetivo": ""})
        r = self.cl.post("/tdr/generar", data=formulario(usar_ia="on"))
        self.assertEqual(r.status_code, 200)
        pendientes = json.loads(unquote(r.headers["X-TDR-Campos-Pendientes-Lista"]))
        self.assertNotIn("Finalidad pública", pendientes)
        self.assertIn("Objetivo de la contratación", pendientes)

    def test_error_inesperado_no_expone(self):
        from app.services.tdr import generator

        async def roto(form, tipo):
            raise RuntimeError("detalle técnico secreto")
        self.parchar(generator, "generar_tdr_o_eett_con_resumen", roto)
        r = self.cl.post("/tdr/generar", data=formulario())
        self.assertEqual(r.status_code, 500)
        self.assertNotIn("secreto", r.text)
        self.assertIn("referencia", r.json())


# ======================================================================
# TDR / EETT firmados
# ======================================================================
import app.routes.tdr_firmado as tdr_firmado  # noqa: E402
from app.services import firma_digital  # noqa: E402

from _qa_datos import BaseQA, firma_falsa  # noqa: E402


class ValidacionPrevia(BaseQA):
    def setUp(self):
        super().setUp()
        self.area = self.usuario("USUARIO")
        self.cl = self.cliente(self.area.correo)

    def _validar(self, archivo, campo="file", cl=None):
        r = (cl or self.cl).post("/tdr-eett/validar-firma", data={"campo": campo}, files={"file": archivo})
        return r

    def test_no_pdf(self):
        r = self._validar(("tdr.docx", b"PK\x03\x04xxx", "application/octet-stream"))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()["ok"])
        self.assertIn("Solo se permiten archivos PDF", r.json()["mensaje"])

    def test_pdf_falso_y_danado(self):
        r = self._validar(("tdr.pdf", b"esto no es un pdf", "application/pdf"))
        self.assertFalse(r.json()["ok"])
        self.assertIn("no es un PDF válido", r.json()["mensaje"])
        r = self._validar(("tdr.pdf", b"%PDF-1.4 basura sin estructura", "application/pdf"))
        self.assertFalse(r.json()["ok"])
        self.assertIn("dañado", r.json()["mensaje"])

    def test_tamano(self):
        self.parchar(tdr_firmado.settings, "max_pdf_mb", 0)
        r = self._validar(self.pdf())
        self.assertFalse(r.json()["ok"])
        self.assertIn("el máximo es 0 MB", r.json()["mensaje"])

    def test_firma(self):
        # Se carga sin firmar (se firma en el aplicativo tras la validación):
        # Cualquier firma previa impide la carga; la ausencia incierta también.
        for estado, ok in (("SIN_FIRMA", True), ("NO_VALIDA", False), ("VALIDA", False),
                           ("INTEGRA", False), ("NO_VERIFICABLE", False)):
            with self.subTest(estado=estado):
                self.parchar(firma_digital, "validar_pdf", firma_falsa(estado))
                r = self._validar(self.pdf())
                self.assertEqual(r.json()["ok"], ok, r.json())
                if estado == "SIN_FIRMA":
                    self.assertIn("sin firmar", r.json()["mensaje"])
                elif estado == "NO_VERIFICABLE":
                    self.assertIn("No se pudo comprobar", r.json()["mensaje"])
                else:
                    self.assertIn("No se puede registrar", r.json()["mensaje"])

    def test_anexo_no_exige_firma(self):
        self.parchar(firma_digital, "validar_pdf", firma_falsa("SIN_FIRMA"))
        r = self._validar(self.pdf(), campo="proveedores")
        self.assertTrue(r.json()["ok"])

    def test_permisos(self):
        admin = self.usuario("ADMINISTRADOR")
        self.sql("DELETE FROM cm.UsuarioRol WHERE UsuarioId=:id AND Rol='USUARIO'", id=admin.id)
        r = self._validar(self.pdf(), cl=self.cliente(admin.correo))
        self.assertEqual(r.status_code, 403)
        self.assertFalse(r.json()["ok"])
        r = self._validar(self.pdf(), cl=self.cliente(None))
        self.assertEqual(r.status_code, 401)


class CargaTdr(BaseQA):
    def setUp(self):
        super().setUp()
        self.parchar(firma_digital, "validar_pdf", firma_falsa("SIN_FIRMA"))
        self.area = self.usuario("USUARIO", "Área Usuaria QA")
        self.jefe = self.usuario("USUARIO", "Jefe Área QA")
        self.analista = self.usuario("ANALISTA_COMPRAS", "Analista QA")
        self.cl = self.cliente(self.area.correo)

    def datos(self, **extra):
        d = {"tipo_documento": "TDR", "denominacion": "Servicio QA de limpieza",
             "area_usuaria": "GG",
             "jefe_area_id": str(self.jefe.id)}
        d.update(extra)
        return d

    def archivos(self, n=3, **cambios):
        a = {"file": self.pdf("tdr firmado.pdf"), "proveedores": self.pdf("proveedores.pdf"),
             "informe": self.pdf("informe.pdf")}
        if n == 2:
            a.pop("informe")
        a.update(cambios)
        return {k: v for k, v in a.items() if v is not None}

    def test_carga_sin_jefe_en_ruta_de_firma(self):
        from app.models import ConfiguracionFirmaPaso

        self.db.query(ConfiguracionFirmaPaso).filter(ConfiguracionFirmaPaso.tipo == "TDR").delete()
        self.db.add(ConfiguracionFirmaPaso(tipo="TDR", orden=1, rol="AREA_USUARIA"))
        self.db.flush()

        respuesta = self.cl.post(
            "/tdr-eett/subir", data=self.datos(jefe_area_id=""),
            files={"file": self.pdf("tdr.pdf")},
        )

        self.assertEqual(respuesta.status_code, 303)
        self.assertRegex(respuesta.headers["location"], r"^/tdr-eett/\d+$")
        tid = int(respuesta.headers["location"].rsplit("/", 1)[1])
        self.assertIsNone(self.sql(
            "SELECT JefeAreaId FROM cm.TdrFirmado WHERE TdrFirmadoId=:i", i=tid,
        ).scalar())
        self.assertFalse(any(self.jefe.correo in correo["para"] for correo in self.correos))

    def test_listado_tdr_carga_con_confirmacion_de_anexos(self):
        self.assertEqual(self.cl.get("/tdr-eett").status_code, 200)
        self.assertEqual(self.cliente(self.analista.correo).get("/tdr-eett").status_code, 200)

    def test_carga_solo_documento_tecnico(self):
        antes = self.sql("SELECT COUNT(*) FROM cm.TdrFirmado").scalar()
        r = self.cl.post("/tdr-eett/subir", data=self.datos(), files=self.archivos())
        self.assertEqual(r.status_code, 303, r.text[:300])
        self.assertRegex(r.headers["location"], r"^/tdr-eett/\d+$")
        tid = int(r.headers["location"].rsplit("/", 1)[1])
        fila = self.sql("SELECT * FROM cm.TdrFirmado WHERE TdrFirmadoId = :i", i=tid).mappings().first()
        self.assertEqual(fila["Estado"], "PENDIENTE_VERIFICACION")
        self.assertEqual(fila["AreaUsuaria"], "Gerencia General")  # sigla -> nombre oficial
        self.assertIsNone(fila["ProveedoresNombreArchivo"])
        self.assertIsNone(fila["InformeNombreArchivo"])
        self.assertIn("cm_pruebas_", fila["UrlArchivo"])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM cm.TdrFirmado").scalar(), antes + 1)
        self.assertEqual(self.acciones_tdr(tid), ["CARGA"])
        # Aviso a los analistas (sin flujo: todos) + campana
        self.assertEqual(self.correos, [])
        from app.services.documentos_tecnicos import procesar_avisos
        import anyio
        anyio.run(anyio.to_thread.run_sync, procesar_avisos)
        self.assertTrue(any(self.analista.correo in c["para"] for c in self.correos))
        notis = self.notificaciones_de(self.analista.id)
        self.assertEqual(len(notis), 1)
        self.assertEqual(notis[0]["Url"], f"/tdr-eett/{tid}")
        self.assertIn("registrado", self.ultimo_flash(self.cl))
        # Detalle y archivos se pueden ver
        self.assertEqual(self.cl.get(f"/tdr-eett/{tid}").status_code, 200)
        self.assertEqual(self.cl.get(f"/tdr-eett/{tid}/archivo").status_code, 200)
        self.assertEqual(self.cl.get(f"/tdr-eett/{tid}/anexo/proveedores").status_code, 404)
        self.assertEqual(self.cl.get(f"/tdr-eett/{tid}/anexo/informe").status_code, 404)
        self.assertEqual(self.cl.get(f"/tdr-eett/{tid}/anexo/otro").status_code, 404)

    def test_carga_dos_pdf(self):
        r = self.cl.post("/tdr-eett/subir", data=self.datos(), files=self.archivos(2))
        self.assertEqual(r.status_code, 303)
        tid = int(r.headers["location"].rsplit("/", 1)[1])
        self.assertIsNone(self.leer_tdr(tid)["InformeNombreArchivo"])

    def test_proveedores_y_adicional_solo_tras_aprobacion(self):
        r = self.cl.post("/tdr-eett/subir", data=self.datos(), files={"file": self.pdf("tdr.pdf")})
        self.assertEqual(r.status_code, 303)
        tid = int(r.headers["location"].rsplit("/", 1)[1])
        url = f"/tdr-eett/{tid}/documentos-posteriores"
        self.assertEqual(self.cl.get(url).status_code, 409)
        self.sql("UPDATE cm.TdrFirmado SET Estado='CONFORME' WHERE TdrFirmadoId=:i", i=tid)
        self.assertEqual(self.cl.get(url).status_code, 200)
        edicion = self.sql("SELECT Edicion FROM cm.TdrFirmado WHERE TdrFirmadoId=:i", i=tid).scalar()
        r = self.cl.post(url, data={"edicion": str(edicion), "proveedores_modo": "adjuntar", "confirmar_anexos": "si"},
            files={"proveedores_documento": self.pdf("proveedores.pdf"), "documento_adicional": self.pdf("sustento.pdf")})
        self.assertEqual(r.status_code, 303, r.text[:300])
        fila = self.leer_tdr(tid)
        self.assertEqual(fila["Estado"], "CONFORME")
        self.assertEqual(fila["ProveedoresNombreArchivo"], "proveedores.pdf")
        self.assertEqual(fila["InformeNombreArchivo"], "sustento.pdf")
        self.assertFalse(self.sql("SELECT AnexosConfirmados FROM cm.TdrFirmado WHERE TdrFirmadoId=:i", i=tid).scalar())
        self.assertEqual(self.cl.get(f"/tdr-eett/{tid}/anexo/proveedores").status_code, 200)

    def test_documento_proveedores_opcional_tras_aprobacion(self):
        from app.routes.web.comun import _requisitos_envio_aprobacion
        self.assertTrue(all(item["cumple"] for item in _requisitos_envio_aprobacion({"TDR"})))
        r = self.cl.post("/tdr-eett/subir", data=self.datos(), files={"file": self.pdf("tdr.pdf")})
        self.assertEqual(r.status_code, 303)
        tid = int(r.headers["location"].rsplit("/", 1)[1])
        self.sql("UPDATE cm.TdrFirmado SET Estado='CONFORME' WHERE TdrFirmadoId=:i", i=tid)
        edicion = self.sql("SELECT Edicion FROM cm.TdrFirmado WHERE TdrFirmadoId=:i", i=tid).scalar()
        sin_confirmar = self.cl.post(f"/tdr-eett/{tid}/documentos-posteriores",
            data={"edicion": str(edicion), "proveedores_modo": "ninguno"})
        self.assertEqual(sin_confirmar.status_code, 303)
        self.assertFalse(self.sql("SELECT AnexosConfirmados FROM cm.TdrFirmado WHERE TdrFirmadoId=:i", i=tid).scalar())
        r = self.cl.post(f"/tdr-eett/{tid}/documentos-posteriores",
            data={"edicion": str(edicion), "proveedores_modo": "ninguno", "confirmar_anexos": "si"},
            files={"documento_adicional": self.pdf("sustento.pdf")})
        self.assertEqual(r.status_code, 303, r.text[:300])
        fila = self.leer_tdr(tid)
        self.assertEqual(fila["Estado"], "CONFORME")
        self.assertIsNone(fila["ProveedoresNombreArchivo"])
        self.assertEqual(fila["InformeNombreArchivo"], "sustento.pdf")
        self.assertTrue(self.sql("SELECT AnexosConfirmados FROM cm.TdrFirmado WHERE TdrFirmadoId=:i", i=tid).scalar())

        pagina = self.cl.get(f"/tdr-eett/{tid}/documentos-posteriores")
        self.assertEqual(pagina.status_code, 303)
        self.assertEqual(pagina.headers["location"], f"/tdr-eett/{tid}")
        self.assertEqual(self.cl.post(f"/tdr-eett/{tid}/documentos-posteriores",
            data={"edicion": str(edicion), "proveedores_modo": "ninguno", "confirmar_anexos": "si"}).status_code, 409)
        self.assertEqual(self.leer_tdr(tid)["InformeNombreArchivo"], "sustento.pdf")

    def test_registrar_proveedor_directamente_tras_aprobacion(self):
        r = self.cl.post("/tdr-eett/subir", data=self.datos(), files={"file": self.pdf("tdr.pdf")})
        self.assertEqual(r.status_code, 303)
        tid = int(r.headers["location"].rsplit("/", 1)[1])
        self.sql("UPDATE cm.TdrFirmado SET Estado='CONFORME' WHERE TdrFirmadoId=:i", i=tid)
        edicion = self.sql("SELECT Edicion FROM cm.TdrFirmado WHERE TdrFirmadoId=:i", i=tid).scalar()
        r = self.cl.post(f"/tdr-eett/{tid}/documentos-posteriores", data={
            "edicion": str(edicion), "proveedores_modo": "generar", "confirmar_anexos": "si",
            "proveedor_1_nombre": "Proveedor de prueba", "proveedor_1_ruc": "20123456789",
            "proveedor_1_contacto": "Ana", "proveedor_1_correo": "ana@example.com",
            "proveedor_1_telefono": "999999999", "proveedor_1_sustento": "Experiencia relevante",
        })
        self.assertEqual(r.status_code, 303, r.text[:300])
        self.assertEqual(r.headers["location"], f"/tdr-eett/{tid}/documentos-posteriores")
        pagina_firma = self.cl.get(r.headers["location"])
        self.assertEqual(pagina_firma.status_code, 200)
        self.assertIn("Firme el documento de proveedores", pagina_firma.text)
        self.assertIn(f"/firmas/proveedores/{tid}/iniciar", pagina_firma.text)
        self.assertFalse(self.sql("SELECT AnexosConfirmados FROM cm.TdrFirmado WHERE TdrFirmadoId=:i", i=tid).scalar())
        self.assertEqual(self.cl.get(f"/tdr-eett/{tid}/anexo/proveedores").status_code, 200)
        with patch("app.routes.firma_proveedores_tdr.fo.firma_disponible", return_value=True):
            inicio = self.cl.post(f"/firmas/proveedores/{tid}/iniciar?metodo=firmaperu&razon_firma=Soy%20autor%20del%20documento")
        self.assertEqual(inicio.status_code, 200, inicio.text[:300])
        import base64
        param = json.loads(base64.b64decode(inicio.json()["param"]))
        token = param["param_token"]
        with patch("app.routes.firma_proveedores_tdr.fo.token_firmaperu", return_value="token-prueba"):
            parametros = self.cl.post("/firmaperu/proveedores/param", data={"param_token": token})
        self.assertEqual(parametros.status_code, 200, parametros.text[:300])
        opciones = json.loads(base64.b64decode(parametros.text))
        self.assertIn(f"/firmaperu/proveedores/subir/{token}", opciones["uploadDocumentSigned"])
        original = self.cl.get(f"/firmaperu/proveedores/documento/{token}").content
        with patch("app.routes.firma_proveedores_tdr.fo.validar_firmado", return_value={"firmante": "Proveedor de prueba"}), patch("app.routes.firma_proveedores_tdr.validar_autor_proveedores"):
            firmado = self.cl.post(f"/firmaperu/proveedores/subir/{token}", files={"signed_file": ("firmado.pdf", original + b"\n%firma-de-prueba", "application/pdf")})
        self.assertEqual(firmado.status_code, 200, firmado.text[:300])
        self.assertTrue(self.sql("SELECT AnexosConfirmados FROM cm.TdrFirmado WHERE TdrFirmadoId=:i", i=tid).scalar())
        self.assertEqual(self.cl.get(f"/firmas/proveedores/{tid}/estado").json()["firmada"], True)
        pagina = self.cl.get(f"/tdr-eett/{tid}")
        self.assertNotIn("Actualizar documentos", pagina.text)
        pagina = self.cl.get(f"/tdr-eett/{tid}/documentos-posteriores")
        self.assertEqual(pagina.status_code, 303)
        self.assertEqual(pagina.headers["location"], f"/tdr-eett/{tid}")
        self.assertEqual(self.cl.post(f"/tdr-eett/{tid}/documentos-posteriores",
            data={"edicion": str(edicion), "proveedores_modo": "ninguno", "confirmar_anexos": "si"}).status_code, 409)
        self.assertTrue(self.sql("SELECT ProveedoresFirmado FROM cm.TdrFirmado WHERE TdrFirmadoId=:i", i=tid).scalar())

    def test_firma_proveedores_coincide_con_firmante_del_tdr(self):
        from types import SimpleNamespace
        from app.routes.firma_proveedores_tdr import validar_autor_proveedores
        from app.services.firma_orden import FirmaError
        tdr = SimpleNamespace(firma_analisis=json.dumps({"firmas": [
            {"firmante": "GUZMAN MAYANGA JUAN JESUS FIR 70876358 hard"},
            {"firmante": "OTRO FIRMANTE"}]}))
        validar_autor_proveedores(tdr, {"firma_nueva": {"firmante": "GUZMAN MAYANGA JUAN JESUS FIR 70876358 hard"}})
        with self.assertRaises(FirmaError):
            validar_autor_proveedores(tdr, {"firma_nueva": {"firmante": "OTRO FIRMANTE"}})

    def _rechazo(self, datos, archivos, campo_error, texto):
        antes = self.sql("SELECT COUNT(*) FROM cm.TdrFirmado").scalar()
        r = self.cl.post("/tdr-eett/subir", data=datos, files=archivos)
        self.assertEqual(r.status_code, 303)
        self.assertEqual(r.headers["location"], "/tdr-eett/subir")
        previo = self.sesion_de(self.cl)["tdr_firmado_form_previo"]
        self.assertEqual(previo["campo_error"], campo_error)
        self.assertEqual(previo["denominacion"], datos["denominacion"].strip())
        self.assertEqual(previo["jefe_area_id"], datos["jefe_area_id"])
        self.assertIn(texto, self.ultimo_flash(self.cl))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM cm.TdrFirmado").scalar(), antes)
        # La pantalla precarga lo escrito y lo consume una sola vez
        pagina = self.cl.get("/tdr-eett")
        self.assertEqual(pagina.status_code, 200)
        self.assertIn(datos["denominacion"].strip(), pagina.text)
        self.assertNotIn("tdr_firmado_form_previo", self.sesion_de(self.cl))

    def test_rechazos_conservan_datos(self):
        from app.models import ConfiguracionFirmaPaso

        self.db.query(ConfiguracionFirmaPaso).filter(ConfiguracionFirmaPaso.tipo == "TDR").delete()
        self.db.add_all([
            ConfiguracionFirmaPaso(tipo="TDR", orden=1, rol="AREA_USUARIA"),
            ConfiguracionFirmaPaso(tipo="TDR", orden=2, rol="JEFE_AREA"),
        ])
        self.db.flush()
        casos = [
            (self.datos(tipo_documento="OTRO"), self.archivos(), "tipo_documento", "TDR o unas EETT"),
            (self.datos(denominacion="  "), self.archivos(), "denominacion", "denominación"),
            (self.datos(area_usuaria="Inventada"), self.archivos(), "area_usuaria", "área usuaria"),
            (self.datos(jefe_area_id=""), self.archivos(), "jefe_area_id", "jefe del área"),
            (self.datos(jefe_area_id="no-valido"), self.archivos(), "jefe_area_id", "jefe del área"),
            (self.datos(), self.archivos(file=("tdr.pdf", b"nada", "application/pdf")), "file", "no es un PDF"),
        ]
        for datos, archivos, campo, texto in casos:
            with self.subTest(campo=campo):
                if campo == "denominacion":
                    datos["denominacion"] = "  "
                    r = self.cl.post("/tdr-eett/subir", data=datos, files=archivos)
                    self.assertEqual(self.sesion_de(self.cl)["tdr_firmado_form_previo"]["campo_error"], campo)
                    self.cl.get("/tdr-eett")
                    continue
                self._rechazo(datos, archivos, campo, texto)

    def test_elaborador_puede_ser_jefe_firmante(self):
        from app.models import ConfiguracionFirmaPaso

        self.db.query(ConfiguracionFirmaPaso).filter(ConfiguracionFirmaPaso.tipo == "TDR").delete()
        self.db.add_all([
            ConfiguracionFirmaPaso(tipo="TDR", orden=1, rol="AREA_USUARIA"),
            ConfiguracionFirmaPaso(tipo="TDR", orden=2, rol="JEFE_AREA"),
        ])
        self.db.flush()
        antes = self.sql("SELECT COUNT(*) FROM cm.TdrFirmado").scalar()
        respuesta = self.cl.post("/tdr-eett/subir", data=self.datos(jefe_area_id=str(self.area.id)),
            files={"file": self.pdf("tdr.pdf")})
        self.assertEqual(respuesta.status_code, 303)
        self.assertRegex(respuesta.headers["location"], r"^/tdr-eett/\d+$")
        tid = int(respuesta.headers["location"].rsplit("/", 1)[1])
        registro = self.sql("SELECT CargadoPorId, JefeAreaId FROM cm.TdrFirmado WHERE TdrFirmadoId=:i", i=tid).one()
        self.assertEqual(tuple(registro), (self.area.id, self.area.id))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM cm.TdrFirmado").scalar(), antes + 1)

    def test_firma_invalida_rechaza(self):
        self.parchar(firma_digital, "validar_pdf", firma_falsa("NO_VALIDA"))
        self._rechazo(self.datos(), self.archivos(), "file", "ya contiene firmas digitales")

    def test_roles_sin_carga(self):
        # Un administrador con rol adicional de área usuaria sí puede cargar.
        # Compruebe aquí una cuenta que solo conserva el rol administrador.
        admin_user = self.usuario("ADMINISTRADOR")
        self.sql("DELETE FROM cm.UsuarioRol WHERE UsuarioId=:id AND Rol='USUARIO'", id=admin_user.id)
        admin = self.cliente(admin_user.correo)
        r = admin.post("/tdr-eett/subir", data=self.datos(), files=self.archivos())
        self.assertEqual(r.status_code, 403)

    def test_busqueda_por_especialista(self):
        coincide = self.tdr(self.area, especialista_firmante="Especialista Zúñiga QA")
        otro = self.tdr(self.area, especialista_firmante="Otra Persona")
        cl = self.cliente(self.analista.correo)
        r = cl.get("/tdr-eett", params={"q": "Zúñiga QA"})
        self.assertEqual(r.status_code, 200)
        self.assertIn(coincide.codigo, r.text)
        self.assertNotIn(otro.codigo, r.text)


class VerificacionSecuencial(BaseQA):
    def setUp(self):
        super().setUp()
        self.autor = self.usuario("USUARIO", "Autor QA")
        self.a1 = self.usuario("ANALISTA_COMPRAS", "Analista Uno")
        self.a2 = self.usuario("ANALISTA_COMPRAS", "Analista Dos")
        self.filas = self.flujo_tdr(self.a1, self.a2)
        self.t = self.tdr(self.autor)
        self.c1 = self.cliente(self.a1.correo)
        self.c2 = self.cliente(self.a2.correo)

    def verificar(self, cl, decision, observacion=""):
        return cl.post(f"/tdr-eett/{self.t.id}/verificar",
                       data={"decision": decision, "observacion": observacion})

    def test_paso_pendiente_muestra_responsables_activos(self):
        from app.db import Session
        from app.models import TdrFirmado
        from app.services import documentos_tecnicos as dt

        primero = self.usuario("PRESUPUESTO", "Presupuesto Uno")
        segundo = self.usuario("PRESUPUESTO", "Presupuesto Dos")
        inactivo = self.usuario("PRESUPUESTO", "Presupuesto Inactivo")
        self.sql("UPDATE cm.Usuario SET Activo=0 WHERE UsuarioId=:id", id=inactivo.id)
        self.sql("INSERT INTO cm.TdrRevisionPaso (TdrFirmadoId, Version, RutaVersion, Orden, Rol, Dias, Estado) "
                 "VALUES (:id, :version, 1, 1, 'PRESUPUESTO', 2, 'PENDIENTE')",
                 id=self.t.id, version=self.t.version)
        self.sql("UPDATE cm.TdrFirmado SET DatosJson=:datos WHERE TdrFirmadoId=:id",
                 datos=json.dumps({"tipo": "TDR", "denominacion": self.t.denominacion}), id=self.t.id)

        with Session() as db:
            tdr = db.get(TdrFirmado, self.t.id)
            responsables = dt.responsables_actuales(db, tdr)
        self.assertIn(primero.nombre_completo, responsables)
        self.assertIn(segundo.nombre_completo, responsables)
        self.assertNotIn(inactivo.nombre_completo, responsables)
        pagina = self.cliente(primero.correo).get(f"/documentos-tecnicos/{self.t.id}")
        self.assertEqual(pagina.status_code, 200)
        self.assertIn(primero.nombre_completo, pagina.text)

    def test_flujo_completo(self):
        import fitz
        ruta_original = self.carpeta_subidas / "tdr-sin-hoja.pdf"
        with fitz.open() as pdf:
            pdf.new_page()
            pdf.save(ruta_original)
        self.sql("UPDATE cm.TdrFirmado SET UrlArchivo=:ruta WHERE TdrFirmadoId=:id",
                 ruta=str(ruta_original), id=self.t.id)
        with fitz.open(ruta_original) as pdf:
            paginas_originales = len(pdf)
        # Ambos revisores pueden decidir desde el inicio, incluso en orden inverso.
        self.verificar(self.c2, "CONFORME")
        self.assertEqual(self.leer_tdr(self.t.id)["Estado"], "PENDIENTE_VERIFICACION")
        self.assertEqual(self.acciones_tdr(self.t.id), ["CARGA", "CONFORME"])
        self.verificar(self.c2, "CONFORME")
        self.assertIn("No le corresponde", self.ultimo_flash(self.c2))
        self.verificar(self.c1, "OBSERVADO", "   ")
        self.assertIn("Indique", self.ultimo_flash(self.c1))
        self.assertEqual(self.leer_tdr(self.t.id)["Estado"], "PENDIENTE_VERIFICACION")
        self.verificar(self.c1, "CONFORME")
        fila = self.leer_tdr(self.t.id)
        self.assertEqual(fila["Estado"], "PENDIENTE_FIRMA")
        ruta_firmable = self.sql("SELECT UrlArchivo FROM cm.TdrFirmado WHERE TdrFirmadoId=:id", id=self.t.id).scalar()
        with fitz.open(ruta_firmable) as pdf:
            self.assertEqual(len(pdf), paginas_originales)
            self.assertFalse(any(p.search_for("HOJA DE FIRMAS") for p in pdf))
        self.assertEqual(fila["VerificadoPorId"], self.a1.id)
        self.assertEqual(self.correos[-1]["para"], [self.autor.correo])
        self.assertIn("pendiente de firma", self.correos[-1]["asunto"])
        notis = self.notificaciones_de(self.autor.id)
        self.assertEqual(len(notis), 1)
        self.assertEqual(notis[0]["Tipo"], "success")
        self.assertFalse(notis[0]["Mensaje"].lower().startswith("hola"))
        # Idempotente
        self.verificar(self.c1, "OBSERVADO", "x")
        self.assertIn("ya fue validado", self.ultimo_flash(self.c1))
        self.assertEqual(self.leer_tdr(self.t.id)["Estado"], "PENDIENTE_FIRMA")

    def test_decision_invalida(self):
        r = self.verificar(self.c1, "QUIZAS")
        self.assertEqual(r.status_code, 400)

    def test_usuario_no_analista(self):
        r = self.verificar(self.cliente(self.autor.correo), "CONFORME")
        self.assertEqual(r.status_code, 303)
        self.assertEqual(self.acciones_tdr(self.t.id), ["CARGA"])

    def test_observar_y_nueva_version_reinicia(self):
        self.verificar(self.c1, "CONFORME")
        self.verificar(self.c2, "OBSERVADO", "Falta firma del jefe")
        fila = self.leer_tdr(self.t.id)
        self.assertEqual(fila["Estado"], "OBSERVADO")
        self.assertIn("Falta firma del jefe", self.correos[-1]["cuerpo"])
        self.assertEqual(self.notificaciones_de(self.autor.id)[-1]["Tipo"], "warning")
        # Solo quien cargó (o admin) sube la nueva versión
        r = self.c1.post(f"/tdr-eett/{self.t.id}/nueva-version", files={"file": self.pdf()})
        self.assertEqual(r.status_code, 403)
        from app.models import ConfiguracionRevisionPaso, UsuarioRol
        self.db.query(ConfiguracionRevisionPaso).filter(ConfiguracionRevisionPaso.tipo == "TDR").delete(synchronize_session=False)
        self.db.query(UsuarioRol).filter(UsuarioRol.usuario_id == self.a2.id,
                                       UsuarioRol.rol == "ANALISTA_COMPRAS").delete(synchronize_session=False)
        self.db.add_all([
            ConfiguracionRevisionPaso(tipo="TDR", orden=1, rol="ANALISTA_COMPRAS", dias=2),
            ConfiguracionRevisionPaso(tipo="TDR", orden=2, rol="PRESUPUESTO", dias=2),
            UsuarioRol(usuario_id=self.a2.id, rol="PRESUPUESTO"),
        ])
        self.db.commit()
        self.parchar(firma_digital, "validar_pdf", firma_falsa("SIN_FIRMA"))
        autor = self.cliente(self.autor.correo)
        r = autor.post(f"/tdr-eett/{self.t.id}/nueva-version", files={"file": self.pdf("v2.pdf")})
        self.assertEqual(r.status_code, 303)
        fila = self.leer_tdr(self.t.id)
        self.assertEqual((fila["Estado"], fila["Version"]), ("PENDIENTE_VERIFICACION", 2))
        self.assertIsNone(fila["VerificadoPorId"])
        self.assertIn(self.a1.correo, self.correos[-1]["para"])
        self.assertIn(self.a2.correo, self.correos[-1]["para"])  # ambas especialidades vuelven a revisar
        # El paso 2 no puede decidir aunque el 1 aprobó la versión 1
        self.verificar(self.c2, "CONFORME")
        self.assertEqual(self.leer_tdr(self.t.id)["Estado"], "PENDIENTE_VERIFICACION")
        self.verificar(self.c1, "CONFORME")
        self.assertEqual(self.leer_tdr(self.t.id)["Estado"], "PENDIENTE_FIRMA")
        # Nueva versión cuando no está observado: rechazada
        r = autor.post(f"/tdr-eett/{self.t.id}/nueva-version", files={"file": self.pdf("v3.pdf")})
        self.assertIn("Solo se puede subir una nueva versión", self.ultimo_flash(autor))
        self.assertEqual(self.leer_tdr(self.t.id)["Version"], 2)

    def test_nueva_version_con_firma_invalida(self):
        self.verificar(self.c1, "OBSERVADO", "Corregir")
        self.assertEqual(self.leer_tdr(self.t.id)["Estado"], "PENDIENTE_VERIFICACION")
        self.verificar(self.c2, "CONFORME")
        self.parchar(firma_digital, "validar_pdf", firma_falsa("NO_VALIDA"))
        autor = self.cliente(self.autor.correo)
        autor.post(f"/tdr-eett/{self.t.id}/nueva-version", files={"file": self.pdf()})
        self.assertIn("No se puede registrar", self.ultimo_flash(autor))
        fila = self.leer_tdr(self.t.id)
        self.assertEqual((fila["Estado"], fila["Version"]), ("OBSERVADO", 1))

    def test_respuesta_del_area_a_la_observacion(self):
        self.verificar(self.c1, "OBSERVADO", "Falta el CMN")
        self.assertEqual(self.leer_tdr(self.t.id)["Estado"], "PENDIENTE_VERIFICACION")
        self.verificar(self.c2, "CONFORME")
        autor = self.cliente(self.autor.correo)
        pagina_autor = autor.get(f"/tdr-eett/{self.t.id}").text
        self.assertIn('name="respuesta"', pagina_autor)
        # El aviso de próximo paso muestra la observación real, no un texto fijo.
        self.assertIn("<blockquote>Falta el CMN</blockquote>", pagina_autor)
        self.parchar(firma_digital, "validar_pdf", firma_falsa("SIN_FIRMA"))
        r = autor.post(f"/tdr-eett/{self.t.id}/nueva-version", files={"file": self.pdf("v2.pdf")},
                       data={"respuesta": "Agregué el CMN en la página 1."})
        self.assertEqual(r.status_code, 303)
        self.assertIn("Agregué el CMN en la página 1.", self.correos[-1]["cuerpo"])
        pagina = self.c1.get(f"/tdr-eett/{self.t.id}").text
        self.assertNotIn("Observación de la versión 1:", pagina)
        historial = pagina[pagina.index('class="card tdrd-hist-card'):]
        self.assertIn("Falta el CMN", historial)
        self.assertIn("Respuesta del área:", historial)
        self.assertIn("Agregué el CMN en la página 1.", historial)
        self.assertNotIn('class="tdrd-respuesta u-mt-10"', pagina)
        # La respuesta permanece en la revisión, además de mostrarse en el detalle.
        comentario = self.sql(
            "SELECT TOP 1 Comentario FROM cm.TdrFirmadoRevision "
            "WHERE TdrFirmadoId=:i AND Accion='NUEVA_VERSION' "
            "ORDER BY TdrFirmadoRevisionId DESC", i=self.t.id,
        ).scalar()
        self.assertIn("Agregué el CMN en la página 1.", comentario)

    def test_sin_flujo_cualquier_analista(self):
        self.sql("DELETE FROM cm.AprobadorFlujo WHERE Flujo = 'TDR'")
        self.verificar(self.c2, "CONFORME")
        # Sin ruta configurada no se debe aprobar un documento por accidente.
        self.assertEqual(self.leer_tdr(self.t.id)["Estado"], "PENDIENTE_VERIFICACION")


class AnexosTdr(BaseQA):
    def setUp(self):
        super().setUp()
        self.autor = self.usuario("USUARIO", "Autor QA")
        self.a1 = self.usuario("ANALISTA_COMPRAS", "Analista Uno")
        self.a2 = self.usuario("ANALISTA_COMPRAS", "Analista Dos")
        self.flujo_tdr(self.a1, self.a2)
        self.cl = self.cliente(self.autor.correo)

    def anexos(self, tid, **archivos):
        return self.cl.post(f"/tdr-eett/{tid}/anexos",
                            files=archivos or {"informe": self.pdf("informe nuevo.pdf")})

    def test_check_admite_anexos_actualizados(self):
        definicion = self.sql(
            "SELECT definition FROM sys.check_constraints WHERE name = 'CK_TdrFirmadoRevision_Accion'"
        ).scalar()
        self.assertIn("ANEXOS_ACTUALIZADOS", definicion)
        self.assertIn("ANEXOS_POST_APROBACION", definicion)
        self.assertIn("FIRMADO", definicion)
        self.assertIn("CORRECCION_EXPEDIENTE", definicion)

    def test_pendiente_sin_conformidades(self):
        t = self.tdr(self.autor)
        r = self.anexos(t.id)
        self.assertEqual(r.headers["location"], f"/tdr-eett/{t.id}")
        self.assertIn("solo se pueden cambiar", self.ultimo_flash(self.cl))
        fila = self.leer_tdr(t.id)
        self.assertEqual(fila["Estado"], "PENDIENTE_VERIFICACION")
        self.assertIsNone(fila["InformeNombreArchivo"])
        self.assertEqual(self.acciones_tdr(t.id), ["CARGA"])
        self.assertEqual(self.correos, [])

    def test_pendiente_con_conformidad_reinicia(self):
        t = self.tdr(self.autor)
        self.conformidad(t, self.a1)
        r = self.anexos(t.id)
        self.assertEqual(r.headers["location"], f"/tdr-eett/{t.id}")
        self.assertIn("solo se pueden cambiar", self.ultimo_flash(self.cl))
        self.assertEqual(self.leer_tdr(t.id)["Estado"], "PENDIENTE_VERIFICACION")
        self.assertEqual(self.correos, [])
        self.assertEqual(self.acciones_tdr(t.id), ["CARGA", "CONFORME"])
        # La conformidad existente se conserva: los anexos no cambiaron.
        c2 = self.cliente(self.a2.correo)
        c2.post(f"/tdr-eett/{t.id}/verificar", data={"decision": "CONFORME"})
        self.assertEqual(self.leer_tdr(t.id)["Estado"], "PENDIENTE_FIRMA")

    def test_conforme_no_vinculado_vuelve_a_pendiente(self):
        t = self.tdr(self.autor, estado="CONFORME", verificado_por_id=self.a2.id)
        self.conformidad(t, self.a1)
        self.conformidad(t, self.a2)
        self.anexos(t.id, proveedores=self.pdf("prov2.pdf"))
        fila = self.leer_tdr(t.id)
        self.assertEqual(fila["Estado"], "CONFORME")
        self.assertEqual(fila["VerificadoPorId"], self.a2.id)
        self.assertEqual(fila["ProveedoresNombreArchivo"], "prov.pdf")
        self.assertEqual(self.acciones_tdr(t.id), ["CARGA", "CONFORME", "CONFORME"])

    def test_conforme_sin_flujo(self):
        self.sql("DELETE FROM cm.AprobadorFlujo WHERE Flujo = 'TDR'")
        t = self.tdr(self.autor, estado="CONFORME")
        self.anexos(t.id)
        self.assertEqual(self.leer_tdr(t.id)["Estado"], "CONFORME")

    def test_vinculado_a_expediente_prohibido(self):
        e = self.expediente(self.autor)
        t = self.tdr(self.autor, estado="CONFORME", expediente_id=e.id)
        self.anexos(t.id)
        self.assertIn("solo se pueden cambiar", self.ultimo_flash(self.cl))
        fila = self.leer_tdr(t.id)
        self.assertEqual(fila["Estado"], "CONFORME")
        self.assertIsNone(fila["InformeNombreArchivo"])

    def test_sin_archivo_y_archivo_invalido(self):
        t = self.tdr(self.autor)
        # Como lo envía el navegador con el campo de archivo vacío: filename="".
        limite = "----limiteQA"
        cuerpo = (
            f'--{limite}\r\nContent-Disposition: form-data; name="informe"; filename=""\r\n'
            f"Content-Type: application/octet-stream\r\n\r\n\r\n"
            f'--{limite}\r\nContent-Disposition: form-data; name="proveedores"; filename=""\r\n'
            f"Content-Type: application/octet-stream\r\n\r\n\r\n--{limite}--\r\n"
        ).encode()
        r = self.cl.post(f"/tdr-eett/{t.id}/anexos", content=cuerpo,
                         headers={"Content-Type": f"multipart/form-data; boundary={limite}"})
        self.assertEqual(r.status_code, 303, r.text[:300])
        self.assertIn("solo se pueden cambiar", self.ultimo_flash(self.cl))
        self.anexos(t.id, informe=("informe.pdf", b"no pdf", "application/pdf"))
        self.assertIn("solo se pueden cambiar", self.ultimo_flash(self.cl))
        self.assertIsNone(self.leer_tdr(t.id)["InformeNombreArchivo"])

    def test_otro_usuario_no_puede(self):
        t = self.tdr(self.autor)
        otro = self.usuario("USUARIO")
        r = self.cliente(otro.correo).post(f"/tdr-eett/{t.id}/anexos", files={"informe": self.pdf()})
        self.assertEqual(r.status_code, 403)

    def test_analista_no_reemplaza_anexos(self):
        # El analista ve y revisa los anexos, pero solo el área usuaria los cambia.
        t = self.tdr(self.autor)
        cl = self.cliente(self.a1.correo)
        r = cl.post(f"/tdr-eett/{t.id}/anexos", files={"informe": self.pdf()})
        self.assertEqual(r.status_code, 303)
        self.assertIn("solo se pueden cambiar", self.ultimo_flash(cl))
        self.assertIsNone(self.leer_tdr(t.id)["InformeNombreArchivo"])
        pagina = cl.get(f"/tdr-eett/{t.id}")
        self.assertEqual(pagina.status_code, 200)
        self.assertNotIn("Guardar anexos", pagina.text)
        self.assertIn(t.codigo, pagina.text)

    def test_firma_del_anexo_al_verlo(self):
        # Al ver un anexo en el visor, el panel de firma muestra la de ese anexo.
        ruta = self.carpeta_subidas / "anexo-firma-qa.pdf"
        ruta.write_bytes(PDF_MINIMO)
        t = self.tdr(self.autor, informe_url_archivo=str(ruta), informe_nombre_archivo=ruta.name)
        r = self.cliente(self.a1.correo).get(f"/tdr-eett/{t.id}/anexo/informe/firma")
        self.assertEqual(r.status_code, 200, r.text[:300])
        self.assertIn("Firma digital · Documento adicional", r.text)
        self.assertIn("Firma válida", r.text)  # validar_pdf está simulado en BaseQA
        self.assertIn("no exigen firma digital", r.text)
        self.assertNotIn("Revalidar firma", r.text)
        r = self.cliente(self.a1.correo).get(f"/tdr-eett/{t.id}/anexo/otro/firma")
        self.assertEqual(r.status_code, 404)


class GenerarDesdeElTdr(BaseQA):
    """Sugerencia de TDR en Requerimientos y requerimientos candidatos en el
    detalle del TDR conforme (con el ERP simulado)."""

    def setUp(self):
        super().setUp()
        from app.integrations import erp
        from app.routes import tdr_firmado, web

        self.autor = self.usuario("USUARIO", "Autor QA")
        self.analista = self.usuario("ANALISTA_COMPRAS", "Analista QA")
        sufijo = secrets.token_hex(3)
        self.t = self.tdr(self.autor, estado="CONFORME")
        # Palabra única: que ningún TDR real de la base compita por la sugerencia.
        self.t.denominacion = f"Licencias Microsoft 365 Copilot qa{sufijo}"
        self.t.anexos_confirmados = True
        self.db.commit()
        self.reqs = [
            {"numero": f"QA{sufijo}1", "compania": "00001", "estado": "AP",
             "observacion": self.t.denominacion,
             "area": "Gerencia General", "tipo_documento_tecnico": "TDR",
             "fecha_aprobacion": datetime.now().isoformat()},
            {"numero": f"QA{sufijo}2", "compania": "00001", "estado": "AP",
             "observacion": "Servicio de limpieza de oficinas",
             "area": "Gerencia General", "tipo_documento_tecnico": "TDR",
             "fecha_aprobacion": "2025-01-10T00:00:00"},
        ]
        falso = lambda *a, **k: [dict(r) for r in self.reqs]  # noqa: E731
        self.parchar(erp, "get_approved_requirements", falso)
        self.parchar(web.requerimientos, "get_approved_requirements", falso)
        self.parchar(tdr_firmado.settings, "erp_enabled", True)
        self.parchar(web.settings, "erp_enabled", True)
        self.cl = self.cliente(self.analista.correo)

    def test_candidatos_en_el_detalle_del_tdr(self):
        pagina = self.cl.get(f"/tdr-eett/{self.t.id}").text
        self.assertIn('id="requerimientos-candidatos"', pagina)
        self.assertIn("Generar expediente con este", pagina)
        # Solo una coincidencia exacta puede vincularse al TDR.
        self.assertNotIn(self.reqs[1]["numero"], pagina)
        self.assertIn('class="notice success tdrd-proximo', pagina)
        self.assertIn('class="sugerido"', pagina)
        self.assertIn("★ Sugerido", pagina)
        self.assertIn(f'name="volver" value="/tdr-eett/{self.t.id}"', pagina)

    def test_afinidad_exacta_se_destaca_en_verde(self):
        self.reqs[0]["observacion"] = self.t.denominacion
        pagina = self.cl.get(f"/tdr-eett/{self.t.id}").text
        self.assertIn('class="notice success tdrd-proximo', pagina)
        self.assertIn('class="sugerido"', pagina)
        self.assertIn("★ Sugerido", pagina)
        self.assertIn("Afinidad 100/100", pagina)

    def test_bandeja_muestra_tdr_ya_vinculado(self):
        expediente = self.expediente(self.analista)
        vinculado = self.tdr(self.autor, estado="CONFORME", expediente_id=expediente.id)
        pagina = self.cl.get("/tdr-eett#bandeja").text
        self.assertIn(self.t.codigo, pagina)
        self.assertIn(vinculado.codigo, pagina)
        self.assertIn("En expediente", pagina)
        filtrada = self.cl.get("/tdr-eett?estado=CONFORME#bandeja").text
        self.assertIn(vinculado.codigo, filtrada)

    def test_codigo_expediente_usa_numero_requerimiento(self):
        from app.routes.web.comun import _codigo_expediente_requerimiento
        self.assertEqual(_codigo_expediente_requerimiento("2024000273"), "EXP-2024000273")

    def test_detalle_muestra_solo_el_mejor_candidato(self):
        for numero in range(3, 9):
            nuevo = dict(self.reqs[1])
            nuevo["numero"] = f"QA-LIMITE-{numero}"
            self.reqs.append(nuevo)
        pagina = self.cl.get(f"/tdr-eett/{self.t.id}").text
        self.assertEqual(pagina.count("Generar expediente con este"), 1)
        self.assertIn("★ Sugerido", pagina)
        self.assertNotIn("QA-LIMITE-4", pagina)

    def test_requerimiento_con_expediente_cancelado_puede_vincularse(self):
        from app.routes.web import requerimientos
        numero = self.reqs[0]["numero"]
        anterior = self.expediente(self.analista, estado="CANCELADO")
        anterior.compania_socio = self.reqs[0]["compania"]
        anterior.requisicion_numero = numero
        anterior.codigo = f"EXP-{numero}"
        self.t.anexos_confirmados = True
        self.db.commit()

        pagina = self.cl.get(f"/tdr-eett/{self.t.id}").text
        self.assertIn(numero, pagina)
        self.parchar(requerimientos, "_find_erp_requirement", lambda *a: self.reqs[0])
        self.parchar(requerimientos.sugerencias_seace, "lanzar", lambda *a: None)
        respuesta = self.cl.post(f"/requerimientos/{numero}/crear-expediente", data={
            "compania": self.reqs[0]["compania"], "tdr_firmado_id": str(self.t.id),
        })
        self.assertEqual(respuesta.status_code, 303)
        nuevo = self.sql("SELECT ExpedienteId, CodigoExpediente FROM cm.Expediente "
                         "WHERE CompaniaSocio=:c AND RequisicionNumero=:n AND Estado<>'CANCELADO'",
                         c=self.reqs[0]["compania"], n=numero).first()
        self.assertIsNotNone(nuevo)
        self.assertEqual(nuevo[1], f"EXP-{numero}")
        self.assertEqual(self.sql("SELECT CodigoExpediente FROM cm.Expediente WHERE ExpedienteId=:i",
                                  i=anterior.id).scalar(), f"EXP-C{anterior.id}")

    def test_area_usuaria_no_ve_candidatos(self):
        pagina = self.cliente(self.autor.correo).get(f"/tdr-eett/{self.t.id}").text
        self.assertNotIn("Generar expediente con este", pagina)

    def test_sugerido_preseleccionado_en_requerimientos(self):
        pagina = self.cl.get("/requerimientos?year=todos").text
        estado = json.loads(pagina.split("data-state='", 1)[1].split("'", 1)[0])
        opciones = [opcion for item in estado["items"] for opcion in item["tdrsArea"] + item["tdrsOtras"]]
        self.assertTrue(any(opcion["id"] == self.t.id and opcion["codigo"] == self.t.codigo and opcion["sugerido"] for opcion in opciones))


class CambioDeFlujo(BaseQA):
    """Al cambiar el flujo TDR pasan a firma los que ya tienen la validación completa."""

    def setUp(self):
        super().setUp()
        self.autor = self.usuario("USUARIO", "Autor QA")
        self.a1 = self.usuario("ANALISTA_COMPRAS", "Analista Uno")
        self.a2 = self.usuario("ANALISTA_COMPRAS", "Analista Dos")
        self.filas = self.flujo_tdr(self.a1, self.a2)
        self.t = self.tdr(self.autor)
        self.conformidad(self.t, self.a1)
        self.otro = self.tdr(self.autor)  # sin conformidades: sigue pendiente
        self.admin = self.cliente(self.correo_con_rol("ADMINISTRADOR"))

    def comprobar_cierre(self):
        fila = self.leer_tdr(self.t.id)
        self.assertEqual(fila["Estado"], "PENDIENTE_FIRMA")
        self.assertEqual(fila["VerificadoPorId"], self.a1.id)
        self.assertEqual(self.leer_tdr(self.otro.id)["Estado"], "PENDIENTE_VERIFICACION")
        avisos = [c for c in self.correos if self.autor.correo in c["para"]]
        self.assertEqual(len(avisos), 1)
        self.assertIn("al actualizarse el flujo", avisos[0]["cuerpo"])
        self.assertEqual(len(self.notificaciones_de(self.autor.id)), 1)
        self.assertTrue(any("pasó a firma" in m for m in self.flashes(self.admin)))
        self.assertIn("Validación completada automáticamente", self.sql(
            "SELECT TOP 1 Comentario FROM cm.TdrFirmadoRevision WHERE TdrFirmadoId = :i "
            "ORDER BY TdrFirmadoRevisionId DESC", i=self.t.id).scalar())

    def test_quitar_paso(self):
        r = self.admin.post(f"/admin/flujos/paso/{self.filas[1].id}/quitar")
        self.assertEqual(r.headers["location"], "/admin/flujos#flujo-tdr")
        self.assertEqual(self.leer_tdr(self.t.id)["Estado"], "PENDIENTE_VERIFICACION")
        self.assertIsNotNone(self.sql(
            "SELECT UsuarioId FROM cm.AprobadorFlujo WHERE AprobadorFlujoId=:i",
            i=self.filas[1].id,
        ).scalar())
        self.assertTrue(any("TDR en revisión" in m for m in self.flashes(self.admin)))

    def test_quitar_paso_sin_tdr_en_revision(self):
        self.sql(
            "UPDATE cm.TdrFirmado SET Estado='PENDIENTE_FIRMA' "
            "WHERE TdrFirmadoId IN (:primero, :segundo)",
            primero=self.t.id, segundo=self.otro.id,
        )
        self.admin.post(f"/admin/flujos/paso/{self.filas[1].id}/quitar")
        self.assertIsNone(self.sql(
            "SELECT UsuarioId FROM cm.AprobadorFlujo WHERE AprobadorFlujoId=:i",
            i=self.filas[1].id,
        ).scalar())

    def test_tdr_estructurado_no_bloquea_flujo_historico(self):
        self.sql(
            "UPDATE cm.TdrFirmado SET DatosJson='{}' "
            "WHERE TdrFirmadoId IN (:primero, :segundo)",
            primero=self.t.id, segundo=self.otro.id,
        )
        self.admin.post(f"/admin/flujos/paso/{self.filas[1].id}/quitar")
        self.assertIsNone(self.sql(
            "SELECT UsuarioId FROM cm.AprobadorFlujo WHERE AprobadorFlujoId=:i",
            i=self.filas[1].id,
        ).scalar())

    def test_desactivar_usuario(self):
        self.admin.post(f"/admin/usuarios/{self.a2.id}/estado")
        self.assertEqual(self.sql("SELECT Activo FROM cm.Usuario WHERE UsuarioId=:i", i=self.a2.id).scalar(), False)
        self.comprobar_cierre()

    def test_quitar_rol(self):
        self.admin.post(f"/admin/usuarios/{self.a2.id}/rol", data={"roles": ["USUARIO"]})
        self.assertEqual(self.leer_tdr(self.t.id)["Estado"], "PENDIENTE_VERIFICACION")
        self.assertEqual(self.leer_tdr(self.otro.id)["Estado"], "PENDIENTE_VERIFICACION")

    def test_quitar_rol_con_otros_titulares_conserva_pendientes(self):
        otro_titular = self.usuario("ANALISTA_COMPRAS", "Otro titular")
        self.admin.post(f"/admin/usuarios/{self.a2.id}/rol", data={"roles": ["USUARIO"]})
        self.assertEqual(self.leer_tdr(self.t.id)["Estado"], "PENDIENTE_VERIFICACION")
        self.assertEqual(self.leer_tdr(self.otro.id)["Estado"], "PENDIENTE_VERIFICACION")
        self.assertEqual(self.sql("SELECT Estado FROM cm.Expediente WHERE ExpedienteId=:i",
                                  i=self.expediente(self.autor, "PENDIENTE_APROBACION").id).scalar(),
                         "PENDIENTE_APROBACION")
        self.assertTrue(otro_titular.activo)

    def test_quitar_rol_al_ultimo_titular_advierte_sin_cerrar(self):
        expediente = self.expediente(self.autor, "PENDIENTE_APROBACION")
        self.sql("DELETE FROM cm.UsuarioRol WHERE Rol='ANALISTA_COMPRAS' "
                 "AND UsuarioId NOT IN (:a, :b)", a=self.a1.id, b=self.a2.id)
        self.admin.post(f"/admin/usuarios/{self.a1.id}/rol", data={"roles": ["USUARIO"]})
        self.admin.post(f"/admin/usuarios/{self.a2.id}/rol", data={"roles": ["USUARIO"]})
        self.assertEqual(self.leer_tdr(self.t.id)["Estado"], "PENDIENTE_VERIFICACION")
        self.assertEqual(self.leer_tdr(self.otro.id)["Estado"], "PENDIENTE_VERIFICACION")
        self.assertEqual(self.sql("SELECT Estado FROM cm.Expediente WHERE ExpedienteId=:i",
                                  i=expediente.id).scalar(), "PENDIENTE_APROBACION")
        self.assertTrue(any("sin responsables" in m.lower() for m in self.flashes(self.admin)))

    def test_reordenar_con_datos_completos(self):
        # Ambos ya aprobaron pero el TDR quedó pendiente: reordenar lo cierra.
        self.conformidad(self.t, self.a2)
        r = self.admin.post(f"/admin/flujos/paso/{self.filas[1].id}/mover", data={"direccion": "subir"})
        self.assertEqual(r.headers["location"], f"/admin/flujos#paso-{self.filas[1].id}")
        self.assertTrue(any(m.startswith("Orden actualizado") for m in self.flashes(self.admin)))
        self.assertEqual(self.leer_tdr(self.t.id)["Estado"], "PENDIENTE_FIRMA")
        orden = [r[0] for r in self.sql(
            "SELECT UsuarioId FROM cm.AprobadorFlujo WHERE Flujo='TDR' ORDER BY Orden")]
        self.assertEqual(orden, [self.a2.id, self.a1.id])

    def test_mover_paso_pendiente_cambia_turno_del_tdr_en_curso(self):
        from app.services import flujos
        self.admin.post(f"/admin/flujos/paso/{self.filas[1].id}/mover", data={"direccion": "subir"})
        self.db.refresh(self.t)
        personas = flujos.pasos(self.db, "TDR")
        self.assertEqual([u.id for u in personas], [self.a2.id, self.a1.id])
        self.assertEqual(flujos.progreso_tdr(self.t, personas)["persona_actual"].id, self.a2.id)
        self.assertEqual(self.leer_tdr(self.t.id)["Estado"], "PENDIENTE_VERIFICACION")

    def test_eliminar_paso_pendiente_no_deberia_cerrar_tdr_en_curso(self):
        self.admin.post(f"/admin/flujos/paso/{self.filas[1].id}/quitar")
        self.assertEqual(self.leer_tdr(self.t.id)["Estado"], "PENDIENTE_VERIFICACION")


if __name__ == "__main__":
    unittest.main()

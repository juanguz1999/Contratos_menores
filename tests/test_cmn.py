"""Cuadro Multianual de Necesidades: analizar, vista previa, confirmar,
cancelar, plantilla, eliminar y permisos."""

import io
import unittest
from pathlib import Path

from openpyxl import Workbook, load_workbook

from _qa_datos import BaseQA

import app.routes.cmn as cmn
from app.services.cmn_parser import COLUMNAS_PLANTILLA, parsear_cmn

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def excel(filas, periodo="PERIODO: 2026", entidad="ENTIDAD: ACTIVOS MINEROS SAC", extra_hoja=False,
          encabezado_importe="Importe (S/)") -> bytes:
    libro = Workbook()
    hoja = libro.active
    hoja.title = "CMN"
    if periodo:
        hoja["A1"] = periodo
    if entidad:
        hoja["A2"] = entidad
    hoja.append([])
    hoja.append(["Área usuaria", "Clasificador y descripción del gasto", "Descripción de la necesidad",
                 encabezado_importe])
    for fila in filas:
        hoja.append(list(fila))
    if extra_hoja:
        libro.create_sheet("Notas")["A1"] = "nada"
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


FILAS_OK = [
    ("Gerencia General", "2.3.2", "Servicio de limpieza", 1500.5),
    ("Gerencia General", "2.3.1", "Útiles de oficina", "2,000.00"),
    ("Contabilidad", "2.3.2", "Auditoría externa", "S/ 10,000"),
]


class Cmn(BaseQA):
    def setUp(self):
        super().setUp()
        self.assertEqual(Path(cmn.settings.upload_dir).resolve(), self.carpeta_subidas.resolve())
        self.analista = self.usuario("ANALISTA_COMPRAS", "Analista CMN")
        self.cl = self.cliente(self.analista.correo)
        self.cuadros_antes = self.sql("SELECT COUNT(*) FROM cm.CuadroNecesidades").scalar()

    def analizar(self, contenido, nombre="cuadro.xlsx", cl=None):
        return (cl or self.cl).post("/cmn/analizar", files={"file": (nombre, contenido, XLSX)})

    def token(self, cl=None):
        return self.sesion_de(cl or self.cl).get("cmn_analisis")

    def confirmar(self, periodo="", cl=None, token=None):
        cl = cl or self.cl
        return cl.post("/cmn/confirmar", data={"token": token or self.token(cl) or "x", "periodo": periodo})

    # -- analizar -----------------------------------------------------------
    def test_analizar_correcto_y_vista_previa(self):
        r = self.analizar(excel(FILAS_OK, extra_hoja=True))
        self.assertEqual(r.headers["location"], "/cmn#vista-previa")
        token = self.token()
        self.assertRegex(token, r"^[0-9a-f]{32}$")
        temporal = self.carpeta_subidas / "cmn" / "_temporal" / f"{token}.xlsx"
        self.assertTrue(temporal.exists())
        # Nada guardado aún
        self.assertEqual(self.sql("SELECT COUNT(*) FROM cm.CuadroNecesidades").scalar(), self.cuadros_antes)
        pagina = self.cl.get("/cmn")
        self.assertEqual(pagina.status_code, 200)
        self.assertIn("Vista previa", pagina.text)
        self.assertIn("13,500.50", pagina.text)
        self.assertIn("Notas", pagina.text)  # hoja ignorada
        self.assertIn("Sin advertencias", pagina.text)
        self.assertNotIn('name="periodo"', pagina.text)

    def test_advertencias(self):
        filas = FILAS_OK + [
            ("Contabilidad", "2.3.2", "Equipo", "mil soles"),
            ("Contabilidad", "2.3.2", None, 500),
            ("Contabilidad", "2.3.2", "Sin monto", None),
            (None, None, "TOTAL GENERAL", 99999),
            (None, None, "Subtotal Contabilidad", 1000),
        ]
        resultado = parsear_cmn(io.BytesIO(excel(filas)))
        self.assertEqual(resultado.cantidad_items, 5)
        self.assertEqual(resultado.monto_total, 13500.5)
        mensajes = " | ".join(a["mensaje"] for a in resultado.advertencias)
        self.assertIn("Importe ilegible («mil soles»)", mensajes)
        self.assertIn("no descripción", mensajes)
        self.assertIn("Sin importe", mensajes)
        self.assertEqual(mensajes.count("Fila de totales"), 2)
        filas_adv = [a["fila"] for a in resultado.advertencias]
        self.assertEqual(filas_adv, [8, 9, 10, 11, 12])
        self.analizar(excel(filas))
        pagina = self.cl.get("/cmn")
        self.assertIn("Advertencias por fila (5)", pagina.text)

    def test_sin_periodo_pide_anio(self):
        self.analizar(excel(FILAS_OK, periodo=None))
        pagina = self.cl.get("/cmn")
        self.assertIn('name="periodo"', pagina.text)
        for malo in ("", "abc", "1999", "2101"):
            with self.subTest(periodo=malo):
                r = self.confirmar(malo)
                self.assertEqual(r.headers["location"], "/cmn#vista-previa")
                self.assertIn("indique el año", self.ultimo_flash(self.cl))
                self.assertIsNotNone(self.token())
        self.confirmar("2027")
        self.assertEqual(self.sql("SELECT TOP 1 Periodo FROM cm.CuadroNecesidades").scalar(), 2027)

    def test_periodo_desde_encabezado_importe(self):
        resultado = parsear_cmn(io.BytesIO(excel(FILAS_OK, periodo=None, encabezado_importe="Importe 2028")))
        self.assertEqual(resultado.periodo, 2028)

    def test_archivos_invalidos(self):
        self.analizar(b"hola", nombre="cuadro.csv")
        self.assertIn("Solo se admiten", self.ultimo_flash(self.cl))
        self.analizar(b"no es zip", nombre="cuadro.xlsx")
        self.assertIn("no parece ser un Excel", self.ultimo_flash(self.cl))
        self.analizar(b"PK\x03\x04 roto", nombre="cuadro.xlsx")
        self.assertIn("No se pudo abrir el archivo como Excel", self.ultimo_flash(self.cl))
        libro = Workbook()
        libro.active["A1"] = "sin tabla"
        libro.active["A2"] = "x"
        salida = io.BytesIO()
        libro.save(salida)
        self.analizar(salida.getvalue())
        self.assertIn("No se reconoció ninguna tabla", self.ultimo_flash(self.cl))
        self.assertIsNone(self.token())

    # -- confirmar / cancelar ---------------------------------------------
    def test_confirmar_y_reemplazar_conserva_respaldo(self):
        self.analizar(excel(FILAS_OK), nombre="primero.xlsx")
        self.confirmar()
        self.assertIn("registrado", self.ultimo_flash(self.cl))
        self.assertIsNone(self.token())
        primero = self.sql("SELECT * FROM cm.CuadroNecesidades").mappings().all()
        self.assertEqual(len(primero), 1)
        self.assertEqual(primero[0]["CantidadItems"], 3)
        self.assertEqual(float(primero[0]["MontoTotal"]), 13500.5)
        self.assertEqual(primero[0]["Periodo"], 2026)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM cm.CuadroNecesidadesItem WHERE CuadroNecesidadesId=:i",
                                  i=primero[0]["CuadroNecesidadesId"]).scalar(), 3)
        ruta_primero = Path(primero[0]["UrlArchivo"])
        self.assertTrue(ruta_primero.exists())
        self.assertIn("cm_pruebas_", str(ruta_primero))
        # El vigente se muestra agrupado por área
        pagina = self.cl.get("/cmn")
        self.assertIn("Auditoría externa", pagina.text)
        self.assertEqual(self.cl.get("/cmn/descargar").status_code, 200)

        self.analizar(excel(FILAS_OK[:1]), nombre="segundo.xlsx")
        self.confirmar()
        self.assertIn("reemplazado", self.ultimo_flash(self.cl))
        filas = self.sql("SELECT * FROM cm.CuadroNecesidades").mappings().all()
        self.assertEqual(len(filas), 1)
        self.assertEqual(filas[0]["NombreArchivo"], "segundo.xlsx")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM cm.CuadroNecesidadesItem i JOIN cm.CuadroNecesidades c "
                                  "ON c.CuadroNecesidadesId = i.CuadroNecesidadesId").scalar(), 1)
        self.assertTrue(ruta_primero.exists(), "El Excel anterior debe quedar como respaldo")
        auditoria = self.sql("SELECT TOP 1 Evento, Detalle FROM cm.Auditoria WHERE Entidad='CUADRO_NECESIDADES' "
                             "ORDER BY AuditoriaId DESC").mappings().first()
        self.assertEqual(auditoria["Evento"], "CMN_REEMPLAZADO")
        self.assertIn("respaldo", auditoria["Detalle"])
        # Volver a confirmar el mismo token: ya no está disponible
        r = self.confirmar(token="0" * 32)
        self.assertIn("ya no está disponible", self.ultimo_flash(self.cl))

    def test_cancelar(self):
        self.analizar(excel(FILAS_OK))
        token = self.token()
        temporal = self.carpeta_subidas / "cmn" / "_temporal" / f"{token}.xlsx"
        self.cl.post("/cmn/cancelar")
        self.assertIn("Análisis descartado", self.ultimo_flash(self.cl))
        self.assertIsNone(self.token())
        self.assertFalse(temporal.exists())
        self.confirmar(token=token)
        self.assertIn("ya no está disponible", self.ultimo_flash(self.cl))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM cm.CuadroNecesidades").scalar(), self.cuadros_antes)

    def test_token_falso_y_ajeno(self):
        self.analizar(excel(FILAS_OK))
        token = self.token()
        # Token falso en el formulario
        self.confirmar(token="f" * 32)
        self.assertIn("ya no está disponible", self.ultimo_flash(self.cl))
        # Token ajeno: otro usuario con ese token en su sesión no puede confirmarlo
        otro = self.usuario("ADMINISTRADOR")
        cl2 = self.cliente(otro.correo)
        sesion = self.sesion_de(cl2)
        sesion["cmn_analisis"] = token
        import base64, json, itsdangerous  # noqa: E401
        from _base import settings
        firmado = itsdangerous.TimestampSigner(str(settings.app_secret_key)).sign(
            base64.b64encode(json.dumps(sesion).encode())).decode()
        cl2.cookies.set("contratos_menores_session", firmado, domain="testserver.local")
        self.confirmar(cl=cl2, token=token)
        self.assertIn("ya no está disponible", self.ultimo_flash(cl2))
        # Token con formato inválido en la sesión
        sesion["cmn_analisis"] = "../../etc"
        firmado = itsdangerous.TimestampSigner(str(settings.app_secret_key)).sign(
            base64.b64encode(json.dumps(sesion).encode())).decode()
        cl2.cookies.set("contratos_menores_session", firmado, domain="testserver.local")
        self.assertEqual(cl2.get("/cmn").status_code, 200)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM cm.CuadroNecesidades").scalar(), self.cuadros_antes)
        # El dueño sí puede
        self.confirmar(token=token)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM cm.CuadroNecesidades").scalar(), 1)

    # -- plantilla ----------------------------------------------------------
    def test_plantilla_la_lee_el_parser(self):
        r = self.cliente(self.usuario("USUARIO").correo).get("/cmn/plantilla")
        self.assertEqual(r.status_code, 200)
        libro = load_workbook(io.BytesIO(r.content))
        hoja = libro["CMN"]
        encabezados = [hoja.cell(row=5, column=i).value for i in range(1, len(COLUMNAS_PLANTILLA) + 1)]
        self.assertEqual(encabezados, [t for _c, t in COLUMNAS_PLANTILLA])
        valores = {
            "codigo_ff": "00", "fuente_financiamiento": "Recursos propios", "codigo_proyecto": "P01",
            "proyecto": "Remediación", "codigo_centro_gestor": "CG1", "centro_gestor": "Sede",
            "codigo_area_usuaria": "A1", "area_usuaria": "Contabilidad", "clasificador_gasto": "2.3.2",
            "plan_estrategico": "PE1", "descripcion": "Servicio de prueba", "importe": 1234.5,
        }
        for i, (campo, _t) in enumerate(COLUMNAS_PLANTILLA, 1):
            hoja.cell(row=6, column=i, value=valores[campo])
        salida = io.BytesIO()
        libro.save(salida)
        resultado = parsear_cmn(io.BytesIO(salida.getvalue()))
        self.assertEqual(resultado.cantidad_items, 1)
        item = resultado.items[0]
        for campo, valor in valores.items():
            self.assertEqual(item[campo], valor if campo == "importe" else str(valor), campo)
        self.assertEqual(resultado.entidad, "ACTIVOS MINEROS SAC")
        self.assertIsNotNone(resultado.periodo)
        self.assertEqual(resultado.advertencias, [])
        # Y por la ruta completa
        self.analizar(salida.getvalue(), nombre="plantilla.xlsx")
        self.confirmar()
        self.assertEqual(self.sql("SELECT COUNT(*) FROM cm.CuadroNecesidades").scalar(), 1)

    # -- eliminar -----------------------------------------------------------
    def test_eliminar(self):
        self.cl.post("/cmn/eliminar")
        self.assertIn("No hay ningún cuadro", self.ultimo_flash(self.cl))
        self.analizar(excel(FILAS_OK))
        self.confirmar()
        ruta = Path(self.sql("SELECT UrlArchivo FROM cm.CuadroNecesidades").scalar())
        self.cl.post("/cmn/eliminar")
        self.assertIn("eliminado", self.ultimo_flash(self.cl))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM cm.CuadroNecesidades").scalar(), 0)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM cm.CuadroNecesidadesItem").scalar(), 0)
        self.assertFalse(ruta.exists())
        self.assertEqual(self.cl.get("/cmn/descargar").status_code, 404)

    # -- permisos -----------------------------------------------------------
    def test_permisos(self):
        for rol in ("USUARIO", "GERENTE_GENERAL", "GERENTE_GENERAL"):
            with self.subTest(rol=rol):
                cl = self.cliente(self.usuario(rol).correo)
                self.assertEqual(cl.get("/cmn").status_code, 200)
                self.assertNotIn("/cmn/analizar", cl.get("/cmn").text)
                self.assertEqual(self.analizar(excel(FILAS_OK), cl=cl).status_code, 403)
                self.assertEqual(cl.post("/cmn/confirmar", data={"token": "a" * 32}).status_code, 403)
                self.assertEqual(cl.post("/cmn/cancelar").status_code, 403)
                self.assertEqual(cl.post("/cmn/eliminar").status_code, 403)
        admin = self.cliente(self.usuario("ADMINISTRADOR").correo)
        self.assertEqual(self.analizar(excel(FILAS_OK), cl=admin).status_code, 303)
        self.assertIn("/cmn/analizar", self.cl.get("/cmn").text)


if __name__ == "__main__":
    unittest.main()

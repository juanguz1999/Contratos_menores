"""Barra del proceso en 7 etapas (app/proceso.py).

  * Definición: todo estado real de un expediente tiene etapa (o es
    cancelado), sin solaparse.
  * /expedientes: conteos por etapa (visibilidad y año), filtro ?etapa=
    combinable con año, estado, búsqueda y paginación; exportación a Excel
    con el mismo filtro.
  * /mis-expedientes: la misma barra con los conteos del analista.
  * Detalle: el avance de la cabecera usa las mismas 7 etapas.

Todo corre dentro de la transacción de la prueba (nada queda guardado).
"""

from __future__ import annotations

import html as html_mod
import io
import json
import re
import secrets
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from _qa_datos import BaseQA

from app import proceso
from app.models import Documento, Expediente, HistorialEstado, TdrDatosVersion

RAIZ = Path(__file__).resolve().parents[1]

# Cada prueba usa años sin expedientes reales y distintos en cada ejecución:
# las pruebas leen con READ UNCOMMITTED y otra batería corriendo a la vez
# podría tener expedientes de prueba sin confirmar en el mismo año.
def _anio_libre() -> str:
    return str(1100 + secrets.randbelow(780))


# ----------------------------------------------------------------------
# Definición de etapas (sin base de datos)
# ----------------------------------------------------------------------
def _estados_usados_en_el_codigo() -> set[str]:
    """Estados de expediente que aparecen en el código: asignaciones a
    `.estado`, comparaciones con Expediente.estado, conjuntos _ESTADOS_* de
    las rutas, destinos de las decisiones del aprobador, siguiente paso de
    Mis expedientes, valor por defecto del modelo y etiquetas de estado."""
    import app.routes.web as web
    from app.routes import admin
    from app.services import alertas

    estados: set[str] = set()
    for nombre in dir(web):
        valor = getattr(web, nombre)
        if nombre.startswith("_ESTADOS_") and isinstance(valor, (set, frozenset)):
            estados |= set(valor)
    estados |= {destino for _, destino in web._DECISIONES_APROBACION.values()}
    estados |= set(web._SIGUIENTE_PASO)
    estados |= set(admin.ESTADOS_EXPEDIENTE_CERRADO) | set(alertas.ESTADOS_CERRADOS)

    patrones = (
        r'expediente\.estado\s*=\s*"([A-Z_]+)"',
        r'Expediente\.estado\s*==\s*"([A-Z_]+)"',
        r'expediente\.estado\s*==\s*"([A-Z_]+)"',
    )
    for archivo in (RAIZ / "app").rglob("*.py"):
        texto = archivo.read_text(encoding="utf-8")
        for patron in patrones:
            estados |= set(re.findall(patron, texto))

    modelos = (RAIZ / "app" / "models.py").read_text(encoding="utf-8")
    estados |= set(re.findall(r"server_default=text\(\"'(PENDIENTE_REGISTRO_PROVEEDORES)'\"\)", modelos))

    # Etiquetas de estados del expediente en template_filters (bloque que va
    # de PENDIENTE_ENVIO_APROBACION a CANCELADO).
    filtros = (RAIZ / "app" / "template_filters.py").read_text(encoding="utf-8")
    bloque = filtros[filtros.index('"PENDIENTE_ENVIO_APROBACION"'):filtros.index('"CANCELADO"') + 12]
    estados |= set(re.findall(r'"([A-Z_]+)":', bloque))
    return estados


class DefinicionEtapas(unittest.TestCase):
    def test_siete_etapas_numeradas_y_claves_unicas(self):
        self.assertEqual([e["n"] for e in proceso.ETAPAS], [1, 2, 3, 4, 5, 6, 7])
        claves = [e["clave"] for e in proceso.ETAPAS] + [proceso.CANCELADOS["clave"]]
        self.assertEqual(len(claves), len(set(claves)))
        self.assertEqual(
            [e["nombre"] for e in proceso.ETAPAS],
            ["Preparación", "Aprobación", "Proveedores y evaluación", "Selección",
             "Ficha y orden", "Notificación y cierre", "Culminado"],
        )

    def test_ningun_estado_en_dos_etapas(self):
        vistos: dict[str, str] = {}
        for etapa in (*proceso.ETAPAS, proceso.CANCELADOS):
            for estado in etapa["estados"]:
                self.assertNotIn(estado, vistos, f"{estado} en {vistos.get(estado)} y {etapa['clave']}")
                vistos[estado] = etapa["clave"]

    def test_todo_estado_del_codigo_tiene_etapa(self):
        usados = _estados_usados_en_el_codigo()
        self.assertGreaterEqual(len(usados), 15)
        sin_etapa = sorted(e for e in usados if proceso.etapa_de_estado(e) is None)
        self.assertEqual(sin_etapa, [], f"Estados sin etapa en app/proceso.py: {sin_etapa}")

    def test_mapeo_principal(self):
        esperado = {
            "PENDIENTE_ENVIO_APROBACION": 1, "PENDIENTE_APROBACION": 2,
            "PENDIENTE_REGISTRO_PROVEEDORES": 3, "PENDIENTE_EVALUACION": 3,
            "PENDIENTE_CUADRO_COMPARATIVO": 4, "PENDIENTE_ORDEN": 5,
            "ORDEN_EMITIDA": 6, "ORDEN_NOTIFICADA": 6, "CULMINADO": 7,
        }
        for estado, n in esperado.items():
            self.assertEqual(proceso.etapa_de_estado(estado)["n"], n, estado)
        self.assertIs(proceso.etapa_de_estado("CANCELADO"), proceso.CANCELADOS)
        self.assertIsNone(proceso.etapa_de_estado("NO_EXISTE"))

    def test_barra_cuenta_por_etapa(self):
        barra = proceso.barra({
            "PENDIENTE_ENVIO_APROBACION": 2, "PENDIENTE_REGISTRO_PROVEEDORES": 1,
            "PENDIENTE_EVALUACION": 3, "CULMINADO": 1, "ORDEN_NOTIFICADA": 1, "CANCELADO": 4,
        }, "proveedores")
        cantidades = [e["cantidad"] for e in barra["etapas"]]
        self.assertEqual(cantidades, [2, 0, 4, 0, 0, 1, 1])
        self.assertEqual(barra["cancelados"]["cantidad"], 4)
        self.assertEqual(barra["total"], 12)
        self.assertEqual([e["clave"] for e in barra["etapas"] if e["activa"]], ["proveedores"])
        self.assertEqual(proceso.barra({}, "inventada")["etapa_sel"], "")

    def test_avance_en_cada_estado(self):
        for estado in proceso.ESTADOS_EXPEDIENTE:
            av = proceso.avance(estado)
            situaciones = [p["situacion"] for p in av["pasos"]]
            self.assertEqual(len(situaciones), 7)
            if estado == "CULMINADO":
                self.assertEqual(set(situaciones), {"hecho"}, estado)
                continue
            n = av["actual"]
            esperado_actual = "detenido" if estado == "CANCELADO" else "actual"
            self.assertEqual(situaciones[n - 1], esperado_actual, estado)
            self.assertTrue(all(s == "hecho" for s in situaciones[:n - 1]), estado)
            self.assertTrue(all(s == "pendiente" for s in situaciones[n:]), estado)
            if estado != "CANCELADO":
                self.assertEqual(n, proceso.etapa_de_estado(estado)["n"], estado)
        # Cancelado: se detiene en la etapa en la que estaba.
        self.assertEqual(proceso.avance("CANCELADO", "PENDIENTE_EVALUACION")["actual"], 3)
        self.assertEqual(proceso.avance("CANCELADO")["actual"], 2)
        self.assertEqual(proceso.avance("DOCUMENTOS_INCOMPLETOS")["alerta"], "warn")


# ----------------------------------------------------------------------
# Pantallas (base real, transacción deshecha)
# ----------------------------------------------------------------------
_RE_PASO = re.compile(r'aria-label="Paso (\d), ([^:"]+): (\d+) expedientes?(?: \(filtro aplicado\))?"')
_RE_CANCELADOS = re.compile(r'aria-label="Cancelados o rechazados: (\d+) expedientes?')


def conteos_barra(html: str) -> dict[int, int]:
    estado = estado_vue(html)
    barra = estado.get("process") or estado["barra"]
    return {etapa["n"]: etapa["cantidad"] for etapa in barra["etapas"]}


def cancelados_barra(html: str) -> int:
    estado = estado_vue(html)
    barra = estado.get("process") or estado["barra"]
    return barra["cancelados"]["cantidad"]


def estado_vue(html: str) -> dict:
    match = re.search(r'id="(?:exp|mx)-vue-root"[^>]*data-state=\'([^\']+)\'', html)
    if match is None:
        raise AssertionError("Falta el estado Vue del listado de expedientes")
    return json.loads(html_mod.unescape(match.group(1)))


class PantallasBarra(BaseQA):
    def setUp(self):
        super().setUp()
        self.admin = self.usuario(["ADMINISTRADOR"])
        self.ana = self.usuario(["ANALISTA_COMPRAS"])
        self.otro = self.usuario(["ANALISTA_COMPRAS"])
        self.anio = _anio_libre()
        self.otro_anio = str(int(self.anio) + 1000)
        self.exp: dict[str, Expediente] = {}
        for nombre, estado, analista, anio in (
            ("prep1", "PENDIENTE_ENVIO_APROBACION", self.ana, self.anio),
            ("prep2", "PENDIENTE_ENVIO_APROBACION", self.ana, self.anio),
            ("apr_ana", "PENDIENTE_APROBACION", self.ana, self.anio),
            ("prov", "PENDIENTE_EVALUACION", self.ana, self.anio),
            ("culm", "CULMINADO", self.ana, self.anio),
            ("canc", "CANCELADO", self.ana, self.anio),
            ("apr_otro", "PENDIENTE_APROBACION", self.otro, self.anio),
            ("notif_otro", "ORDEN_EMITIDA", self.otro, self.anio),
            ("apr_ana_viejo", "PENDIENTE_APROBACION", self.ana, self.otro_anio),
        ):
            self.exp[nombre] = self.nuevo(estado, analista, anio)

    def nuevo(self, estado: str, analista, anio: str = "") -> Expediente:
        sufijo = secrets.token_hex(3).upper()
        e = Expediente(
            codigo=f"EX-{anio or self.anio}-Q{sufijo}",
            compania_socio="QA",
            requisicion_numero=f"QA{sufijo}",
            fecha_creacion=datetime(int(anio or self.anio), 1, 15),
            estado=estado,
            creado_por_id=self.admin.id,
            analista_responsable_id=analista.id if analista else None,
        )
        self.db.add(e)
        self.db.commit()
        return e

    def codigos(self, html: str, *nombres: str) -> dict[str, bool]:
        return {n: self.exp[n].codigo in html for n in nombres}

    # -- /expedientes ------------------------------------------------------
    def test_conteos_por_etapa_respetan_anio_y_visibilidad(self):
        r = self.cliente(self.admin.correo).get(f"/expedientes?anio={self.anio}")
        self.assertEqual(r.status_code, 200)
        self.assertIn('id="exp-vue-root"', r.text)
        self.assertEqual(conteos_barra(r.text), {1: 2, 2: 2, 3: 1, 4: 0, 5: 0, 6: 1, 7: 1})
        self.assertEqual(cancelados_barra(r.text), 1)
        # El analista restringido solo cuenta lo suyo (y del año elegido).
        r = self.cliente(self.ana.correo).get(f"/expedientes?anio={self.anio}")
        self.assertEqual(conteos_barra(r.text), {1: 2, 2: 1, 3: 1, 4: 0, 5: 0, 6: 0, 7: 1})
        r = self.cliente(self.ana.correo).get("/expedientes?anio=todos")
        conteo = conteos_barra(r.text)
        self.assertEqual(conteo[2], 1 + 1)  # el del otro año también cuenta
        # Los conteos no dependen de la etapa ni del estado elegidos.
        r = self.cliente(self.admin.correo).get(f"/expedientes?anio={self.anio}&etapa=culminado&estado=CULMINADO")
        self.assertEqual(conteos_barra(r.text), {1: 2, 2: 2, 3: 1, 4: 0, 5: 0, 6: 1, 7: 1})

    def test_filtro_etapa_en_la_lista(self):
        cl = self.cliente(self.admin.correo)
        r = cl.get(f"/expedientes?anio={self.anio}&etapa=aprobacion")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(
            self.codigos(r.text, "apr_ana", "apr_otro", "prep1", "culm", "apr_ana_viejo"),
            {"apr_ana": True, "apr_otro": True, "prep1": False, "culm": False, "apr_ana_viejo": False},
        )
        texto = html_mod.unescape(r.text)
        barra = estado_vue(r.text)["process"]
        self.assertEqual(barra["etapa_sel"], "aprobacion")
        self.assertEqual(barra["etapas"][1]["cantidad"], 2)
        self.assertTrue(barra["etapas"][1]["activa"])
        # "Todas las etapas" quita el filtro y conserva el año.
        self.assertEqual(barra["url_todas"], f"/expedientes?anio={self.anio}")
        # Cada bloque conserva el año; la exportación lleva la etapa.
        self.assertEqual(barra["etapas"][0]["url"], f"/expedientes?anio={self.anio}&etapa=preparacion")
        self.assertIn(f"/exportar/expedientes.xlsx?anio={self.anio}&etapa=aprobacion", estado_vue(r.text)["exportUrl"])

        # Cancelados aparte.
        r = cl.get(f"/expedientes?anio={self.anio}&etapa=cancelados")
        self.assertEqual(self.codigos(r.text, "canc", "prep1"), {"canc": True, "prep1": False})
        # Etapa inválida: se ignora.
        r = cl.get(f"/expedientes?anio={self.anio}&etapa=inventada")
        self.assertTrue(all(self.codigos(r.text, "prep1", "culm", "canc").values()))
        # Combinada con estado: ambas condiciones.
        r = cl.get(f"/expedientes?anio={self.anio}&etapa=preparacion&estado=PENDIENTE_APROBACION")
        self.assertEqual(self.codigos(r.text, "prep1", "apr_ana"), {"prep1": False, "apr_ana": False})
        r = cl.get(f"/expedientes?anio={self.anio}&etapa=aprobacion&estado=PENDIENTE_APROBACION")
        self.assertTrue(all(self.codigos(r.text, "apr_ana", "apr_otro").values()))
        # Combinada con búsqueda: busca dentro de la etapa; los conteos siguen la búsqueda.
        codigo = self.exp["apr_ana"].codigo
        r = cl.get(f"/expedientes?anio={self.anio}&etapa=aprobacion&q={codigo}")
        self.assertEqual(self.codigos(r.text, "apr_ana", "apr_otro"), {"apr_ana": True, "apr_otro": False})
        self.assertEqual(conteos_barra(r.text)[2], 1)
        self.assertEqual(conteos_barra(r.text)[1], 0)
        r = cl.get(f"/expedientes?anio={self.anio}&etapa=preparacion&q={codigo}")
        self.assertNotIn(codigo + "</a>", r.text)

    def test_etapa_se_conserva_al_paginar(self):
        for _ in range(26):
            self.nuevo("PENDIENTE_ORDEN", self.otro)
        cl = self.cliente(self.admin.correo)
        r = cl.get(f"/expedientes?anio={self.anio}&etapa=orden")
        estado = estado_vue(r.text)
        self.assertEqual(conteos_barra(r.text)[5], 26)
        enlace = estado["pagination"]["next_url"]
        self.assertIn("page=2", enlace)
        self.assertIn("etapa=orden", enlace)
        r2 = cl.get(enlace)
        self.assertEqual(r2.status_code, 200)
        self.assertNotIn(self.exp["prep1"].codigo, r2.text)

    def test_exportacion_excel_con_etapa(self):
        from openpyxl import load_workbook

        cl = self.cliente(self.admin.correo)
        r = cl.get(f"/exportar/expedientes.xlsx?anio={self.anio}&etapa=aprobacion")
        self.assertEqual(r.status_code, 200)
        libro = load_workbook(io.BytesIO(r.content), read_only=True)
        celdas = {
            str(v) for hoja in libro.worksheets for fila in hoja.iter_rows(values_only=True) for v in fila if v
        }
        self.assertIn(self.exp["apr_ana"].codigo, celdas)
        self.assertIn(self.exp["apr_otro"].codigo, celdas)
        self.assertNotIn(self.exp["prep1"].codigo, celdas)
        self.assertNotIn(self.exp["culm"].codigo, celdas)
        self.assertTrue(any("etapa: Aprobación" in c for c in celdas), "El libro no indica la etapa filtrada")
        # El analista restringido exporta solo lo suyo dentro de la etapa.
        r = self.cliente(self.ana.correo).get(f"/exportar/expedientes.xlsx?anio={self.anio}&etapa=aprobacion")
        libro = load_workbook(io.BytesIO(r.content), read_only=True)
        celdas = {
            str(v) for hoja in libro.worksheets for fila in hoja.iter_rows(values_only=True) for v in fila if v
        }
        self.assertIn(self.exp["apr_ana"].codigo, celdas)
        self.assertNotIn(self.exp["apr_otro"].codigo, celdas)

    # -- /mis-expedientes --------------------------------------------------
    def test_mis_expedientes_barra_y_filtro(self):
        cl = self.cliente(self.ana.correo)
        r = cl.get("/mis-expedientes")
        self.assertEqual(r.status_code, 200)
        # Todos los suyos (sin filtro de año), también los cerrados.
        self.assertEqual(conteos_barra(r.text), {1: 2, 2: 2, 3: 1, 4: 0, 5: 0, 6: 0, 7: 1})
        self.assertEqual(cancelados_barra(r.text), 1)
        self.assertIn('id="mx-vue-root"', r.text)
        self.assertGreaterEqual(estado_vue(r.text)["summary"]["me_toca"], 1)
        # Ya no están los indicadores redundantes con la barra.
        self.assertNotIn("kpi-grid lt-kpis", r.text)

        r = cl.get("/mis-expedientes?etapa=preparacion")
        self.assertEqual(
            self.codigos(r.text, "prep1", "prep2", "apr_ana", "culm"),
            {"prep1": True, "prep2": True, "apr_ana": False, "culm": False},
        )
        self.assertEqual(estado_vue(r.text)["barra"]["etapa_sel"], "preparacion")
        self.assertEqual(estado_vue(r.text)["barra"]["etapas"][0]["cantidad"], 2)
        # Una etapa de cerrados muestra los cerrados aunque estén ocultos por defecto.
        r = cl.get("/mis-expedientes?etapa=culminado")
        self.assertEqual(self.codigos(r.text, "culm", "prep1"), {"culm": True, "prep1": False})
        # "Me toca" sigue funcionando como filtro.
        r = cl.get("/mis-expedientes?vista=me_toca")
        self.assertEqual(self.codigos(r.text, "prep1", "prov", "apr_ana"),
                         {"prep1": True, "prov": True, "apr_ana": False})
        # Otro analista no ve ni cuenta los de este.
        r = self.cliente(self.otro.correo).get("/mis-expedientes")
        self.assertEqual(conteos_barra(r.text), {1: 0, 2: 1, 3: 0, 4: 0, 5: 0, 6: 1, 7: 0})

    # -- detalle -----------------------------------------------------------
    def test_sugerencias_oece_siguen_visibles_con_plazo_de_cotizacion(self):
        expediente = self.exp["prov"]
        expediente.fecha_limite_cotizacion = datetime(2027, 1, 15)
        self.db.commit()
        respuesta = self.cliente(self.ana.correo).get(f"/expedientes/{expediente.id}")
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('id="seace-sug"', respuesta.text)
        self.assertIn('id="expediente-proveedor-registro-vue"', respuesta.text)

    def _migrar_propuestas_historicas(self):
        from app.migraciones import CARPETA, _sentencias
        from sqlalchemy import text
        archivo = CARPETA / "2026-12-29_proveedores_propuestos.sql"
        for sentencia in _sentencias(archivo.read_text(encoding="utf-8")):
            self.db.execute(text(sentencia))
        self.db.commit()

    def test_proveedores_escritos_en_tdr_aparecen_aunque_copia_sea_anterior(self):
        expediente = self.exp["prov"]
        expediente.datos_tecnicos_json = json.dumps({"tipo": "TDR"})
        tdr = self.tdr(self.ana, estado="CONFORME")
        tdr.expediente_id = expediente.id
        tdr.datos_json = json.dumps({"tipo": "TDR", "proveedores_modo": "generar", "referidos": [
            {"razon_social": "Proveedor propuesto de prueba", "documento": "20123456789", "correo": "proveedor@example.com"}
        ]})
        self.db.add(Documento(
            expediente_id=expediente.id, tipo_documento="PROVEEDORES_PROPUESTOS",
            nombre_archivo="referidos.pdf", url_archivo="no-existe-prov.pdf",
            cargado_por_id=self.ana.id,
        ))
        self.db.commit()
        self._migrar_propuestas_historicas()
        respuesta = self.cliente(self.ana.correo).get(f"/expedientes/{expediente.id}")
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("Proveedor propuesto de prueba", respuesta.text)
        self.assertIn("Propuesta del área usuaria", respuesta.text)
        self.assertIn('data-referido-documento="20123456789"', respuesta.text)
        self.assertNotIn("No hay datos de proveedores disponibles", respuesta.text)

    def test_propuesta_generada_se_recupera_del_historial_de_datos(self):
        expediente = self.exp["prov"]
        tdr = self.tdr(self.ana, estado="CONFORME")
        tdr.expediente_id = expediente.id
        tdr.datos_json = json.dumps({"tipo": "TDR", "proveedores_modo": "generar"})
        self.db.add(TdrDatosVersion(
            tdr_id=tdr.id, version=tdr.version, edicion=1,
            datos_json=json.dumps({"tipo": "TDR", "proveedores_modo": "generar", "referidos": [
                {"razon_social": "Proveedor recuperado", "documento": "20987654321"}
            ]}), cambios_json="[]", usuario_id=self.ana.id,
        ))
        self.db.add(Documento(
            expediente_id=expediente.id, tipo_documento="PROVEEDORES_PROPUESTOS",
            nombre_archivo="referidos.pdf", url_archivo="no-existe-prov.pdf",
            cargado_por_id=self.ana.id,
        ))
        self.db.commit()
        self._migrar_propuestas_historicas()
        respuesta = self.cliente(self.ana.correo).get(f"/expedientes/{expediente.id}")
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("Proveedor recuperado", respuesta.text)
        self.assertIn('data-referido-documento="20987654321"', respuesta.text)

    def test_propuesta_generada_se_recupera_de_copia_del_expediente(self):
        expediente = self.exp["prov"]
        expediente.datos_tecnicos_json = json.dumps({"tipo": "TDR", "proveedores_modo": "generar", "referidos": [
            {"razon_social": "Proveedor en expediente", "documento": "20456789123"}
        ]})
        tdr = self.tdr(self.ana, estado="CONFORME")
        tdr.expediente_id = expediente.id
        tdr.datos_json = json.dumps({"tipo": "TDR", "proveedores_modo": "generar"})
        self.db.add(Documento(
            expediente_id=expediente.id, tipo_documento="PROVEEDORES_PROPUESTOS",
            nombre_archivo="referidos.pdf", url_archivo="no-existe-prov.pdf",
            cargado_por_id=self.ana.id,
        ))
        self.db.commit()
        self._migrar_propuestas_historicas()
        respuesta = self.cliente(self.ana.correo).get(f"/expedientes/{expediente.id}")
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("Proveedor en expediente", respuesta.text)
        self.assertIn('data-referido-documento="20456789123"', respuesta.text)

    def test_gerencias_consultan_expedientes_de_distintos_analistas(self):
        from app import permissions

        for rol in sorted(permissions.MANAGER_ROLES):
            gerente = self.usuario([rol])
            cliente = self.cliente(gerente.correo)
            listado = cliente.get(f"/expedientes?anio={self.anio}")
            self.assertEqual(listado.status_code, 200, rol)
            self.assertIn(self.exp["apr_ana"].codigo, listado.text, rol)
            self.assertIn(self.exp["apr_otro"].codigo, listado.text, rol)
            self.assertIn('href="/expedientes"', listado.text, rol)
            detalle = cliente.get(f'/expedientes/{self.exp["apr_otro"].id}')
            self.assertEqual(detalle.status_code, 200, rol)
            self.assertIn(self.exp["apr_otro"].codigo, detalle.text, rol)

    def test_gerente_puede_abrir_documento_de_otro_analista(self):
        gerente = self.usuario(["GERENTE_OPERACIONES"])
        expediente = self.exp["apr_otro"]
        with tempfile.TemporaryDirectory() as directorio:
            archivo = Path(directorio) / "sustento.pdf"
            archivo.write_bytes(b"%PDF-1.4\n% prueba de consulta\n")
            documento = Documento(
                expediente_id=expediente.id,
                tipo_documento="TDR",
                nombre_archivo="sustento.pdf",
                url_archivo=str(archivo),
                cargado_por_id=self.otro.id,
            )
            self.db.add(documento)
            self.db.commit()
            respuesta = self.cliente(gerente.correo).get(
                f"/expedientes/{expediente.id}/documentos/{documento.id}/archivo"
            )
            self.assertEqual(respuesta.status_code, 200)
            self.assertEqual(respuesta.content, archivo.read_bytes())

    def test_avance_del_detalle_en_cada_estado(self):
        e = self.exp["prep1"]
        cl = self.cliente(self.admin.correo)
        for estado in sorted(proceso.ESTADOS_EXPEDIENTE):
            self.sql("UPDATE cm.Expediente SET Estado = :e WHERE ExpedienteId = :i", e=estado, i=e.id)
            r = cl.get(f"/expedientes/{e.id}")
            self.assertEqual(r.status_code, 200, estado)
            texto = r.text
            self.assertIn('data-tour="exp-avance"', texto)
            self.assertIn('aria-label="Avance del expediente"', texto)
            clases = re.findall(r'<li class="pb-av-paso (\w+)', texto)
            av = proceso.avance(estado)
            self.assertEqual(clases, [p["situacion"] for p in av["pasos"]], estado)
            # Enlaces a las pestañas.
            self.assertEqual(len(re.findall(r'<a href="#tab-\w+" data-ir-tab="\w+"', texto)), 7, estado)
            if av["terminado"]:
                self.assertIn("Paso 7 de 7: proceso culminado", texto)
                self.assertNotIn('aria-current="step"', texto[texto.find("pb-av-lista"):texto.find("</ol>", texto.find("pb-av-lista"))])
            elif estado == "CANCELADO":
                self.assertIn("Detenido en el paso", texto)
            else:
                self.assertIn(f"Paso {av['actual']} de 7: {av['nombre_actual']}", html_mod.unescape(texto))
                self.assertEqual(texto.count('aria-current="step"'), 1, estado)

    def test_detalle_cancelado_se_detiene_en_su_etapa(self):
        e = self.exp["canc"]
        self.db.add(HistorialEstado(
            expediente_id=e.id, estado_anterior="PENDIENTE_EVALUACION", estado_nuevo="CANCELADO",
            comentario="Prueba", usuario_id=self.admin.id,
        ))
        self.db.commit()
        r = self.cliente(self.admin.correo).get(f"/expedientes/{e.id}")
        texto = html_mod.unescape(r.text)
        self.assertIn("Detenido en el paso 3 de 7: Proveedores y evaluación (cancelado)", texto)
        clases = re.findall(r'<li class="pb-av-paso (\w+)', r.text)
        self.assertEqual(clases, ["hecho", "hecho", "detenido", "pendiente", "pendiente", "pendiente", "pendiente"])


if __name__ == "__main__":
    unittest.main()

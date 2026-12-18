"""Pruebas de "Mi trabajo de hoy" (panel "/", app/services/mi_trabajo.py).

Comprueban, por rol, qué tareas aparecen, su orden por urgencia y que el
botón de cada tarea lleve a una página que responde y contiene el ancla a la
que apunta. Todo dentro de la transacción de la prueba (nada queda guardado).
"""

from __future__ import annotations

import html
import json
import re
import unittest
from datetime import datetime, timedelta

from _qa_datos import BaseQA, settings

from app.models import AprobadorFlujo, Documento, RevisionAprobador, Usuario
from app.services import alertas as alertas_service
from app.services import mi_trabajo

RANGO = {"danger": 0, "warning": 1, "devuelto": 2, "normal": 3}


class PruebaMiTrabajo(BaseQA):

    # -- utilidades -------------------------------------------------------
    def tareas(self, usuario: Usuario) -> list[dict]:
        sesion = self.nueva_sesion()
        try:
            u = sesion.get(Usuario, usuario.id)
            return mi_trabajo.construir(sesion, u, alertas_service.calcular_alertas(sesion, u))["tareas"]
        finally:
            sesion.close()

    def de(self, tareas: list[dict], codigo: str) -> list[dict]:
        return [t for t in tareas if t["codigo"] == codigo]

    def una(self, tareas: list[dict], codigo: str) -> dict:
        encontradas = self.de(tareas, codigo)
        self.assertEqual(len(encontradas), 1, f"Se esperaba una tarea de {codigo}: {encontradas}")
        return encontradas[0]

    def assertOrdenado(self, tareas: list[dict]) -> None:  # noqa: N802
        rangos = [RANGO[t["urgencia"]] for t in tareas]
        self.assertEqual(rangos, sorted(rangos), "Las tareas no están ordenadas por urgencia")

    def assertDestino(self, correo: str, url: str) -> None:  # noqa: N802
        """La URL de la tarea responde 200 y su ancla existe en el HTML."""
        ruta, _, ancla = url.partition("#")
        r = self.cliente(correo).get(ruta)
        self.assertEqual(r.status_code, 200, f"{url}: {r.text[:300]}")
        if ancla:
            if ruta.startswith("/admin/asignaciones") and ancla.startswith("exp-"):
                estado = json.loads(html.unescape(re.search(r'id="asignaciones-vue" data-state=\'([^\']+)\'', r.text).group(1)))
                self.assertIn(int(ancla[4:]), [caso["id"] for caso in estado["cases"]])
            elif ancla == "seccion-documentos" and "expediente-resumen-gestion-vue" in r.text:
                self.assertIn('id="expediente-resumen-gestion-vue"', r.text)
            elif ancla == "seccion-aprobacion" and "expediente-aprobacion-vue" in r.text:
                self.assertIn('id="expediente-aprobacion-vue"', r.text)
            else:
                self.assertIn(f'id="{ancla}"', r.text, f"{ruta} no tiene el ancla #{ancla}")

    def panel(self, correo: str) -> str:
        r = self.cliente(correo).get("/")
        self.assertEqual(r.status_code, 200, r.text[:500])
        return r.text

    def documento(self, expediente, tipo: str, autor: Usuario) -> None:
        self.db.add(Documento(
            expediente_id=expediente.id, tipo_documento=tipo, nombre_archivo=f"{tipo.lower()}.pdf",
            url_archivo="no-existe.pdf", cargado_por_id=autor.id,
        ))
        self.db.commit()

    # -- analista ---------------------------------------------------------
    def test_analista_devuelto_faltantes_y_orden(self):
        a = self.usuario("ANALISTA_COMPRAS", "Analista Bandeja")
        falta_tecnico = self.expediente(a, "PENDIENTE_ENVIO_APROBACION", a)
        falta_proveedores = self.expediente(a, "PENDIENTE_ENVIO_APROBACION", a)
        self.documento(falta_proveedores, "TDR", a)
        devuelto = self.expediente(a, "PENDIENTE_ENVIO_APROBACION", a)
        self.documento(devuelto, "TDR", a)
        self.documento(devuelto, "PROVEEDORES_PROPUESTOS", a)
        sup = self.usuario("GERENTE_GENERAL")
        self.db.add(RevisionAprobador(
            expediente_id=devuelto.id, decision="DEVUELTO_CON_OBSERVACIONES", etapa="EXPEDIENTE",
            nivel=1, observaciones="Corregir el monto", estado_expediente_anterior="PENDIENTE_APROBACION",
            aprobador_id=sup.id,
        ))
        self.db.commit()
        proveedores = self.expediente(a, "PENDIENTE_REGISTRO_PROVEEDORES", a)
        en_aprobacion = self.expediente(a, "PENDIENTE_APROBACION", a)
        culminado = self.expediente(a, "CULMINADO", a)
        # Sin movimiento hace más del doble del umbral: alerta roja.
        detenido = self.expediente(a, "PENDIENTE_REGISTRO_PROVEEDORES", a)
        hace = datetime.now() - timedelta(days=2 * settings.alerta_dias_detenido + 3)
        self.sql("UPDATE cm.Expediente SET FechaModificacion=:f, FechaCreacion=:f, FechaInicio=:f "
                 "WHERE ExpedienteId=:i", f=hace, i=detenido.id)

        tareas = self.tareas(a)
        self.assertOrdenado(tareas)

        t = self.una(tareas, falta_tecnico.codigo)
        self.assertEqual(t["accion"], "Cargar el documento técnico")
        self.assertTrue(t["url"].endswith("#seccion-documentos"))
        t = self.una(tareas, falta_proveedores.codigo)
        self.assertEqual(t["accion"], "Enviar a aprobación")
        self.assertTrue(t["url"].endswith("#seccion-aprobacion"))
        t = self.una(tareas, devuelto.codigo)
        self.assertEqual(t["urgencia"], "devuelto")
        self.assertEqual(t["boton"], "Corregir")
        self.assertTrue(t["url"].endswith("#seccion-aprobacion"))
        t = self.una(tareas, proveedores.codigo)
        self.assertTrue(t["url"].endswith("#seccion-proveedores"))
        t = self.una(tareas, detenido.codigo)
        self.assertEqual(t["urgencia"], "danger", t)
        self.assertIn("Sin movimiento", t["etiqueta"])
        # No son tareas: espera a otros o ya terminó.
        self.assertEqual(self.de(tareas, en_aprobacion.codigo), [])
        self.assertEqual(self.de(tareas, culminado.codigo), [])

        # Orden relativo: urgente, devuelto y luego el resto.
        codigos = [t["codigo"] for t in tareas]
        self.assertLess(codigos.index(detenido.codigo), codigos.index(devuelto.codigo))
        self.assertLess(codigos.index(devuelto.codigo), codigos.index(falta_tecnico.codigo))

        # Cada botón lleva a una página que existe y contiene su ancla.
        for e in (falta_tecnico, falta_proveedores, devuelto, proveedores, detenido):
            self.assertDestino(a.correo, self.una(tareas, e.codigo)["url"])

        # El panel lo muestra (y ya no la tabla de últimos expedientes).
        pagina = self.panel(a.correo)
        self.assertIn("Mi trabajo", pagina)
        self.assertIn(devuelto.codigo, pagina)
        self.assertIn(html.escape(self.una(tareas, falta_tecnico.codigo)["url"]), pagina)
        for tour in ("panel-tareas", "panel-filtros", "panel-plazos", "panel-resumen"):
            self.assertIn(f'data-tour="{tour}"', pagina)
        self.assertNotIn("Últimos expedientes", pagina)
        self.assertIn('data-filtro="urgentes"', pagina)

    def test_analista_tdr_por_verificar(self):
        a = self.usuario("ANALISTA_COMPRAS")
        otro = self.usuario("ANALISTA_COMPRAS")
        autor = self.usuario("USUARIO")
        self.sql("DELETE FROM cm.AprobadorFlujo WHERE Flujo = 'TDR'")
        self.flujo_tdr(a, otro)
        tdr = self.tdr(autor)
        t = self.una(self.tareas(a), tdr.codigo)
        self.assertEqual(t["tipo"], "documento")
        self.assertEqual(t["boton"], "Validar")
        self.assertEqual(t["url"], f"/tdr-eett/{tdr.id}#form-verificar")
        self.assertDestino(a.correo, t["url"])
        # Los revisores pueden atender el documento en paralelo.
        self.assertEqual(self.una(self.tareas(otro), tdr.codigo)["boton"], "Validar")

    # -- aprobador --------------------------------------------------------
    def test_aprobador_solo_su_nivel(self):
        a = self.usuario("ANALISTA_COMPRAS")
        s1 = self.usuario("GERENTE_GENERAL", "Gerente General Uno")
        s2 = self.usuario("GERENTE_GENERAL", "Gerente General Dos")
        self.sql("DELETE FROM cm.ConfiguracionAprobacionPaso")
        self.sql("DELETE FROM cm.AprobadorFlujo WHERE Flujo = 'EXPEDIENTE'")
        for orden, u in enumerate((s1, s2), 1):
            self.db.add(AprobadorFlujo(flujo="EXPEDIENTE", orden=orden, usuario_id=u.id))
        self.db.commit()
        en_nivel_1 = self.expediente(a, "PENDIENTE_APROBACION", a)
        en_nivel_2 = self.expediente(a, "PENDIENTE_APROBACION", a)
        self.db.add(RevisionAprobador(
            expediente_id=en_nivel_2.id, decision="APROBADO", etapa="EXPEDIENTE", nivel=1,
            estado_expediente_anterior="PENDIENTE_APROBACION", aprobador_id=s1.id,
        ))
        self.db.commit()

        t1 = self.tareas(s1)
        t = self.una(t1, en_nivel_1.codigo)
        self.assertEqual(t["tipo"], "aprobacion")
        self.assertEqual(t["boton"], "Revisar")
        self.assertEqual(t["url"], f"/expedientes/{en_nivel_1.id}/revision")
        self.assertTrue(re.match(r"(Esperando hace \d+ días?|Llegó hoy a su nivel)", t["etiqueta"])
                        or t["urgente"], t)
        self.assertIn("Nivel 1 de 2", t["detalle"])
        self.assertEqual(self.de(t1, en_nivel_2.codigo), [], "Ya aprobó: no es su tarea")
        self.assertOrdenado(t1)
        self.assertDestino(s1.correo, t["url"])

        t2 = self.tareas(s2)
        self.una(t2, en_nivel_2.codigo)
        self.assertEqual(self.de(t2, en_nivel_1.codigo), [], "Aún no llega a su nivel")
        self.assertIn(en_nivel_1.codigo, self.panel(s1.correo))

    def test_aprobador_resumen_sin_senales_contrarias(self):
        """Panel «Aprobaciones» del aprobador (v10, problema 9): solo «Esperan su
        decisión» resalta y lleva a Por aprobar; lo demás es informativo (gris),
        una cifra en cero no es enlace y no se muestra trabajo del analista
        («Orden por registrar», «Por enviar a aprobación»)."""
        a = self.usuario("ANALISTA_COMPRAS")
        s1 = self.usuario("GERENTE_GENERAL", "Gerente General Uno")
        s2 = self.usuario("GERENTE_GENERAL", "Gerente General Dos")
        fuera = self.usuario("GERENTE_GENERAL", "Gerente General Sin Turno")
        self.sql("DELETE FROM cm.ConfiguracionAprobacionPaso")
        self.sql("DELETE FROM cm.AprobadorFlujo WHERE Flujo = 'EXPEDIENTE'")
        for orden, u in enumerate((s1, s2), 1):
            self.db.add(AprobadorFlujo(flujo="EXPEDIENTE", orden=orden, usuario_id=u.id))
        self.db.commit()
        en_nivel_1 = self.expediente(a, "PENDIENTE_APROBACION", a)
        self.expediente(a, "PENDIENTE_ENVIO_APROBACION", a)

        def resumen(usuario):
            sesion = self.nueva_sesion()
            try:
                u = sesion.get(Usuario, usuario.id)
                return mi_trabajo.construir(sesion, u, [])["resumen"]
            finally:
                sesion.close()

        r = resumen(s1)
        etiquetas = [k["etiqueta"] for k in r["items"]]
        self.assertEqual(etiquetas, ["Esperan su decisión", "En otros niveles", "En preparación por el analista"])
        por_k = {k["etiqueta"]: k for k in r["items"]}
        self.assertEqual(por_k["Esperan su decisión"]["valor"], 1)
        self.assertEqual(por_k["Esperan su decisión"]["url"], "/aprobaciones")
        self.assertEqual(por_k["Esperan su decisión"]["tono"], "ok")
        self.assertEqual(por_k["En otros niveles"]["tono"], "neutral")
        self.assertGreaterEqual(por_k["En preparación por el analista"]["valor"], 1)
        self.assertIn("no requiere su acción", por_k["En preparación por el analista"]["ayuda"])
        self.assertTrue(por_k["En preparación por el analista"]["url"].endswith("estado=PENDIENTE_ENVIO_APROBACION"))

        # Sin turno: la cifra principal es cero y no es enlace.
        r = resumen(fuera)
        por_k = {k["etiqueta"]: k for k in r["items"]}
        self.assertNotIn("Esperan su decisión", por_k)

        pagina = self.panel(s1.correo)
        self.assertIn("Esperan su decisión", pagina)
        self.assertIn("En preparación por el analista", pagina)
        self.assertNotIn("Orden por registrar", pagina)
        self.assertNotIn("Por enviar a aprobación", pagina)
        # Un solo botón hacia Por aprobar (el principal); ya no hay
        # «Ver mis aprobaciones» ni «Ir a mis aprobaciones».
        self.assertNotIn("mis aprobaciones", pagina)
        pagina = self.panel(fuera.correo)
        self.assertNotIn('class="mt-kpi" href="/aprobaciones"', pagina)
        self.assertIn("No tiene acciones pendientes", pagina)

        # El enlace de la tarjeta filtra de verdad: con el año sin expedientes,
        # la lista lo dice en vez de mostrar «Todos los estados».
        r = self.cliente(s1.correo).get("/expedientes?anio=1999&estado=PENDIENTE_APROBACION")
        self.assertEqual(r.status_code, 200)
        estado = json.loads(html.unescape(re.search(r'id="exp-vue-root" data-state=\'([^\']+)\'', r.text).group(1)))
        self.assertEqual(estado["items"], [])
        self.assertEqual(estado["status"], "PENDIENTE_APROBACION")
        self.assertIn({"value": "PENDIENTE_APROBACION", "label": "En aprobación"}, estado["statuses"])
        r = self.cliente(s1.correo).get("/expedientes?anio=todos&estado=PENDIENTE_APROBACION")
        self.assertIn(en_nivel_1.codigo, r.text)

    def test_plazos_vencido_solo_con_fecha(self):
        """«Vencido» solo para la subsanación (tiene fecha límite); una espera
        larga sin fecha es «atrasado»."""
        alertas = [
            {"tipo": "DETENIDO", "gravedad": "danger"},
            {"tipo": "SUBSANACION", "gravedad": "danger"},
            {"tipo": "APROBACION", "gravedad": "warning"},
        ]
        self.assertEqual(mi_trabajo.resumen_plazos(alertas), {"rojas": 2, "vencidos": 1, "atrasados": 1})

    # -- estado En preparación / Listo para enviar -----------------------
    def test_estado_en_preparacion_y_listo_para_enviar(self):
        """v10, problema 13: el chip dice «En preparación» mientras falte un
        requisito y «Listo para enviar a aprobación» cuando están todos, con
        la misma redacción en los listados, la cabecera y la pestaña Aprobación."""
        a = self.usuario("ANALISTA_COMPRAS", "Analista Preparación")
        incompleto = self.expediente(a, "PENDIENTE_ENVIO_APROBACION", a)
        listo = self.expediente(a, "PENDIENTE_ENVIO_APROBACION", a)
        self.documento(listo, "TDR", a)
        self.documento(listo, "PROVEEDORES_PROPUESTOS", a)

        tareas = self.tareas(a)
        self.assertEqual(self.una(tareas, listo.codigo)["etiqueta"], "Listo para enviar a aprobación")
        self.assertEqual(self.una(tareas, listo.codigo)["boton"], "Enviar")
        self.assertEqual(self.una(tareas, incompleto.codigo)["etiqueta"], "Falta el documento técnico")

        cl = self.cliente(a.correo)
        for ruta in ("/mis-expedientes", f"/expedientes?anio=todos&q={listo.codigo}", f"/expedientes/{listo.id}"):
            r = cl.get(ruta)
            self.assertEqual(r.status_code, 200, ruta)
            if ruta.startswith("/expedientes?"):
                estado = json.loads(html.unescape(re.search(r'id="exp-vue-root" data-state=\'([^\']+)\'', r.text).group(1)))
                self.assertEqual(next(item for item in estado["items"] if item["codigo"] == listo.codigo)["estado_texto"], "Listo para enviar a aprobación")
            else:
                self.assertIn("Listo para enviar a aprobación", r.text, ruta)
            self.assertNotIn("Pendiente de envío a aprobación", r.text, ruta)
            self.assertNotIn("Pendiente de enviar a aprobación", r.text, ruta)
        r = cl.get(f"/expedientes/{incompleto.id}")
        self.assertIn("En preparación", r.text)
        self.assertNotIn("Listo para enviar a aprobación", r.text)
        # Cabecera y estado entregado al componente de aprobación.
        self.assertGreaterEqual(r.text.count(">En preparación<"), 1)
        self.assertIn('id="expediente-aprobacion-vue"', r.text)
        r = cl.get("/mis-expedientes")
        self.assertRegex(r.text, r'<span class="status[^"]*">En preparación</span>')

    # -- área usuaria -----------------------------------------------------
    def test_area_usuaria_observado_y_primer_tdr(self):
        u = self.usuario("USUARIO", "Área Usuaria Uno")
        observado = self.tdr(u, "OBSERVADO", observacion_verificacion="Falta la firma del jefe")
        pendiente = self.tdr(u)
        tareas = self.tareas(u)
        t = self.una(tareas, observado.codigo)
        self.assertEqual(t["boton"], "Subir corrección")
        self.assertEqual(t["url"], f"/tdr-eett/{observado.id}#tdrd-archivo")
        self.assertEqual(t["urgencia"], "devuelto")
        self.assertDestino(u.correo, t["url"])
        # El que espera verificación no es tarea suya.
        self.assertEqual(self.de(tareas, pendiente.codigo), [])
        self.assertFalse(any(t["url"] == "/tdr-eett/subir" for t in tareas))
        pagina = self.panel(u.correo)
        self.assertIn(observado.codigo, pagina)

        nuevo = self.usuario("USUARIO", "Área Usuaria Dos")
        bandeja = mi_trabajo.construir(self.db, nuevo, [])
        self.assertEqual(bandeja["tareas"], [])
        self.assertEqual(bandeja["conteos"]["todas"], 0)
        self.assertEqual(bandeja["orientacion_inicio"]["url"], "/tdr-eett/subir")
        pagina = self.panel(nuevo.correo)
        self.assertIn("No tiene acciones pendientes", pagina)
        self.assertIn("Ir a TDR/EETT", pagina)

    # -- administrador ----------------------------------------------------
    def test_admin_sin_asignar(self):
        adm = self.usuario("ADMINISTRADOR", "Admin Bandeja")
        sin_analista = self.expediente(adm, "PENDIENTE_REGISTRO_PROVEEDORES")
        # Para que entre entre los listados uno a uno, los demás sin
        # analista se asignan (dentro de la transacción de la prueba).
        self.sql("UPDATE cm.Expediente SET AnalistaResponsableId=:u WHERE AnalistaResponsableId IS NULL "
                 "AND ExpedienteId <> :i", u=adm.id, i=sin_analista.id)
        tareas = self.tareas(adm)
        t = self.una(tareas, sin_analista.codigo)
        self.assertEqual(t["tipo"], "asignacion")
        self.assertEqual(t["boton"], "Asignar")
        self.assertTrue(t["url"].startswith("/admin/asignaciones?"))
        self.assertTrue(t["url"].endswith(f"#exp-{sin_analista.id}"))
        self.assertDestino(adm.correo, t["url"])
        self.assertOrdenado(tareas)
        self.assertIn(sin_analista.codigo, self.panel(adm.correo))

    def test_gerente_general_sin_asignaciones(self):
        c = self.usuario("GERENTE_GENERAL")
        self.assertEqual(self.tareas(c), [])
        self.assertIn("No tiene acciones pendientes", self.panel(c.correo))


if __name__ == "__main__":
    unittest.main()

"""Exportaciones a Excel, auditoría, alertas de plazos, resumen semanal y ayuda."""

import asyncio
import html
import io
import json
import re
import unittest
from datetime import date, datetime, timedelta

from openpyxl import load_workbook

from _qa_datos import BaseQA

from app.config import cfg
from app.models import AprobadorFlujo, ConfiguracionAprobacionPaso, CriterioEvaluacion, HistorialEstado, Subsanacion
from app.services import alertas, notificaciones


def filas_excel(contenido: bytes) -> tuple[list[str], list[list]]:
    hoja = load_workbook(io.BytesIO(contenido)).active
    filtros = str(hoja["A3"].value)
    datos = [list(f) for f in hoja.iter_rows(min_row=6, values_only=True)]
    return [filtros], datos


class Exportaciones(BaseQA):
    def setUp(self):
        super().setUp()
        self.admin_u = self.usuario("ADMINISTRADOR")
        self.a1 = self.usuario("ANALISTA_COMPRAS")
        self.a2 = self.usuario("ANALISTA_COMPRAS")
        self.e1 = self.expediente(self.admin_u, analista=self.a1)
        self.e2 = self.expediente(self.admin_u, analista=self.a2)

    def test_expedientes_analista_solo_lo_suyo(self):
        cl = self.cliente(self.a1.correo)
        r = cl.get("/exportar/expedientes.xlsx", params={"anio": "todos"})
        self.assertEqual(r.status_code, 200, r.text[:300])
        self.assertIn("attachment", r.headers["content-disposition"])
        filtros, filas = filas_excel(r.content)
        codigos = [f[0] for f in filas]
        self.assertIn(self.e1.codigo, codigos)
        self.assertNotIn(self.e2.codigo, codigos)
        self.assertEqual(filtros[0], "Filtros: todos los años; expedientes asignados a usted o compartidos por su área")
        evento = self.sql("SELECT TOP 1 Evento, UsuarioCorreo FROM cm.Auditoria ORDER BY AuditoriaId DESC").first()
        self.assertEqual(tuple(evento), ("EXPORTACION_EXCEL", self.a1.correo))

    def test_expedientes_admin_y_filtros(self):
        cl = self.cliente(self.admin_u.correo)
        r = cl.get("/exportar/expedientes.xlsx", params={"anio": "todos"})
        codigos = [f[0] for f in filas_excel(r.content)[1]]
        self.assertIn(self.e1.codigo, codigos)
        self.assertIn(self.e2.codigo, codigos)
        r = cl.get("/exportar/expedientes.xlsx",
                   params={"anio": "todos", "estado": "PENDIENTE_REGISTRO_PROVEEDORES"})
        filtros, filas = filas_excel(r.content)
        self.assertIn("estado:", filtros[0])
        self.assertTrue(all(f[7] for f in filas))
        r = cl.get("/exportar/expedientes.xlsx", params={"q": self.e1.codigo})
        codigos = [f[0] for f in filas_excel(r.content)[1]]
        self.assertEqual(codigos, [self.e1.codigo])

    def test_expedientes_permisos(self):
        self.assertEqual(self.cliente(self.usuario("USUARIO").correo).get("/exportar/expedientes.xlsx").status_code, 403)
        self.assertEqual(self.cliente(None).get("/exportar/expedientes.xlsx").status_code, 303)

    def test_requerimientos(self):
        self.assertEqual(self.cliente(self.usuario("USUARIO").correo).get("/exportar/requerimientos.xlsx").status_code, 403)
        r = self.cliente(self.a1.correo).get("/exportar/requerimientos.xlsx",
                                             params={"year": str(date.today().year), "sort": "monto"})
        self.assertIn(r.status_code, (200, 502, 503), r.text[:300])
        if r.status_code == 200:
            filtros, filas = filas_excel(r.content)
            self.assertIn("orden:", filtros[0])
            # El analista restringido no ve el código de expedientes ajenos
            for f in filas:
                self.assertNotIn(self.e2.codigo, [str(v) for v in f])

    def test_auditoria(self):
        self.assertEqual(self.cliente(self.a1.correo).get("/exportar/auditoria.xlsx").status_code, 403)
        self.assertEqual(self.cliente(self.a1.correo).get("/auditoria").status_code, 403)
        hoy = date.today()
        marca = self.admin_u.correo
        fin_de_dia = datetime.combine(hoy, datetime.max.time()).replace(microsecond=0)
        for fecha, detalle in ((fin_de_dia, "ultimo-segundo"), (fin_de_dia + timedelta(seconds=1), "manana"),
                               (datetime.combine(hoy, datetime.min.time()), "primero")):
            self.sql("INSERT INTO cm.Auditoria (UsuarioCorreo, Evento, Entidad, Detalle, Resultado, FechaEvento) "
                     "VALUES (:c, 'PRUEBA_QA', 'PRUEBA', :d, 'EXITOSO', :f)", c=marca, d=detalle, f=fecha)
        cl = self.cliente(self.admin_u.correo)
        params = {"usuario": marca, "desde": hoy.isoformat(), "hasta": hoy.isoformat()}
        r = cl.get("/exportar/auditoria.xlsx", params=params)
        self.assertEqual(r.status_code, 200)
        filtros, filas = filas_excel(r.content)
        detalles = sorted(f[7] for f in filas if f[7] in {"ultimo-segundo", "manana", "primero"})
        self.assertEqual(detalles, ["primero", "ultimo-segundo"])
        self.assertIn(f"desde: {hoy:%d/%m/%Y}", filtros[0])
        pagina = cl.get("/auditoria", params=params)
        self.assertEqual(pagina.status_code, 200)
        self.assertIn("ultimo-segundo", pagina.text)
        self.assertNotIn("manana", pagina.text)
        # Rango invertido: aviso y sin eventos
        invertido = {"usuario": marca, "desde": hoy.isoformat(), "hasta": (hoy - timedelta(days=3)).isoformat()}
        pagina = cl.get("/auditoria", params=invertido)
        self.assertIn("es posterior a", pagina.text)
        self.assertNotIn("ultimo-segundo", pagina.text)
        r = cl.get("/exportar/auditoria.xlsx", params=invertido)
        self.assertEqual(r.status_code, 200)
        self.assertEqual([f for f in filas_excel(r.content)[1] if f[7] == "primero"], [])
        # Fechas inválidas se ignoran sin error
        self.assertEqual(cl.get("/auditoria", params={"desde": "31/12/2026", "hasta": "x", "page": "abc"}).status_code, 200)
        self.assertEqual(cl.get("/exportar/auditoria.xlsx", params={"desde": "nada", "expediente_id": "EX"}).status_code, 200)

    def test_auditoria_agrupa_y_traduce(self):
        """v10, problema 11: los eventos idénticos consecutivos van en una fila
        («en 3 expedientes · ver lista») y el texto interno queda plegado en
        «Detalle técnico»; la frase visible va en lenguaje de usuario."""
        from app.services import auditoria_vista

        marca = self.usuario("ADMINISTRADOR", "Admin Auditoria").correo
        exps = [self.expediente(self.admin_u, analista=self.a1) for _ in range(3)]
        nota = ("PENDIENTE_REGISTRO_PROVEEDORES -> PENDIENTE_ENVIO_APROBACION. Corrección de datos: "
                "expediente creado con el flujo anterior, sin aprobación de aprobadores.")
        for e in exps:
            self.sql("INSERT INTO cm.Auditoria (UsuarioCorreo, Evento, Entidad, EntidadId, ExpedienteId, Detalle, Resultado) "
                     "VALUES (:c, 'ESTADO_CORREGIDO', 'EXPEDIENTE', :i, :e, :d, 'EXITOSO')",
                     c=marca, i=str(e.id), e=e.id, d=nota)
        self.sql("INSERT INTO cm.Auditoria (UsuarioCorreo, Evento, Entidad, EntidadId, Detalle, Resultado) "
                 "VALUES (:c, 'TDR_FIRMADO_FIRMA_REVALIDADA', 'TDR_FIRMADO', '7', :d, 'EXITOSO')",
                 c=marca, d="TDR-QA-1 v1: firma digital revalidada (FIRMA_PERU_WEB): Firma válida (PRADO VIERA Erik FAU 20103030791 hard).")
        cl = self.cliente(self.admin_u.correo)
        r = cl.get("/auditoria", params={"usuario": marca})
        self.assertEqual(r.status_code, 200)
        estado = json.loads(html.unescape(re.search(r"data-state='([^']+)'", r.text).group(1)))
        grupos = estado["groups"]
        grupo = next(g for g in grupos if g["count"] == 3)
        self.assertEqual({c["code"] for c in grupo["cases"]}, {e.codigo for e in exps})
        self.assertEqual(grupo["event"], "Estado corregido")
        self.assertIn("Estado ajustado al flujo de aprobación actual", grupo["detail"])
        self.assertIn("de Registro de proveedores a En preparación", grupo["detail"])
        self.assertIn("PENDIENTE_REGISTRO_PROVEEDORES", grupo["technicalDetail"])
        firma = next(g for g in grupos if g["count"] == 1)
        self.assertIn("firma digital revalidada: Firma válida.", firma["detail"])
        self.assertNotIn("FIRMA_PERU_WEB", firma["detail"])
        # La lógica de traducción, sin pantalla.
        v = auditoria_vista.detalle_para_usuario("ROL_USUARIO_MODIFICADO", "Roles de x@amsac.pe: ['USUARIO'] a ['GERENTE_GENERAL', 'USUARIO'].")
        self.assertEqual(v["texto"], "Roles de x@amsac.pe: antes Área usuaria; ahora Gerente General, Área usuaria.")
        self.assertTrue(v["tecnico"])
        v = auditoria_vista.detalle_para_usuario("PROVEEDOR_REGISTRADO", "Proveedor ACME S.A.C. (RUC 20100000001).")
        self.assertEqual(v["texto"], "Proveedor ACME S.A.C. (RUC 20100000001).")
        self.assertIsNone(v["tecnico"])
        v = auditoria_vista.detalle_para_usuario("TDR_FIRMADO_CONFORME", "TDR-2026-000002 v1 marcado CONFORME.")
        self.assertEqual(v["texto"], "TDR-2026-000002 v1 marcado conforme.")
        v = auditoria_vista.detalle_para_usuario(
            "EVALUACION_IA_EJECUTADA",
            'Comparación TDR vs CV — ACME (modelo openai/gpt-oss-120b): {"resultado_general": "REQUIERE_VALIDACION", "criterios": []}',
        )
        self.assertEqual(v["texto"], "Comparación TDR vs CV — ACME. Resultado general: Requiere validación.")
        self.assertIn("criterios", v["tecnico"])
        # Misma operación con textos distintos (cada expediente venía de otro
        # estado, mismo segundo): una fila con la parte común y el detalle de
        # cada uno, con su código, en «Detalle técnico».
        from types import SimpleNamespace as N
        t0 = datetime(2026, 10, 8, 17, 21, 2)
        filas = [
            N(evento="ESTADO_CORREGIDO", usuario_correo="a@x", entidad="EXPEDIENTE", resultado="EXITOSO",
              entidad_id="1", expediente_id=1, fecha_evento=t0,
              detalle="PENDIENTE_EVALUACION -> PENDIENTE_ENVIO_APROBACION. Corrección de datos: nota."),
            N(evento="ESTADO_CORREGIDO", usuario_correo="a@x", entidad="EXPEDIENTE", resultado="EXITOSO",
              entidad_id="2", expediente_id=2, fecha_evento=t0 - timedelta(seconds=1),
              detalle="PENDIENTE_REGISTRO_PROVEEDORES -> PENDIENTE_ENVIO_APROBACION. Corrección de datos: nota."),
            N(evento="DOCUMENTO_CARGADO", usuario_correo="a@x", entidad="DOCUMENTO", resultado="EXITOSO",
              entidad_id="9", expediente_id=2, fecha_evento=t0 - timedelta(seconds=1), detalle="CV: cv.pdf. Páginas: 2."),
        ]
        grupos = auditoria_vista.agrupar_consecutivos(filas, {1: "EX-1", 2: "EX-2"})
        self.assertEqual([g["n"] for g in grupos], [2, 1])
        self.assertEqual(grupos[0]["expediente_ids"], [1, 2])
        self.assertTrue(grupos[0]["detalle"].startswith("Estado ajustado al flujo de aprobación actual."), grupos[0]["detalle"])
        self.assertIn("EX-1: PENDIENTE_EVALUACION -> PENDIENTE_ENVIO_APROBACION", grupos[0]["detalle_tecnico"])
        self.assertIn("EX-2: PENDIENTE_REGISTRO_PROVEEDORES", grupos[0]["detalle_tecnico"])
        self.assertIsNone(grupos[1]["detalle_tecnico"])


class AlertasPlazos(BaseQA):
    def setUp(self):
        super().setUp()
        s = cfg()
        self.n_det, self.n_apr, self.n_sub = s.alerta_dias_detenido, s.alerta_dias_aprobacion, s.alerta_dias_subsanacion
        self.admin_u = self.usuario("ADMINISTRADOR")
        self.a1 = self.usuario("ANALISTA_COMPRAS")
        self.a2 = self.usuario("ANALISTA_COMPRAS")
        self.s1 = self.usuario("GERENTE_GENERAL")
        self.s2 = self.usuario("GERENTE_GENERAL")
        self.autor = self.usuario("USUARIO")
        # Configuración explícita: no heredar los roles del servidor conectado.
        self.db.query(ConfiguracionAprobacionPaso).delete(synchronize_session=False)
        self.db.add(ConfiguracionAprobacionPaso(orden=1, rol="GERENTE_GENERAL"))
        # TDR = [a1]; expediente = todos los titulares activos de GERENTE_GENERAL.
        self.flujo_tdr(self.a1)
        self.db.add(AprobadorFlujo(flujo="EXPEDIENTE", orden=1, usuario_id=self.s1.id))
        self.db.commit()

        self.detenido = self.expediente(self.admin_u, analista=self.a1)
        self.en_aprob = self.expediente(self.admin_u, estado="PENDIENTE_APROBACION", analista=self.a2)
        self.db.add(HistorialEstado(expediente_id=self.en_aprob.id, estado_anterior="PENDIENTE_ENVIO_APROBACION",
                                    estado_nuevo="PENDIENTE_APROBACION", usuario_id=self.a2.id))
        self.con_sub = self.expediente(self.admin_u, estado="EN_EVALUACION" if False else "PENDIENTE_REGISTRO_PROVEEDORES",
                                       analista=self.a2)
        criterio = CriterioEvaluacion(expediente_id=self.con_sub.id, requisito="Experiencia",
                                      resultado="REQUIERE_SUBSANACION")
        self.db.add(criterio)
        self.db.flush()
        self.plazo = date.today() + timedelta(days=2)
        self.db.add(Subsanacion(criterio_evaluacion_id=criterio.id, observacion="Falta constancia",
                                plazo_subsanacion=self.plazo, solicitado_por_id=self.a2.id))
        self.db.commit()
        self.tdr_pend = self.tdr(self.autor)
        self.codigos = {self.detenido.codigo, self.en_aprob.codigo, self.con_sub.codigo, self.tdr_pend.codigo}

    def alertas(self, usuario, dias):
        ahora = datetime.now() + timedelta(days=dias)
        return [a for a in alertas.calcular_alertas(self.db, usuario, ahora) if a["codigo"] in self.codigos]

    def tipos(self, lista):
        return sorted((a["tipo"], a["codigo"]) for a in lista)

    def test_sin_atraso_no_hay_alertas(self):
        for u in (self.admin_u, self.a1, self.s1, self.autor):
            # Hoy: la subsanación vence en 2 días (alerta si el umbral lo cubre)
            for a in self.alertas(u, 0):
                self.assertEqual(a["tipo"], "SUBSANACION")

    def test_por_rol(self):
        dias = max(self.n_det, self.n_apr) + 1
        todas = self.alertas(self.admin_u, dias)
        self.assertEqual({a["tipo"] for a in todas}, {"DETENIDO", "APROBACION", "SUBSANACION", "TDR"})
        # El detenido de a2 (con_sub) también aparece si supera el umbral
        self.assertIn(("DETENIDO", self.detenido.codigo), self.tipos(todas))
        self.assertEqual(self.tipos(self.alertas(self.a1, dias)),
                         sorted([("DETENIDO", self.detenido.codigo), ("TDR", self.tdr_pend.codigo)]))
        a2 = self.tipos(self.alertas(self.a2, dias))
        self.assertIn(("SUBSANACION", self.con_sub.codigo), a2)
        self.assertIn(("DETENIDO", self.con_sub.codigo), a2)
        self.assertNotIn(("TDR", self.tdr_pend.codigo), a2)  # no está en el flujo TDR
        self.assertNotIn(("APROBACION", self.en_aprob.codigo), a2)  # es el analista, no aprueba
        self.assertEqual(self.tipos(self.alertas(self.s1, dias)), [("APROBACION", self.en_aprob.codigo)])
        self.assertEqual(self.tipos(self.alertas(self.s2, dias)), [("APROBACION", self.en_aprob.codigo)])
        self.assertEqual(self.tipos(self.alertas(self.autor, dias)), [("TDR", self.tdr_pend.codigo)])
        # Todas las personas activas del rol configurado reciben la alerta.
        self.assertEqual(self.tipos(self.alertas(self.usuario("GERENTE_GENERAL"), dias)),
                         [("APROBACION", self.en_aprob.codigo)])
        self.assertNotIn(("APROBACION", self.en_aprob.codigo),
                         self.tipos(self.alertas(self.usuario("USUARIO"), dias)))
        self.assertEqual(self.alertas(self.usuario("GERENTE_GENERAL", activo=False), dias), [])
        # Inactivo: nada
        inactivo = self.usuario("ADMINISTRADOR", activo=False)
        self.assertEqual(alertas.calcular_alertas(self.db, inactivo), [])

    def test_gravedad_y_subsanacion_vencida(self):
        dias = 2 * max(self.n_det, self.n_apr) + 3
        todas = {a["tipo"] + a["codigo"]: a for a in self.alertas(self.admin_u, dias)}
        for a in todas.values():
            self.assertEqual(a["gravedad"], "danger", a)
        sub = todas["SUBSANACION" + self.con_sub.codigo]
        self.assertIn("venció hace", sub["detalle"])
        self.assertEqual(sub["dias_texto"], "Vencida")
        self.assertTrue(sub["url"].startswith(f"/expedientes/{self.con_sub.id}#subsanacion-"))
        # Ordenadas: danger primero
        lista = self.alertas(self.admin_u, dias)
        self.assertEqual(lista, sorted(lista, key=lambda a: (0 if a["gravedad"] == "danger" else 1, -a["dias"])))

    def test_tdr_sin_flujo_no_asigna_revisiones(self):
        self.sql("DELETE FROM cm.AprobadorFlujo WHERE Flujo = 'TDR'")
        dias = self.n_apr + 1
        self.assertNotIn(("TDR", self.tdr_pend.codigo), self.tipos(self.alertas(self.a2, dias)))

    def test_cerrados_no_alertan(self):
        self.sql("UPDATE cm.Expediente SET Estado='CULMINADO' WHERE ExpedienteId IN (:a, :b)",
                 a=self.detenido.id, b=self.con_sub.id)
        dias = max(self.n_det, self.n_apr) + 1
        tipos = self.tipos(self.alertas(self.admin_u, dias))
        self.assertNotIn(("DETENIDO", self.detenido.codigo), tipos)
        self.assertNotIn(("SUBSANACION", self.con_sub.codigo), tipos)

    def test_panel_muestra_alertas(self):
        for u in (self.admin_u, self.a1, self.s1, self.autor):
            self.assertEqual(self.cliente(u.correo).get("/").status_code, 200)

    # -- resumen semanal ---------------------------------------------------
    def _resumen(self, ahora, resultado_envio=True):
        enviados = []

        async def enviar(para, asunto, cuerpo):
            enviados.append((para, asunto, cuerpo))
            return resultado_envio

        res = asyncio.run(alertas.enviar_resumen_semanal(
            ahora, enviar=enviar, session_factory=self.nueva_sesion, notificar=notificaciones.crear,
        ))
        return res, enviados

    def test_resumen_semanal(self):
        lunes = datetime.now() + timedelta(days=max(self.n_det, self.n_apr) + 1)
        lunes = lunes - timedelta(days=lunes.weekday())
        lunes = lunes.replace(hour=9) + timedelta(days=7)
        res, enviados = self._resumen(lunes)
        destinatarios = {p[0] for p, _a, _c in enviados}
        for u in (self.admin_u, self.a1, self.a2, self.s1, self.autor):
            self.assertIn(u.correo, destinatarios)
        self.assertIn(self.s2.correo, destinatarios)
        self.assertEqual(res["enviados"], len(enviados))
        self.assertEqual(self.correos, [])  # nunca por Graph
        semana = alertas.semana_iso(lunes)
        fila = self.sql("SELECT CantidadAlertas, Enviado FROM cm.ResumenSemanalEnviado WHERE Semana=:s AND UsuarioId=:u",
                        s=semana, u=self.a1.id).first()
        # Incluye también los TDR pendientes reales que le tocan (flujo TDR = [a1]).
        n = len(alertas.calcular_alertas(self.db, self.a1, lunes))
        self.assertGreaterEqual(n, 2)
        self.assertEqual(tuple(fila), (n, True))
        aviso = self.notificaciones_de(self.a1.id)
        self.assertEqual(len(aviso), 1)
        self.assertEqual(aviso[0]["Url"], "/")
        self.assertIn(f"Resumen semanal: {n} alertas de plazos", aviso[0]["Titulo"])
        _asunto = [a for p, a, _c in enviados if p == [self.a1.correo]][0]
        self.assertIn(f"{n} alertas de plazos", _asunto)
        self.assertIn(self.detenido.codigo, [c for p, _a, c in enviados if p == [self.a1.correo]][0])
        # Segunda vez en la misma semana: no duplica
        res2, enviados2 = self._resumen(lunes + timedelta(hours=2))
        self.assertEqual(enviados2, [])
        self.assertEqual(res2["enviados"], 0)
        self.assertEqual(len(self.notificaciones_de(self.a1.id)), 1)

    def test_resumen_correo_fallido_queda_en_auditoria(self):
        lunes = datetime.now() + timedelta(days=max(self.n_det, self.n_apr) + 8)
        lunes = (lunes - timedelta(days=lunes.weekday())).replace(hour=9)
        antes = self.sql("SELECT ISNULL(MAX(AuditoriaId), 0) FROM cm.Auditoria").scalar()
        res, enviados = self._resumen(lunes, resultado_envio=False)
        self.assertGreater(res["fallidos"], 0)
        self.assertEqual(res["enviados"], 0)
        fallidos = self.sql("SELECT COUNT(*) FROM cm.Auditoria WHERE AuditoriaId > :a AND Evento='CORREO_FALLIDO'",
                            a=antes).scalar()
        self.assertEqual(fallidos, res["fallidos"])
        fila = self.sql("SELECT Enviado FROM cm.ResumenSemanalEnviado WHERE Semana=:s AND UsuarioId=:u",
                        s=alertas.semana_iso(lunes), u=self.a1.id).scalar()
        self.assertFalse(fila)

    def test_toca_enviar(self):
        self.assertTrue(alertas.toca_enviar(datetime(2026, 10, 12, 9), 8))
        self.assertFalse(alertas.toca_enviar(datetime(2026, 10, 12, 7), 8))
        self.assertFalse(alertas.toca_enviar(datetime(2026, 10, 13, 9), 8))
        self.assertEqual(alertas.semana_iso(datetime(2026, 1, 1)), "2026-W01")


class Ayuda(BaseQA):
    def test_ayuda_por_rol(self):
        esperado = {
            "ADMINISTRADOR": ("/admin/flujos", None),
            "ANALISTA_COMPRAS": ("/mis-expedientes", "/admin/usuarios"),
            "GERENTE_GENERAL": ("/aprobaciones", "/admin/usuarios"),
            "USUARIO": ("/tdr-eett", "/auditoria"),
        }
        for rol, (incluye, excluye) in esperado.items():
            with self.subTest(rol=rol):
                r = self.cliente(self.usuario(rol).correo).get("/ayuda")
                self.assertEqual(r.status_code, 200)
                self.assertIn(f'href="{incluye}?tour=1"', r.text)
                if excluye:
                    self.assertNotIn(f'href="{excluye}?tour=1"', r.text)
        self.assertEqual(self.cliente(None).get("/ayuda").status_code, 303)


if __name__ == "__main__":
    unittest.main()

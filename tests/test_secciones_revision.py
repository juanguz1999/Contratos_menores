"""El administrador limita los apartados observables por cada especialidad."""
import html
import json
from pathlib import Path
import re

import fitz
import pytest

from _qa_datos import BaseQA
from app import permissions
from app.models import ConfiguracionRevisionPaso, ConfiguracionSeccionesRevision, TdrRevisionPaso
from app.services import documentos_tecnicos as dt, secciones_revision as sr


def test_catalogo_incluye_niveles_dos_tres_y_clausula_ssoma():
    for tipo in ("TDR", "EETT"):
        apartados = sr.catalogo(tipo)
        assert {1, 2, 3} <= {a.level for a in apartados}
        assert any("MEDIO AMBIENTE" in a.label.upper() for a in apartados)
        assert len({a.value for a in apartados}) == len(apartados)
        assert all(len(a.value) <= 80 for a in apartados)


class SeccionesRevision(BaseQA):
    def setUp(self):
        super().setUp()
        self.admin = self.usuario(permissions.ADMIN, "Administrador")
        self.autor = self.usuario("USUARIO", "Elaborador")
        self.revisor = self.usuario("SSOMA", "Revisor")
        self.doc = self.tdr(self.autor)
        self.db.add(TdrRevisionPaso(tdr_id=self.doc.id, version=self.doc.version,
            orden=1, rol="SSOMA", dias=2, estado="PENDIENTE"))
        ruta = Path(self.carpeta_subidas) / "apartados.pdf"
        with fitz.open() as pdf:
            pdf.new_page()
            pdf.save(ruta)
        self.doc.url_archivo = str(ruta)
        self.db.commit()
        self.ssoma = next(a for a in sr.catalogo("TDR") if "MEDIO AMBIENTE" in a.label.upper())

    def asignar(self):
        sr.guardar(self.db, self.admin, "TDR", "SSOMA", [self.ssoma.value], False)

    def test_selector_solo_incluye_roles_configurados_por_tipo(self):
        self.db.query(ConfiguracionRevisionPaso).filter(
            ConfiguracionRevisionPaso.tipo.in_(("TDR", "EETT"))).delete(synchronize_session=False)
        self.db.add_all([
            ConfiguracionRevisionPaso(tipo="TDR", orden=1, rol="SSOMA", dias=2),
            ConfiguracionRevisionPaso(tipo="TDR", orden=2, rol="CONTABILIDAD", dias=2),
            ConfiguracionRevisionPaso(tipo="EETT", orden=1, rol="SSOMA", dias=2),
        ])
        self.db.commit()
        pagina = self.cliente(self.admin.correo).get("/admin/flujos")
        self.assertEqual(pagina.status_code, 200)
        for tipo, esperado in (("TDR", ["SSOMA", "CONTABILIDAD"]), ("EETT", ["SSOMA"])):
            selector = re.search(rf'<select[^>]+id="sr-rol-{tipo}"[^>]*>(.*?)</select>',
                                 pagina.text, re.S)[1]
            self.assertEqual(re.findall(r'<option value="([^"]+)"', selector), esperado)
        self.db.query(ConfiguracionRevisionPaso).filter(
            ConfiguracionRevisionPaso.tipo == "EETT").delete(synchronize_session=False)
        self.db.commit()
        self.assertEqual(sr.panel(self.db)["EETT"].especialidades, ())

    def test_administrador_guarda_y_pdf_muestra_solo_apartados_asignados(self):
        respuesta = self.cliente(self.admin.correo).post("/admin/flujos/secciones-revision",
            data={"tipo": "TDR", "rol": "SSOMA", "secciones": [self.ssoma.value]})
        self.assertEqual(respuesta.status_code, 303)
        detalle = self.cliente(self.revisor.correo).get(f"/tdr-eett/{self.doc.id}")
        self.assertEqual(detalle.status_code, 200)
        estado = json.loads(html.unescape(re.search(
            r"id=\"documento-acciones-vue\" data-state='([^']+)'", detalle.text)[1]))
        self.assertEqual(estado["fields"], [{"value": self.ssoma.value, "label": self.ssoma.label}])
        self.assertEqual(self.cliente(self.admin.correo).get("/admin/flujos").status_code, 200)

    def test_otro_usuario_no_puede_cambiar_la_asignacion(self):
        respuesta = self.cliente(self.revisor.correo).post("/admin/flujos/secciones-revision",
            data={"tipo": "TDR", "rol": "SSOMA", "todos": "true"})
        self.assertEqual(respuesta.status_code, 403)

    def test_validacion_rechaza_general_otras_secciones_y_campos_falsos(self):
        self.asignar()
        for campo in ("general", "denominacion", "apartado_inventado"):
            with pytest.raises(dt.ErrorDocumento):
                sr.validar(self.db, self.doc, self.revisor, campo)
        sr.validar(self.db, self.doc, self.revisor, self.ssoma.value)

    def test_pdf_registra_apartado_y_rechaza_manipular_el_formulario(self):
        self.asignar()
        cliente = self.cliente(self.revisor.correo)
        url = f"/tdr-eett/{self.doc.id}/verificar"
        cliente.post(url, data={"decision": "OBSERVADO", "campo": "general", "observacion": "Corregir"})
        self.db.expire_all()
        self.assertEqual(dt.pasos_vigentes(self.doc)[0].estado, "PENDIENTE")
        cliente.post(url, data={"decision": "OBSERVADO", "campo": self.ssoma.value,
                                "observacion": "Corregir cláusula SSOMA"})
        self.db.expire_all()
        self.assertEqual(dt.pasos_vigentes(self.doc)[0].campo, self.ssoma.value)
        self.assertEqual(self.doc.estado, "OBSERVADO")
        self.assertIn(self.ssoma.label, self.doc.observacion_verificacion)

    def test_titulo_autoriza_subtitulos_y_alcance_es_independiente_por_tipo(self):
        hijo = next(a for a in sr.catalogo("TDR") if a.level == 3)
        sr.guardar(self.db, self.admin, "TDR", "SSOMA", [hijo.ancestors[0]], False)
        sr.validar(self.db, self.doc, self.revisor, hijo.value)
        self.assertEqual(sr.configuracion(self.db, "EETT"), {})

    def test_guardar_todos_restaura_general_y_rechaza_asignacion_vacia(self):
        self.asignar()
        with pytest.raises(ValueError):
            sr.guardar(self.db, self.admin, "TDR", "SSOMA", [], False)
        sr.guardar(self.db, self.admin, "TDR", "SSOMA", [], True)
        sr.validar(self.db, self.doc, self.revisor, "general")
        self.assertEqual(json.loads(self.db.get(ConfiguracionSeccionesRevision,
                                               ("TDR", "SSOMA")).secciones_json), [])

    def test_guardar_todo_conserva_especialidad_y_habilita_apartados_en_word(self):
        self.asignar()
        self.doc.datos_json = dt.serializar({"tipo": "TDR", "_word_manual": {"archivo": "qa.docx"}})
        self.db.commit()
        cliente = self.cliente(self.admin.correo)
        respuesta = cliente.post("/admin/flujos/secciones-revision",
            data={"tipo": "TDR", "rol": "SSOMA", "todos": "true"})
        self.assertEqual(respuesta.status_code, 303)
        self.assertIn("revision_tipo=TDR&revision_rol=SSOMA", respuesta.headers["location"])
        pagina = cliente.get(respuesta.headers["location"])
        self.assertEqual(pagina.status_code, 200)
        self.db.expire_all()
        campos = sr.opciones(self.db, self.doc, self.revisor)
        self.assertIn("general", {campo["value"] for campo in campos})
        self.assertIn(self.ssoma.value, {campo["value"] for campo in campos})
        sr.validar(self.db, self.doc, self.revisor, self.ssoma.value)

    def test_word_y_documento_estructurado_respetan_la_asignacion(self):
        self.asignar()
        self.doc.datos_json = dt.serializar({"tipo": "TDR", "_word_manual": {"archivo": "prueba.docx"}})
        self.db.commit()
        sr.validar(self.db, self.doc, self.revisor, self.ssoma.value)
        respuesta = self.cliente(self.revisor.correo).post(
            f"/documentos-tecnicos/{self.doc.id}/revisar", data={"edicion": self.doc.edicion,
            "version": self.doc.version, "decision": "OBSERVADO", "campo": self.ssoma.value,
            "observacion": "Actualizar seguridad ocupacional"})
        self.assertEqual(respuesta.status_code, 303)

    def test_especialidad_adicional_asignada_puede_observar_documento_estructurado(self):
        adicional = self.usuario("GERENTE", "Revisor adicional")
        paso = dt.pasos_vigentes(self.doc)[0]
        paso.rol = "GERENTE"
        self.doc.datos_json = dt.serializar({"tipo": "TDR", "denominacion": "Servicio de prueba"})
        self.db.commit()
        sr.guardar(self.db, self.admin, "TDR", "GERENTE", [self.ssoma.value], False)
        respuesta = self.cliente(adicional.correo).post(
            f"/documentos-tecnicos/{self.doc.id}/revisar", data={"edicion": self.doc.edicion,
            "version": self.doc.version, "decision": "OBSERVADO", "campo": self.ssoma.value,
            "observacion": "Actualizar cláusula asignada"})
        self.assertEqual(respuesta.status_code, 303)
        self.db.expire_all()
        self.assertEqual(dt.pasos_vigentes(self.doc)[0].campo, self.ssoma.value)

    def test_migracion_crea_tabla_con_claves_correctas_y_es_repetible(self):
        from app.migraciones import CARPETA, _sentencias
        sql = (CARPETA / "2026-12-21_secciones_revision.sql").read_text(encoding="utf-8")
        sql = sql.replace("ConfiguracionSeccionesRevision", "ConfiguracionSeccionesRevisionPrueba")
        sql = sql.replace("FK_SeccionesRevision_", "FK_SeccionesRevisionPrueba_")
        for _ in range(2):
            for sentencia in _sentencias(sql):
                self.sql(sentencia)
        tipo = self.sql("SELECT TYPE_NAME(system_type_id) FROM sys.columns "
            "WHERE object_id = OBJECT_ID('cm.ConfiguracionSeccionesRevisionPrueba') "
            "AND name = 'ModificadoPorId'").scalar()
        self.assertEqual(tipo, "bigint")

"""La organización del creador es histórica y no la elige el formulario."""

import secrets

from sqlalchemy import select

from _qa_datos import BaseQA, firma_falsa
from app.integrations import graph_directory
from app.models import ConfiguracionFirmaPaso, Expediente, TdrFirmado
from app.routes.web import requerimientos
from app.services import correccion_tdr_expediente, expedientes_area, firma_digital, sugerencias_seace


class OrganizacionCreadores(BaseQA):
    def setUp(self):
        super().setUp()
        self.autor = self.usuario("USUARIO")
        self.analista = self.usuario("ANALISTA_COMPRAS")
        self.perfil = {"gerencia": "Gerencia de Ingeniería", "departamento": "Departamento QA"}
        self.parchar(graph_directory, "perfil_de", lambda correo: dict(self.perfil))
        self.parchar(firma_digital, "validar_pdf", firma_falsa("SIN_FIRMA"))
        self.parchar(sugerencias_seace, "lanzar", lambda *a: None)
        self.db.query(ConfiguracionFirmaPaso).filter_by(tipo="TDR").delete()
        self.db.add(ConfiguracionFirmaPaso(tipo="TDR", orden=1, rol="AREA_USUARIA"))
        self.db.commit()

    def _comprobar_origen(self, documento, gerencia="Gerencia de Ingeniería", area="Departamento QA"):
        self.db.refresh(documento)
        self.assertEqual(documento.creador_gerencia, gerencia)
        self.assertEqual(documento.creador_area, area)

    def test_borradores_tdr_y_eett_conservan_origen_al_editar(self):
        cliente = self.cliente(self.autor.correo)
        for tipo in ("TDR", "EETT"):
            with self.subTest(tipo=tipo):
                self.perfil.update(gerencia="Gerencia de Ingeniería", departamento="Departamento QA")
                datos = {"tipo": tipo, "accion": "guardar", "clave": secrets.token_hex(16),
                         "denominacion": "Documento QA", "area_usuaria": "Gerencia General",
                         "creador_gerencia": "No confiar en formulario", "creador_area": "Otra área"}
                respuesta = cliente.post("/documentos-tecnicos/guardar", data=datos)
                self.assertEqual(respuesta.status_code, 303)
                tid = int(respuesta.headers["location"].split("/")[2])
                tdr = self.db.get(TdrFirmado, tid)
                self._comprobar_origen(tdr)
                self.assertEqual(tdr.area_usuaria, "Gerencia General")
                self.perfil.update(gerencia="Otra gerencia", departamento="Otra área")
                respuesta = cliente.post("/documentos-tecnicos/guardar", data={
                    **datos, "tid": str(tid), "edicion": str(tdr.edicion), "denominacion": "Editado QA",
                })
                self.assertEqual(respuesta.status_code, 303)
                self._comprobar_origen(tdr)

    def test_pdf_subido_conserva_origen_al_reemplazar_version(self):
        cliente = self.cliente(self.autor.correo)
        respuesta = cliente.post("/tdr-eett/subir", data={
            "tipo_documento": "TDR", "denominacion": "Servicio QA", "area_usuaria": "GG",
            "creador_area": "Dato falsificado",
        }, files={"file": self.pdf()})
        self.assertEqual(respuesta.status_code, 303)
        self.assertRegex(respuesta.headers["location"], r"^/tdr-eett/\d+$")
        tdr = self.db.get(TdrFirmado, int(respuesta.headers["location"].rsplit("/", 1)[1]))
        self._comprobar_origen(tdr)
        self.perfil.update(gerencia="Otra gerencia", departamento="Otra área")
        respuesta = cliente.post(f"/tdr-eett/{tdr.id}/nueva-version", files={"file": self.pdf("v2.pdf")})
        self.assertEqual(respuesta.status_code, 303)
        self._comprobar_origen(tdr)

    def test_consulta_directorio_antes_de_bloquear_correlativo(self):
        def consultar(correo):
            modo = self.sql("SELECT APPLOCK_MODE('public', 'cm.correlativo.tdr.TDR', 'Transaction')").scalar()
            self.assertEqual(modo, "NoLock")
            return dict(self.perfil)

        self.parchar(graph_directory, "perfil_de", consultar)
        respuesta = self.cliente(self.autor.correo).post("/tdr-eett/subir", data={
            "tipo_documento": "TDR", "denominacion": "Servicio QA", "area_usuaria": "GG",
        }, files={"file": self.pdf()})
        self.assertEqual(respuesta.status_code, 303)
        self.assertRegex(respuesta.headers["location"], r"^/tdr-eett/\d+$")

    def _crear_expediente(self, creador):
        tdr = self.tdr(self.autor, estado="CONFORME")
        tdr.anexos_confirmados = True
        self.db.commit()
        numero = f"QA{secrets.token_hex(4)}"
        requerimiento = {"numero": numero, "compania": "QA", "estado": "AP",
                         "area": "Gerencia General", "tipo_documento_tecnico": "TDR",
                         "observacion": tdr.denominacion}
        self.parchar(requerimientos, "_find_erp_requirement", lambda *a: requerimiento)
        respuesta = self.cliente(creador.correo).post(f"/requerimientos/{numero}/crear-expediente", data={
            "compania": "QA", "tdr_firmado_id": str(tdr.id), "creador_area": "Área falsa",
        })
        self.assertEqual(respuesta.status_code, 303)
        expediente = self.db.scalar(select(Expediente).where(Expediente.requisicion_numero == numero))
        self.assertIsNotNone(expediente)
        return expediente, tdr

    def test_expediente_guarda_organizacion_del_analista_que_lo_crea(self):
        self.perfil.update(gerencia="Gerencia Administrativa", departamento="Compras QA")
        expediente, tdr = self._crear_expediente(self.analista)
        self.assertEqual(expediente.creado_por_id, self.analista.id)
        self.assertNotEqual(expediente.creado_por_id, tdr.cargado_por_id)
        self._comprobar_origen(expediente, "Gerencia Administrativa", "Compras QA")
        # Un TDR histórico sin datos de origen no se completa con los del analista.
        self._comprobar_origen(tdr, None, None)

    def test_expediente_creado_por_area_guarda_su_propia_organizacion(self):
        self.parchar(expedientes_area, "area_activa", lambda u: "Gerencia General")
        expediente, _ = self._crear_expediente(self.autor)
        self.assertEqual(expediente.creado_por_id, self.autor.id)
        self._comprobar_origen(expediente)

    def test_directorio_sin_datos_no_inventa_organizacion(self):
        self.parchar(graph_directory, "perfil_de", lambda correo: None)
        expediente, tdr = self._crear_expediente(self.analista)
        self._comprobar_origen(expediente, None, None)
        self._comprobar_origen(tdr, None, None)

    def test_correccion_conserva_organizacion_original_y_no_la_del_revisor(self):
        expediente = self.expediente(self.analista)
        original = self.tdr(self.autor, estado="CONFORME")
        original.expediente_id = expediente.id
        original.creador_gerencia = "Gerencia de origen"
        original.creador_area = "Área de origen"
        self.db.commit()
        nuevo = correccion_tdr_expediente.crear(self.db, original, self.analista, 1, "Corrección QA")
        self.db.commit()
        self.assertEqual(nuevo.cargado_por_id, self.autor.id)
        self._comprobar_origen(nuevo, "Gerencia de origen", "Área de origen")
        self._comprobar_origen(original, "Gerencia de origen", "Área de origen")

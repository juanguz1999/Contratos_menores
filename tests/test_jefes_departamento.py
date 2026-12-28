"""Firmantes restringidos al departamento Entra del elaborador."""
from uuid import uuid4
from unittest.mock import patch
import unittest

from _qa_datos import BaseQA, firma_falsa
from app.domain.departamentos_entra import DepartamentoEntra, IntegranteEntra
from app.integrations import departamentos_entra
from app.models import TdrFirmado
from app.services import jefes_departamento as servicio, firma_digital


class DepartamentoFirmante(BaseQA):
    def setUp(self):
        super().setUp()
        self.autor = self.usuario("USUARIO")
        self.colega = self.usuario("USUARIO")
        self.otro = self.usuario("USUARIO")
        self.persona = IntegranteEntra(str(uuid4()), "Integrante QA", self.colega.correo,
                                      self.colega.correo, "Tecnologia", True)
        self.grupo = DepartamentoEntra("ok", "Tecnologia", (self.persona,))
        self.parchar(departamentos_entra, "departamento_de", lambda *a: self.grupo)

    def test_selector_muestra_solo_departamento_sin_exigir_cargo(self):
        opciones = servicio.opciones(self.db, self.autor.id)
        self.assertEqual([p.id for p in opciones.personas], [self.colega.id])
        self.assertEqual(opciones.departamento, "Tecnologia")
        self.assertIsNone(servicio.resolver(self.db, self.otro.id, self.autor.id))
        self.assertEqual(servicio.resolver(self.db, self.colega.id, self.autor.id).id, self.colega.id)

    def test_carga_permite_elegir_otro_elaborador_y_al_registrador_como_jefe(self):
        from app.services import carga_tdr
        propia = IntegranteEntra(str(uuid4()), "Registrador QA", self.autor.correo,
                                self.autor.correo, "Tecnologia", True)
        self.grupo = DepartamentoEntra("ok", "Tecnologia", (propia, self.persona))
        self.assertIn(self.autor.id, [p.id for p in servicio.opciones(
            self.db, self.autor.id, incluir_autor=True).personas])
        entrada = carga_tdr.EntradaCarga("TDR", "Prueba", "GG", str(self.autor.id),
                                        elaborador=str(self.colega.id))
        self.assertEqual(carga_tdr._resolver_elaborador(self.db, self.autor, entrada).id, self.colega.id)
        self.assertEqual(servicio.resolver(self.db, entrada.jefe, self.autor.id,
                                         incluir_autor=True).id, self.autor.id)
        self.parchar(firma_digital, "validar_pdf", firma_falsa("SIN_FIRMA"))
        client = self.cliente(self.autor.correo)
        respuesta = client.post("/tdr-eett/subir", data={
            "tipo_documento": "TDR", "denominacion": "Carga delegada QA", "area_usuaria": "GG",
            "jefe_area_id": str(self.autor.id), "elaborador_id": str(self.colega.id),
            "clave": "carga-delegada-qa-000001",
        }, files={"file": self.pdf("tdr.pdf")})
        self.assertEqual(respuesta.status_code, 303)
        tdr = self.db.query(TdrFirmado).filter_by(denominacion="Carga delegada QA").one()
        self.assertEqual(tdr.cargado_por_id, self.autor.id)
        self.assertEqual(tdr.elaborador_id, self.colega.id)
        self.assertEqual(tdr.jefe_area_id, self.autor.id)

    def test_firma_corresponde_al_elaborador_designado(self):
        from app.services import firma_orden as fo
        from types import SimpleNamespace
        tdr = SimpleNamespace(estado=fo.ESTADO_TDR_EN_FIRMA, elaborador_id=self.colega.id,
                              cargado_por_id=self.autor.id)
        paso = SimpleNamespace(es_tdr=True, estado="PENDIENTE", rol=fo.FIRMA_AREA, tdr=tdr)
        self.assertTrue(fo.puede_firmar(self.colega, None, paso))
        self.assertFalse(fo.puede_firmar(self.autor, None, paso))

    def test_misma_persona_puede_ser_elaborador_y_jefe(self):
        propia = IntegranteEntra(str(uuid4()), "Registrador QA", self.autor.correo,
                                self.autor.correo, "Tecnologia", True)
        self.grupo = DepartamentoEntra("ok", "Tecnologia", (propia, self.persona))
        self.parchar(firma_digital, "validar_pdf", firma_falsa("SIN_FIRMA"))
        client = self.cliente(self.autor.correo)
        respuesta = client.post("/tdr-eett/subir", data={
            "tipo_documento": "TDR", "denominacion": "Mismo firmante QA", "area_usuaria": "GG",
            "jefe_area_id": str(self.autor.id), "elaborador_id": str(self.autor.id),
            "clave": "mismo-firmante-qa-000001",
        }, files={"file": self.pdf("tdr.pdf")})
        self.assertEqual(respuesta.status_code, 303)
        tdr = self.db.query(TdrFirmado).filter_by(denominacion="Mismo firmante QA").one()
        self.assertEqual(tdr.elaborador_id, self.autor.id)
        self.assertEqual(tdr.jefe_area_id, self.autor.id)

    def test_gerente_puede_firmar_aunque_sea_el_elaborador(self):
        from app.services import gerente_tdr
        from app import permissions
        from app.models import Usuario, UsuarioRol
        for otro in self.db.query(Usuario).filter(Usuario.roles.any(UsuarioRol.rol == permissions.GERENTE)):
            otro.activo = False
        gerente = self.usuario(permissions.GERENTE)
        elegido, aviso = gerente_tdr.resolver(self.db, gerente)
        self.assertIsNotNone(elegido)
        self.assertEqual(elegido.id, gerente.id)
        self.assertEqual(aviso, "")

    def test_carga_rechaza_identificador_de_otro_departamento(self):
        self.parchar(firma_digital, "validar_pdf", firma_falsa("SIN_FIRMA"))
        client = self.cliente(self.autor.correo)
        respuesta = client.post("/tdr-eett/subir", data={
            "tipo_documento": "TDR", "denominacion": "Servicio QA", "area_usuaria": "GG",
            "jefe_area_id": str(self.otro.id), "clave": "departamento-qa-000001",
        }, files={"file": self.pdf("tdr.pdf")})
        self.assertEqual(respuesta.status_code, 303)
        self.assertIn("departamento", self.ultimo_flash(client))
        self.assertEqual(self.db.query(TdrFirmado).filter_by(cargado_por_id=self.autor.id).count(), 0)
        self.assertFalse(list(self.carpeta_subidas.rglob("*.pdf")))

    def test_editor_rechaza_jefe_de_otro_departamento(self):
        client = self.cliente(self.autor.correo)
        respuesta = client.post("/documentos-tecnicos/guardar", data={
            "accion": "guardar", "tipo": "TDR", "denominacion": "Borrador QA",
            "clave": "borrador-departamento-00001", "jefe_area_id": str(self.otro.id),
        })
        self.assertEqual(respuesta.status_code, 422)
        self.assertIn("departamento", respuesta.context["error"])
        self.assertEqual(self.db.query(TdrFirmado).filter_by(cargado_por_id=self.autor.id).count(), 0)

    def test_editor_usa_departamento_del_elaborador_y_restringe_terceros(self):
        from app.services import documentos_tecnicos as dt
        admin = self.usuario("ADMINISTRADOR")
        datos = dt.recoger({"tipo": "TDR", "denominacion": "Borrador QA"})
        tdr = self.tdr(self.autor, estado="BORRADOR", datos_json=dt.serializar(datos), edicion=1)
        consultas = []

        def consultar(correo, oid=""):
            consultas.append(correo)
            return self.grupo if correo == self.autor.correo else DepartamentoEntra("sin_departamento")

        self.parchar(departamentos_entra, "departamento_de", consultar)
        tercero = self.cliente(admin.correo).get(f"/documentos-tecnicos/{tdr.id}/editar")
        self.assertEqual(tercero.status_code, 409)
        pagina = self.cliente(self.autor.correo).get(f"/documentos-tecnicos/{tdr.id}/editar")
        self.assertEqual(pagina.status_code, 200)
        self.assertEqual([p["id"] for p in pagina.context["editor_vue_config"]["jefes"]], [self.colega.id])
        self.assertTrue(consultas)
        self.assertEqual(set(consultas), {self.autor.correo})

    def test_inactivo_local_no_se_reactiva(self):
        self.colega.activo = False
        self.db.flush()
        self.assertEqual(servicio.opciones(self.db, self.autor.id).personas, ())
        self.assertIsNone(servicio.resolver(self.db, f"entra:{self.persona.id}", self.autor.id))
        self.assertFalse(self.colega.activo)

    def test_integrante_nuevo_se_registra_solo_al_resolver(self):
        nueva = IntegranteEntra(str(uuid4()), "Persona QA", "integrante-nuevo-qa@example.invalid",
                               "integrante-nuevo-qa@example.invalid", "Tecnologia", True)
        self.grupo = DepartamentoEntra("ok", "Tecnologia", (nueva,))
        valor = servicio.opciones(self.db, self.autor.id).personas[0].id
        self.assertEqual(valor, f"entra:{nueva.id}")
        usuario = servicio.resolver(self.db, valor, self.autor.id)
        self.assertIsNotNone(usuario)
        self.assertTrue(servicio.coincide_seleccion(valor, usuario))

    def test_error_entra_no_habilita_todos_los_usuarios(self):
        for estado in ("sin_departamento", "no_disponible"):
            self.grupo = DepartamentoEntra(estado)
            self.assertEqual(servicio.opciones(self.db, self.autor.id).personas, ())
            self.assertTrue(servicio.opciones(self.db, self.autor.id).aviso)
            self.assertIsNone(servicio.resolver(self.db, self.colega.id, self.autor.id))


class DirectorioDepartamento(unittest.TestCase):
    def test_filtra_activos_y_normaliza_departamento(self):
        autor = IntegranteEntra(str(uuid4()), "Autor", "autor@example.invalid", "", " TI ", True)
        colega = IntegranteEntra(str(uuid4()), "Colega", "colega@example.invalid", "", "ti", True)
        otro = IntegranteEntra(str(uuid4()), "Otro", "otro@example.invalid", "", "Legal", True)
        with patch.object(departamentos_entra, "directorio", return_value=(autor, colega, otro)):
            resultado = departamentos_entra.departamento_de(autor.correo)
        self.assertEqual(resultado.integrantes, (autor, colega))

    def test_cache_comparte_consulta(self):
        with patch.object(departamentos_entra, "_cache", None), patch.object(
                departamentos_entra, "_consultar", return_value=()) as consulta:
            departamentos_entra.directorio()
            departamentos_entra.directorio()
        consulta.assert_called_once()

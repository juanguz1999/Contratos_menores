"""Regresiones de firma sin base de producción ni servicios externos."""
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.models import FirmaOrden
from app.services import firma_orden as fo


class ValidacionFirma(unittest.TestCase):
    def validar(self, estado="VALIDA", firmas=None):
        firmas_anteriores = [
            {"firmante": "Firmante previo 1"},
            {"firmante": "Firmante previo 2"},
        ]
        resultado = {
            "estado": estado,
            "resumen": estado,
            "firmas": firmas if firmas is not None else [
                {"firmante": "Firmante previo 1"},
                {"firmante": "Firmante previo 2"},
                {"firmante": "Ana Pérez"},
            ],
        }
        with patch(
            "app.integrations.firmaperu_web.validar",
            side_effect=[{"estado": "VALIDA", "firmas": firmas_anteriores}, resultado],
        ):
            return fo.validar_firmado(b"%PDF original", b"%PDF original firmado")

    def test_acepta_resultado_valido_del_validador_oficial(self):
        self.assertEqual(self.validar()["firmante"], "Ana Pérez")

    def test_rechaza_resultado_no_valido_o_indeterminado(self):
        for estado in ("NO_VALIDA", "INDETERMINADA", "NO_VERIFICABLE"):
            with self.subTest(estado=estado), self.assertRaises(fo.FirmaError):
                self.validar(estado=estado)

    def test_rechaza_documento_distinto(self):
        with self.assertRaises(fo.FirmaError):
            fo.validar_firmado(b"%PDF original", b"%PDF otro")

    def test_rechaza_documento_sin_firma_nueva(self):
        firmas = [{"firmante": "Firmante previo 1"}, {"firmante": "Firmante previo 2"}]
        resultado = {"estado": "VALIDA", "firmas": firmas}
        with patch(
            "app.integrations.firmaperu_web.validar", side_effect=[resultado, resultado]
        ), self.assertRaisesRegex(fo.FirmaError, "Se esperaba una firma nueva"):
            fo.validar_firmado(b"%PDF original", b"%PDF original otro")

    def test_rechaza_firma_criptografica_invalida(self):
        with self.assertRaisesRegex(fo.FirmaError, "NO_VALIDA"):
            self.validar(estado="NO_VALIDA")


class IdentidadFirma(unittest.TestCase):
    def setUp(self):
        self.usuario = SimpleNamespace(correo="ana@entidad.pe", nombre_completo="Ana María Pérez López")

    def validar(self, **firma):
        fo.validar_identidad({"firma_nueva": firma}, self.usuario)

    def test_correo_certificado_coincide(self):
        self.validar(correos=["ANA@entidad.pe"], firmante="Otra representación")

    def test_correo_ajeno_no_se_acepta_aunque_coincida_nombre(self):
        with self.assertRaises(fo.FirmaError):
            self.validar(correos=["otro@entidad.pe"], firmante=self.usuario.nombre_completo)

    def test_nombre_reordenado_y_sin_tildes(self):
        self.validar(firmante="PEREZ LOPEZ, ANA MARIA")

    def test_otra_persona_o_nombre_parcial_no_se_acepta(self):
        for nombre in ("Ana Pérez", "Pedro Pérez López", None):
            with self.subTest(nombre=nombre), self.assertRaises(fo.FirmaError):
                self.validar(firmante=nombre)

    def test_nombre_completo_del_sujeto_es_alternativa_al_cn(self):
        self.validar(firmante="CN técnico", nombre_persona=self.usuario.nombre_completo)


class TokenAtomico(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        self.db = Session(self.engine)
        self.db.execute(text("ATTACH DATABASE ':memory:' AS cm"))
        self.db.execute(text('CREATE TABLE cm.FirmaOrden (FirmaOrdenId INTEGER PRIMARY KEY, TokenHash TEXT, TokenUsuarioId INTEGER, TokenExpira DATETIME, Estado TEXT)'))
        self.vence = datetime.now() + timedelta(minutes=5)
        self.db.execute(text('INSERT INTO cm.FirmaOrden VALUES (1, :token, 7, :vence, :estado)'), {"token": "hash", "vence": self.vence, "estado": "PENDIENTE"})
        self.db.commit()
        self.paso = SimpleNamespace(id=1, token_hash="hash", token_usuario_id=7)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_token_solo_puede_consumirse_una_vez_incluso_con_objeto_obsoleto(self):
        fo.consumir_token(self.db, self.paso)
        self.db.commit()
        with self.assertRaises(fo.FirmaError):
            fo.consumir_token(self.db, self.paso)

    def test_rollback_permite_reintentar_si_falla_el_registro(self):
        fo.consumir_token(self.db, self.paso)
        self.db.rollback()
        fo.consumir_token(self.db, self.paso)

    def test_token_reemplazado_no_se_puede_consumir(self):
        self.db.execute(text("UPDATE cm.FirmaOrden SET TokenHash='nuevo'"))
        self.db.commit()
        with self.assertRaises(fo.FirmaError):
            fo.consumir_token(self.db, self.paso)

    def test_token_vencido_no_se_puede_consumir(self):
        self.db.execute(text('UPDATE cm.FirmaOrden SET TokenExpira=:vence'), {"vence": datetime.now()-timedelta(minutes=1)})
        self.db.commit()
        with self.assertRaises(fo.FirmaError):
            fo.consumir_token(self.db, self.paso)


class RegistroYEstado(unittest.IsolatedAsyncioTestCase):
    async def test_firma_y_aprobacion_se_confirman_juntas(self):
        from app.routes import firma_orden as rutas
        expediente = SimpleNamespace(id=1, codigo="QA", estado="PENDIENTE_FICHA", analista_responsable=None, fecha_creacion=datetime(2026, 12, 1))
        ficha = SimpleNamespace(id=2, estado="PENDIENTE", expediente=expediente, fecha_revision=datetime.now())
        paso = SimpleNamespace(id=3, es_tdr=False, es_ficha=True, paso=3, ficha=ficha, ficha_id=2)
        usuario = SimpleNamespace(id=7, nombre_completo="Ana Pérez", correo="ana@entidad.pe")
        request = SimpleNamespace(client=None, headers={})
        anterior = SimpleNamespace(id=4, proveedor_id=None)
        db = Mock()
        estados_al_confirmar = []
        db.commit.side_effect = lambda: estados_al_confirmar.append((paso.estado, ficha.estado, expediente.estado))
        with TemporaryDirectory() as carpeta:
            ruta = Path(carpeta)/"firmado.pdf"
            ruta.write_bytes(b"%PDF prueba")
            with patch.object(rutas, "save_pdf_bytes", return_value=(str(ruta), "hash", 1)), patch.object(
                fo, "expediente_de", return_value=expediente
            ), patch.object(fo, "pasos_del_documento", return_value=[]), patch.object(fo, "etiqueta", return_value="Presupuesto"):
                await rutas._registrar_firma_impl(db, request, paso, usuario, anterior, b"%PDF prueba", {"firmante": "Ana Pérez"})
        self.assertEqual(estados_al_confirmar, [("FIRMADA", "APROBADA", "PENDIENTE_ORDEN")])

    async def test_fallo_del_registro_revierte_reserva_de_token(self):
        from app.routes import firma_orden as rutas
        db = Mock()
        paso = SimpleNamespace(id=3)
        with patch.object(fo, "consumir_token", side_effect=fo.FirmaError("Enlace usado")), self.assertRaises(fo.FirmaError):
            await rutas._registrar_firma(db, None, paso, None, None, b"", {})
        db.rollback.assert_called_once()
        db.commit.assert_not_called()

    async def test_fallo_de_correo_no_revierte_aprobacion_guardada(self):
        from app.routes import presupuesto
        from unittest.mock import AsyncMock
        expediente = SimpleNamespace(id=1, codigo="QA", estado="PENDIENTE_FICHA", analista_responsable=SimpleNamespace(correo="analista@entidad.pe"))
        ficha = SimpleNamespace(id=2, expediente=expediente)
        usuario = SimpleNamespace(id=7, correo="ana@entidad.pe")
        db = Mock()
        request = SimpleNamespace(client=None, headers={})
        with patch.object(presupuesto, "_correo_aviso_html", return_value="correo"), patch.object(
            presupuesto, "_enviar_aviso_registrado", new=AsyncMock(side_effect=RuntimeError("Sin servicio"))
        ), self.assertLogs(presupuesto.logger, level="ERROR"):
            resultado = await presupuesto.registrar_decision_ficha(db, request, ficha, usuario, True, por_firma=True)
        self.assertFalse(resultado)
        self.assertEqual(ficha.estado, "APROBADA")
        db.commit.assert_called_once()
        db.rollback.assert_not_called()

    async def test_estado_no_expone_firma_de_otro_usuario(self):
        from app.routes import firma_orden as rutas
        from fastapi import HTTPException
        db = Mock()
        db.get.return_value = SimpleNamespace(token_usuario_id=7, usuario_id=7, estado="FIRMADA")
        with patch.object(rutas.permissions, "require_login", return_value=SimpleNamespace(id=8)), self.assertRaises(HTTPException) as error:
            rutas.estado_firma(3, None, db)
        self.assertEqual(error.exception.status_code, 404)

    async def test_estado_propietario_confirma_y_no_se_cachea(self):
        from app.routes import firma_orden as rutas
        import json
        db = Mock()
        db.get.return_value = SimpleNamespace(token_usuario_id=7, usuario_id=7, estado="FIRMADA")
        with patch.object(rutas.permissions, "require_login", return_value=SimpleNamespace(id=7)):
            respuesta = rutas.estado_firma(3, None, db)
        self.assertTrue(json.loads(respuesta.body)["firmada"])
        self.assertEqual(respuesta.headers["cache-control"], "no-store")


if __name__ == "__main__":
    unittest.main()

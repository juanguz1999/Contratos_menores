"""Persistencia, historial y migración de propuestas en la base sintética."""
import json
from dataclasses import replace

from sqlalchemy import func, select, text

from _qa_datos import BaseQA
from app.domain.proveedores_propuestos import ProveedorPropuesto
from app.models import Proveedor, TdrDatosVersion, TdrProveedorPropuesto, TdrPropuestaProveedores
from app.services import proveedores_propuestos as servicio


class Propuestas(BaseQA):
    def setUp(self):
        super().setUp()
        self.autor = self.usuario("USUARIO", "Autor de prueba")
        self.documento = self.tdr(self.autor, estado="CONFORME")
        self.dato = ProveedorPropuesto("Empresa de prueba", "20987654321", "RUC", sustento="Experiencia pertinente")

    def test_directorio_unico_e_historial_inmutable(self):
        existente = Proveedor(razon_social="Nombre del directorio", numero_documento=self.dato.documento,
            tipo_documento="RUC", correo="directorio@example.com")
        self.db.add(existente)
        self.db.flush()
        primera = servicio.guardar(self.db, self.documento, self.autor, "generar", (self.dato,))
        self.documento.edicion += 1
        nueva = replace(self.dato, razon_social="Nombre actualizado", sustento="Nuevo sustento")
        servicio.guardar(self.db, self.documento, self.autor, "generar", (nueva,))
        self.assertEqual(servicio.consultar(self.db, self.documento)[0].razon_social, nueva.razon_social)
        historica = self.db.scalar(select(TdrProveedorPropuesto).order_by(TdrProveedorPropuesto.id))
        self.assertEqual(historica.razon_social, self.dato.razon_social)
        self.assertEqual(primera[0].id, existente.id)
        self.assertEqual(existente.razon_social, "Nombre del directorio")
        self.assertEqual(self.db.scalar(select(func.count()).select_from(Proveedor).where(
            Proveedor.numero_documento == self.dato.documento)), 1)

    def test_cambiar_a_pdf_no_recupera_propuesta_anterior(self):
        servicio.guardar(self.db, self.documento, self.autor, "generar", (self.dato,))
        self.documento.edicion += 1
        servicio.guardar(self.db, self.documento, self.autor, "adjuntar", ())
        self.assertEqual(servicio.consultar(self.db, self.documento), ())
        self.assertEqual(self.db.scalar(select(func.count()).select_from(TdrProveedorPropuesto).where(
            TdrProveedorPropuesto.documento == self.dato.documento)), 1)

    def test_consulta_no_usa_json_como_fuente(self):
        self.documento.datos_json = json.dumps({"referidos": [{"razon_social": "Dato obsoleto"}]})
        self.assertEqual(servicio.consultar(self.db, self.documento), ())
        servicio.guardar(self.db, self.documento, self.autor, "generar", (self.dato,))
        self.assertEqual(servicio.consultar(self.db, self.documento)[0].razon_social, self.dato.razon_social)

    def test_rechaza_duplicados_y_documentos_invalidos(self):
        with self.assertRaises(ValueError):
            servicio.guardar(self.db, self.documento, self.autor, "generar", (self.dato, self.dato))
        with self.assertRaises(ValueError):
            servicio.validar((replace(self.dato, documento="123"),))
        with self.assertRaises(ValueError):
            servicio.desde_formulario({"proveedor_1_nombre": "Empresa", "proveedor_1_ruc": "20987654321",
                "proveedor_1_dni": "12345678", "proveedor_1_sustento": "Experiencia"})

    def test_migracion_repetible_conserva_json_y_documento(self):
        from app.migraciones import CARPETA, _sentencias
        original = json.dumps({"proveedores_modo": "generar", "referidos": servicio.para_documento((self.dato,))})
        self.documento.datos_json = original
        self.documento.hash_sha256 = "a" * 64
        self.db.add(TdrDatosVersion(tdr_id=self.documento.id, version=1, edicion=self.documento.edicion,
            datos_json=original, cambios_json="[]", usuario_id=self.autor.id))
        self.db.flush()
        sentencias = _sentencias((CARPETA / "2026-12-29_proveedores_propuestos.sql").read_text(encoding="utf-8"))
        for _ in range(2):
            for sentencia in sentencias:
                self.db.execute(text(sentencia))
        self.db.expire_all()
        propuesta = servicio.consultar(self.db, self.documento)
        self.assertEqual(len(propuesta), 1)
        self.assertIsNotNone(propuesta[0].id)
        self.assertEqual(self.documento.datos_json, original)
        self.assertEqual(self.documento.hash_sha256, "a" * 64)
        self.assertEqual(self.db.scalar(select(func.count()).select_from(TdrPropuestaProveedores).where(
            TdrPropuestaProveedores.tdr_id == self.documento.id)), 1)

    def test_otro_usuario_no_modifica_propuesta(self):
        otro = self.usuario("USUARIO", "Otro usuario de prueba")
        respuesta = self.cliente(otro.correo).post(f"/tdr-eett/{self.documento.id}/documentos-posteriores",
            data={"edicion": str(self.documento.edicion), "proveedores_modo": "ninguno", "confirmar_anexos": "si"})
        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(servicio.consultar(self.db, self.documento), ())

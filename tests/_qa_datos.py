"""Utilidades de datos para las pruebas de TDR, CMN, administración, avisos
y reportes. Todo se crea dentro de la transacción de la prueba
(PruebaIntegracion) y se deshace al terminar."""

from __future__ import annotations

import base64
import json
import secrets

import itsdangerous

from _base import PDF_MINIMO, PruebaIntegracion, settings  # noqa: F401

from app.models import AprobadorFlujo, Expediente, TdrFirmado, TdrFirmadoRevision, Usuario, UsuarioRol
from app.services import firma_digital

COOKIE = "contratos_menores_session"


def firma_falsa(estado: str = "VALIDA", firmante: str = "PÉREZ GÓMEZ JUAN"):
    """Sustituto de firma_digital.validar_pdf con el resultado indicado."""
    def validar(raw, nombre="documento.pdf"):
        return {
            "estado": estado,
            "etiqueta": firma_digital.ETIQUETAS.get(estado, estado),
            "fuente": "PRUEBA",
            "resumen": "Resultado de prueba.",
            "firmas": [] if estado == "SIN_FIRMA" else [{"firmante": firmante, "errores": (
                ["El documento fue modificado después de firmarse."] if estado == "NO_VALIDA" else []
            )}],
            "observaciones": [],
            "fecha_validacion": "09/10/2026 10:00:00",
            "detalle": {},
        }
    return validar


class BaseQA(PruebaIntegracion):
    """PruebaIntegracion con fábricas de usuarios, TDR y expedientes."""

    def setUp(self):
        super().setUp()
        self.parchar(firma_digital, "validar_pdf", firma_falsa("VALIDA"))

    # -- sesión / flash ---------------------------------------------------
    def sesion_de(self, cl) -> dict:
        valor = cl.cookies.get(COOKIE)
        if not valor:
            return {}
        signer = itsdangerous.TimestampSigner(str(settings.app_secret_key))
        datos = signer.unsign(valor.encode() if isinstance(valor, str) else valor)
        return json.loads(base64.b64decode(datos))

    def flashes(self, cl) -> list[str]:
        """Mensajes flash pendientes (sin consumirlos)."""
        return [f["message"] for f in self.sesion_de(cl).get("_flashes", [])]

    def ultimo_flash(self, cl) -> str:
        mensajes = self.flashes(cl)
        return mensajes[-1] if mensajes else ""

    def limpiar_flashes(self, cl) -> None:
        sesion = self.sesion_de(cl)
        sesion.pop("_flashes", None)
        signer = itsdangerous.TimestampSigner(str(settings.app_secret_key))
        cl.cookies.set(COOKIE, signer.sign(base64.b64encode(json.dumps(sesion).encode())).decode(),
                       domain="testserver.local")

    # -- fábricas ---------------------------------------------------------
    def usuario(self, roles, nombre: str | None = None, activo: bool = True) -> Usuario:
        if isinstance(roles, str):
            roles = [roles]
        roles = list(dict.fromkeys(["USUARIO", *roles]))
        sufijo = secrets.token_hex(4)
        u = Usuario(
            correo=f"qa.{sufijo}@prueba.amsac.pe",
            nombre_completo=nombre or f"Usuario QA {sufijo}",
            activo=activo,
        )
        u.roles = [UsuarioRol(rol=r) for r in roles]
        self.db.add(u)
        self.db.commit()
        return u

    def flujo_tdr(self, *usuarios: Usuario) -> list[AprobadorFlujo]:
        filas = []
        for i, u in enumerate(usuarios, 1):
            fila = AprobadorFlujo(flujo="TDR", orden=i, usuario_id=u.id)
            self.db.add(fila)
            filas.append(fila)
        self.db.commit()
        return filas

    def expediente(self, creador: Usuario, estado: str = "PENDIENTE_REGISTRO_PROVEEDORES",
                   analista: Usuario | None = None) -> Expediente:
        sufijo = secrets.token_hex(3).upper()
        e = Expediente(
            codigo=f"QA-{sufijo}",
            compania_socio="QA",
            requisicion_numero=f"QA{sufijo}",
            estado=estado,
            creado_por_id=creador.id,
            analista_responsable_id=analista.id if analista else None,
        )
        self.db.add(e)
        self.db.commit()
        return e

    def tdr(self, autor: Usuario, estado: str = "PENDIENTE_VERIFICACION", **extra) -> TdrFirmado:
        sufijo = secrets.token_hex(3).upper()
        t = TdrFirmado(
            codigo=f"TDR-QA-{sufijo}",
            tipo_documento="TDR",
            denominacion=f"Servicio de prueba {sufijo}",
            area_usuaria="Gerencia General",
            estado=estado,
            version=1,
            nombre_archivo="tdr.pdf",
            url_archivo="no-existe.pdf",
            proveedores_nombre_archivo="prov.pdf",
            proveedores_url_archivo="no-existe-prov.pdf",
            cargado_por_id=autor.id,
            **extra,
        )
        self.db.add(t)
        self.db.flush()
        self.db.add(TdrFirmadoRevision(tdr_id=t.id, version=1, accion="CARGA", usuario_id=autor.id))
        self.db.commit()
        return t

    def conformidad(self, tdr: TdrFirmado, usuario: Usuario, accion: str = "CONFORME") -> None:
        self.db.add(TdrFirmadoRevision(tdr_id=tdr.id, version=tdr.version, accion=accion, usuario_id=usuario.id))
        self.db.commit()

    def leer_tdr(self, tid: int):
        return self.sql(
            "SELECT Estado, Version, VerificadoPorId, ProveedoresNombreArchivo, InformeNombreArchivo, ExpedienteId "
            "FROM cm.TdrFirmado WHERE TdrFirmadoId = :i", i=tid,
        ).mappings().first()

    def acciones_tdr(self, tid: int) -> list[str]:
        return [r[0] for r in self.sql(
            "SELECT Accion FROM cm.TdrFirmadoRevision WHERE TdrFirmadoId = :i ORDER BY TdrFirmadoRevisionId", i=tid
        )]

    def notificaciones_de(self, usuario_id: int) -> list:
        return list(self.sql(
            "SELECT Titulo, Mensaje, Url, Tipo, Leida FROM cm.Notificacion WHERE UsuarioId = :u ORDER BY NotificacionId",
            u=usuario_id,
        ).mappings())

    @staticmethod
    def pdf(nombre: str = "doc.pdf", contenido: bytes = PDF_MINIMO):
        return (nombre, contenido, "application/pdf")

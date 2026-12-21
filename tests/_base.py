"""
Base común de las pruebas de integración.

Cada prueba corre contra una base sintética exclusiva terminada en _Test dentro de UNA
transacción externa que se deshace al terminar: las rutas pueden hacer
commit (se convierten en savepoints) y nada queda guardado. Además:

  * Los correos (graph_mail.send_mail) no se envían: se guardan en
    `self.correos` para revisarlos.
  * Los archivos subidos van a una carpeta temporal (UPLOAD_DIR).
  * No se ejecuta el arranque de la app (ni migraciones ni tareas de fondo).

Uso:
    .venv\\Scripts\\python.exe -m unittest discover -s tests -v
"""

from __future__ import annotations

import base64
import json
import os
import sys
import tempfile
import time
import unittest
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
RAIZ = Path(__file__).resolve().parents[1]
os.chdir(RAIZ)
sys.path.insert(0, str(RAIZ))

# Antes de importar la app: archivos a una carpeta temporal.
_CARPETA_SUBIDAS_INICIAL = tempfile.TemporaryDirectory(prefix="cm_pruebas_import_")
CARPETA_SUBIDAS = _CARPETA_SUBIDAS_INICIAL.name
os.environ["UPLOAD_DIR"] = CARPETA_SUBIDAS

import itsdangerous  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.orm import Session as SQLAlchemySession  # noqa: E402

import app.db as app_db  # noqa: E402
from app.config import cfg  # noqa: E402
from app.main import app  # noqa: E402

settings = cfg()

# PDF mínimo válido (cabecera %PDF y estructura que abre pypdf/fitz).
PDF_MINIMO = (
    b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
    b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]>>endobj\n"
    b"xref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000052 00000 n \n0000000101 00000 n \n"
    b"trailer<</Size 4/Root 1 0 R>>\nstartxref\n164\n%%EOF\n"
)


class SesionPrueba(SQLAlchemySession):
    """Sesión sobre la conexión compartida de la prueba.

    Todas las sesiones usan la misma conexión, así que cada transacción de
    sesión es un SAVEPOINT. En SQL Server, deshacer un savepoint deshace
    también todo lo escrito DESPUÉS por otras sesiones (p. ej. la
    notificación que `app.services.notificaciones` guarda con su propia
    sesión mientras la de la petición sigue abierta). En producción cada
    sesión tiene su conexión y eso no ocurre; para imitarlo, al cerrar una
    sesión que solo leyó se confirma (RELEASE, sin efecto) en lugar de
    deshacer. Si la sesión escribió sin confirmar, se deshace como siempre.
    """

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.info["escrito"] = False

    def close(self) -> None:
        if self.in_transaction() and not self.info.get("escrito") and not (self.new or self.dirty or self.deleted):
            try:
                self.commit()
            except Exception:
                pass
        super().close()


from sqlalchemy import event  # noqa: E402


@event.listens_for(SesionPrueba, "after_flush")
def _marcar_escrito(sesion, _contexto):
    sesion.info["escrito"] = True


@event.listens_for(SesionPrueba, "after_commit")
@event.listens_for(SesionPrueba, "after_soft_rollback")
def _limpiar_escrito(sesion, *_):
    sesion.info["escrito"] = False


class PruebaIntegracion(unittest.TestCase):
    """Base sintética marcada, con transacción deshecha al final."""

    def setUp(self) -> None:
        from database_support import nombre_pruebas
        if settings.app_database_name != nombre_pruebas():
            raise RuntimeError("Las pruebas solo pueden usar su base exclusiva.")
        # READ UNCOMMITTED: las lecturas no toman bloqueos compartidos. Así,
        # varias baterías corriendo a la vez (o la app real) no se bloquean
        # mutuamente con interbloqueos (error 1205) por las filas que cada
        # prueba inserta sin confirmar. SQLAlchemy restablece el nivel al
        # devolver la conexión al pool.
        self.conexion = app_db.engine.connect().execution_options(isolation_level="READ UNCOMMITTED")
        self.transaccion = self.conexion.begin()

        def nueva_sesion() -> SQLAlchemySession:
            return SesionPrueba(
                bind=self.conexion,
                autoflush=False,
                expire_on_commit=False,
                join_transaction_mode="create_savepoint",
            )

        self.nueva_sesion = nueva_sesion
        self.db = nueva_sesion()

        # Cada prueba parte sin flujos de aprobación configurados (las que lo
        # necesitan arman el suyo): la configuración real de la base no debe
        # cambiar quién aprueba ni chocar con los aprobadores de la prueba.
        # Se deshace con la transacción, como todo lo demás.
        self.conexion.execute(text("DELETE FROM cm.AprobadorFlujo"))

        def get_db_prueba():
            sesion = nueva_sesion()
            try:
                yield sesion
            finally:
                sesion.close()

        app.dependency_overrides[app_db.get_db] = get_db_prueba

        # Todas las sesiones "propias" (servicios, roles, avisos) usan la
        # misma conexión de la prueba.
        self._parches: list[tuple[object, str, object]] = []
        self._carpeta_subidas = tempfile.TemporaryDirectory(prefix="cm_pruebas_uploads_")
        self.carpeta_subidas = Path(self._carpeta_subidas.name)
        self._parchar(settings, "upload_dir", self.carpeta_subidas)
        self._parchar(app_db, "Session", nueva_sesion)
        import app.routes.web.comun as web_comun

        self._parchar(web_comun, "AppSession", nueva_sesion)

        # Correos: nunca se envían.
        self.correos: list[dict] = []
        from app.integrations import graph_mail

        async def enviar_falso(destinatarios, asunto, cuerpo, *a, **k):
            self.correos.append({"para": list(destinatarios or []), "asunto": asunto, "cuerpo": str(cuerpo)})
            return True

        self._parchar(graph_mail, "send_mail", enviar_falso)
        from app.repositories import correos_config
        from app.domain.plantilla_correo import ConfiguracionCorreo
        self._parchar(correos_config, "_cache", None)
        self._parchar(correos_config, "vigente", lambda: ConfiguracionCorreo())
        self._parchar(correos_config, "instantanea", lambda: ConfiguracionCorreo())
        from app.repositories import tipos_correo
        from app.domain.tipos_correo import ConfiguracionTipoCorreo
        self._parchar(tipos_correo, "_cache", {})
        self._parchar(tipos_correo, "vigente", lambda codigo: ConfiguracionTipoCorreo(codigo))

        # Jefe en Microsoft 365: no se consulta (sin jefe asignado, salvo que
        # la prueba lo parche).
        from app.integrations import graph_directory

        self._parchar(graph_directory, "jefe_de", lambda correo: None)
        self._parchar(graph_directory, "perfil_de", lambda correo: None)

        from uuid import UUID
        from sqlalchemy import select
        from app.models import Usuario
        from app.domain.departamentos_entra import DepartamentoEntra, IntegranteEntra
        from app.integrations import departamentos_entra

        def departamento_qa(correo, oid=""):
            personas = tuple(IntegranteEntra(
                str(u.entra_object_id or UUID(int=u.id)), u.nombre_completo or u.correo,
                u.correo, u.correo, "Departamento QA", u.activo,
            ) for u in self.conexion.execute(select(
                Usuario.id.label("id"), Usuario.entra_object_id.label("entra_object_id"),
                Usuario.nombre_completo.label("nombre_completo"),
                Usuario.correo.label("correo"), Usuario.activo.label("activo"))).all())
            return DepartamentoEntra("ok", "Departamento QA", personas)

        self._parchar(departamentos_entra, "departamento_de", departamento_qa)

        # Catálogo explícito de prueba; no depende de consultar el ERP real.
        from app import areas
        catalogo = [(nombre, sigla or nombre) for nombre, sigla, _ in areas._AREAS]
        self._parchar(areas, "_vigentes", lambda: catalogo)

        # Directorio de Microsoft 365 (cargos de firma, sincronización): vacío
        # y sin consultas reales, salvo que la prueba lo parche.
        from app.services import cargos_firma, sincronizacion_entra

        self._parchar(cargos_firma, "directorio", lambda forzar=False: [])
        self._parchar(sincronizacion_entra, "_cuenta_existe", lambda correo: None)

    def tearDown(self) -> None:
        app.dependency_overrides.pop(app_db.get_db, None)
        for objeto, nombre, original in reversed(self._parches):
            setattr(objeto, nombre, original)
        try:
            self.db.close()
        finally:
            try:
                self.transaccion.rollback()
            finally:
                try:
                    self.conexion.close()
                finally:
                    self._carpeta_subidas.cleanup()

    # -- utilidades -------------------------------------------------------
    def _parchar(self, objeto: object, nombre: str, valor: object) -> None:
        self._parches.append((objeto, nombre, getattr(objeto, nombre)))
        setattr(objeto, nombre, valor)

    def parchar(self, objeto: object, nombre: str, valor: object) -> None:
        """Sustituye un atributo solo durante esta prueba."""
        self._parchar(objeto, nombre, valor)

    def cliente(self, correo: str | None) -> TestClient:
        """Cliente HTTP con la sesión iniciada como `correo` (None = sin sesión)."""
        # https: en producción la cookie de sesión es https_only.
        # Origin: como el navegador, que lo envía en todo POST (ver app/middleware_csrf.py).
        cl = TestClient(app, base_url="https://testserver", follow_redirects=False,
                        headers={"Origin": "https://testserver"})
        if correo:
            signer = itsdangerous.TimestampSigner(str(settings.app_secret_key))
            # Las cuentas administradoras de las pruebas representan también
            # la asignación del App Role que Entra incluiría en el inicio real.
            es_admin = self.sql(
                "SELECT COUNT(*) FROM cm.Usuario u JOIN cm.UsuarioRol r ON r.UsuarioId=u.UsuarioId "
                "WHERE LOWER(u.Correo)=LOWER(:correo) AND r.Rol='ADMINISTRADOR'",
                correo=correo,
            ).scalar() > 0
            usuario_sesion = {"email": correo}
            if es_admin:
                usuario_sesion["app_roles"] = ["admin.cm"]
            else:
                # Los usuarios de las pruebas simulan una asignación real
                # del App Role que habilita la entrada general.
                usuario_sesion["app_roles"] = ["users.cm"]
            from app.services.sesiones import emitir
            from app.models import Usuario
            from sqlalchemy import select, func
            usuario = self.db.scalar(select(Usuario).where(func.lower(Usuario.correo) == correo.lower()))
            sid = emitir(self.db, usuario, es_admin)
            datos = base64.b64encode(json.dumps({"user": usuario_sesion, "_sid": sid,
                "_started_at": int(time.time()), "_last_seen": int(time.time())}).encode())
            # Mismo dominio con el que la guarda el servidor ("testserver.local"):
            # así la cookie renovada reemplaza a esta en lugar de convivir dos.
            cl.cookies.set("contratos_menores_session", signer.sign(datos).decode(), domain="testserver.local")
        return cl

    def sql(self, consulta: str, **params):
        return self.conexion.execute(text(consulta), params)

    def correo_con_rol(self, rol: str) -> str | None:
        fila = self.sql(
            "SELECT TOP 1 u.Correo FROM cm.Usuario u JOIN cm.UsuarioRol r ON r.UsuarioId = u.UsuarioId "
            "WHERE u.Activo = 1 AND r.Rol = :rol ORDER BY u.UsuarioId",
            rol=rol,
        ).first()
        return fila[0] if fila else None

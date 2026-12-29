"""Base SQL exclusiva y sintética. Nunca copia datos de la base de negocio."""
import os
import re

from sqlalchemy import create_engine, text


def nombre_pruebas() -> str:
    nombre = os.environ.get("CM_TEST_DATABASE_NAME", "ContratosMenores_Test")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,110}_Test", nombre):
        raise RuntimeError("La base de pruebas debe tener un nombre simple terminado en _Test.")
    return nombre


def _crear_base(url, nombre, engine):
    from sqlalchemy.exc import DBAPIError
    try:
        with engine.connect() as con:
            con.execute(text("SELECT 1"))
        return False
    except DBAPIError:
        pass
    maestro = create_engine(url.set(database="master"), isolation_level="AUTOCOMMIT")
    try:
        with maestro.connect() as con:
            if con.execute(text("SELECT DB_ID(:nombre)"), {"nombre": nombre}).scalar() is None:
                con.execute(text(f"CREATE DATABASE [{nombre}]"))
                return True
        return False
    finally:
        maestro.dispose()


def _marcar_base(engine, nueva):
    with engine.begin() as con:
        marca = con.execute(text(
            "SELECT CONVERT(VARCHAR(50), value) FROM sys.extended_properties "
            "WHERE class = 0 AND name = 'CM_TestOnly'"
        )).scalar()
        if marca != "synthetic-only" and not nueva:
            raise RuntimeError("La base existente no está marcada como exclusiva de pruebas; no se toca.")
        if nueva:
            con.execute(text("EXEC sys.sp_addextendedproperty @name=N'CM_TestOnly', @value=N'synthetic-only'"))
        con.execute(text("IF SCHEMA_ID('cm') IS NULL EXEC('CREATE SCHEMA cm')"))


def _sembrar(engine):
    from sqlalchemy.orm import Session
    from app import permissions
    from app.models import ConfiguracionCompletadoIA, Rol, TipoDocumento, Usuario, UsuarioRol
    with Session(engine) as db:
        for codigo, nombre in permissions.ROLE_LABELS.items():
            if db.get(Rol, codigo) is None:
                db.add(Rol(codigo=codigo, nombre=nombre))
        for codigo in ("TDR", "EETT", "DOCUMENTO_TECNICO", "CV", "FICHA_TECNICA",
                       "PROVEEDORES_PROPUESTOS", "INFORME_TECNICO_PREVIO", "COTIZACION",
                       "FICHA_PRESUPUESTAL", "ORDEN_DE_COMPRA", "ORDEN_DE_SERVICIO", "CONTRATO"):
            if db.get(TipoDocumento, codigo) is None:
                db.add(TipoDocumento(codigo=codigo, nombre=codigo, permite_tdr_firmado=codigo in {"TDR", "EETT"}))
        db.flush()
        if db.get(ConfiguracionCompletadoIA, 1) is None:
            db.add(ConfiguracionCompletadoIA(id=1, habilitado=True, version=0))
        if db.query(Usuario).count() == 0:
            for rol in permissions.ROLE_LABELS:
                usuario = Usuario(correo=f"{rol.lower()}@example.invalid", nombre_completo=f"QA {rol}")
                usuario.roles = [UsuarioRol(rol=r) for r in {permissions.USUARIO, rol}]
                db.add(usuario)
        db.commit()


def _registrar_modelos_prueba(engine):
    """El esquema ORM es una baseline sintética, no una migración productiva."""
    import hashlib
    from app.migraciones import CARPETA, _CREAR_CONTROL
    with engine.begin() as con:
        con.execute(text(_CREAR_CONTROL))
        for archivo in sorted(CARPETA.glob("*.sql")):
            con.execute(text(
                "IF NOT EXISTS (SELECT 1 FROM cm.MigracionAplicada WHERE Archivo=:archivo) "
                "INSERT cm.MigracionAplicada (Archivo, HashSHA256, Modo) "
                "VALUES (:archivo, :hash, 'MODELOS_PRUEBA')"
            ), {"archivo": archivo.name, "hash": hashlib.sha256(archivo.read_bytes()).hexdigest()})


def _configuracion_revision(engine):
    from sqlalchemy.orm import Session
    from app.models import ConfiguracionRevisionPaso
    with Session(engine) as db:
        for tipo in ("TDR", "EETT"):
            if db.query(ConfiguracionRevisionPaso).filter_by(tipo=tipo).first() is None:
                for orden, rol in enumerate(("ANALISTA_COMPRAS", "CONTABILIDAD", "PRESUPUESTO", "SSOMA"), 1):
                    db.add(ConfiguracionRevisionPaso(tipo=tipo, orden=orden, rol=rol, dias=2))
        db.commit()


def _actualizar_fechas_sinteticas(engine):
    """Corrige la primera baseline ORM, que usaba DATETIME en vez de DATETIME2."""
    with engine.begin() as con:
        columnas = con.execute(text(
            "SELECT t.name, c.name, c.is_nullable, d.name, d.definition FROM sys.columns c "
            "JOIN sys.tables t ON t.object_id=c.object_id "
            "LEFT JOIN sys.default_constraints d ON d.object_id=c.default_object_id "
            "WHERE SCHEMA_NAME(t.schema_id)='cm' AND c.system_type_id=61"
        )).all()
        for tabla, columna, nullable, defecto, definicion in columnas:
            tabla, columna = tabla.replace(']', ']]'), columna.replace(']', ']]')
            if defecto:
                defecto = defecto.replace(']', ']]')
                con.execute(text(f"ALTER TABLE cm.[{tabla}] DROP CONSTRAINT [{defecto}]"))
            con.execute(text(f"ALTER TABLE cm.[{tabla}] ALTER COLUMN [{columna}] "
                             f"DATETIME2 {'NULL' if nullable else 'NOT NULL'}"))
            if defecto:
                con.execute(text(f"ALTER TABLE cm.[{tabla}] ADD CONSTRAINT [{defecto}] "
                                 f"DEFAULT {definicion} FOR [{columna}]"))


def _restricciones_modelos(engine, metadata):
    from sqlalchemy import CheckConstraint
    from sqlalchemy.schema import AddConstraint
    with engine.begin() as con:
        existentes = set(con.execute(text("SELECT name FROM sys.check_constraints")).scalars())
        for tabla in metadata.tables.values():
            for restriccion in tabla.constraints:
                if isinstance(restriccion, CheckConstraint) and restriccion.name not in existentes:
                    con.execute(AddConstraint(restriccion))


def _organizacion_creadores(engine):
    """DDL aditivo real sobre la baseline sintética existente, ya verificada."""
    from app.migraciones import CARPETA, _sentencias
    archivo = CARPETA / "2026-12-11_organizacion_creadores.sql"
    with engine.begin() as con:
        for sentencia in _sentencias(archivo.read_text(encoding="utf-8")):
            con.execute(text(sentencia))
        word = CARPETA / "2026-12-11_historial_word_editado.sql"
        for sentencia in _sentencias(word.read_text(encoding="utf-8")):
            con.execute(text(sentencia))
        revision = CARPETA / "2026-12-18_revision_tdr_ruta_observaciones.sql"
        for sentencia in _sentencias(revision.read_text(encoding="utf-8")):
            con.execute(text(sentencia))
        ssoma = CARPETA / "2026-12-18_notificaciones_orden_ssoma.sql"
        for sentencia in _sentencias(ssoma.read_text(encoding="utf-8")):
            con.execute(text(sentencia))
        calendario = CARPETA / "2026-12-25_calendario_laboral.sql"
        for sentencia in _sentencias(calendario.read_text(encoding="utf-8")):
            con.execute(text(sentencia))
        elaborador = CARPETA / "2026-12-28_tdr_elaborador.sql"
        for sentencia in _sentencias(elaborador.read_text(encoding="utf-8")):
            con.execute(text(sentencia))
        propuestas = CARPETA / "2026-12-29_proveedores_propuestos.sql"
        for sentencia in _sentencias(propuestas.read_text(encoding="utf-8")):
            con.execute(text(sentencia))


def preparar() -> None:
    nombre = nombre_pruebas()
    # Debe ocurrir antes de importar cfg()/app.db: el engine nunca apunta a negocio.
    os.environ["APP_DATABASE_NAME"] = nombre
    from app.db import Base, build_database_url, engine
    import app.models  # Registra todos los modelos, sin importar app.main.
    url = build_database_url()
    if url.database != nombre:
        raise RuntimeError("Configuración de BD ya cargada fuera de pruebas; se rechaza antes de conectar.")
    nueva = _crear_base(url, nombre, engine)
    _marcar_base(engine, nueva)
    Base.metadata.create_all(engine)
    _organizacion_creadores(engine)
    _actualizar_fechas_sinteticas(engine)
    _restricciones_modelos(engine, Base.metadata)
    _sembrar(engine)
    _configuracion_revision(engine)
    _registrar_modelos_prueba(engine)

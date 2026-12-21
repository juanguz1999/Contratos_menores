"""Edición del DOCX real; cada guardado conserva una copia y una edición auditable."""
from dataclasses import asdict, replace
import time
import hashlib
from uuid import uuid4

import jwt

from app import permissions
from app.config import cfg
from app.domain.word_editable import ErrorWord, SesionWord
from app.integrations.onlyoffice import Onlyoffice
from app.models import TdrFirmado, TdrFirmadoRevision, Usuario
from app.repositories import word_sesiones
from app.services import documentos_tecnicos as dt, plantillas_tecnicas as pt, word_archivos
from app.services.tdr.template_layout import corregir_copia
from app.services.tdr import word_layout_checks


def disponible() -> bool:
    settings = cfg()
    return bool(settings.word_editor_enabled and settings.onlyoffice_public_url
                and settings.onlyoffice_internal_url and len(settings.onlyoffice_jwt_secret) >= 32)


def motor() -> Onlyoffice:
    settings = cfg()
    if not disponible():
        raise ErrorWord("El editor de Word aún no está disponible. Sus datos permanecen guardados.", 503)
    return Onlyoffice(settings.onlyoffice_public_url.rstrip("/"), settings.onlyoffice_internal_url.rstrip("/"),
                      settings.onlyoffice_jwt_secret)


def documento(db, tid: int, usuario: Usuario) -> TdrFirmado:
    tdr = db.get(TdrFirmado, tid)
    if tdr is None:
        raise ErrorWord("Documento no encontrado.", 404)
    if not permissions.puede_cargar_tdr(usuario) or tdr.cargado_por_id != usuario.id:
        raise ErrorWord("No tiene permiso para editar este documento.", 403)
    if tdr.estado not in ("BORRADOR", "OBSERVADO") or tdr.expediente_id is not None or not tdr.datos_json:
        raise ErrorWord("El documento ya no admite edición en Word.")
    return tdr


def sesion(datos: dict, key: str = "") -> SesionWord:
    try:
        state = SesionWord(**datos["_word_sesion"])
        if state.vence < int(time.time()) or (key and state.clave != key):
            raise ValueError("Sesión caducada")
        return state
    except (KeyError, TypeError, ValueError):
        raise ErrorWord("La sesión de Word terminó. Vuelva a abrir el documento.") from None


def _token(tid: int, state: SesionWord, purpose: str) -> str:
    return jwt.encode({"tid": tid, "key": state.clave, "purpose": purpose, "exp": state.vence},
                      cfg().app_secret_key, algorithm="HS256")


def _desde_token(db, token: str, purpose: str):
    try:
        payload = jwt.decode(token, cfg().app_secret_key, algorithms=["HS256"], options={"require": ["exp", "tid", "key", "purpose"]})
        if payload["purpose"] != purpose:
            raise ValueError("Propósito incorrecto")
        tdr = db.get(TdrFirmado, int(payload["tid"]))
        if tdr is None:
            raise ValueError("Documento ausente")
        usuario = db.get(Usuario, tdr.cargado_por_id)
        documento(db, tdr.id, usuario)
        datos = dt.cargar(tdr.datos_json)
        state = sesion(datos, payload["key"])
        if state.autor != usuario.id or state.edicion != tdr.edicion:
            raise ErrorWord("El borrador cambió mientras Word estaba abierto. No se sobrescribió ninguna versión.")
        return tdr, usuario, datos, state
    except (jwt.PyJWTError, ValueError, TypeError, AttributeError) as error:
        if isinstance(error, ErrorWord):
            raise
        raise ErrorWord("El enlace del editor de Word no es válido o venció.", 403) from None


def _reservar(db, tdr, edition: int) -> None:
    try:
        dt.reservar(db, tdr, edition, ("BORRADOR", "OBSERVADO"))
    except dt.ErrorDocumento as error:
        raise ErrorWord(str(error)) from None


def _iniciar(db, tdr, usuario, datos: dict, edicion: int) -> SesionWord:
    raw = word_archivos.manual(datos)
    if not raw:
        try:
            raw = pt.generar_docx(datos)
        except ValueError as error:
            # La plantilla o los datos requieren corrección; no es una caída del motor.
            raise ErrorWord(str(error), 409) from None
    compatible = corregir_copia(raw)
    _reservar(db, tdr, edicion)
    stored = word_archivos.conservar(compatible, tdr, datos)
    try:
        state = SesionWord(uuid4().hex, usuario.id, tdr.edicion, int(time.time()) + 8 * 3600,
                           stored.archivo, stored.sha256)
        datos["_word_sesion"] = asdict(state)
        antes = dict(datos)
        if compatible != raw and datos.get("_word_manual"):
            word_archivos.aplicar_referencia(datos, stored)
        tdr.datos_json = dt.serializar(datos)
        if compatible != raw and datos.get("_word_manual"):
            dt.guardar_version_datos(db, tdr, usuario, antes, datos)
            db.add(TdrFirmadoRevision(tdr_id=tdr.id, version=tdr.version, accion="WORD_EDITADO",
                                     comentario="Disposición de la plantilla corregida sin cambiar el texto.", usuario_id=usuario.id))
        db.commit()
        word_layout_checks.registrar(state.huella)
        return state
    except Exception:
        db.rollback()
        word_archivos.borrar_no_confirmado(stored)
        raise


def abrir(db, tid: int, usuario: Usuario, edicion: int) -> dict:
    engine = motor()
    tdr = documento(db, tid, usuario)
    if tdr.edicion != edicion:
        raise ErrorWord("El borrador cambió. Actualice la página antes de abrir Word.")
    datos = dt.cargar(tdr.datos_json)
    try:
        state = sesion(datos)
        if state.edicion != tdr.edicion or state.cerrada:
            raise ErrorWord("Sesión anterior")
    except ErrorWord:
        state = _iniciar(db, tdr, usuario, datos, edicion)
    source = word_archivos.leer_seguro(state.origen, state.huella)
    if not word_layout_checks.compatible(source, state.huella):
        if not engine.puede_renovar(state.clave):
            raise ErrorWord("Guarde y cierre las ventanas de Word abiertas para aplicar la corrección de formato sin perder cambios. Después vuelva a abrir Editar Word.")
        state = _iniciar(db, tdr, usuario, datos, state.edicion)
    base = cfg().app_base_url.rstrip("/")
    document = {"fileType": "docx", "key": state.clave, "title": f"{tdr.codigo}.docx",
                "url": f"{base}/word-editor/archivo?token={_token(tdr.id, state, 'archivo')}",
                "permissions": {"edit": True, "download": True, "print": True}}
    editor = {"mode": "edit", "lang": "es", "user": {"id": str(usuario.id), "name": usuario.nombre_completo},
              "callbackUrl": f"{base}/word-editor/callback?token={_token(tdr.id, state, 'callback')}",
              "customization": {"forcesave": True, "autosave": True}}
    config = {"documentType": "word", "document": document, "editorConfig": editor}
    return {"server": engine.public_url, "config": {**config, "token": engine.firmar(config)},
            "key": state.clave, "edicion": tdr.edicion, "guardados": state.guardados}


def archivo(db, token: str) -> bytes:
    _, _, _, state = _desde_token(db, token, "archivo")
    return word_archivos.leer_seguro(state.origen, state.huella)


def _cerrar_guardado(db, tdr, datos: dict, state: SesionWord) -> None:
    datos["_word_sesion"] = asdict(replace(state, cerrada=True))
    if not word_sesiones.cerrar(db, tdr.id, state.edicion, tdr.datos_json, dt.serializar(datos)):
        raise ErrorWord("El borrador cambió al cerrar Word. No se sobrescribió ninguna versión.")
    db.commit()
    db.refresh(tdr)


def callback(db, token: str, body: dict, authorization: str) -> None:
    engine = motor()
    engine.verificar_callback(authorization.removeprefix("Bearer ") or str(body.get("token") or ""), body)
    tdr, usuario, datos, state = _desde_token(db, token, "callback")
    if body.get("key") != state.clave:
        raise ErrorWord("El guardado corresponde a otra sesión de Word.", 403)
    if body.get("status") == 4:
        if not state.cerrada:
            _cerrar_guardado(db, tdr, datos, state)
        return
    if body.get("status") not in (2, 6):
        return
    raw = engine.descargar(str(body.get("url") or ""))
    word_archivos.validar_docx(raw)
    anterior = datos.get("_word_manual", {})
    if anterior.get("sha256") == hashlib.sha256(raw).hexdigest():
        if body.get("status") == 2 and not state.cerrada:
            _cerrar_guardado(db, tdr, datos, state)
        return
    _reservar(db, tdr, state.edicion)
    word = word_archivos.conservar(raw, tdr, datos)
    try:
        antes = dict(datos)
        word_archivos.aplicar_referencia(datos, word)
        datos["_word_sesion"] = asdict(replace(state, edicion=tdr.edicion, guardados=state.guardados + 1, cerrada=body.get("status") == 2))
        tdr.datos_json = dt.serializar(datos)
        dt.guardar_version_datos(db, tdr, usuario, antes, datos)
        db.add(TdrFirmadoRevision(tdr_id=tdr.id, version=tdr.version, accion="WORD_EDITADO",
                                 comentario="Documento Word editado y conservado.", usuario_id=usuario.id))
        db.commit()
    except Exception:
        db.rollback()
        word_archivos.borrar_no_confirmado(word)
        raise


def estado(db, tid: int, usuario: Usuario) -> dict:
    tdr = documento(db, tid, usuario)
    state = sesion(dt.cargar(tdr.datos_json))
    return {"key": state.clave, "edicion": tdr.edicion, "guardados": state.guardados}


def solicitar_guardado(db, tid: int, usuario: Usuario) -> dict:
    status = estado(db, tid, usuario)
    status["sin_cambios"] = not motor().guardar(status["key"])
    return status

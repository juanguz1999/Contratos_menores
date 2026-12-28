"""TDR/EETT estructurados: datos, revisión congelada por versión y avisos durables."""
from __future__ import annotations

import html
import json
import logging
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import select, update, or_
from sqlalchemy.orm import selectinload
from app import areas, permissions
from app.services import plantillas_tecnicas as pt
from app.models import TdrFirmado, TdrDatosVersion, TdrRevisionPaso, TdrAviso, TdrFirmadoRevision, Proveedor, Usuario, UsuarioRol, Notificacion

logger = logging.getLogger(__name__)
ROLES = (permissions.ANALISTA, permissions.CONTABILIDAD, permissions.PRESUPUESTO, permissions.SSOMA)
# Clave, etiqueta, tipos aplicables y obligatoriedad para enviar a revisión.
CAMPOS_ANTERIORES = (
    ("denominacion", "Denominación de la contratación", "ambos", True),
    ("area_usuaria", "Área usuaria", "ambos", True),
    ("finalidad_publica", "Finalidad pública", "ambos", True),
    ("objetivo", "Objetivo", "ambos", True),
    ("alcance", "Alcance y características técnicas", "ambos", True),
    ("actividades", "Actividades y metodología", "TDR", True),
    ("entregables", "Entregables y criterios de aceptación", "TDR", True),
    ("caracteristicas", "Especificaciones técnicas de los bienes", "EETT", True),
    ("garantia", "Garantía y condiciones de reposición", "EETT", True),
    ("items", "Ítems: cantidad | unidad | descripción (una fila por ítem)", "ambos", True),
    ("plazo", "Plazo de ejecución o entrega", "ambos", True),
    ("lugar", "Lugar de ejecución o entrega", "ambos", True),
    ("monto", "Monto estimado en soles", "ambos", True),
    ("forma_pago", "Forma y condiciones de pago", "ambos", True),
    ("requisitos_proveedor", "Requisitos y experiencia del proveedor", "ambos", True),
    ("personal", "Personal, equipamiento e infraestructura", "TDR", False),
    ("conformidad", "Área y condiciones para otorgar conformidad", "ambos", True),
    ("administrador", "Administrador del contrato", "ambos", True),
    ("administrador_suplente", "Administrador suplente", "ambos", True),
    ("seguridad", "Requisitos SSOMA, seguridad y seguros", "ambos", False),
    ("obligaciones", "Obligaciones y condiciones adicionales", "ambos", False),
    ("req_compania", "Compañía del requerimiento ERP (si ya existe)", "ambos", False),
    ("req_numero", "Número de requerimiento ERP (si ya existe)", "ambos", False),
    ("referidos_motivo", "Sustento de los proveedores referidos", "ambos", True),
)
CAMPOS = pt.CAMPOS
ETIQUETAS = {k: etiqueta for k, etiqueta, _, _ in CAMPOS_ANTERIORES}
ETIQUETAS.update(pt.ETIQUETAS)
ETIQUETAS.update(tipo="Tipo de documento", referidos="Proveedores referidos", dias="Días hábiles por revisión", revisar_ssoma="Revisión SSOMA", copia_ssoma="Copia de OS a SSOMA")


class ErrorDocumento(ValueError):
    def __init__(self, mensaje: str, campo: str = ""):
        super().__init__(mensaje)
        self.campo = campo


def ahora():
    return datetime.now(timezone(timedelta(hours=-5))).replace(tzinfo=None)


def cargar(valor):
    try:
        datos = json.loads(valor or "{}")
        return datos if isinstance(datos, dict) else {}
    except (TypeError, ValueError):
        return {}


def serializar(valor):
    return json.dumps(valor, ensure_ascii=False, sort_keys=True)


def validar_recursos_financieros(datos, tdr=None, *, completo=False):
    from app.services import recursos_financieros as rf
    anteriores = cargar(tdr.datos_json) if tdr else {}
    nuevos = tuple(str(datos.get(key) or '').strip() for key in rf.CAMPOS)
    previos = tuple(str(anteriores.get(key) or '').strip() for key in rf.CAMPOS)
    try:
        rf.validar(nuevos, previos, completo=completo)
    except ValueError as error:
        raise ErrorDocumento(str(error), 'centro_costo') from error


def recoger(form, *, completo=False):
    from app.services.tdr.text_safety import entero_en_rango, texto_xml_valido
    tipo = str(form.get("tipo") or "TDR").strip().upper()
    if tipo not in ("TDR", "EETT"):
        raise ErrorDocumento("Seleccione TDR (servicios) o EETT (bienes).", "tipo")
    datos = {"tipo": tipo}
    for campo, etiqueta, aplica, requerido in CAMPOS:
        if aplica not in ("ambos", tipo):
            continue
        if campo in pt.TABLAS:
            try:
                valor = pt.leer_tabla(form, campo, tipo)
            except ValueError as error:
                raise ErrorDocumento(str(error), campo) from error
        else:
            valor = str(form.get(campo) or "").strip().replace("\r\n", "\n")
            limite = 500 if campo in pt.CORTOS else 12000
            if len(valor) > limite:
                raise ErrorDocumento(f"Revise {etiqueta}: máximo {limite} caracteres.", campo)
            if not texto_xml_valido(valor):
                raise ErrorDocumento(f"Revise {etiqueta}: contiene caracteres que Word no admite. Pegue el texto sin esos caracteres.", campo)
            if campo in pt.NUMERICOS and valor and not entero_en_rango(valor, 1, 3650):
                raise ErrorDocumento(f"{etiqueta}: indique un entero entre 1 y 3650.", campo)
        if completo and requerido and not valor:
            raise ErrorDocumento(f"Complete {etiqueta}. Si no corresponde, indique No aplica con su sustento.", campo)
        datos[campo] = valor
    if datos.get("area_usuaria") and not areas.es_valida(datos["area_usuaria"]):
        raise ErrorDocumento("Seleccione un área del catálogo.", "area_usuaria")
    if bool(datos.get("req_compania")) != bool(datos.get("req_numero")):
        raise ErrorDocumento("Para identificar el requerimiento, indique compañía y número juntos.", "req_numero")
    try:
        pt.validar_plazos_entregables(datos, tipo)
    except ValueError as error:
        raise ErrorDocumento(str(error), "entregables_descripcion") from error
    try:
        dias = int(str(form.get("dias") or "2"))
        if not 1 <= dias <= 365:
            raise ValueError()
    except ValueError:
        raise ErrorDocumento("Seleccione entre 1 y 365 días hábiles.", "dias") from None
    datos["dias"] = dias
    datos["revisar_ssoma"] = tipo == "TDR" or str(form.get("revisar_ssoma") or "") == "1"
    datos["copia_ssoma"] = str(form.get("copia_ssoma") or "") == "1"
    if datos["copia_ssoma"] and tipo != "TDR":
        raise ErrorDocumento("La copia de OS a SSOMA corresponde a un TDR de servicios.", "copia_ssoma")
    monto = datos.get("monto")
    if monto:
        try:
            if not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?", monto):
                raise InvalidOperation()
            cantidad = Decimal(monto)
            if cantidad <= 0 or cantidad > Decimal("9999999999.99"):
                raise InvalidOperation()
        except InvalidOperation:
            raise ErrorDocumento("Indique un monto positivo, sin separadores de miles y con hasta dos decimales.", "monto") from None
    if monto:
        from app.config import cfg
        if Decimal(monto) > Decimal(str(cfg().uit_valor)) * 8:
            raise ErrorDocumento("El monto supera el límite de 8 UIT configurado para este módulo.", "monto")
    datos["_esquema"] = pt.VERSION_ESQUEMA
    datos["_plantilla_nombre"] = pt.ARCHIVOS[tipo]
    datos["_plantilla_sha256"] = pt.hashlib.sha256(pt.ruta_plantilla(tipo).read_bytes()).hexdigest()
    return datos


ETIQUETAS["proveedores_modo"] = "Preparación del documento de referidos"
ETIQUETAS["documento_proveedores"] = "Documento de proveedores propuestos o referidos"

def cambios(antes, despues):
    return [{"campo": k, "etiqueta": ETIQUETAS.get(k, k), "antes": antes.get(k), "despues": despues.get(k)}
            for k in sorted(set(antes) | set(despues)) if not k.startswith("_") and antes.get(k) != despues.get(k)]


def proveedores_snapshot(db, ids, *, completo, sustentos=None):
    sustentos = sustentos or {}
    try:
        claves = sorted({int(i) for i in ids})
    except (ValueError, TypeError):
        raise ErrorDocumento("Seleccione proveedores válidos del directorio.", "referidos") from None
    if len(claves) > 10 or (completo and not claves):
        raise ErrorDocumento("Seleccione entre uno y diez proveedores referidos del directorio.", "referidos")
    resultado = []
    for pid in claves:
        proveedor = db.get(Proveedor, pid)
        if proveedor is None or not proveedor.activo:
            raise ErrorDocumento("Uno de los proveedores seleccionados ya no está disponible.", "referidos")
        sustento = str(sustentos.get(proveedor.id, sustentos.get(str(proveedor.id), "")) or "").strip()
        if len(sustento) > 1500 or "\x00" in sustento:
            raise ErrorDocumento("El sustento de cada proveedor admite hasta 1500 caracteres.", f"referido_sustento_{proveedor.id}")
        resultado.append({"id": proveedor.id, "documento": proveedor.numero_documento, "tipo": proveedor.tipo_documento,
            "razon_social": proveedor.razon_social, "correo": proveedor.correo, "telefono": proveedor.telefono,
            "representante_legal": proveedor.representante_legal, "representante_documento": proveedor.representante_documento,
            "domicilio_legal": proveedor.domicilio_legal, "sustento": sustento})
    return resultado


def validar_sustentos_referidos(proveedores):
    faltante = next((p for p in proveedores if not str(p.get("sustento") or "").strip()), None)
    if faltante:
        raise ErrorDocumento(f"Complete el sustento de {faltante.get('razon_social') or 'cada proveedor referido'}.", f"referido_sustento_{faltante.get('id')}")


def reservar(db, tdr, edicion, estados):
    if tdr.edicion != edicion or tdr.estado not in estados or not tdr.datos_json:
        raise ErrorDocumento("El documento cambió o ya no admite esta acción. Actualice la página.")
    n = db.execute(update(TdrFirmado).where(TdrFirmado.id == tdr.id, TdrFirmado.edicion == edicion,
        TdrFirmado.estado.in_(estados)).values(edicion=edicion + 1).execution_options(synchronize_session=False)).rowcount
    if n != 1:
        raise ErrorDocumento("Otra persona modificó el documento. Actualice la página para evitar sobrescribir cambios.")
    db.refresh(tdr)


def reservar_revision(db, tdr, version):
    """Serializa decisiones paralelas sobre el TDR sin exigir la edición de otra especialidad."""
    n = db.execute(update(TdrFirmado).where(
        TdrFirmado.id == tdr.id,
        TdrFirmado.version == version,
        TdrFirmado.estado == "PENDIENTE_VERIFICACION",
    ).values(edicion=TdrFirmado.edicion + 1).execution_options(synchronize_session=False)).rowcount
    if n != 1:
        raise ErrorDocumento("La versión cambió o ya no admite revisiones. Actualice la página.")
    db.refresh(tdr)


def pasos_vigentes(tdr):
    candidatos = [p for p in tdr.revision_pasos if p.version == tdr.version]
    ruta_version = max(((p.ruta_version or 1) for p in candidatos), default=1)
    return sorted((p for p in candidatos if (p.ruta_version or 1) == ruta_version), key=lambda p: p.orden)


def actual(tdr):
    return next((p for p in pasos_vigentes(tdr) if p.estado == "PENDIENTE"), None)


def paso_para_usuario(tdr, usuario):
    """Paso pendiente que el usuario puede resolver en la ronda vigente."""
    aprobadores = {p.usuario_id for p in pasos_vigentes(tdr) if p.estado in ("CONFORME", "OBSERVADO")}
    if tdr.estado != "PENDIENTE_VERIFICACION" or not usuario.activo or usuario.id in aprobadores:
        return None
    roles = permissions.get_role_codes(usuario)
    return next((p for p in pasos_vigentes(tdr) if p.estado == "PENDIENTE" and p.rol in roles
        and (p.rol != permissions.ANALISTA or tdr.analista_revisor_id in (None, usuario.id))), None)


def puede_revisar(tdr, usuario):
    return paso_para_usuario(tdr, usuario) is not None


def responsables_actuales(db, tdr) -> str:
    """Nombres de quienes pueden decidir alguna revisión pendiente."""
    if tdr.estado != "PENDIENTE_VERIFICACION":
        return ""
    usuarios = db.scalars(
        select(Usuario).join(UsuarioRol, UsuarioRol.usuario_id == Usuario.id)
        .where(UsuarioRol.rol.in_({p.rol for p in pasos_vigentes(tdr) if p.estado == "PENDIENTE"}), Usuario.activo == True)  # noqa: E712
        .options(selectinload(Usuario.roles))
    ).unique()
    nombres = sorted({u.nombre_completo or u.correo for u in usuarios if puede_revisar(tdr, u)})
    return ", ".join(nombres) if nombres else "Sin responsables activos"


def responsables_por_paso(db, tdr) -> dict[int, str]:
    pendientes = [p for p in pasos_vigentes(tdr) if p.estado == "PENDIENTE"]
    if not pendientes or tdr.estado != "PENDIENTE_VERIFICACION":
        return {}
    usuarios = list(db.scalars(select(Usuario).join(UsuarioRol, UsuarioRol.usuario_id == Usuario.id)
        .where(UsuarioRol.rol.in_({p.rol for p in pendientes}), Usuario.activo == True)  # noqa: E712
        .options(selectinload(Usuario.roles))).unique())
    return {p.id: ", ".join(sorted({u.nombre_completo or u.correo for u in usuarios
        if paso_para_usuario(tdr, u) is p})) or "Sin responsables activos" for p in pendientes}


def progreso(tdr):
    filas = pasos_vigentes(tdr)
    turno = actual(tdr)
    return {"secuencial": False, "pasos": [{"orden": p.orden, "usuario": p.usuario, "aprobado": p.estado == "CONFORME",
            "resuelto": p.estado in ("CONFORME", "OBSERVADO"), "observado": p.estado == "OBSERVADO", "rol": p.rol} for p in filas],
        "total": len(filas), "paso_actual": turno.orden if turno else None, "persona_actual": turno.usuario if turno else None,
        "completo": bool(filas) and all(p.estado == "CONFORME" for p in filas)}


def preparar_pasos(db, tdr, datos):
    from app.services import flujos
    from app.services.calendario_laboral import vencimiento
    # Una correccion adopta la configuracion vigente. Los pasos de versiones
    # anteriores permanecen asociados al documento como evidencia historica.
    ruta = flujos.ruta_revision(db, tdr.tipo_documento)
    if not ruta:
        raise ErrorDocumento(f"Administración no configuró una ruta de revisión para {tdr.tipo_documento}.")
    datos["revisar_ssoma"] = any(paso["rol"] == permissions.SSOMA for paso in ruta)
    datos["dias"] = ruta[0]["dias"]
    for numero, configurado in enumerate(ruta, 1):
        rol, dias = configurado["rol"], configurado["dias"]
        inicio = ahora()
        tdr.revision_pasos.append(TdrRevisionPaso(version=tdr.version, orden=numero, rol=rol, dias=dias,
            tipo_plazo="HABILES_PE", estado="PENDIENTE", inicio=inicio,
            vence=vencimiento(db, inicio, dias) if inicio else None))


def actualizar_ruta_en_revision(db, tipo, ruta, actor_id):
    """Conserva decisiones e historial; los roles nuevos quedan pendientes en otra RutaVersion."""
    from app.services import avisos_ssoma
    from app.services.calendario_laboral import vencimiento

    documentos = list(db.scalars(
        select(TdrFirmado)
        .options(selectinload(TdrFirmado.revision_pasos))
        .where(
            TdrFirmado.tipo_documento == tipo,
            TdrFirmado.estado == "PENDIENTE_VERIFICACION",
        )
    ))
    actualizados = cerrados = 0
    momento = ahora()
    for tdr in documentos:
        anteriores = pasos_vigentes(tdr)
        decididos = {p.rol: p for p in anteriores if p.estado in ("CONFORME", "OBSERVADO")}
        nueva_version = max(((p.ruta_version or 1) for p in tdr.revision_pasos), default=0) + 1
        nuevos = []
        for orden, configurado in enumerate(ruta, 1):
            anterior = decididos.get(configurado["rol"])
            nuevos.append(TdrRevisionPaso(
                version=tdr.version,
                ruta_version=nueva_version,
                orden=orden,
                rol=configurado["rol"],
                dias=configurado["dias"],
                tipo_plazo=anterior.tipo_plazo if anterior else "HABILES_PE",
                dias_habiles_extra=anterior.dias_habiles_extra if anterior else 0,
                estado=anterior.estado if anterior else "PENDIENTE",
                usuario_id=anterior.usuario_id if anterior else None,
                fecha=anterior.fecha if anterior else None,
                campo=anterior.campo if anterior else None,
                observacion=anterior.observacion if anterior else None,
            ))
        pendientes = [p for p in nuevos if p.estado == "PENDIENTE"]
        for pendiente in pendientes:
            pendiente.inicio = momento
            pendiente.vence = vencimiento(db, momento, pendiente.dias)
        tdr.revision_pasos.extend(nuevos)
        avisos_ssoma.conservar_ruta(db, tdr, max((p.ruta_version or 1 for p in anteriores), default=0), nueva_version)
        db.add(TdrFirmadoRevision(tdr_id=tdr.id, version=tdr.version, accion="RUTA_ACTUALIZADA",
            comentario=(
                f"Ruta de revision actualizada a la version {nueva_version}: "
                + " -> ".join(p.rol for p in nuevos)
            ),
            usuario_id=actor_id,
        ))
        if pendientes:
            for pendiente in pendientes:
                encolar_aviso(db, tdr, f"ruta-{nueva_version}-{pendiente.rol}",
                    "La ruta de revision cambio; le corresponde revisar el documento",
                    rol=pendiente.rol)
        else:
            from app.services import revision_tdr
            revision_tdr.finalizar_ronda(db, tdr, db.get(Usuario, actor_id))
            cerrados += 1
        actualizados += 1
    return {"actualizados": actualizados, "cerrados": cerrados}


def guardar_version_datos(db, tdr, usuario, antes, datos, *, enviada=False):
    snapshot = dict(datos)
    snapshot["_envio"] = enviada
    tdr.datos_versiones.append(TdrDatosVersion(tdr_id=tdr.id, version=tdr.version, edicion=tdr.edicion, datos_json=serializar(snapshot),
        cambios_json=serializar(cambios(antes, datos)), usuario_id=usuario.id, fecha=ahora()))


def generar_pdf(datos, codigo, version, *, anexo=False):
    """Exporta ambos documentos desde sus respectivas plantillas Word institucionales."""
    if not anexo:
        from app.services import word_archivos
        conservado = word_archivos.manual(datos)
        datos = pt.normalizar(datos)
        incompleto = any(not datos.get(k) for k, _, aplica, requerido in CAMPOS if requerido and aplica in ("ambos", datos["tipo"]))
        return pt.pdf_desde_docx(conservado or pt.generar_docx(datos, borrador=incompleto), codigo, version)
    from app.services.plantilla_referidos import generar_pdf as pdf_referidos
    return pdf_referidos(datos)



def _usuarios_para_aviso(db, rol: str | None, usuario_id: int | None,
                        ids: list[int] | None = None) -> list[Usuario]:
    if ids is not None:
        if not ids:
            return []
        filtro = Usuario.id.in_(ids)
    else:
        condiciones = []
        if rol:
            condiciones.append(Usuario.id.in_(select(UsuarioRol.usuario_id).where(UsuarioRol.rol == rol)))
        if usuario_id:
            condiciones.append(Usuario.id == usuario_id)
        if not condiciones:
            return []
        filtro = or_(*condiciones)
    return list(db.scalars(select(Usuario).where(Usuario.activo == True, filtro)
        .options(selectinload(Usuario.roles))))


def encolar_aviso(db, tdr, evento, mensaje, *, rol=None, usuario_id=None, cuerpo_html=None, url=None):
    from dataclasses import asdict
    from app.services import correo_cola
    clave = f"tdr:{tdr.id}:v{tdr.version}:e{tdr.edicion}:{evento}"
    if db.scalar(select(TdrAviso.id).where(TdrAviso.clave == clave)):
        return
    usuarios = _usuarios_para_aviso(db, rol, usuario_id)
    es_turno_revision = bool(rol and tdr.estado == "PENDIENTE_VERIFICACION" and
        (evento.startswith("revision") or evento.startswith("ruta-")))
    destinatarios_ids = sorted({u.id for u in usuarios if
        ((rol and rol in permissions.get_role_codes(u)) or u.id == usuario_id) and
        (not es_turno_revision or (paso_para_usuario(tdr, u) is not None
                                  and paso_para_usuario(tdr, u).rol == rol))})
    titulo = f"{tdr.codigo}: {mensaje}"[:200]
    url_documento = url or (f"/tdr-eett/{tdr.id}" if evento == "anexos-confirmados" else f"/documentos-tecnicos/{tdr.id}")
    for destinatario_id in destinatarios_ids:
        db.add(Notificacion(usuario_id=destinatario_id, titulo=titulo,
            mensaje=(tdr.denominacion or "")[:1000], url=url_documento,
            tipo="warning" if evento == "observado" else "success" if evento == "firma" else "info", leida=False))
    db.add(TdrAviso(clave=clave, tdr_id=tdr.id, destinatarios=serializar({"rol": rol, "usuario_id": usuario_id,
        "usuario_ids": destinatarios_ids, "url": url_documento,
        "notificacion_creada": True, **asdict(correo_cola.metadatos(cuerpo_html, evento))}), asunto=f"{tdr.codigo}: {mensaje}"[:300],
        cuerpo=str(cuerpo_html) if cuerpo_html else f"<p>{html.escape(mensaje)}</p><p>{html.escape(tdr.denominacion)}</p>", estado="PENDIENTE", intentos=0, proximo=ahora()))


def procesar_avisos(limite=10):
    """Cola durable, reserva con caducidad y reintentos; sin transacciones durante la llamada de correo."""
    from app.repositories.correos_config import vigente
    from app.services import correo_cola
    if not vigente().habilitado:
        return
    from app.db import Session
    from app.config import cfg
    from app.services.correo_avisos import enviar as _enviar_correo
    with Session() as db:
        ids = list(db.scalars(select(TdrAviso.id).where(TdrAviso.estado.in_(("PENDIENTE", "ENVIANDO")),
            TdrAviso.proximo <= ahora()).order_by(TdrAviso.id).limit(limite)))
    for aid in ids:
        with Session() as db:
            if not correo_cola.habilitado(db, db.get(TdrAviso, aid)):
                db.commit()
                continue
            n = db.execute(update(TdrAviso).where(TdrAviso.id == aid, TdrAviso.estado.in_(("PENDIENTE", "ENVIANDO")),
                TdrAviso.proximo <= ahora()).values(estado="ENVIANDO", proximo=ahora()+timedelta(minutes=10),
                intentos=TdrAviso.intentos+1).execution_options(synchronize_session=False)).rowcount
            db.commit()
            if n != 1:
                continue
            aviso = db.get(TdrAviso, aid)
            if ":os:" in aviso.clave:
                from app.services import avisos_ssoma
                if not avisos_ssoma.autorizar_aviso(db, aviso):
                    aviso.estado, aviso.error = "OMITIDO", "El aviso no está autorizado por la solicitud SSOMA vigente."
                    db.commit()
                    continue
            destino = cargar(aviso.destinatarios)
            ids_fijados = destino.get("usuario_ids")
            usuarios = _usuarios_para_aviso(db, destino.get("rol"), destino.get("usuario_id"), ids_fijados)
            correos = sorted({u.correo for u in usuarios if u.correo and u.id != destino.get("excluir") and
                (u.id in ids_fijados if ids_fijados is not None else
                 ((destino.get("rol") and destino["rol"] in permissions.get_role_codes(u)) or u.id == destino.get("usuario_id")))})
            url_documento = destino.get("url") or (f'/tdr-eett/{aviso.tdr_id}' if aviso.clave.endswith(':anexos-confirmados') else f'/documentos-tecnicos/{aviso.tdr_id}')
            cuerpo = aviso.cuerpo + '<p><a href="' + html.escape(cfg().app_base_url.rstrip('/') + url_documento, quote=True) + '">Ver documento</a></p>'
            db.commit()  # Libera la transacción de lectura antes de llamar al correo.
            try:
                enviado = bool(correos) and _enviar_correo(
                    correos, aviso.asunto, correo_cola.recuperar(cuerpo, destino),
                    crear_notificacion=not destino.get("notificacion_creada"),
                    tipo_correo=correo_cola.codigo(aviso),
                )
            except Exception:
                enviado = False
                logger.exception("Fallo al enviar aviso técnico %s", aid)
            aviso.estado = "ENVIADO" if enviado else "ERROR" if aviso.intentos >= 8 else "PENDIENTE"
            aviso.error = None if enviado else "No se pudo entregar el aviso o no hay destinatarios activos."
            aviso.proximo = ahora() + timedelta(minutes=min(60, 2 ** min(aviso.intentos, 6)))
            db.commit()


def campos_para(datos):
    return CAMPOS if datos.get("_esquema") == pt.VERSION_ESQUEMA else CAMPOS_ANTERIORES

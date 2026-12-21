"""Elaboración y revisión estructurada de TDR (servicios) y EETT (bienes)."""
from __future__ import annotations

import hashlib
import json
import logging
import secrets
from dataclasses import asdict
from datetime import timedelta
from pathlib import Path

from app.services import jefes_departamento, jefe_manual
from fastapi import APIRouter, Depends, Form, HTTPException, Request, BackgroundTasks
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import areas, permissions
from app.db import get_db
from app.flash import flash
from app.models import Auditoria, Documento, Expediente, TdrFirmado, TdrFirmadoRevision, TdrDatosVersion, TdrAviso, Proveedor
from app.routes.web import ctx, templates
from app.routes.tdr_firmado import _cargar_tdr, _next_codigo, _jefe_valido, _jefes_posibles, _auditar, _revisar_pdf, _jefe_entra, _requerimientos_candidatos, _guardar_anexo
from app.services import documentos_tecnicos as dt, expedientes_area, firma_orden as fo, flujos, gerente_tdr
from app.services.pdf import save_pdf_bytes
from app.services import plantillas_tecnicas as pt
from app.services import completado_ia_config
from app.services import organizacion_creadores
from app.services import editor_word, word_archivos, revision_tdr, avisos_ssoma
from fastapi.responses import FileResponse
from starlette.datastructures import UploadFile, FormData
from app.services.pdf import _sanitizar_nombre
from app.services.storage_paths import carpeta_expediente
from app.config import cfg
from app.integrations import graph_directory

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get('/tdr-eett/catalogos/recursos-financieros')
def recursos_financieros(request: Request, db: Session = Depends(get_db)):
    from app.services.recursos_financieros import catalogo, CatalogoNoDisponible
    usuario = permissions.require_login(request, db)
    if not permissions.puede_cargar_tdr(usuario):
        raise HTTPException(403, 'Su rol no permite elaborar documentos técnicos.')
    try:
        return catalogo()
    except CatalogoNoDisponible as error:
        raise HTTPException(503, str(error)) from error


@router.get("/tdr-eett/plantilla/{tipo}/vista-previa")
async def vista_previa_plantilla(tipo: str, request: Request, db: Session = Depends(get_db)):
    """Muestra el Word institucional vigente, con sus textos fijos y marcadores."""
    permissions.require_login(request, db)
    tipo = tipo.upper()
    if tipo not in pt.ARCHIVOS:
        raise HTTPException(404, "Tipo de plantilla no válido.")
    from app.services.docx_pdf import ErrorConversionDocumento, convertir_docx_a_pdf

    try:
        pdf = await run_in_threadpool(convertir_docx_a_pdf, pt.ruta_plantilla(tipo).read_bytes())
    except ErrorConversionDocumento as error:
        raise HTTPException(503, str(error)) from error
    return Response(pdf, media_type="application/pdf", headers={
        "Cache-Control": "no-store",
        "Content-Disposition": f'inline; filename="plantilla_{tipo}.pdf"',
    })


def documento(db, tid, usuario):
    tdr = _cargar_tdr(db, tid, usuario)
    if not tdr.datos_json or dt.cargar(tdr.datos_json).get("_solo_anexos"):
        raise HTTPException(409, "Este documento fue cargado como PDF; utilice su flujo de carga de archivos.")
    return tdr


def puede_editar(tdr, usuario):
    return permissions.puede_cargar_tdr(usuario) and (tdr is None or (tdr.cargado_por_id == usuario.id and tdr.estado in ("BORRADOR", "OBSERVADO") and tdr.expediente_id is None))


def _valor_cambio_legible(campo: str, valor):
    """Convierte snapshots internos en texto útil para el historial visual.

    Las huellas SHA-256 y demás metadatos sirven para verificar archivos,
    pero no son información que el usuario deba comparar en pantalla.
    """
    if valor is None or valor == "":
        return "Sin dato"
    if isinstance(valor, bool):
        return "Sí" if valor else "No"
    if campo == "documento_proveedores" and isinstance(valor, dict):
        nombre = valor.get("nombre") or "Documento sin nombre"
        origen = {"generado": "Generado por el sistema", "adjunto": "Archivo adjunto"}.get(
            valor.get("origen"), "Documento registrado"
        )
        return f"{nombre}\n{origen}"
    if isinstance(valor, list):
        if not valor:
            return "Sin registros"
        filas = []
        for numero, fila in enumerate(valor, 1):
            if isinstance(fila, dict):
                partes = [
                    f"{str(clave).replace('_', ' ').capitalize()}: {contenido}"
                    for clave, contenido in fila.items()
                    if contenido not in (None, "") and clave not in {"sha256", "hash"}
                ]
                filas.append(f"{numero}. " + " · ".join(partes))
            else:
                filas.append(f"{numero}. {fila}")
        return "\n".join(filas)
    if isinstance(valor, dict):
        partes = [
            f"{str(clave).replace('_', ' ').capitalize()}: {contenido}"
            for clave, contenido in valor.items()
            if contenido not in (None, "") and clave not in {"sha256", "hash"}
        ]
        return "\n".join(partes) if partes else "Sin datos visibles"
    return str(valor)


def _cambios_legibles(cambios):
    resultado = []
    for cambio in cambios if isinstance(cambios, list) else []:
        copia = dict(cambio)
        campo = str(copia.get("campo") or "")
        copia["antes"] = _valor_cambio_legible(campo, copia.get("antes"))
        copia["despues"] = _valor_cambio_legible(campo, copia.get("despues"))
        resultado.append(copia)
    return resultado


def mostrar_editor(request, db, usuario, tdr=None, datos=None, error=None, clave=None, status=200):
    if pt.actualizar_esquema_si_cambio():
        dt.CAMPOS = pt.CAMPOS
        dt.ETIQUETAS.update(pt.ETIQUETAS)
    from app.services import correccion_tdr_expediente
    codigo_visible = correccion_tdr_expediente.codigo_visible(db, tdr) if tdr else None
    version_visible = correccion_tdr_expediente.version_visible(db, tdr) if tdr else None
    datos = datos if datos is not None else dt.cargar(tdr.datos_json) if tdr else {"tipo": "TDR", "dias": 2, "revisar_ssoma": True}
    anterior = datos.get("_esquema") != pt.VERSION_ESQUEMA and tdr is not None
    datos = pt.normalizar(datos)
    if datos.get("area_conformidad"):
        datos["area_conformidad"] = areas.nombre_visible(datos["area_conformidad"])
    if not error:
        # Se sugieren solo campos vacíos; nunca se reemplaza contenido que el
        # elaborador ya revisó o escribió.
        try:
            perfil = graph_directory.perfil_de(usuario.correo) or {}
            manager_entra = graph_directory.jefe_de(usuario.correo) or {}
            if not str(datos.get("area_usuaria") or "").strip() and tdr and tdr.area_usuaria:
                datos["area_usuaria"] = areas.canonica(tdr.area_usuaria) or tdr.area_usuaria
            if not str(datos.get("area_usuaria") or "").strip():
                datos["area_usuaria"] = areas.area_usuario(perfil.get("dni"))
            if not str(datos.get("area_usuaria") or "").strip() and perfil.get("departamento"):
                datos["area_usuaria"] = areas.canonica(perfil["departamento"])
            area_sugerida = str(datos.get("area_usuaria") or "").strip()
            if not area_sugerida and perfil.get("departamento"):
                area_sugerida = areas.canonica(perfil["departamento"]) or perfil["departamento"]
            if not str(datos.get("area_conformidad") or "").strip():
                datos["area_conformidad"] = area_sugerida
            if not str(datos.get("plazo_conformidad") or "").strip():
                datos["plazo_conformidad"] = "10"
            if not str(datos.get("admin_titular") or "").strip() and manager_entra.get("puesto"):
                datos["admin_titular"] = manager_entra["puesto"]
            if not str(datos.get("admin_suplente") or "").strip() and perfil.get("puesto"):
                datos["admin_suplente"] = perfil["puesto"]
        except Exception:
            logger.warning("No se pudieron proponer los datos corporativos del elaborador.", exc_info=True)
    reglas = {tipo:flujos.revision_documento(db,tipo,tdr if tdr and tdr.tipo_documento==tipo else None) for tipo in ("TDR","EETT")}
    datos.update(reglas[datos["tipo"]])
    autor_jefe = tdr.cargado_por if tdr else usuario
    jefe_automatico = False
    jefe_aviso = None
    if not error and not datos.get("jefe_area_id"):
        try:
            _, manager = _jefe_entra(db, autor_jefe, crear=True)
            if manager and _jefe_valido(db, manager.id, autor_jefe.id):
                datos["jefe_area_id"] = manager.id
                jefe_automatico = True
                db.commit()
            else:
                jefe_aviso = "No se encontró un jefe disponible en Microsoft 365. Seleccione quién firmará."
        except Exception:
            db.rollback()
            logger.warning("No se pudo proponer el manager del elaborador.", exc_info=True)
            jefe_aviso = "No se pudo consultar su jefe en Microsoft 365. Puede seleccionarlo manualmente."
    opciones_jefe = jefes_departamento.opciones(db, autor_jefe.id)
    designado = jefe_manual.asignado(db, tdr, str(datos.get("jefe_area_id") or ""))
    if designado and not any(str(p.id) == str(designado.id) for p in opciones_jefe.personas):
        opciones_jefe = jefes_departamento.OpcionesJefe(opciones_jefe.departamento,
            (*opciones_jefe.personas, jefes_departamento.OpcionJefe(
                designado.id, designado.nombre_completo or designado.correo, designado.correo)),
            "El jefe seleccionado fue designado expresamente por Administración.")
    datos.setdefault("proveedores_modo", "adjuntar" if tdr and tdr.proveedores_url_archivo else "generar")
    seleccionados = {p["id"] for p in datos.get("referidos", [])}
    sustento_anterior = str(datos.get("referidos_motivo") or "")
    sustentos_referidos = {p["id"]: str(p.get("sustento") or sustento_anterior) for p in datos.get("referidos", [])}
    proveedores = list(db.scalars(select(Proveedor).where(Proveedor.activo == True).order_by(Proveedor.razon_social).limit(100)))
    for pid in seleccionados:
        if not any(p.id == pid for p in proveedores):
            p = db.get(Proveedor, pid)
            if p:
                proveedores.append(p)
    observacion_paso = next((p for p in reversed(dt.pasos_vigentes(tdr)) if p.estado == "OBSERVADO"), None) if tdr else None
    correccion = revision_tdr.correccion_actual(tdr) if tdr else None
    # Una respuesta solo sirve para la observación que la originó. Los datos
    # antiguos sin identificador corresponden a una ronda previa.
    if tdr and tdr.estado == "OBSERVADO" and not error:
        guardados = dt.cargar(tdr.datos_json)
        if guardados.get("_respuesta_observacion_paso_id") != (observacion_paso.id if observacion_paso else None):
            datos["respuesta"] = ""
    clave = clave or secrets.token_urlsafe(24)
    return templates.TemplateResponse("documento_tecnico_editor_vue.html", ctx(request, "tdr_eett", tdr=tdr, datos=datos,
        codigo_visible=codigo_visible,
        version_visible=version_visible,
        campos=dt.CAMPOS, areas_usuarias=areas.opciones(), proveedores=proveedores, seleccionados=seleccionados, sustentos_referidos=sustentos_referidos,
        revision_documentos=reglas, jefe_automatico=jefe_automatico, jefe_aviso=jefe_aviso,
        puede_revisar_ia=bool(tdr and tdr.cargado_por_id == usuario.id), ia_disponible=cfg().groq_enabled,
        editor_ia=True,
        secciones=pt.SECCIONES, etiquetas=pt.ETIQUETAS, tablas=pt.TABLAS, cortos=pt.CORTOS, numericos=pt.NUMERICOS,
        columnas_tablas={tipo:{campo:pt.columnas(campo,tipo) for campo in pt.TABLAS} for tipo in pt.SECCIONES},
        editor_vue_config={
            "datos": {k: (datos.get(k) or []) if k in pt.TABLAS else str(datos.get(k) or "")
                      for k in ("tipo", "jefe_area_id", "respuesta", *(campo[0] for campo in pt.CAMPOS))},
            "secciones": pt.SECCIONES, "etiquetas": pt.ETIQUETAS,
            "tablas": list(pt.TABLAS), "cortos": list(pt.CORTOS), "numericos": list(pt.NUMERICOS),
            "columnas": {tipo: {campo: pt.columnas(campo, tipo) for campo in pt.TABLAS} for tipo in pt.SECCIONES},
            "areas": areas.opciones(),
            "departamento_jefe": opciones_jefe.departamento,
            "aviso_jefes": opciones_jefe.aviso,
            "jefes": [{"id": j.id, "nombre": j.nombre_completo or j.correo} for j in opciones_jefe.personas],
            "revision": reglas, "clausulas": {tipo: pt.clausulas(tipo) for tipo in pt.SECCIONES},
            "firma_roles": [rol for _, rol, _, _ in fo.plantilla_firma(db, "TDR")],
            "textos_fijos": {tipo: pt.textos_fijos_por_seccion(tipo) for tipo in pt.SECCIONES},
            "vista_editor": {tipo: pt.vista_editor_por_seccion(tipo) for tipo in pt.SECCIONES},
            "tablas_fijas": {tipo: pt.tablas_fijas_por_seccion(tipo) for tipo in pt.SECCIONES},
            "marcadores": {tipo: pt.campos_por_marcador(tipo) for tipo in pt.SECCIONES},
            "tablas_numeradas": {tipo: [campo for campo in pt.TABLAS if pt.tabla_numerada(campo, tipo)] for tipo in pt.SECCIONES},
            "autor_id": usuario.id,
            "tid": tdr.id if tdr else None, "edicion": tdr.edicion if tdr else 0,
            "word_editor_disponible": editor_word.disponible(),
            "word_editado": bool(datos.get("_word_manual")),
            "codigo": codigo_visible,
            "observado": bool(tdr and tdr.estado == "OBSERVADO"),
            "observacion": correccion.text if correccion else "",
            "campo_observado": correccion.field if correccion else "",
            "campo_error": getattr(error, "campo", ""), "error": str(error) if error else "",
            "clave": clave, "ia_disponible": cfg().groq_enabled,
            "completado_ia_habilitado": completado_ia_config.estado(db).habilitado,
            "puede_revisar_ia": bool(tdr and tdr.cargado_por_id == usuario.id),
        },
        clausulas={tipo:pt.clausulas(tipo) for tipo in pt.SECCIONES}, formato_anterior=anterior,
        max_pdf_mb=cfg().max_pdf_mb, documento_proveedores=datos.get("documento_proveedores") or ({"nombre":tdr.proveedores_nombre_archivo} if tdr and tdr.proveedores_url_archivo else None),
        jefes=list(opciones_jefe.personas), error=str(error) if error else None, campo_error=getattr(error, "campo", ""),
        observacion_paso=observacion_paso,
        clave=clave or secrets.token_urlsafe(24), edicion=tdr.edicion if tdr else 0), status_code=status)


@router.get("/documentos-tecnicos/nuevo", response_class=HTMLResponse)
def nuevo(request: Request, db: Session = Depends(get_db)):
    if request.url.path == "/documentos-tecnicos/nuevo":
        destino = "/tdr-eett/nuevo"
        if request.url.query:
            destino += f"?{request.url.query}"
        return RedirectResponse(destino, status_code=308)
    usuario = permissions.require_login(request, db)
    if not puede_editar(None, usuario):
        raise HTTPException(403, "Su rol no permite elaborar documentos técnicos.")
    return mostrar_editor(request, db, usuario)


@router.get("/documentos-tecnicos/{tid}/editar", response_class=HTMLResponse)
def editar(tid: int, request: Request, db: Session = Depends(get_db)):
    usuario = permissions.require_login(request, db)
    tdr = documento(db, tid, usuario)
    if not puede_editar(tdr, usuario):
        raise HTTPException(409, "La versión está en revisión, firma o ya fue aprobada. Su contenido está bloqueado.")
    return mostrar_editor(request, db, usuario, tdr)


@router.post("/documentos-tecnicos/ia/completar")
async def completar_ia(request: Request, db: Session = Depends(get_db)):
    from fastapi.responses import JSONResponse
    from app.services import editor_documentos_ia as ai
    usuario = permissions.require_login(request, db)
    if not puede_editar(None, usuario):
        raise HTTPException(403, "Su rol no permite elaborar documentos técnicos.")
    if not completado_ia_config.estado(db).habilitado:
        return JSONResponse({"detail": completado_ia_config.MENSAJE_DESHABILITADO},
                            status_code=403, headers={"Cache-Control": "no-store"})
    raw=await request.body()
    if len(raw)>180000:
        raise HTTPException(413,"El contenido es demasiado extenso para AMSAC AI.")
    try:
        payload=json.loads(raw)
        if not isinstance(payload,dict): raise ValueError()
        tid=int(payload.get("tid") or 0)
    except (ValueError,TypeError):
        raise HTTPException(422,"No se pudo leer la información del documento.") from None
    if tid and not puede_editar(documento(db,tid,usuario),usuario):
        raise HTTPException(409,"Este documento está bloqueado para edición.")
    try:
        resultado=await ai.completar(payload)
    except ai.ErrorIA as error:
        return JSONResponse({"detail":str(error),"campos":error.campos},status_code=error.status,headers={"Cache-Control":"no-store"})
    return JSONResponse(resultado,headers={"Cache-Control":"no-store"})


@router.post("/documentos-tecnicos/guardar")
async def guardar(request: Request, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    usuario = permissions.require_login(request, db)
    async with request.form(max_fields=2200, max_files=1) as form:
        return await run_in_threadpool(_guardar, request, background_tasks, db, usuario, form)


def _respuesta_reintento(tdr, usuario, abrir_word):
    destino = f'/documentos-tecnicos/{tdr.id}'
    if abrir_word and puede_editar(tdr, usuario) and editor_word.disponible():
        destino += '/editar?word=1#paso-envio'
    return RedirectResponse(destino, status_code=303)


def _guardar(request, background_tasks, db, usuario, form):
    if pt.actualizar_esquema_si_cambio():
        dt.CAMPOS = pt.CAMPOS
        dt.ETIQUETAS.update(pt.ETIQUETAS)
    tdr = None
    archivos = []
    datos = None
    clave = str(form.get("clave") or "")
    try:
        tid = int(form.get("tid") or 0)
        edicion = int(form.get("edicion") or 0)
        enviar = form.get("accion") == "enviar"
        if form.get("accion") not in ("guardar", "enviar"):
            raise dt.ErrorDocumento("Seleccione guardar borrador o enviar a revisión.")
        if tid:
            tdr = documento(db, tid, usuario)
        elif not 16 <= len(clave) <= 100:
            raise dt.ErrorDocumento("El formulario venció. Abra un nuevo borrador.")
        clave_hash = hashlib.sha256(f"{usuario.id}:{clave}".encode()).hexdigest()
        if not tid:
            existente = db.scalar(select(TdrFirmado).where(TdrFirmado.clave_creacion == clave_hash))
            if existente:
                return _respuesta_reintento(existente, usuario, form.get('abrir_word') == '1')
        if not puede_editar(tdr, usuario):
            raise HTTPException(409, "El documento ya no admite cambios.")
        # Las reglas de revisión pertenecen a Administración, no al formulario del elaborador.
        tipo_revision = str(form.get("tipo") or "TDR").strip().upper()
        if tipo_revision not in ("TDR","EETT"):
            raise dt.ErrorDocumento("Seleccione TDR o EETT.","tipo")
        reglas = flujos.revision_documento(db,tipo_revision,tdr)
        valores = [(k,v) for k,v in form.multi_items() if k not in ("dias","revisar_ssoma","copia_ssoma")]
        valores.extend((("dias",str(reglas["dias"])),("revisar_ssoma","1" if reglas["revisar_ssoma"] else "")))
        datos = dt.recoger(FormData(valores), completo=enviar)
        dt.validar_recursos_financieros(datos, tdr, completo=enviar)
        # La propuesta de proveedores pertenece a la etapa posterior a la firma.
        # En una corrección se conserva cualquier anexo histórico sin modificarlo.
        if tdr:
            anteriores_anexos = dt.cargar(tdr.datos_json)
            for clave_anexo in ("referidos", "documento_proveedores", "_proveedores_url", "documento_adicional", "_docx_url", "_docx_sha256"):
                if clave_anexo in anteriores_anexos:
                    datos[clave_anexo] = anteriores_anexos[clave_anexo]
        datos["respuesta"] = str(form.get("respuesta") or "").strip()
        if tdr and tdr.estado == "OBSERVADO":
            paso_observado = next((p for p in reversed(dt.pasos_vigentes(tdr)) if p.estado == "OBSERVADO"), None)
            datos["_respuesta_observacion_paso_id"] = paso_observado.id if paso_observado else None
        if len(datos["respuesta"]) > 4000:
            raise dt.ErrorDocumento("La respuesta admite hasta 4000 caracteres.", "respuesta")
        seleccion_jefe = str(form.get("jefe_area_id") or "")
        autor_id = tdr.cargado_por_id if tdr else usuario.id
        jefe_elegido = jefe_manual.asignado(db, tdr, seleccion_jefe)
        if jefe_elegido is None and seleccion_jefe:
            jefe_elegido = _jefe_valido(db, seleccion_jefe, autor_id)
        if seleccion_jefe and jefe_elegido is None:
            raise dt.ErrorDocumento("Seleccione un integrante activo de su departamento en Entra ID.", "jefe_area_id")
        jefe_id = jefe_elegido.id if jefe_elegido else None
        datos["jefe_area_id"] = jefe_id
        if jefe_manual.asignado(db, tdr, seleccion_jefe):
            datos["_jefe_designado_admin"] = jefe_id
        ruta_firma = fo.plantilla_firma(db, "TDR")
        roles_firma = {rol for _, rol, _, _ in ruta_firma}
        if enviar and fo.FIRMA_JEFE_AREA in roles_firma and jefe_elegido is None:
            raise dt.ErrorDocumento("Seleccione un jefe activo distinto del elaborador.", "jefe_area_id")
        if enviar and any(rol == fo.FIRMA_GERENTE_AREA or (paso == 3 and rol == permissions.GERENTE) for paso, rol, _, _ in ruta_firma):
            gerente, aviso_gerente = gerente_tdr.resolver(db, usuario)
            if gerente is None:
                raise dt.ErrorDocumento(aviso_gerente, "jefe_area_id")
        if tdr and tdr.estado == "OBSERVADO" and enviar and not datos["respuesta"]:
            raise dt.ErrorDocumento("Explique cómo atendió la observación antes de reenviar.", "respuesta")
        antes = dt.cargar(tdr.datos_json) if tdr else {}
        word_archivos.preservar(antes, datos, descartar=form.get("descartar_word") == "1")
        # La revision tecnica no solicita datos de expediente. Conservar los historicos al editar.
        for campo_vinculo in ("monto", "req_compania", "req_numero", "copia_ssoma"):
            if tdr and campo_vinculo not in form:
                datos[campo_vinculo] = antes.get(campo_vinculo, "")
        # Mantener los valores anteriores de campos que la plantilla actual ya no utiliza.
        if tdr:
            for campo_inactivo in ("area_conformidad", "plazo_conformidad", "prestaciones_accesorias", "area_recepcion"):
                if campo_inactivo not in datos and campo_inactivo in antes:
                    datos[campo_inactivo] = antes[campo_inactivo]
        if tdr and tdr.estado == "OBSERVADO" and any(p.rol == permissions.SSOMA for p in dt.pasos_vigentes(tdr)) and not datos["revisar_ssoma"]:
            raise dt.ErrorDocumento("La revisión SSOMA de este documento debe mantenerse en la nueva versión.", "revisar_ssoma")
        if enviar and form.get("revision_previa") == "1" and form.get("revision_confirmada") != "1":
            raise dt.ErrorDocumento("Revise el contenido del TDR/EETT y confirme antes de enviar.")
        if tdr:
            dt.reservar(db, tdr, edicion, ("BORRADOR", "OBSERVADO"))
        else:
            origen = organizacion_creadores.consultar(usuario)
            tdr = TdrFirmado(codigo=_next_codigo(db, datos["tipo"]), tipo_documento=datos["tipo"], denominacion=datos["denominacion"] or "Borrador",
                area_usuaria=datos.get("area_usuaria"), cargado_por_id=usuario.id, estado="BORRADOR", version=1,
                edicion=1, nombre_archivo="Borrador", url_archivo="", clave_creacion=clave_hash, datos_json="{}", fecha_carga=dt.ahora())
            organizacion_creadores.registrar(tdr, usuario, origen)
            db.add(tdr)
            db.flush()
        if tdr.tipo_documento != datos["tipo"]:
            raise dt.ErrorDocumento("El tipo no puede cambiar después de crear el borrador. Cree otro documento.", "tipo")
        if enviar and tdr.estado == "OBSERVADO":
            tdr.version += 1
        from app.services import correccion_tdr_expediente
        codigo_publico = correccion_tdr_expediente.codigo_visible(db, tdr)
        version_publica = correccion_tdr_expediente.version_visible(db, tdr)
        tdr.datos_json = dt.serializar(datos)
        tdr.denominacion = datos["denominacion"] or (f"Documento {tdr.codigo}" if enviar else f"Borrador {datos['tipo']}")
        tdr.area_usuaria = datos.get("area_usuaria") or None
        if enviar:
            word = word_archivos.manual(datos) or pt.generar_docx(datos)
            pdf = pt.pdf_desde_docx(word, codigo_publico, version_publica)
            ruta, huella, _ = save_pdf_bytes(pdf, tdr.codigo, f"v{tdr.version}_revision", fecha_tdr=tdr.fecha_creacion)
            archivos.append(Path(ruta))
            tdr.nombre_archivo = f"{codigo_publico}_v{version_publica}.pdf"
            tdr.url_archivo = str(ruta)
            tdr.hash_sha256 = huella
            tdr.tamano_bytes = Path(ruta).stat().st_size
            word_ruta = Path(ruta).with_suffix(".docx")
            archivos.append(word_ruta)
            word_ruta.write_bytes(word)
            datos["_docx_url"] = str(word_ruta)
            datos["_docx_sha256"] = hashlib.sha256(word).hexdigest()
            tdr.estado = "PENDIENTE_VERIFICACION"
            tdr.jefe_area_id = jefe_id
            tdr.verificado_por_id = None
            tdr.fecha_verificacion = None
            tdr.observacion_verificacion = None
            tdr.firma_estado = "SIN_FIRMA"
            tdr.firma_analisis = None
            dt.preparar_pasos(db, tdr, datos)
            db.add(TdrFirmadoRevision(tdr_id=tdr.id, version=tdr.version, accion="CARGA" if tdr.version == 1 else "NUEVA_VERSION",
                comentario="Generado desde datos estructurados. " + datos["respuesta"], usuario_id=usuario.id,
                nombre_archivo=tdr.nombre_archivo, url_archivo=tdr.url_archivo, hash_sha256=tdr.hash_sha256))
            for paso in dt.pasos_vigentes(tdr):
                dt.encolar_aviso(db, tdr, f"revision-{paso.rol}",
                    "Documento enviado a revisión", rol=paso.rol)
        tdr.datos_json = dt.serializar(datos)
        dt.guardar_version_datos(db, tdr, usuario, antes, datos, enviada=enviar)
        _auditar(request, db, usuario, tdr, "DOCUMENTO_ENVIADO" if enviar else "DOCUMENTO_GUARDADO", f"{tdr.codigo} v{tdr.version}, edición {tdr.edicion}.")
        db.commit()
    except IntegrityError:
        db.rollback()
        for ruta in archivos:
            ruta.unlink(missing_ok=True)
        existente = db.scalar(select(TdrFirmado).where(TdrFirmado.clave_creacion == hashlib.sha256(f"{usuario.id}:{clave}".encode()).hexdigest()))
        if existente:
            return _respuesta_reintento(existente, usuario, form.get('abrir_word') == '1')
        raise HTTPException(409, "Hubo un conflicto de edición. Actualice la página.") from None
    except (dt.ErrorDocumento, ValueError) as error:
        db.rollback()
        for ruta in archivos:
            ruta.unlink(missing_ok=True)
        # Recupera todos los textos enviados, incluso si la primera validación falló.
        if datos is None:
            datos = {k: str(form.get(k) or "") for k, _, _, _ in dt.CAMPOS if k not in pt.TABLAS}
            tipo_error = str(form.get("tipo") or "TDR")
            for campo in pt.TABLAS:
                if campo + "__0" in form:
                    from itertools import zip_longest
                    cols = pt.columnas(campo, tipo_error if tipo_error in pt.SECCIONES else "TDR")
                    datos[campo] = [list(fila) for fila in zip_longest(*(form.getlist(campo + "__" + str(i)) for i in range(len(cols))), fillvalue="")]
                elif form.get(campo):
                    try:
                        datos[campo] = pt.leer_tabla(form, campo, tipo_error if tipo_error in pt.SECCIONES else "TDR")
                    except ValueError:
                        datos[campo] = []
            datos.update(tipo=tipo_error, dias=form.get("dias") or 2,
                revisar_ssoma=form.get("revisar_ssoma") == "1", copia_ssoma=form.get("copia_ssoma") == "1")
        datos["respuesta"] = str(form.get("respuesta") or "")
        datos["jefe_area_id"] = str(form.get("jefe_area_id") or "")
        if tdr and not db.get(TdrFirmado, tdr.id):
            tdr = None
        return mostrar_editor(request, db, usuario, tdr, datos, error, clave, status=422)
    except Exception:
        db.rollback()
        for ruta in archivos:
            ruta.unlink(missing_ok=True)
        raise
    background_tasks.add_task(dt.procesar_avisos)
    flash(request, "TDR/EETT enviado a revisión." if enviar else "Borrador guardado.", "success")
    destino = f"/documentos-tecnicos/{tdr.id}" if enviar else f"/documentos-tecnicos/{tdr.id}/editar"
    if not enviar and form.get("abrir_word") == "1" and editor_word.disponible():
        destino += "?word=1"
    paso_ui = str(form.get("paso_ui") or "")
    if not enviar and paso_ui in ("inicio", "objeto", "entrega", "condiciones", "expediente", "adicional", "envio"):
        destino += f"#paso-{paso_ui}"
    return RedirectResponse(destino, status_code=303)


@router.get("/documentos-tecnicos/{tid}", response_class=HTMLResponse)
def detalle(tid: int, request: Request, db: Session = Depends(get_db)):
    usuario = permissions.require_login(request, db)
    tdr = documento(db, tid, usuario)
    from app.services import correccion_tdr_expediente
    codigo_visible = correccion_tdr_expediente.codigo_visible(db, tdr)
    version_visible = correccion_tdr_expediente.version_visible(db, tdr)
    datos = dt.cargar(tdr.datos_json)
    pasos = dt.pasos_vigentes(tdr)
    responsables_turno = dt.responsables_actuales(db, tdr)
    responsables_pasos = dt.responsables_por_paso(db, tdr)
    historial = [{"fila": v, "cambios": _cambios_legibles(json.loads(v.cambios_json)), "word_manual": bool(dt.cargar(v.datos_json).get("_word_manual")), "enviada": dt.cargar(v.datos_json).get("_envio"), "posterior":dt.cargar(v.datos_json).get("_posterior_aprobacion"), "proveedores":dt.cargar(v.datos_json).get("_proveedores_url")} for v in reversed(tdr.datos_versiones)]
    firma_pasos = fo.pasos_tdr(db, tdr.id) if tdr.estado in ("PENDIENTE_FIRMA", "CONFORME") else []
    firma_actual = fo.paso_actual(firma_pasos) if tdr.estado == "PENDIENTE_FIRMA" else None
    necesita_gerente = any(p.rol == fo.FIRMA_GERENTE_AREA or (p.paso == 3 and p.rol == permissions.GERENTE) for p in firma_pasos)
    gerente_firmante, _ = gerente_tdr.resolver(db, tdr.cargado_por) if necesita_gerente else (None, "")
    firmantes_previstos = {
        fo.FIRMA_AREA: tdr.cargado_por.nombre_completo or tdr.cargado_por.correo,
        fo.FIRMA_JEFE_AREA: (tdr.jefe_area.nombre_completo or tdr.jefe_area.correo) if tdr.jefe_area else "",
        fo.FIRMA_GERENTE_AREA: (gerente_firmante.nombre_completo or gerente_firmante.correo) if gerente_firmante else "",
        permissions.GERENTE: (gerente_firmante.nombre_completo or gerente_firmante.correo) if gerente_firmante else "",
    }
    candidatos, candidatos_error = _requerimientos_candidatos(db, tdr, usuario)
    puede_desvincular = False
    if tdr.expediente_id and permissions.ADMIN in permissions.get_role_codes(usuario):
        from app.routes.admin import puede_desvincular_tdr
        puede_desvincular = puede_desvincular_tdr(db, tdr)
    habilitado_prueba = db.scalar(select(Auditoria.id).where(
        Auditoria.evento == "TDR_HABILITADO_PRUEBA", Auditoria.entidad == "TDR_FIRMADO",
        Auditoria.entidad_id == str(tdr.id),
    ).limit(1)) is not None and tdr.firma_estado == "SIN_FIRMA"
    avisos = list(db.scalars(select(TdrAviso).where(TdrAviso.tdr_id == tid).order_by(TdrAviso.id.desc()).limit(20)))
    secciones_lectura = list(pt.SECCIONES.get(tdr.tipo_documento, ()))
    claves_agrupadas = {k for _, _, claves in secciones_lectura for k in claves}
    otros = tuple(k for k, _, aplica, _ in dt.campos_para(datos)
        if aplica in ("ambos", tdr.tipo_documento) and k not in claves_agrupadas and k not in pt.OPERATIVOS)
    if otros:
        secciones_lectura.append(("otros", "Otros datos del documento", otros))
    panel_jefe = jefe_manual.panel(db, usuario, tdr, permissions.has_entra_admin_role(request))
    return templates.TemplateResponse("documento_tecnico_detalle.html", ctx(request, "tdr_eett", tdr=tdr, datos=datos,
        jefe_manual_panel=asdict(panel_jefe) if panel_jefe else None,
        creador_vista=asdict(organizacion_creadores.para_vista(tdr)),
        correccion_vista=asdict(revision_tdr.correccion_actual(tdr)) if tdr.estado == "OBSERVADO" else None,
        opcion_aviso_ssoma=avisos_ssoma.mostrar_opcion(db, tdr, usuario),
        codigo_visible=codigo_visible,
        version_visible=version_visible,
        secciones_lectura=secciones_lectura, campos_cortos=pt.CORTOS,
        campos=dt.campos_para(datos), etiquetas=dt.ETIQUETAS, tablas=pt.TABLAS, columnas_tablas={k:pt.columnas(k,tdr.tipo_documento) for k in pt.TABLAS}, tablas_fijas_lectura=pt.tablas_fijas_por_seccion(tdr.tipo_documento), pasos=pasos, turno=dt.paso_para_usuario(tdr, usuario), responsables_turno=responsables_turno, responsables_pasos=responsables_pasos, historial=historial,
        puede_editar=puede_editar(tdr, usuario), puede_revisar=dt.puede_revisar(tdr, usuario),
        puede_revisar_ia=(tdr.cargado_por_id == usuario.id or permissions.ADMIN in permissions.get_role_codes(usuario)
                          or dt.puede_revisar(tdr, usuario)),
        ia_disponible=cfg().groq_enabled,
        puede_registrar_posteriores=(tdr.estado == "CONFORME"
            and not (tdr.anexos_confirmados or tdr.proveedores_firmado)
            and (tdr.expediente_id is None or (tdr.expediente and tdr.expediente.estado == "PENDIENTE_ENVIO_APROBACION"))
            and tdr.cargado_por_id == usuario.id),
        puede_vincular=expedientes_area.puede_iniciar(usuario) and (
            not expedientes_area.es_usuario_area(usuario)
            or expedientes_area.pertenece_al_area(usuario, tdr.area_usuaria)
        ),
        puede_desvincular=puede_desvincular,
        puede_firmar_proveedores=bool(tdr.estado == "CONFORME" and tdr.proveedores_url_archivo and not tdr.proveedores_firmado and not tdr.expediente_id and tdr.cargado_por_id == usuario.id),
        es_admin=permissions.ADMIN in permissions.get_role_codes(usuario), ahora=dt.ahora(), avisos=avisos,
        firma_pasos=firma_pasos, firma_actual=firma_actual, firmantes_previstos=firmantes_previstos, puede_firmar=fo.puede_firmar(usuario, None, firma_actual),
        firma_metodos=fo.metodos_disponibles(), refirma_script=fo.settings.refirma_script_url, rol_label=permissions.role_label,
        candidatos=candidatos, candidatos_error=candidatos_error, habilitado_prueba=habilitado_prueba))


def _anexos_tras_aprobacion(db, tid, usuario):
    tdr = _cargar_tdr(db, tid, usuario)
    expediente = db.get(Expediente, tdr.expediente_id) if tdr.expediente_id else None
    if tdr.estado != "CONFORME" or (expediente and expediente.estado != "PENDIENTE_ENVIO_APROBACION"):
        raise HTTPException(409, "Los anexos solo se pueden registrar después de aprobar el TDR/EETT y antes de enviar el expediente a aprobación.")
    if tdr.cargado_por_id != usuario.id:
        raise HTTPException(403, "Solo quien elaboró el TDR/EETT puede registrar o confirmar los documentos opcionales.")
    return tdr


@router.get("/tdr-eett/{tid}/documentos-posteriores", response_class=HTMLResponse)
def documentos_posteriores(tid: int, request: Request, db: Session = Depends(get_db)):
    usuario = permissions.require_login(request, db)
    tdr = _anexos_tras_aprobacion(db, tid, usuario)
    if tdr.anexos_confirmados or tdr.proveedores_firmado:
        return RedirectResponse(f"/tdr-eett/{tid}", status_code=303)
    datos = dt.cargar(tdr.datos_json)
    referidos = datos.get("referidos") or []
    return templates.TemplateResponse("tdr_documentos_posteriores.html", ctx(request, "tdr_eett",
        tdr=tdr, referidos=referidos,
        max_pdf_mb=cfg().max_pdf_mb, modo=datos.get("proveedores_modo") or ("adjuntar" if tdr.proveedores_url_archivo else "ninguno"),
        puede_firmar_proveedores=bool(tdr.proveedores_url_archivo and not tdr.proveedores_firmado and not tdr.expediente_id and tdr.cargado_por_id == usuario.id),
        firma_metodos=fo.metodos_disponibles(), refirma_script=fo.settings.refirma_script_url))


@router.post("/tdr-eett/{tid}/documentos-posteriores")
async def guardar_documentos_posteriores(tid: int, request: Request, db: Session = Depends(get_db)):
    usuario = permissions.require_login(request, db)
    async with request.form(max_fields=80, max_files=2) as form:
        tdr = _anexos_tras_aprobacion(db, tid, usuario)
        if tdr.anexos_confirmados or tdr.proveedores_firmado:
            raise HTTPException(409, "La etapa de documentos ya fue confirmada y no se puede modificar.")
        edicion = int(form.get("edicion") or 0)
        modo = str(form.get("proveedores_modo") or "")
        archivo_proveedores = form.get("proveedores_documento")
        archivo_adicional = form.get("documento_adicional")
        if str(form.get("confirmar_anexos") or "") != "si":
            flash(request, "Confirme si terminó de registrar los documentos opcionales antes de enviar el TDR/EETT al analista.", "warning")
            return RedirectResponse(f"/tdr-eett/{tid}/documentos-posteriores", status_code=303)
        if edicion != tdr.edicion:
            flash(request, "El documento cambió. Actualice la página antes de guardar los anexos.", "warning")
            return RedirectResponse(f"/tdr-eett/{tid}/documentos-posteriores", status_code=303)
        if modo not in ("ninguno", "generar", "adjuntar"):
            flash(request, "Seleccione si desea registrar proveedores propuestos.", "warning")
            return RedirectResponse(f"/tdr-eett/{tid}/documentos-posteriores", status_code=303)
        if modo == "adjuntar" and not (isinstance(archivo_proveedores, UploadFile) and archivo_proveedores.filename) and not tdr.proveedores_url_archivo:
            flash(request, "Adjunte el PDF de proveedores propuestos.", "warning")
            return RedirectResponse(f"/tdr-eett/{tid}/documentos-posteriores", status_code=303)
        try:
            datos = dt.cargar(tdr.datos_json)
            if not tdr.datos_json:
                datos["_solo_anexos"] = True
            datos.setdefault("denominacion", tdr.denominacion)
            datos.setdefault("area_usuaria", tdr.area_usuaria)
            antes = dict(datos)
            if modo == "generar":
                indices = sorted({int(key.split("_")[1]) for key in form.keys() if key.startswith("proveedor_") and key.split("_")[1].isdigit()})
                if not 1 <= len(indices) <= 10:
                    raise dt.ErrorDocumento("Registre entre uno y diez proveedores.")
                referidos = []
                for indice in indices:
                    def campo(nombre):
                        return str(form.get(f"proveedor_{indice}_{nombre}") or "").strip()
                    nombre, ruc, dni, sustento = (campo(c) for c in ("nombre", "ruc", "dni", "sustento"))
                    if not nombre or not sustento or not (ruc or dni):
                        raise dt.ErrorDocumento(f"Complete el nombre, RUC o DNI y sustento del proveedor {indice}.")
                    if ruc and (not ruc.isdigit() or len(ruc) != 11) or dni and (not dni.isdigit() or len(dni) != 8):
                        raise dt.ErrorDocumento(f"Revise el RUC o DNI del proveedor {indice}.")
                    if any(len(campo(k)) > limite for k, limite in (("nombre", 250), ("contacto", 250), ("correo", 250), ("telefono", 50), ("sustento", 1500))):
                        raise dt.ErrorDocumento(f"Uno de los datos del proveedor {indice} supera el largo permitido.")
                    referidos.append({"razon_social": nombre, "documento": ruc or dni, "ruc": ruc, "dni": dni,
                        "tipo": "RUC" if ruc else "DNI", "persona_contacto": campo("contacto"),
                        "correo": campo("correo"), "telefono": campo("telefono"), "sustento": sustento})
                datos["referidos"] = referidos
                dt.validar_sustentos_referidos(datos["referidos"])
            elif modo == "adjuntar":
                datos["referidos"] = []
            else:
                datos["referidos"] = []
            regenerar_proveedores = (modo == "generar" and
                (datos.get("referidos") != antes.get("referidos") or not tdr.proveedores_url_archivo))
            datos["proveedores_modo"] = modo
            if db.execute(update(TdrFirmado).where(TdrFirmado.id == tid, TdrFirmado.edicion == edicion,
                    TdrFirmado.estado == "CONFORME")
                    .values(edicion=edicion + 1).execution_options(synchronize_session=False)).rowcount != 1:
                raise dt.ErrorDocumento("El documento cambió. Actualice la página.")
            db.refresh(tdr)
            if regenerar_proveedores:
                from app.services import correccion_tdr_expediente
                codigo = correccion_tdr_expediente.codigo_visible(db, tdr)
                version = correccion_tdr_expediente.version_visible(db, tdr)
                raw = dt.generar_pdf(datos, codigo, version, anexo=True)
                ruta, huella, _ = save_pdf_bytes(raw, tdr.codigo, f"proveedores_v{tdr.version}_e{tdr.edicion}", fecha_tdr=tdr.fecha_creacion)
                tdr.proveedores_url_archivo = str(ruta)
                tdr.proveedores_hash_sha256 = huella
                tdr.proveedores_nombre_archivo = f"{codigo}_v{version}_referidos.pdf"
                datos["documento_proveedores"] = {"nombre": tdr.proveedores_nombre_archivo, "sha256": huella, "origen": "generado"}
                datos["_proveedores_url"] = str(ruta)
                tdr.proveedores_firmado = False
                tdr.proveedores_firma_token_hash = None
                tdr.proveedores_firma_token_expira = None
            elif isinstance(archivo_proveedores, UploadFile) and archivo_proveedores.filename:
                _guardar_anexo(tdr, "proveedores", archivo_proveedores)
                datos["documento_proveedores"] = {"nombre": tdr.proveedores_nombre_archivo, "sha256": tdr.proveedores_hash_sha256, "origen": "adjunto"}
                datos["_proveedores_url"] = tdr.proveedores_url_archivo
                tdr.proveedores_firmado = False
                tdr.proveedores_firma_token_hash = None
                tdr.proveedores_firma_token_expira = None
            elif modo == "ninguno" and not tdr.expediente_id:
                tdr.proveedores_nombre_archivo = None
                tdr.proveedores_url_archivo = None
                tdr.proveedores_hash_sha256 = None
                tdr.proveedores_firmado = False
                tdr.proveedores_firma_token_hash = None
                tdr.proveedores_firma_token_expira = None
                datos.pop("documento_proveedores", None)
                datos.pop("_proveedores_url", None)
            if isinstance(archivo_adicional, UploadFile) and archivo_adicional.filename:
                _guardar_anexo(tdr, "informe", archivo_adicional)
                datos["documento_adicional"] = {"nombre": tdr.informe_nombre_archivo, "sha256": tdr.informe_hash_sha256}
            primera_confirmacion = not tdr.anexos_confirmados
            tdr.anexos_confirmados = not tdr.proveedores_url_archivo or tdr.proveedores_firmado
            if tdr.expediente_id:
                expediente = db.get(Expediente, tdr.expediente_id)
                if expediente is None or expediente.estado != "PENDIENTE_ENVIO_APROBACION":
                    raise dt.ErrorDocumento("El expediente cambió de etapa. Actualice la página.")
                carpeta = carpeta_expediente(expediente.codigo, expediente.fecha_creacion)
                carpeta.mkdir(parents=True, exist_ok=True)
                for tipo, nombre, url, sha in (
                    ("PROVEEDORES_PROPUESTOS", tdr.proveedores_nombre_archivo, tdr.proveedores_url_archivo, tdr.proveedores_hash_sha256),
                    ("INFORME_TECNICO_PREVIO", tdr.informe_nombre_archivo, tdr.informe_url_archivo, tdr.informe_hash_sha256),
                ):
                    if not url:
                        continue
                    existente = db.scalar(select(Documento).where(Documento.expediente_id == expediente.id, Documento.tipo_documento == tipo))
                    if existente and existente.hash_sha256 == sha:
                        continue
                    origen = Path(url)
                    if not origen.is_file():
                        raise dt.ErrorDocumento("No se encontró el archivo adjunto. Vuelva a cargarlo.")
                    destino = carpeta / f"{tipo.lower()}_{(sha or 'doc')[:10]}.pdf"
                    destino.write_bytes(origen.read_bytes())
                    if existente:
                        existente.nombre_archivo = nombre or origen.name
                        existente.url_archivo = str(destino)
                        existente.hash_sha256 = sha
                        existente.tamano_bytes = destino.stat().st_size
                    else:
                        db.add(Documento(expediente_id=expediente.id, tipo_documento=tipo,
                            nombre_archivo=nombre or origen.name, url_archivo=str(destino),
                            hash_sha256=sha, mime_type="application/pdf", tamano_bytes=destino.stat().st_size,
                            estado_documento="VIGENTE", cargado_por_id=usuario.id))
            datos["_posterior_aprobacion"] = True
            tdr.datos_json = dt.serializar(datos)
            if tdr.expediente_id:
                expediente.datos_tecnicos_json = tdr.datos_json
            if antes:
                dt.guardar_version_datos(db, tdr, usuario, antes, datos, enviada=False)
            db.add(TdrFirmadoRevision(tdr_id=tdr.id, version=tdr.version, accion="ANEXOS_POST_APROBACION",
                comentario="Propuesta de proveedores y documentos adicionales registrados tras aprobar el TDR/EETT.", usuario_id=usuario.id))
            if primera_confirmacion and tdr.anexos_confirmados:
                dt.encolar_aviso(db, tdr, "anexos-confirmados",
                    "El área usuaria completó la etapa de documentos opcionales; puede vincular el TDR/EETT a un requerimiento",
                    rol=permissions.ANALISTA)
            _auditar(request, db, usuario, tdr, "ANEXOS_POST_APROBACION", f"{tdr.codigo}: documentos posteriores a la aprobación actualizados.")
            db.commit()
        except (dt.ErrorDocumento, ValueError) as error:
            db.rollback()
            flash(request, str(error), "warning")
            return RedirectResponse(f"/tdr-eett/{tid}/documentos-posteriores", status_code=303)
        flash(request, "El documento de proveedores está listo para su firma digital. Fírmelo para enviar esta etapa al analista." if tdr.proveedores_url_archivo and not tdr.proveedores_firmado else "Etapa de documentos opcionales confirmada. Se avisó a los analistas y el TDR/EETT ya puede vincularse.", "success")
        return RedirectResponse(f"/tdr-eett/{tid}/documentos-posteriores", status_code=303)


@router.get("/documentos-tecnicos/{tid}/vista-previa")
def vista_previa(tid: int, request: Request, db: Session = Depends(get_db)):
    usuario = permissions.require_login(request, db)
    tdr = documento(db, tid, usuario)
    if tdr.estado not in ("BORRADOR", "OBSERVADO"):
        return RedirectResponse(f"/tdr-eett/{tid}/archivo", status_code=303)
    from app.services.docx_pdf import ErrorConversionDocumento
    try:
        from app.services import correccion_tdr_expediente
        pdf = dt.generar_pdf(dt.cargar(tdr.datos_json), correccion_tdr_expediente.codigo_visible(db, tdr), correccion_tdr_expediente.version_visible(db, tdr))
    except ErrorConversionDocumento as error:
        raise HTTPException(503, str(error)) from error
    descargar = request.query_params.get("descargar") == "1"
    disposicion = "attachment" if descargar else "inline"
    nombre = _sanitizar_nombre(f"{correccion_tdr_expediente.codigo_visible(db, tdr)}_{tdr.tipo_documento}_borrador.pdf")
    return Response(pdf, media_type="application/pdf",
        headers={"Cache-Control": "no-store", "Content-Disposition": f'{disposicion}; filename="{nombre}"'})


@router.post("/tdr-eett/editor/descargar/{formato}")
async def descargar_editor_actual(formato: str, request: Request, db: Session = Depends(get_db)):
    """Genera el Word/PDF con los datos visibles sin crear ni modificar un borrador."""
    from app.services.docx_pdf import ErrorConversionDocumento
    usuario = permissions.require_login(request, db)
    if formato not in ("word", "pdf"):
        raise HTTPException(404, "Formato no disponible.")
    if pt.actualizar_esquema_si_cambio():
        dt.CAMPOS = pt.CAMPOS
        dt.ETIQUETAS.update(pt.ETIQUETAS)
    async with request.form(max_fields=2200, max_files=0) as form:
        try:
            tid = int(form.get("tid") or 0)
        except (TypeError, ValueError):
            raise HTTPException(422, "Borrador no válido.") from None
        tdr = documento(db, tid, usuario) if tid else None
        if not puede_editar(tdr, usuario):
            raise HTTPException(403, "No tiene permiso para generar este documento.")
        try:
            datos = dt.recoger(form, completo=False)
            if tdr and tdr.tipo_documento != datos["tipo"]:
                raise dt.ErrorDocumento("El tipo de documento no coincide con el borrador.")
            if tdr:
                word_archivos.preservar(dt.cargar(tdr.datos_json), datos)
            word = await run_in_threadpool(lambda: word_archivos.manual(datos) or pt.generar_docx(datos, borrador=True))
            contenido = word if formato == "word" else await run_in_threadpool(lambda: pt.pdf_desde_docx(word, "BORRADOR", 1))
        except dt.ErrorDocumento as error:
            raise HTTPException(422, {"message": str(error), "field": error.campo}) from error
        except ErrorConversionDocumento as error:
            raise HTTPException(503, str(error)) from error
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
    extension = "docx" if formato == "word" else "pdf"
    mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document" if formato == "word" else "application/pdf"
    nombre = _sanitizar_nombre(f"{datos['tipo']}_borrador_actual.{extension}")
    return Response(contenido, media_type=mime, headers={
        "Cache-Control": "no-store", "Content-Disposition": f'attachment; filename="{nombre}"',
    })


@router.post("/documentos-tecnicos/{tid}/revisar")
def revisar(tid: int, request: Request, background_tasks: BackgroundTasks, edicion: int = Form(...), version: int = Form(...),
    decision: str = Form(...), campo: str = Form(""), observacion: str = Form(""),
    notificar_orden_ssoma: bool = Form(False), db: Session = Depends(get_db)):
    usuario = permissions.require_roles(request, db, *dt.ROLES)
    tdr = documento(db, tid, usuario)
    if version != tdr.version or not dt.puede_revisar(tdr, usuario):
        raise HTTPException(409, "Esta versión ya cambió o no le corresponde revisarla.")
    if decision not in ("CONFORME", "OBSERVADO"):
        raise HTTPException(422, "Decisión no válida.")
    observacion = observacion.strip()
    campos = {k for k, _, aplica, _ in dt.campos_para(dt.cargar(tdr.datos_json)) if aplica in ("ambos", tdr.tipo_documento)} | {"general", "revisar_ssoma", "copia_ssoma"}
    if len(observacion) > 4000 or (decision == "OBSERVADO" and (not observacion or campo not in campos)):
        raise HTTPException(422, "Para observar, seleccione un campo e indique la corrección (máximo 4000 caracteres).")
    try:
        resultado = revision_tdr.registrar(db, tdr, usuario,
            revision_tdr.DecisionRevision(version, decision, observacion, campo, notificar_orden_ssoma))
        _auditar(request, db, usuario, tdr, "DOCUMENTO_"+decision,
            f"Versión {version}. Rol {resultado.rol}. Campo {campo}.")
        db.commit()
    except dt.ErrorDocumento as error:
        db.rollback()
        raise HTTPException(409, str(error)) from error
    background_tasks.add_task(dt.procesar_avisos)
    flash(request, resultado.mensaje, "warning" if resultado.estado == "OBSERVADO" else "success")
    return RedirectResponse(f"/documentos-tecnicos/{tid}", status_code=303)


@router.post("/documentos-tecnicos/{tid}/ampliar")
def ampliar(tid: int, request: Request, edicion: int = Form(...), dias: int = Form(...), motivo: str = Form(...), rol: str = Form(...), db: Session = Depends(get_db)):
    usuario = permissions.require_roles(request, db, permissions.ADMIN)
    tdr = documento(db, tid, usuario)
    motivo = motivo.strip()
    if not 1 <= dias <= 365 or not motivo or len(motivo) > 2000:
        raise HTTPException(422, "Indique entre 1 y 365 días adicionales y el motivo (máximo 2000 caracteres).")
    try:
        dt.reservar(db, tdr, edicion, ("PENDIENTE_VERIFICACION",))
        paso = next((p for p in dt.pasos_vigentes(tdr) if p.estado == "PENDIENTE" and p.rol == rol), None)
        if paso is None or paso.vence is None or paso.dias + dias > 365:
            raise dt.ErrorDocumento("No hay un plazo activo ampliable o el total superaría 365 días.")
        anterior = paso.vence
        paso.vence += timedelta(days=dias)
        paso.dias += dias
        _auditar(request, db, usuario, tdr, "DOCUMENTO_PLAZO_AMPLIADO", f"{paso.rol}: {anterior.isoformat()} -> {paso.vence.isoformat()}. +{dias} días calendario. Motivo: {motivo}")
        db.add(TdrFirmadoRevision(tdr_id=tid, version=tdr.version, accion="ANEXOS_ACTUALIZADOS", comentario=f"Ampliación de plazo {paso.rol}: +{dias} días calendario. {motivo}", usuario_id=usuario.id))
        db.commit()
    except dt.ErrorDocumento as error:
        db.rollback()
        raise HTTPException(409, str(error)) from error
    flash(request, "Plazo ampliado y motivo registrado.", "success")
    return RedirectResponse(f"/documentos-tecnicos/{tid}", status_code=303)


@router.post("/documentos-tecnicos/{tid}/reintentar-avisos")
def reintentar_avisos(tid: int, request: Request, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    usuario = permissions.require_roles(request, db, permissions.ADMIN)
    documento(db, tid, usuario)
    for aviso in db.scalars(select(TdrAviso).where(TdrAviso.tdr_id == tid, TdrAviso.estado.in_(("ERROR", "PENDIENTE")))):
        aviso.estado, aviso.intentos, aviso.proximo = "PENDIENTE", 0, dt.ahora()
    db.commit()
    background_tasks.add_task(dt.procesar_avisos)
    flash(request, "Reintento de avisos programado.", "success")
    return RedirectResponse(f"/documentos-tecnicos/{tid}", status_code=303)


@router.get("/documentos-tecnicos/{tid}/word")
def descargar_word(tid: int, request: Request, edicion: int = 0, db: Session = Depends(get_db)):
    usuario = permissions.require_login(request, db)
    tdr = documento(db, tid, usuario)
    datos = dt.cargar(tdr.datos_json)
    if edicion:
        snapshot = db.scalar(select(TdrDatosVersion).where(TdrDatosVersion.tdr_id == tid, TdrDatosVersion.edicion == edicion))
        if snapshot is None:
            raise HTTPException(404, "Edición no encontrada.")
        datos = dt.cargar(snapshot.datos_json)
    version_word = snapshot.version if edicion else tdr.version
    from app.services import correccion_tdr_expediente
    version_publica = version_word + (correccion_tdr_expediente.version_visible(db, tdr) - tdr.version)
    nombre = f"{correccion_tdr_expediente.codigo_visible(db, tdr)}_v{version_publica}.docx"
    if datos.get("_docx_url"):
        ruta = Path(datos["_docx_url"]).resolve()
        if not ruta.is_relative_to(fo.settings.upload_dir.resolve()) or not ruta.is_file():
            raise HTTPException(404, "El Word conservado no está disponible.")
        if hashlib.sha256(ruta.read_bytes()).hexdigest() != datos.get("_docx_sha256"):
            raise HTTPException(409, "No se pudo comprobar la integridad del Word conservado.")
        return FileResponse(ruta, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            filename=nombre, headers={"Cache-Control":"no-store"})
    if edicion or tdr.estado not in ("BORRADOR", "OBSERVADO"):
        raise HTTPException(404, "Esta versión no tiene un Word conservado.")
    datos = pt.normalizar(datos)
    return Response(pt.generar_docx(datos, borrador=True), media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Cache-Control":"no-store", "Content-Disposition":f'attachment; filename="{nombre}"'})


@router.get("/documentos-tecnicos/{tid}/proveedores")
def archivo_proveedores(tid: int, request: Request, edicion: int | None = None, db: Session = Depends(get_db)):
    usuario = permissions.require_login(request, db)
    tdr = documento(db, tid, usuario)
    datos = dt.cargar(tdr.datos_json)
    if edicion is not None:
        version = db.scalar(select(TdrDatosVersion).where(TdrDatosVersion.tdr_id == tid, TdrDatosVersion.edicion == edicion))
        if version is None:
            raise HTTPException(404, "Edición no encontrada.")
        datos = dt.cargar(version.datos_json)
    referencia = datos.get("documento_proveedores") or {}
    url = (tdr.proveedores_url_archivo if edicion is None else datos.get("_proveedores_url"))
    ruta = Path(url).resolve() if url else None
    if ruta is None or not ruta.is_relative_to(Path(fo.settings.upload_dir).resolve()) or not ruta.is_file():
        raise HTTPException(404, "Documento de proveedores no encontrado.")
    huella = referencia.get("sha256") or (tdr.proveedores_hash_sha256 if edicion is None else None)
    if huella and hashlib.sha256(ruta.read_bytes()).hexdigest() != huella:
        raise HTTPException(409, "El documento no coincide con su huella conservada.")
    return FileResponse(ruta, media_type="application/pdf", filename=referencia.get("nombre") or "proveedores.pdf", content_disposition_type="inline")

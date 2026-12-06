"""Directorio general de empresas, separado de su historial de contrataciones."""
import json
import re
from datetime import datetime
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from sqlalchemy import select, func, or_, update, exists
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app import permissions
from app.db import get_db
from app.flash import flash
from app.models import Proveedor, OrdenExpediente, Expediente, Auditoria
from app.routes.web import ctx, templates

router = APIRouter()
CAMPOS = (("razon_social", "Razón social / nombre", 250), ("numero_documento", "RUC o DNI", 20),
    ("representante_legal", "Representante legal", 250), ("representante_documento", "Documento del representante", 20),
    ("domicilio_legal", "Domicilio legal", 500), ("correo", "Correo de la empresa", 256), ("telefono", "Teléfono", 30),
    ("departamento", "Departamento", 100), ("provincia", "Provincia", 100), ("distrito", "Distrito", 100),
    ("actividad", "Actividad económica", 500), ("contacto", "Persona de contacto", 250), ("web", "Sitio web", 300))
DIRECTOS = {"razon_social", "numero_documento", "representante_legal", "representante_documento", "domicilio_legal", "correo", "telefono"}


def validar(datos):
    resultado = {}
    for campo, nombre, limite in CAMPOS:
        valor = str(datos.get(campo) or "").strip()
        if len(valor) > limite or "\x00" in valor:
            raise ValueError(f"{nombre}: máximo {limite} caracteres.")
        resultado[campo] = valor
    doc = resultado["numero_documento"]
    if not re.fullmatch(r"(?:[0-9]{8}|[0-9]{11})", doc):
        raise ValueError("Ingrese un DNI de 8 dígitos o RUC de 11 dígitos.")
    if len(doc) == 11:
        pesos = (5,4,3,2,7,6,5,4,3,2)
        digito = (11 - sum(int(n)*p for n,p in zip(doc[:10],pesos)) % 11) % 10
        if int(doc[-1]) != digito:
            raise ValueError("El dígito verificador del RUC no es válido.")
    if not resultado["razon_social"] or not resultado["domicilio_legal"]:
        raise ValueError("Razón social y domicilio legal son obligatorios.")
    if len(doc) == 11 and not resultado["representante_legal"]:
        raise ValueError("Registre el representante legal de la empresa.")
    if resultado["representante_documento"] and not re.fullmatch(r"[A-Za-z0-9-]{6,20}", resultado["representante_documento"]):
        raise ValueError("Revise el documento del representante legal.")
    if resultado["correo"] and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", resultado["correo"]):
        raise ValueError("Ingrese un correo válido.")
    resultado["correo"] = resultado["correo"].lower()
    return resultado


@router.get("/directorio-proveedores", response_class=HTMLResponse)
def listado(request: Request, q: str = "", contratados: bool = False, page: int = 1, db: Session = Depends(get_db)):
    usuario = permissions.require_login(request, db)
    q = q.strip()[:100]
    base = select(Proveedor)
    if q:
        base = base.where(or_(Proveedor.razon_social.ilike(f"%{q}%"), Proveedor.numero_documento.ilike(f"%{q}%")))
    if contratados:
        base = base.where(exists(select(OrdenExpediente.id).join(Expediente, Expediente.id == OrdenExpediente.expediente_id)
            .where(OrdenExpediente.proveedor_id == Proveedor.id,
                   Expediente.estado.in_(("ORDEN_NOTIFICADA", "CULMINADO")))))
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    page = max(1, min(page, max(1, (total+29)//30)))
    proveedores = list(db.scalars(base.order_by(Proveedor.razon_social).offset((page-1)*30).limit(30)))
    cantidades = {}
    if proveedores:
        cantidades = dict(db.execute(select(OrdenExpediente.proveedor_id, func.count(OrdenExpediente.id))
            .join(Expediente, Expediente.id == OrdenExpediente.expediente_id)
            .where(OrdenExpediente.proveedor_id.in_([proveedor.id for proveedor in proveedores]),
                   Expediente.estado.in_(("ORDEN_NOTIFICADA", "CULMINADO")))
            .group_by(OrdenExpediente.proveedor_id)).all())
    filas = [(proveedor, cantidades.get(proveedor.id, 0)) for proveedor in proveedores]
    puede_editar = bool(permissions.get_role_codes(usuario)&{permissions.ADMIN,permissions.ANALISTA})
    vue_state = {
        "items": [{"id": proveedor.id, "documento": proveedor.numero_documento,
                   "nombre": proveedor.razon_social, "domicilio": proveedor.domicilio_legal or "Pendiente",
                   "representante": proveedor.representante_legal or "Pendiente / no aplica",
                   "correo": proveedor.correo or "", "telefono": proveedor.telefono or "",
                   "contrataciones": cantidad} for proveedor, cantidad in filas],
        "query": q, "contracted": contratados, "total": total, "page": page,
        "hasNext": page * 30 < total, "canEdit": puede_editar,
    }
    return templates.TemplateResponse("directorio_proveedores.html", ctx(request,"proveedores", filas=filas,q=q,
        contratados=contratados,total=total,page=page,hay_mas=page*30 < total,
        puede_editar=puede_editar,vue_state=vue_state))


@router.get("/directorio-proveedores/buscar")
def buscar(request: Request, q: str = "", db: Session = Depends(get_db)):
    permissions.require_login(request, db)
    q = q.strip()[:100]
    consulta = select(Proveedor).where(Proveedor.activo == True)
    if q:
        consulta = consulta.where(or_(Proveedor.razon_social.ilike(f"%{q}%"), Proveedor.numero_documento.ilike(f"%{q}%")))
    filas = list(db.scalars(consulta.order_by(Proveedor.razon_social).limit(30)))
    return JSONResponse({"proveedores":[{"id":p.id,"nombre":p.razon_social,"documento":p.numero_documento} for p in filas]}, headers={"Cache-Control":"no-store"})


@router.get("/directorio-proveedores/nuevo", response_class=HTMLResponse)
def nuevo(request: Request, db: Session = Depends(get_db)):
    permissions.require_roles(request,db,permissions.ADMIN,permissions.ANALISTA)
    return templates.TemplateResponse("proveedor_editor.html",ctx(request,"proveedores",proveedor=None,datos={},campos=CAMPOS,error=None,
        vue_state=_editor_state(None, {}, None)))


def _editor_state(proveedor, datos, error):
    return {"editing": bool(proveedor), "pid": proveedor.id if proveedor else "",
            "version": proveedor.version_fila.hex() if proveedor and proveedor.version_fila else "",
            "fields": [{"key": key, "label": label, "max": limit} for key, label, limit in CAMPOS],
            "data": {key: str(datos.get(key) or "") for key, _, _ in CAMPOS}, "error": error or ""}


@router.get("/directorio-proveedores/{pid}/editar", response_class=HTMLResponse)
def editar(pid: int, request: Request, db: Session = Depends(get_db)):
    permissions.require_roles(request,db,permissions.ADMIN,permissions.ANALISTA)
    proveedor = db.get(Proveedor,pid)
    if proveedor is None:
        raise HTTPException(404,"Proveedor no encontrado.")
    datos = json.loads(proveedor.datos_empresa_json or "{}")
    datos.update({campo:getattr(proveedor,campo) or "" for campo in DIRECTOS})
    return templates.TemplateResponse("proveedor_editor.html",ctx(request,"proveedores",proveedor=proveedor,datos=datos,campos=CAMPOS,error=None,
        vue_state=_editor_state(proveedor, datos, None)))


@router.post("/directorio-proveedores/guardar")
async def guardar(request: Request, db: Session = Depends(get_db)):
    usuario = permissions.require_roles(request,db,permissions.ADMIN,permissions.ANALISTA)
    form = await request.form(max_fields=40)
    proveedor = None
    pid = 0
    try:
        pid = int(form.get("pid") or 0)
        datos = validar(form)
        if pid:
            permissions.require_roles(request,db,permissions.ADMIN,permissions.ANALISTA)
            proveedor = db.get(Proveedor,pid)
            if proveedor is None:
                raise HTTPException(404,"Proveedor no encontrado.")
            if proveedor.numero_documento != datos["numero_documento"]:
                raise ValueError("El RUC/DNI no se puede cambiar. Registre otra empresa si corresponde.")
            try:
                version = bytes.fromhex(str(form.get("version") or ""))
            except ValueError:
                raise ValueError("Actualice la página antes de editar.") from None
            n = db.execute(update(Proveedor).where(Proveedor.id==pid,Proveedor.version_fila==version).values(
                fecha_modificacion=datetime.now()).execution_options(synchronize_session=False)).rowcount
            if n != 1:
                raise HTTPException(409,"Los datos cambiaron en otra sesión. Actualice la página.")
            db.refresh(proveedor)
        else:
            existente = db.scalar(select(Proveedor).where(Proveedor.numero_documento==datos["numero_documento"]))
            if existente:
                raise ValueError("Este RUC/DNI ya está en el directorio. Solicite al analista actualizarlo si corresponde.")
            proveedor = Proveedor(numero_documento=datos["numero_documento"],activo=True)
            db.add(proveedor)
        for campo in DIRECTOS:
            setattr(proveedor,campo,datos[campo] or None)
        proveedor.tipo_documento = "RUC" if len(datos["numero_documento"])==11 else "DNI"
        proveedor.datos_empresa_json = json.dumps({k:v for k,v in datos.items() if k not in DIRECTOS},ensure_ascii=False)
        proveedor.fecha_modificacion = datetime.now()
        db.flush()
        db.add(Auditoria(usuario_id=usuario.id,usuario_correo=usuario.correo,evento="PROVEEDOR_DIRECTORIO_GUARDADO",entidad="PROVEEDOR",
            entidad_id=str(proveedor.id),detalle="Datos de empresa y domicilio legal registrados. Las versiones de expedientes anteriores se conservan.",
            direccion_ip=request.client.host if request.client else None,user_agent=request.headers.get("user-agent"),resultado="EXITOSO"))
        db.commit()
    except (ValueError,IntegrityError) as error:
        db.rollback()
        proveedor = db.get(Proveedor, pid) if pid else None
        mensaje = str(error) if isinstance(error,ValueError) else "El RUC/DNI ya está registrado. Actualice el directorio."
        return templates.TemplateResponse("proveedor_editor.html",ctx(request,"proveedores",proveedor=proveedor,datos=dict(form),campos=CAMPOS,error=mensaje,
            vue_state=_editor_state(proveedor, dict(form), mensaje)),status_code=422)
    flash(request,"Proveedor guardado en el directorio general.","success")
    return RedirectResponse("/directorio-proveedores",status_code=303)

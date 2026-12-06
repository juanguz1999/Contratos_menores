"""Ayuda y tutorial: guía del proceso, guías por rol, glosario y preguntas
frecuentes. Accesible para cualquier usuario con sesión iniciada.

El recorrido guiado interactivo vive en app/static/tutorial.js; esta página
lista los recorridos disponibles (cada pantalla con ?tour=1 lo arranca).
"""

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app import permissions
from app.config import cfg
from app.routes.web import ctx, templates

router = APIRouter()


# Recorridos con pantalla propia (las de detalle se abren desde un registro).
# Título = nombre de la pantalla en el menú.
# (ruta, título, descripción, roles que la ven; None = cualquier usuario)
_RECORRIDOS = [
    ("/", "Mi trabajo", "Sus tareas ordenadas por urgencia, plazos, resumen y su acción principal.", None),
    ("/tdr-eett", "Documentos TDR/EETT", "Subir, verificar y seguir los TDR/EETT firmados y sus anexos.", None),
    ("/cmn", "Cuadro de necesidades", "Carga y consulta del Cuadro Multianual de Necesidades (CMN).",
     {permissions.ADMIN, permissions.ANALISTA, permissions.GERENTE_GENERAL}),
    ("/requerimientos", "Requerimientos", "Requerimientos aprobados en el ERP Spring y generación del expediente.",
     {permissions.ADMIN, permissions.ANALISTA, permissions.GERENTE_GENERAL}),
    ("/expedientes", "Expedientes", "Búsqueda, filtros, etapas y estados de todos los expedientes.",
     {permissions.ADMIN, permissions.ANALISTA, permissions.GERENTE_GENERAL}),
    ("/mis-expedientes", "Mis expedientes", "Lo que le toca hacer como analista responsable.",
     {permissions.ANALISTA}),
    ("/aprobaciones", "Por aprobar", "Expedientes que esperan su decisión.", {permissions.GERENTE_GENERAL}),
    ("/presupuesto", "Fichas presupuestales",
     "Fichas de autorización por aprobar u observar antes de la orden.", {permissions.PRESUPUESTO}),
    ("/admin/usuarios", "Usuarios y roles", "Roles y estado de las cuentas.", {permissions.ADMIN}),
    ("/admin/asignaciones", "Asignar analistas", "Asignar, reasignar o retirar al analista responsable.",
     {permissions.ADMIN}),
    ("/admin/flujos", "Flujos de aprobación", "Orden de quienes verifican y aprueban.", {permissions.ADMIN}),
    ("/auditoria", "Auditoría", "Quién hizo cada acción, cuándo y con qué resultado.", {permissions.ADMIN}),
    ("/configuracion", "Integraciones", "Lo que usted configura y el estado de las integraciones.", {permissions.ADMIN}),
]


@router.get("/ayuda", response_class=HTMLResponse)
def ayuda(request: Request):
    if not isinstance(request.session.get("user"), dict):
        return RedirectResponse(url="/login", status_code=303)

    contexto = ctx(request, "ayuda")
    roles = set(contexto.get("user_roles") or [])
    recorridos = [
        {"ruta": ruta, "titulo": titulo, "descripcion": descripcion}
        for ruta, titulo, descripcion, permitidos in _RECORRIDOS
        if permitidos is None or roles & permitidos
    ]
    contexto.update(
        recorridos=recorridos,
        uit_valor=cfg().uit_valor,
    )
    return templates.TemplateResponse("ayuda.html", contexto)

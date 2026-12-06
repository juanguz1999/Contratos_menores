import secrets
import time
from typing import Optional
from urllib.parse import quote

import httpx
import msal
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import RedirectResponse, Response

from app.config import cfg
from app.db import get_db
from app.models import Usuario, UsuarioRol
from app import permissions
from app.services import graph_token_cache
from sqlalchemy import func, select
from sqlalchemy.orm import Session


router = APIRouter(prefix="/auth", tags=["Autenticación"])
settings = cfg()

# Segundos máximos de cada llamada HTTP de MSAL a Entra ID. MSAL es
# síncrono: en estas rutas async se ejecuta con run_in_threadpool para no
# detener el event loop (con el loop detenido ninguna solicitud avanza ni
# devuelve su conexión a la base, y el pool se agota).
MSAL_TIMEOUT = 15
_MSAL_HTTP_CACHE: dict = {}

# Foto de perfil ya resuelta por usuario (oid -> (vence, bytes, tipo); bytes
# None = no tiene foto). Se pide en cada página: sin esto, cada carga
# consultaba a Entra ID y a Graph.
_FOTOS: dict[str, tuple[float, Optional[bytes], str]] = {}
_FOTO_TTL = 60 * 60
_SIN_FOTO_TTL = 10 * 60

_GRAPH_PHOTO_SCOPE = ["User.Read"]
# Graph recorta y sirve estas miniaturas cuadradas (48/64/96/120/...) él
# mismo del lado del servidor. Se pide directamente esta, en vez de
# /me/photo/$value (la foto más grande disponible, de forma o proporción
# variable), para no depender de que el recorte en el navegador (CSS
# object-fit) adivine bien el encuadre de una imagen que puede no ser
# cuadrada. Si esta cuenta no tiene esa miniatura generada, se intenta con
# /me/photo/$value como respaldo.
_GRAPH_PHOTO_URL = "https://graph.microsoft.com/v1.0/me/photos/96x96/$value"
_GRAPH_PHOTO_FALLBACK_URL = "https://graph.microsoft.com/v1.0/me/photo/$value"


def create_msal_application(
    cache: Optional[msal.SerializableTokenCache] = None,
) -> msal.ConfidentialClientApplication:
    """
    Crea el cliente confidencial de Microsoft Entra ID.

    El secreto nunca debe escribirse directamente en este archivo.
    Se obtiene desde ENTRA_CLIENT_SECRET en el archivo .env.
    """

    if not settings.entra_client_id:
        raise RuntimeError("ENTRA_CLIENT_ID no está configurado.")

    if not settings.entra_client_secret:
        raise RuntimeError("ENTRA_CLIENT_SECRET no está configurado.")

    if not settings.entra_tenant_id:
        raise RuntimeError("ENTRA_TENANT_ID no está configurado.")

    authority = (
        "https://login.microsoftonline.com/"
        f"{settings.entra_tenant_id}"
    )

    return msal.ConfidentialClientApplication(
        client_id=settings.entra_client_id,
        client_credential=settings.entra_client_secret,
        authority=authority,
        token_cache=cache,
        # Sin límite, una respuesta lenta de Entra ID dejaba la solicitud
        # (y el hilo) esperando indefinidamente.
        timeout=MSAL_TIMEOUT,
        # Cada cliente nuevo consultaba a Entra ID la configuración del
        # tenant (~1 s); con este caché compartido solo la primera vez.
        http_cache=_MSAL_HTTP_CACHE,
    )


_SESSION_NEXT_KEY = "auth_next"


def safe_next_path(value: Optional[str]) -> Optional[str]:
    """Devuelve `value` solo si es una ruta interna segura para redirigir.

    Evita redirecciones abiertas: se acepta únicamente una ruta relativa
    que empiece con "/" (no "//" ni "/\\", que el navegador interpreta como
    otro dominio), sin caracteres de control, y que no apunte de nuevo al
    flujo de inicio/cierre de sesión.
    """
    if not value or not isinstance(value, str) or len(value) > 2000:
        return None
    value = value.strip()
    if not value.startswith("/") or value.startswith("//") or value.startswith("/\\"):
        return None
    if "\\" in value or any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        return None
    path = value.split("?", 1)[0].split("#", 1)[0]
    if path in {"/login", "/logout"} or path.startswith("/auth/"):
        return None
    return value


def _login_redirect(
    error: str,
    message: Optional[str] = None,
    next_url: Optional[str] = None,
) -> RedirectResponse:
    """Vuelve a /login con un código de error (lo traduce login.html) y,
    si había una ruta pendiente, la conserva para el siguiente intento."""
    url = f"/login?error={quote(error)}"
    if message:
        url += f"&message={quote(message)}"
    if next_url:
        url += f"&next={quote(next_url, safe='')}"
    return RedirectResponse(url=url, status_code=302)


def _acquire_graph_token(object_id: str) -> Optional[str]:
    """Obtiene (sin interacción del usuario) un access token de Graph.

    Reutiliza el refresh token guardado en el cache de MSAL de este
    usuario. Devuelve None si nunca inició sesión con este servidor
    activo (cache vacío) o si Entra ID rechaza la renovación silenciosa.
    """
    cache = graph_token_cache.load(object_id)
    msal_app = create_msal_application(cache=cache)

    accounts = msal_app.get_accounts()
    if not accounts:
        return None

    result = msal_app.acquire_token_silent(_GRAPH_PHOTO_SCOPE, account=accounts[0])
    graph_token_cache.save(object_id, cache)

    if not result or "access_token" not in result:
        return None

    return result["access_token"]


@router.get("/login", name="auth_login")
async def login(request: Request, next: Optional[str] = None):
    """
    Inicia el flujo de autenticación con Microsoft 365.

    `next` es la ruta interna a la que se vuelve tras ingresar (p. ej. la
    página que el usuario intentaba abrir cuando expiró su sesión).
    """

    next_url = safe_next_path(next)

    if not settings.entra_enabled:
        return _login_redirect("entra_disabled", next_url=next_url)

    try:
        state = secrets.token_urlsafe(32)
        request.session["auth_state"] = state
        if next_url:
            request.session[_SESSION_NEXT_KEY] = next_url
        else:
            request.session.pop(_SESSION_NEXT_KEY, None)

        msal_app = await run_in_threadpool(create_msal_application)

        authorization_url = await run_in_threadpool(
            msal_app.get_authorization_request_url,
            scopes=["User.Read"],
            state=state,
            redirect_uri=settings.entra_redirect_uri,
        )

        return RedirectResponse(
            url=authorization_url,
            status_code=302,
        )

    except Exception as exc:
        print(
            "Error iniciando autenticación con Microsoft Entra ID:",
            type(exc).__name__,
            str(exc),
        )

        return _login_redirect("auth_configuration", next_url=next_url)


@router.get("/callback", name="auth_callback")
async def callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    error_description: str | None = None,
    db: Session = Depends(get_db),
):
    """
    Recibe la respuesta de Microsoft Entra ID después del login.
    """

    # Ruta que el usuario intentaba abrir (guardada en /auth/login). Se lee
    # antes de cualquier `session.clear()` para no perderla.
    next_url = safe_next_path(request.session.get(_SESSION_NEXT_KEY))

    if error:
        print(
            "Microsoft Entra ID devolvió un error:",
            error,
            error_description,
        )

        return _login_redirect(
            "microsoft",
            error_description or "Microsoft no pudo completar la autenticación.",
            next_url,
        )

    if not code:
        return _login_redirect("missing_code", next_url=next_url)

    expected_state = request.session.get("auth_state")

    if not expected_state or not state:
        request.session.clear()

        return _login_redirect("missing_state", next_url=next_url)

    if not secrets.compare_digest(expected_state, state):
        request.session.clear()

        return _login_redirect("invalid_state", next_url=next_url)

    try:
        token_cache = msal.SerializableTokenCache()
        msal_app = await run_in_threadpool(create_msal_application, cache=token_cache)

        token_result = await run_in_threadpool(
            msal_app.acquire_token_by_authorization_code,
            code=code,
            scopes=["User.Read"],
            redirect_uri=settings.entra_redirect_uri,
        )

    except Exception as exc:
        print(
            "Error procesando el callback de Microsoft Entra ID:",
            type(exc).__name__,
            str(exc),
        )

        request.session.clear()

        return _login_redirect("callback_error", next_url=next_url)

    if "error" in token_result:
        print(
            "No se pudo obtener el token:",
            token_result.get("error"),
            token_result.get("error_description"),
            token_result.get("correlation_id"),
        )

        request.session.clear()

        return _login_redirect(
            "token",
            token_result.get(
                "error_description",
                "No se pudo validar la cuenta corporativa.",
            ),
            next_url,
        )

    claims = token_result.get("id_token_claims", {})

    token_tenant_id = claims.get("tid")

    if token_tenant_id != settings.entra_tenant_id:
        print(
            "Intento de acceso desde tenant no autorizado:",
            token_tenant_id,
        )

        request.session.clear()

        # login.html explica el motivo (cuenta ajena a AMSAC); antes se
        # redirigía a /acceso-denegado, una ruta que no existe.
        return _login_redirect("invalid_tenant")

    user_email = (
        claims.get("preferred_username")
        or claims.get("email")
        or claims.get("upn")
    )

    user_name = claims.get("name") or user_email or "Usuario AMSAC"
    user_object_id = claims.get("oid")
    account_username = user_email or ""
    app_roles_claim = claims.get("roles", [])
    if isinstance(app_roles_claim, str):
        app_roles_claim = [app_roles_claim]
    app_roles = [
        str(role).strip()
        for role in app_roles_claim
        if str(role).strip()
    ] if isinstance(app_roles_claim, (list, tuple, set)) else []

    if not user_email:
        request.session.clear()

        return _login_redirect("email_not_found")

    database_user = db.scalar(
        select(Usuario).where(func.lower(Usuario.correo) == user_email.lower())
    )
    if not permissions.can_access_app(database_user, set(app_roles)):
        request.session.clear()
        return _login_redirect("access_denied")

    # Se limpia la sesión previa (state, flashes, datos de otra cuenta);
    # `next_url` ya se leyó arriba y se usa al final para volver a la página
    # que el usuario intentaba abrir.
    request.session.clear()

    request.session["authenticated"] = True

    request.session["user"] = {
        "name": user_name,
        "email": user_email,
        "object_id": user_object_id,
        "tenant_id": token_tenant_id,
        "username": account_username,
        "app_roles": app_roles,
    }

    # Entra ID es la única fuente del rol Administrador. Se conserva en la
    # base local para que el resto de la autorización siga usando el modelo
    # de roles existente, pero se agrega o retira en cada inicio de sesión
    # según el claim `roles` del ID token.
    permissions.ensure_auth_roles(db)
    if database_user is None:
        database_user = Usuario(
            correo=user_email.lower(),
            nombre_completo=user_name,
            entra_object_id=user_object_id,
            activo=True,
        )
        db.add(database_user)
        db.flush()
        database_user.roles.append(UsuarioRol(rol=permissions.USUARIO))
    else:
        if user_name:
            database_user.nombre_completo = user_name
        if user_object_id:
            database_user.entra_object_id = user_object_id
    permissions.sync_entra_admin_role(
        database_user,
        permissions.ENTRA_ADMIN_APP_ROLE.lower()
        in {role.lower() for role in app_roles},
    )
    db.commit()

    # El access token y el refresh token de Graph nunca se guardan en la
    # cookie de sesión (viaja al navegador): quedan en el cache de MSAL en
    # memoria del servidor, indexado por el id de objeto del usuario. Se
    # usan, por ejemplo, para mostrar su foto de perfil (ver /auth/foto).
    if user_object_id:
        graph_token_cache.save(user_object_id, token_cache)
        _FOTOS.pop(user_object_id, None)  # con tokens nuevos, volver a pedirla

    return RedirectResponse(
        url=next_url or "/",
        status_code=302,
    )


@router.get("/logout", name="auth_logout")
async def logout(request: Request):
    """
    Elimina la sesión local y redirige al cierre de sesión de Microsoft.
    """

    request.session.clear()

    post_logout_redirect_uri = f"{settings.app_base_url.rstrip('/')}/login"

    logout_url = (
        "https://login.microsoftonline.com/"
        f"{settings.entra_tenant_id}"
        "/oauth2/v2.0/logout"
        f"?post_logout_redirect_uri={quote(post_logout_redirect_uri, safe=':/')}"
    )

    return RedirectResponse(
        url=logout_url,
        status_code=302,
    )


@router.get("/me", name="auth_current_user")
async def current_user(request: Request):
    """
    Endpoint auxiliar para revisar el usuario autenticado.
    No devuelve tokens ni secretos.
    """

    user = request.session.get("user")

    if not user:
        return {
            "authenticated": False,
            "user": None,
        }

    return {
        "authenticated": True,
        "user": user,
    }


@router.get("/foto", name="auth_profile_photo")
async def profile_photo(request: Request):
    """
    Foto de perfil del usuario, obtenida de Microsoft Graph.

    Devuelve 404 (nunca un error) cuando el usuario no tiene sesión, no
    hay un cache de Graph vigente para él, o su cuenta de Entra ID no
    tiene una foto configurada: la plantilla cae de vuelta a mostrar sus
    iniciales en esos casos.
    """

    user = request.session.get("user")
    object_id = user.get("object_id") if isinstance(user, dict) else None

    # El navegador guarda también la respuesta negativa un rato: así no
    # vuelve a pedirla en cada página.
    sin_foto = HTTPException(
        status_code=404,
        detail="Sin foto disponible.",
        headers={"Cache-Control": f"private, max-age={_SIN_FOTO_TTL}"},
    )

    if not object_id:
        raise sin_foto

    guardada = _FOTOS.get(object_id)
    if guardada and guardada[0] > time.monotonic():
        _, contenido, tipo = guardada
        if contenido is None:
            raise sin_foto
        return Response(content=contenido, media_type=tipo,
                        headers={"Cache-Control": f"private, max-age={_FOTO_TTL}"})

    # Sin tokens guardados (p. ej. tras reiniciar el servidor) no hay a quién
    # preguntar: no se crea el cliente de MSAL.
    if not graph_token_cache.tiene_cache(object_id):
        raise sin_foto

    token = await run_in_threadpool(_acquire_graph_token, object_id)
    if not token:
        _FOTOS[object_id] = (time.monotonic() + _SIN_FOTO_TTL, None, "")
        raise sin_foto

    headers = {"Authorization": f"Bearer {token}"}

    async with httpx.AsyncClient(timeout=10) as client:
        try:
            graph_response = await client.get(_GRAPH_PHOTO_URL, headers=headers)
            if graph_response.status_code != 200:
                # No todas las cuentas tienen generada la miniatura 96x96
                # (depende de cuándo se subió/actualizó la foto en Microsoft
                # 365); /me/photo/$value siempre trae la más grande
                # disponible si es que existe alguna.
                graph_response = await client.get(
                    _GRAPH_PHOTO_FALLBACK_URL, headers=headers
                )
        except httpx.HTTPError as exc:
            print("[foto] Error de red llamando a Graph:", type(exc).__name__, str(exc))
            raise sin_foto

    if graph_response.status_code != 200:
        if graph_response.status_code != 404:  # 404 = la cuenta no tiene foto
            print(
                "[foto] Graph respondió",
                graph_response.status_code,
                "-",
                graph_response.text[:300],
            )
        _FOTOS[object_id] = (time.monotonic() + _SIN_FOTO_TTL, None, "")
        raise sin_foto

    tipo = graph_response.headers.get("content-type", "image/jpeg")
    _FOTOS[object_id] = (time.monotonic() + _FOTO_TTL, graph_response.content, tipo)
    return Response(
        content=graph_response.content,
        media_type=tipo,
        headers={"Cache-Control": f"private, max-age={_FOTO_TTL}"},
    )

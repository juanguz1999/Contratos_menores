"""Validador web público de Firma Perú (PCM).

Consume la página https://apps.firmaperu.gob.pe/web/validador.xhtml igual
que un navegador: no es un API documentado, sino las mismas llamadas AJAX
de JSF/PrimeFaces que hace la página al subir un archivo. Por eso:

- Cada validación abre su propia sesión (GET de la página para obtener
  JSESSIONID, ViewState y nonce) y los identificadores de los componentes
  (`j_idt33:j_idt36`, etc.) se leen del HTML, no se fijan en el código, ya
  que JSF los genera y pueden cambiar si PCM modifica la página.
- El resultado llega como HTML dentro de un <partial-response> y se
  interpreta por las etiquetas visibles ("Estado de la firma", "Certificado
  raíz del firmante en TSL"...). Si PCM cambia la página, `validar` lanza
  `FirmaPeruWebError` y quien llama recurre a la validación local.

Límite de la página: 10 MB por documento.
"""

from __future__ import annotations

import html as html_lib
import re
from typing import Any

import httpx

from app.config import cfg

MAX_BYTES = 10 * 1024 * 1024

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/154.0.0.0 Safari/537.36"
)

_RESULTADOS = {
    "resultado valido": "VALIDA",
    "resultado indeterminado": "INDETERMINADA",
    "resultado no valido": "NO_VALIDA",
    "sin firmas digitales": "SIN_FIRMA",
    "documento sin firmas digitales": "SIN_FIRMA",
}


class FirmaPeruWebError(RuntimeError):
    """La página no respondió como se esperaba (caída o cambió su estructura)."""


def _sin_tildes(texto: str) -> str:
    import unicodedata

    return "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    ).lower()


def _texto(fragmento: str) -> str:
    sin_tags = re.sub(r"<[^>]+>", " ", fragmento)
    return re.sub(r"\s+", " ", html_lib.unescape(sin_tags)).strip()


def _vacio(valor: str | None) -> bool:
    return not valor or set(valor.replace(" ", "")) <= {"-"}


def _items(bloque: str) -> dict[str, list[str]]:
    """Pares etiqueta -> valores de los <li> de un bloque: la etiqueta es el
    primer <span> y los valores, los <small> que le siguen."""
    datos: dict[str, list[str]] = {}
    for li in re.findall(r"<li\b[^>]*>(.*?)</li>", bloque, re.S):
        etiqueta = re.search(r"<span[^>]*>(.*?)</span>", li, re.S)
        if not etiqueta:
            continue
        clave = _texto(etiqueta.group(1))
        valores = [_texto(v) for v in re.findall(r"<small[^>]*>(.*?)</small>", li, re.S)]
        valores = [v for v in valores if not _vacio(v)]
        if clave:
            datos.setdefault(clave, []).extend(valores)
    return datos


def _primero(datos: dict[str, list[str]], clave: str) -> str | None:
    valores = datos.get(clave) or []
    return valores[0] if valores else None


def _fecha(texto: str | None):
    """'21/04/2026 12:29:22-0500 (*)' -> datetime con zona; None si no se entiende."""
    from datetime import datetime

    if not texto:
        return None
    m = re.search(r"(\d{2}/\d{2}/\d{4} \d{2}:\d{2}:\d{2})([+-]\d{4})", texto)
    if not m:
        return None
    try:
        return datetime.strptime(m.group(1) + m.group(2), "%d/%m/%Y %H:%M:%S%z")
    except ValueError:
        return None


def _explicar_indeterminada(firma: dict[str, Any], desde: str | None, hasta: str | None) -> dict | None:
    """Explicación en lenguaje claro (por qué / qué está bien / qué hacer)
    para el caso más común de firma indeterminada: certificado ya vencido y
    firma sin sello de tiempo. None si no es ese caso."""
    from datetime import datetime, timezone

    vence = _fecha(hasta)
    firmo = _fecha(firma.get("fecha"))
    if not vence or firma.get("sello_tiempo"):
        return None
    if vence >= datetime.now(timezone.utc):
        return None

    vence_txt = vence.strftime("%d/%m/%Y")
    # "PRADO VIERA Erik Alonso FAU 20103030791 hard" -> "PRADO VIERA Erik Alonso"
    nombre = re.split(r"\s+(?:FAU|FIR|DNI:|RUC:)", firma.get("firmante") or "")[0].strip() or "El firmante"
    firmo_en_vigencia = firmo and firmo <= vence and (not _fecha(desde) or firmo >= _fecha(desde))

    return {
        "porque": [
            f"El certificado de {nombre} venció el {vence_txt} y la firma no tiene sello de tiempo, "
            "por eso no se puede confirmar que firmó antes de esa fecha."
        ],
        "bien": ["El documento no fue modificado."],
        "que_hacer": [
            "Puede darlo conforme o pedir que se firme de nuevo."
            if firmo_en_vigencia
            else "Pida que se firme de nuevo con un certificado vigente."
        ],
        "corto": f"Certificado vencido el {vence_txt} · firma sin sello de tiempo",
    }


def _abrir_sesion(client: httpx.Client, url: str) -> dict[str, str]:
    response = client.get(url)
    response.raise_for_status()
    pagina = response.text

    def buscar(patron: str, nombre: str) -> str:
        m = re.search(patron, pagina)
        if not m:
            raise FirmaPeruWebError(f"no se encontró {nombre} en la página del validador")
        return m.group(1)

    return {
        "view_state": buscar(r'name="jakarta\.faces\.ViewState"[^>]*value="([^"]+)"', "el ViewState"),
        "nonce": buscar(r'nonce="([^"]+)"', "el nonce"),
        "form": buscar(r'<form id="([^"]+)"', "el formulario"),
        "upload": buscar(r'PrimeFaces\.cw\("SimpleFileUpload","[^"]+",\{id:"([^"]+)"', "el control de carga"),
        "locale": buscar(r'rcSendLocale = function\(\) \{return PrimeFaces\.ab\(\{s:"([^"]+)"', "el envío de zona horaria"),
    }


def _actualizar_view_state(respuesta: str, actual: str) -> str:
    m = re.search(r'ViewState[^>]*><!\[CDATA\[([^\]]+)\]\]>', respuesta)
    return m.group(1) if m else actual


def validar(raw: bytes, nombre_archivo: str) -> dict[str, Any]:
    """Envía el PDF al validador web de Firma Perú y devuelve el resultado
    normalizado (mismo formato que `app.services.firma_digital`)."""
    settings = cfg()
    url = settings.firmaperu_web_url

    if len(raw) > MAX_BYTES:
        raise FirmaPeruWebError("el documento supera los 10 MB que admite el validador de Firma Perú")

    ajax = {
        "faces-request": "partial/ajax",
        "x-requested-with": "XMLHttpRequest",
        "origin": re.match(r"https?://[^/]+", url).group(0),
        "referer": url,
    }

    with httpx.Client(
        timeout=settings.firmaperu_web_timeout,
        follow_redirects=True,
        headers={"user-agent": _USER_AGENT, "accept-language": "es-ES,es;q=0.9"},
    ) as client:
        sesion = _abrir_sesion(client, url)

        # La página envía la zona horaria al cargarse; las fechas del
        # resultado se expresan en ella.
        respuesta = client.post(
            url,
            headers=ajax,
            data={
                "jakarta.faces.partial.ajax": "true",
                "jakarta.faces.source": sesion["locale"],
                "jakarta.faces.partial.execute": "@all",
                sesion["locale"]: sesion["locale"],
                "offsetVal": "-0500 ",
                "countryVal": "es-ES",
                sesion["form"]: sesion["form"],
                "jakarta.faces.ViewState": sesion["view_state"],
                "primefaces.nonce": sesion["nonce"],
            },
        )
        respuesta.raise_for_status()
        view_state = _actualizar_view_state(respuesta.text, sesion["view_state"])

        respuesta = client.post(
            url,
            headers=ajax,
            data={
                "jakarta.faces.partial.ajax": "true",
                "jakarta.faces.source": sesion["upload"],
                "jakarta.faces.partial.execute": f"{sesion['upload']} {sesion['upload']}",
                "jakarta.faces.partial.render": "select result",
                "jakarta.faces.ViewState": view_state,
                "primefaces.nonce": sesion["nonce"],
            },
            files={f"{sesion['upload']}_input": (nombre_archivo, raw, "application/pdf")},
        )
        respuesta.raise_for_status()

    return _interpretar(respuesta.text)


def _interpretar(xml: str) -> dict[str, Any]:
    # PDF sin firma embebida: la página no muestra resultado, sino que pide
    # la firma desacoplada (.p7s) en el panel "select".
    seleccion = re.search(r'<update id="select"><!\[CDATA\[(.*?)\]\]></update>', xml, re.S)
    if seleccion and "sin firma embebida" in _sin_tildes(_texto(seleccion.group(1))):
        return {
            "estado": "SIN_FIRMA",
            "fuente": "FIRMA_PERU_WEB",
            "resumen": "Firma Perú: el documento no tiene firma digital embebida.",
            "firmas": [],
            "observaciones": [],
            "detalle": {"result": "SIN FIRMA EMBEBIDA"},
        }

    m = re.search(r'<update id="result"><!\[CDATA\[(.*?)\]\]></update>', xml, re.S)
    if not m:
        raise FirmaPeruWebError("la respuesta del validador no trae el bloque de resultado")
    bloque = m.group(1)

    # Título del resultado: <h2 class=" titulo_verde|naranja|rojo">; se
    # excluyen los títulos de cada firma (titulo_collapse) y "subtitulo_".
    titulo = re.search(r'<h2 class="[^"]*?\btitulo_(?!collapse)[a-z]+[^"]*">(.*?)</h2>', bloque, re.S)
    titulo_txt = _texto(titulo.group(1)) if titulo else ""
    estado = _RESULTADOS.get(_sin_tildes(titulo_txt))
    if estado is None:
        if not titulo_txt and not re.search(r'id="heading\d+"', bloque):
            # Página respondió pero sin resultado (p. ej. archivo rechazado).
            mensaje = _texto(bloque) or "sin contenido"
            raise FirmaPeruWebError(f"el validador no devolvió un resultado: {mensaje[:200]}")
        estado = "NO_VERIFICABLE"

    cabecera = bloque.split('id="heading1"', 1)[0]
    general = _items(cabecera)
    procesadas = re.search(r"Firmas procesadas \((\d+)\) - Firmas válidas \((\d+)\)", _texto(cabecera))

    firmas: list[dict[str, Any]] = []
    explicaciones: list[dict] = []
    for numero, cuerpo in re.findall(
        r'id="heading(\d+)"(.*?)(?=id="heading\d+"|\Z)', bloque, re.S
    ):
        titulos = [_texto(t) for t in re.findall(r'<h2 class="titulo_collapse[^"]*">(.*?)</h2>', cuerpo, re.S)]
        nombre = re.sub(r"^\d+\s*", "", titulos[0]).strip() if titulos else None
        datos = _items(cuerpo)
        estado_firma = _primero(datos, "Estado de la firma")
        raiz_en_tsl = _primero(datos, "Certificado raíz del firmante en TSL")
        notas = [
            n for n in (datos.get("Indicaciones del proceso de validación") or [])
        ] + [n for n in (datos.get("Notas del sello de tiempo (TSA)") or [])]
        desde = _primero(datos, "Validez desde")
        hasta = _primero(datos, "Validez hasta")
        errores = []
        advertencias = []
        firma = {
            # "(*) (**)" son llamadas a notas al pie de la página.
            "fecha": re.sub(r"\s*\(\*+\)", "", _primero(datos, "Fecha y hora") or "") or None,
            "sello_tiempo": _primero(datos, "Fecha y hora (TSA)"),
            "firmante": _primero(datos, "Firma digital generada por") or nombre,
            "raiz_en_tsl": bool(raiz_en_tsl) and _sin_tildes(raiz_en_tsl) == "si",
        }
        if estado_firma and _sin_tildes(estado_firma) not in {"valido"}:
            if "no valido" in _sin_tildes(estado_firma):
                errores.append(f"Firma Perú: estado de la firma {estado_firma}.")
            else:
                explicacion = _explicar_indeterminada(firma, desde, hasta)
                if explicacion:
                    explicaciones.append(explicacion)
                    advertencias.append(explicacion["corto"])
                    # La nota "(*) No se utilizó un servicio de sello de
                    # tiempo..." ya queda dicha en la advertencia corta.
                    notas = [n for n in notas if "sello de tiempo" not in _sin_tildes(n)]
                else:
                    advertencias.append(f"Firma Perú: estado de la firma {estado_firma}.")
        firmas.append({
            "numero": int(numero),
            "firmante": firma["firmante"],
            "estado": estado_firma,
            "fecha": firma["fecha"],
            "formato": _primero(datos, "Formato y nivel"),
            "algoritmo": _primero(datos, "Algoritmo de firma y resumen"),
            "emisor": None,
            "cadena": datos.get("Ruta de certificación") or [],
            "raiz_en_tsl": (_sin_tildes(raiz_en_tsl) == "si") if raiz_en_tsl else None,
            "sello_tiempo": firma["sello_tiempo"],
            "vigencia": f"{desde} – {hasta}" if desde or hasta else None,
            "errores": errores,
            "advertencias": advertencias,
            "notas": notas,
        })

    resumen_partes = []
    if procesadas:
        resumen_partes.append(f"{procesadas.group(2)} de {procesadas.group(1)} firma(s) válida(s).")
    resumen_partes.extend(general.get("Integridad") or [])

    observaciones = general.get("Observaciones") or []
    # Con una explicación concreta, sobra la lista genérica de "posibles
    # causas" de la página, que confunde más de lo que aclara.
    if estado == "INDETERMINADA" and explicaciones:
        observaciones = []

    return {
        "estado": estado,
        "fuente": "FIRMA_PERU_WEB",
        "resumen": " ".join(resumen_partes) or titulo_txt,
        "firmas": firmas,
        "observaciones": observaciones,
        "detalle": {
            "result": titulo_txt,
            "validationDate": _primero(general, "Fecha de validación"),
        },
        "explicacion": _unir_explicaciones(explicaciones),
    }


def _unir_explicaciones(explicaciones: list[dict]) -> dict | None:
    """Una sola explicación para la tarjeta aunque haya varias firmas en el
    mismo caso (se juntan los «por qué» sin repetir frases)."""
    if not explicaciones:
        return None
    unida = {k: [] for k in ("porque", "bien", "que_hacer")}
    for e in explicaciones:
        for clave in unida:
            for frase in e[clave]:
                if frase not in unida[clave]:
                    unida[clave].append(frase)
    return unida

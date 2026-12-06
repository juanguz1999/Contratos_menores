"""Sugerencias de proveedores a partir de adjudicaciones del SEACE.

Para un expediente, busca en línea en la API OCDS del OECE
(contratacionesabiertas.oece.gob.pe) los procesos adjudicados cuyo objeto se
parece al del requerimiento (p. ej. "licenciamiento de Microsoft Copilot") y
sugiere a los proveedores que los ganaron.

No se descarga ni se guarda ninguna base del SEACE: las páginas de la API se
recorren en memoria y solo se guarda el resultado final (la lista corta de
proveedores sugeridos con su antecedente) en cm.SugerenciaSeace.

El buscador del portal del OECE permite consultar por palabras clave y año.
Se consultan términos distintivos del objeto, se filtran resultados y solo se
descargan los registros completos de los candidatos pertinentes. La búsqueda
corre en segundo plano y tiene un límite de tiempo.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import unicodedata
from datetime import date, datetime, timedelta
from typing import Any, Optional

import httpx
from sqlalchemy import select

from app.config import cfg

logger = logging.getLogger(__name__)

API_RELEASES = "https://contratacionesabiertas.oece.gob.pe/api/v1/releases"
API_BUSQUEDA = "https://contratacionesabiertas.oece.gob.pe/api/v1/search"
API_REGISTRO = "https://contratacionesabiertas.oece.gob.pe/api/v1/record/{ocid}"
URL_PROCESO = "https://contratacionesabiertas.oece.gob.pe/proceso/{ocid}"
URL_PROVEEDOR = "https://contratacionesabiertas.oece.gob.pe/proveedor/{id}"

CATEGORIAS = ("services", "goods")
MAX_PROVEEDORES = 15
MAX_ANTECEDENTES = 3
MAX_SEGUNDOS_OECE = 22

# Palabras que no distinguen un objeto de otro (para los términos sin IA).
_VACIAS = set(
    """
    servicio servicios contratacion adquisicion compra suministro bienes bien para
    del de la las los el en con por una uno sus que segun como sobre entre hasta
    desde otros otras otro otra todo toda todos todas cada mas menos tipo marca
    unidad unidades item items requerimiento amsac activos mineros sac anual
    mensual periodo plazo meses dias año años nivel general varios diversos
    """.split()
)

# Términos frecuentes en muchos contratos que no acreditan por sí solos que
# una adjudicación corresponda al objeto buscado.
_ANCLAS_VACIAS = _VACIAS | {
    "operacion", "operativo", "sistema", "sistemas", "mantenimiento",
    "gestion", "ejecucion", "integral", "tecnico", "tecnica", "temporal",
}

# Búsquedas en curso en este proceso: {expediente_id: tarea}, y su avance.
_tareas: dict[int, asyncio.Task] = {}
_avance: dict[int, dict[str, int]] = {}
_loop: Optional[asyncio.AbstractEventLoop] = None


def registrar_loop(loop: asyncio.AbstractEventLoop) -> None:
    """Guarda el loop de la aplicación (startup) para poder lanzar búsquedas
    desde rutas síncronas, que corren en otro hilo."""
    global _loop
    _loop = loop


# ------------------------------------------------------------------
# Texto y términos de búsqueda
# ------------------------------------------------------------------

def normalizar(texto: Optional[str]) -> str:
    texto = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", texto.lower()).strip()


def _terminos_sin_ia(objeto: str, detalles: list[str]) -> list[str]:
    palabras: list[str] = []
    for palabra in re.findall(r"[a-z0-9]+", normalizar(" ".join([objeto, *detalles]))):
        if len(palabra) >= 4 and palabra not in _VACIAS and not palabra.isdigit() and palabra not in palabras:
            palabras.append(palabra)
    return palabras[:8]


def _limpiar_terminos(terminos: Any, excluir: list[str]) -> list[str]:
    limpios: list[str] = []
    if not isinstance(terminos, list):
        return limpios
    for termino in terminos:
        t = normalizar(str(termino))
        if 3 <= len(t) <= 60 and t not in _VACIAS and "amsac" not in t and t not in limpios and t not in excluir:
            limpios.append(t)
    return limpios[:8]


async def terminos_busqueda(objeto: str, detalles: list[str]) -> tuple[list[str], list[str], bool]:
    """Términos con los que se buscará en el SEACE: (específicos, amplios, con_ia).

    Con IA (Groq) se piden dos niveles: los específicos del objeto y sus
    variantes comerciales ("copilot", "microsoft 365") y los del rubro
    relacionado ("inteligencia artificial", "licencias de software"), para
    sugerir proveedores del mismo rubro aunque nadie haya vendido exactamente
    lo mismo. Sin IA solo hay específicos (las palabras significativas del
    objeto) y se exige que coincidan al menos dos (ver `_coincidencias`)."""
    from app.integrations import groq_ai

    texto = (objeto or "").strip()
    if detalles:
        texto += "\nÍtems:\n" + "\n".join(f"- {d}" for d in detalles[:15])
    respuesta = await groq_ai._llamar_groq(
        "Eres analista de compras públicas del Perú. A partir del objeto de un "
        "requerimiento, propones términos para encontrar en el SEACE procesos "
        "adjudicados a proveedores que podrían venderlo. Responde solo JSON: "
        '{"especificos": ["..."], "amplios": ["..."]}. Todos los términos en '
        "minúsculas, de 1 a 3 palabras, tal como aparecerían en la descripción "
        "de un proceso, sin el nombre de la entidad que compra (AMSAC).\n"
        "- especificos (4 a 8): el producto o servicio exacto, su familia "
        "comercial y sinónimos usuales (ej.: licencias de Microsoft Copilot -> "
        "copilot, microsoft 365, office 365, licencias microsoft, suscripcion "
        "microsoft; fumigación -> fumigacion, desinsectacion, desratizacion).\n"
        "- amplios (3 a 6): el rubro relacionado, para hallar proveedores del "
        "mismo giro aunque no hayan vendido exactamente lo mismo (ej.: para "
        "Copilot -> inteligencia artificial, agente de ia, asistente virtual, "
        "licencias de software, software de productividad; para fumigación -> "
        "control de plagas, saneamiento ambiental). Deben seguir siendo del "
        "rubro: nunca palabras sueltas genéricas como servicio, contratación, "
        "adquisición, mantenimiento, licencias, software o tecnología.",
        texto[:3000],
        # Holgado: el modelo principal razona antes de responder y esos
        # tokens cuentan; con poco margen devuelve JSON vacío (error 400).
        max_tokens=2000,
        temperature=0.1,
    )
    resultado = respuesta.get("resultado") or {}
    especificos = _limpiar_terminos(resultado.get("especificos") or resultado.get("terminos"), [])
    if especificos:
        return especificos, _limpiar_terminos(resultado.get("amplios"), especificos), True
    if respuesta.get("error"):
        logger.info("[SEACE] Términos sin IA: %s", respuesta.get("error"))
    return _terminos_sin_ia(objeto, detalles), [], False


def _patrones(terminos: list[str]) -> list[tuple[str, re.Pattern]]:
    """Cada término como patrón de palabras completas, en orden y con hasta 3
    palabras intermedias: "licencias microsoft" encuentra "licencias de
    software microsoft"."""
    patrones = []
    for termino in terminos:
        palabras = [re.escape(p) for p in termino.split()]
        patrones.append((termino, re.compile(
            r"\b" + r"(?:\W+\w+){0,3}?\W+".join(palabras) + r"\b"
        )))
    return patrones


# Nivel de parecido de un proceso con el requerimiento.
SIMILAR = 2      # coincide con un término específico ("Mismo objeto")
RELACIONADO = 1  # solo con un término amplio ("Rubro relacionado")


def _criterio(especificos: list[str], amplios: list[str], con_ia: bool,
             objeto: str = "") -> dict[str, Any]:
    anclas = {
        palabra for palabra in re.findall(r"[a-z0-9]+", normalizar(objeto))
        if len(palabra) >= 4 and palabra not in _ANCLAS_VACIAS and not palabra.isdigit()
    }
    return {
        "especificos": _patrones(especificos), "amplios": _patrones(amplios),
        "con_ia": con_ia, "anclas": anclas,
    }


def _coincidencias(texto: str, criterio: dict[str, Any]) -> tuple[int, list[str]]:
    """(nivel, términos encontrados); nivel 0 si el proceso no se parece."""
    anclas = criterio.get("anclas") or set()
    palabras = set(re.findall(r"[a-z0-9]+", texto))
    comunes = anclas & palabras
    especificos = criterio["especificos"]
    encontrados = [t for t, patron in especificos if patron.search(texto)]
    minimo = 1 if criterio["con_ia"] else min(2, len(especificos))
    # Una palabra distintiva del propio objeto (p. ej. «antispam») basta.
    # Las frases genéricas generadas por IA siguen exigiendo más contexto.
    especifico_del_objeto = any(
        set(termino.split()) & comunes for termino in encontrados
    )
    if encontrados and (len(encontrados) >= minimo or especifico_del_objeto) and (
        not anclas or especifico_del_objeto or len(comunes) >= min(3, len(anclas))
    ):
        return SIMILAR, encontrados
    amplios = [t for t, patron in criterio["amplios"] if patron.search(texto)]
    if amplios and (not anclas or len(comunes) >= min(3 if len(anclas) >= 5 else 2, len(anclas))):
        return RELACIONADO, amplios
    return 0, []


# ------------------------------------------------------------------
# Recorrido de la API OCDS
# ------------------------------------------------------------------

def _semanas(meses: int) -> list[tuple[str, str]]:
    hoy = date.today()
    inicio = hoy - timedelta(days=round(meses * 30.5))
    ventanas = []
    while inicio <= hoy:
        fin = min(inicio + timedelta(days=6), hoy)
        ventanas.append((inicio.isoformat(), fin.isoformat()))
        inicio = fin + timedelta(days=1)
    return ventanas


def _ruc_de(proveedor_id: Optional[str]) -> Optional[str]:
    coincidencia = re.search(r"PE-RUC-(\d{11})$", proveedor_id or "")
    return coincidencia.group(1) if coincidencia else None


def _ruc_proveedor(proveedor: dict[str, Any], partes: list[dict[str, Any]]) -> Optional[str]:
    """Obtiene el RUC declarado por el OECE, sin atribuir el de un consorciado."""
    identificadores = [proveedor.get("id"), proveedor.get("identifier")]
    for parte in partes:
        if parte.get("id") != proveedor.get("id") or not proveedor.get("id"):
            continue
        identificadores.append(parte.get("identifier"))
        identificadores.extend(parte.get("additionalIdentifiers") or [])
    for identificador in identificadores:
        if isinstance(identificador, dict):
            esquema = str(identificador.get("scheme") or "").upper()
            valor = str(identificador.get("id") or "")
            if esquema in {"PE-RUC", "RUC"} and re.fullmatch(r"\d{11}", valor):
                return valor
            identificador = valor
        ruc = _ruc_de(str(identificador or ""))
        if ruc:
            return ruc
    return None


def _contratos_firmados(entrega: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Relaciona cada adjudicación solo con contratos efectivamente firmados."""
    contratos: dict[str, dict[str, Any]] = {}
    for contrato in entrega.get("contracts") or []:
        adjudicacion_id = contrato.get("awardID")
        estado = (contrato.get("status") or "").lower()
        firmado = bool(contrato.get("dateSigned"))
        if adjudicacion_id is None or not (
            estado in {"active", "terminated"}
            or (firmado and estado not in {"pending", "cancelled"})
        ):
            continue
        contratos[str(adjudicacion_id)] = contrato
    return contratos


async def _recorrer_ventana(
    cliente: httpx.AsyncClient,
    semaforo: asyncio.Semaphore,
    categoria: str,
    desde: str,
    hasta: str,
    criterio: dict[str, Any],
    hallazgos: dict[tuple[str, str], dict[str, Any]],
    avance: dict[str, int],
) -> None:
    url: Optional[str] = (
        f"{API_RELEASES}?size=100&mainProcurementCategory={categoria}"
        f"&startDate={desde}&endDate={hasta}"
    )
    while url:
        datos = None
        for intento in range(3):
            async with semaforo:
                try:
                    respuesta = await cliente.get(url)
                except httpx.HTTPError:
                    respuesta = None
            if respuesta is not None and respuesta.status_code == 200:
                datos = respuesta.json()
                break
            if respuesta is not None and respuesta.status_code == 404:
                # Más allá de la página 500 la API responde 404.
                return
            await asyncio.sleep(1 + intento * 2)
        if datos is None:
            avance["errores"] += 1
            logger.warning("[SEACE] No se pudo leer %s", url)
            return
        avance["paginas"] += 1
        for entrega in datos.get("releases") or []:
            avance["entregas"] += 1
            contratos = _contratos_firmados(entrega)
            adjudicaciones = entrega.get("awards") or []
            if not adjudicaciones or not contratos:
                continue
            licitacion = entrega.get("tender") or {}
            texto = normalizar(" ".join(
                [licitacion.get("title") or "", licitacion.get("description") or ""]
                + [i.get("description") or "" for i in licitacion.get("items") or []]
            ))
            nivel, terminos = _coincidencias(texto, criterio)
            if not nivel:
                continue
            for adjudicacion in adjudicaciones:
                if (adjudicacion.get("status") or "") in {"cancelled", "unsuccessful"}:
                    continue
                contrato = contratos.get(str(adjudicacion.get("id")))
                if not contrato:
                    continue
                clave = (entrega.get("ocid") or "", str(adjudicacion.get("id") or ""))
                valor = contrato.get("value") or adjudicacion.get("value") or {}
                hallazgos[clave] = {
                    "ocid": entrega.get("ocid"),
                    "entidad": (entrega.get("buyer") or {}).get("name"),
                    "descripcion": (licitacion.get("description") or licitacion.get("title") or "")[:300],
                    "nomenclatura": licitacion.get("title"),
                    "fecha": (contrato.get("dateSigned") or adjudicacion.get("date") or "")[:10] or None,
                    "monto": valor.get("amount"),
                    "moneda": valor.get("currency"),
                    "nivel": nivel,
                    "terminos": terminos,
                    "proveedores": [
                        {"id": p.get("id"), "nombre": p.get("name"),
                         "ruc": _ruc_proveedor(p, entrega.get("parties") or [])}
                        for p in adjudicacion.get("suppliers") or []
                    ],
                }
        url = (datos.get("links") or {}).get("next")


def _agrupar_por_proveedor(hallazgos: dict[tuple[str, str], dict[str, Any]]) -> list[dict[str, Any]]:
    proveedores: dict[str, dict[str, Any]] = {}
    for hallazgo in hallazgos.values():
        antecedente = {
            "ocid": hallazgo["ocid"],
            "url": URL_PROCESO.format(ocid=hallazgo["ocid"]),
            "entidad": hallazgo["entidad"],
            "descripcion": hallazgo["descripcion"],
            "nomenclatura": hallazgo["nomenclatura"],
            "fecha": hallazgo["fecha"],
            "monto": hallazgo["monto"],
            "moneda": hallazgo["moneda"],
            "nivel": hallazgo["nivel"],
            "terminos": hallazgo["terminos"],
        }
        for proveedor in hallazgo["proveedores"]:
            clave = proveedor["id"] or normalizar(proveedor["nombre"])
            if not clave:
                continue
            fila = proveedores.setdefault(clave, {
                "ruc": proveedor.get("ruc") or _ruc_de(proveedor["id"]),
                "codigo_oece": proveedor.get("id") if not (proveedor.get("ruc") or _ruc_de(proveedor["id"])) else None,
                "nombre": proveedor["nombre"],
                "url": URL_PROVEEDOR.format(id=proveedor["id"]) if proveedor["id"] else None,
                "nivel": 0,
                "adjudicaciones": 0,
                "puntaje": 0,
                "fecha_ultimo_contrato": None,
                "monto_pen": 0.0,
                "antecedentes": [],
            })
            fila["nivel"] = max(fila["nivel"], hallazgo["nivel"])
            fila["adjudicaciones"] += 1
            fila["puntaje"] = max(fila["puntaje"], len(hallazgo["terminos"]))
            if hallazgo["fecha"] and (not fila["fecha_ultimo_contrato"] or hallazgo["fecha"] > fila["fecha_ultimo_contrato"]):
                fila["fecha_ultimo_contrato"] = hallazgo["fecha"]
            if hallazgo["moneda"] == "PEN" and isinstance(hallazgo["monto"], (int, float)):
                fila["monto_pen"] += float(hallazgo["monto"])
            fila["antecedentes"].append(antecedente)
    # Primero los contratos más recientes; la afinidad y el RUC desempatan.
    resultado = sorted(
        proveedores.values(),
        key=lambda p: (p["fecha_ultimo_contrato"] or "", p["nivel"], p["ruc"] is not None,
                       p["puntaje"], p["adjudicaciones"], p["monto_pen"]),
        reverse=True,
    )[:MAX_PROVEEDORES]
    for fila in resultado:
        fila["antecedentes"] = sorted(
            fila["antecedentes"], key=lambda a: (a["nivel"], a["fecha"] or ""), reverse=True
        )[:MAX_ANTECEDENTES]
    return resultado


def _consultas_busqueda(especificos: list[str], amplios: list[str], anclas: set[str],
                       objeto: str) -> list[str]:
    """Combina frases precisas y términos de cobertura sin repetir consultas."""
    consultas: list[str] = []

    def agregar(termino: str) -> None:
        termino = normalizar(termino)
        if termino and termino not in consultas:
            consultas.append(termino)

    frases = [t for t in especificos if set(t.split()) & anclas]
    for termino in frases[:3]:
        agregar(termino)
    palabras = re.findall(r"[a-z0-9]+", normalizar(objeto))
    pares = [f"{a} {b}" for a, b in zip(palabras, palabras[1:]) if a in anclas and b in anclas]
    if pares:
        agregar(max(pares, key=lambda p: sum(map(len, p.split()))))
    for palabra in sorted(anclas, key=len, reverse=True)[:2]:
        agregar(palabra)
    if amplios:
        agregar(amplios[0])
    for termino in especificos:
        if len(consultas) >= 7:
            break
        agregar(termino)
    return consultas[:7]


async def buscar_proveedores(
    especificos: list[str], amplios: list[str], con_ia: bool, meses: int,
    avance: dict[str, int], objeto: str = "",
) -> list[dict[str, Any]]:
    criterio = _criterio(especificos, amplios, con_ia, objeto)
    hallazgos: dict[tuple[str, str], dict[str, Any]] = {}
    anclas = criterio["anclas"]
    consultas = _consultas_busqueda(especificos, amplios, anclas, objeto)
    inicio = date.today() - timedelta(days=round(meses * 30.5))
    anios = range(date.today().year, inicio.year - 1, -1)
    avance["limite_segundos"] = MAX_SEGUNDOS_OECE
    avance["consultas"] = (len(consultas) + min(3, len(consultas))) * len(anios)
    cabeceras = {
        "User-Agent": "ContratosMenores/1.0 (+https://amsac.pe)",
        "Accept": "application/json",
        "Referer": "https://contratacionesabiertas.oece.gob.pe/",
    }
    async with httpx.AsyncClient(timeout=8, headers=cabeceras, follow_redirects=True) as cliente:
        semaforo = asyncio.Semaphore(8)

        async def buscar(termino: str, anio: int, pagina: int) -> list[dict[str, Any]]:
            try:
                async with semaforo:
                    respuesta = await cliente.get(API_BUSQUEDA, params={
                        "search": termino, "year": anio, "has_awards": "true",
                        "page": pagina, "paginateBy": 30, "format": "json",
                    })
                respuesta.raise_for_status()
                avance["paginas"] += 1
                return respuesta.json().get("results") or []
            except (httpx.HTTPError, ValueError):
                avance["errores"] += 1
                return []

        async def completar() -> None:
            lotes = await asyncio.gather(*(
                buscar(termino, anio, pagina)
                for posicion, termino in enumerate(consultas)
                for anio in anios
                for pagina in ((1, 2) if posicion < 3 else (1,))
            ))
            candidatos: dict[str, tuple[int, str]] = {}
            for lote in lotes:
                for fila in lote:
                    entrega = fila.get("compiledRelease") or {}
                    ocid = entrega.get("ocid")
                    periodo = ((entrega.get("dataSegmentation") or {}).get("id") or "")[:7]
                    if not ocid or periodo < inicio.strftime("%Y-%m"):
                        continue
                    licitacion = entrega.get("tender") or {}
                    texto = normalizar(" ".join((licitacion.get("description") or "", licitacion.get("title") or "")))
                    nivel, terminos = _coincidencias(texto, criterio)
                    if nivel:
                        candidatos[ocid] = (nivel * 10 + len(terminos), periodo)
            avance["entregas"] = sum(map(len, lotes))
            ordenados = sorted(candidatos, key=lambda x: candidatos[x], reverse=True)[:45]

            async def detalle(ocid: str) -> None:
                try:
                    async with semaforo:
                        respuesta = await cliente.get(API_REGISTRO.format(ocid=ocid))
                    respuesta.raise_for_status()
                    registros = respuesta.json().get("records") or []
                    entrega = (registros[0].get("compiledRelease") or {}) if registros else {}
                    contratos = _contratos_firmados(entrega)
                    if not contratos:
                        return
                    licitacion = entrega.get("tender") or {}
                    texto = normalizar(" ".join([
                        licitacion.get("title") or "", licitacion.get("description") or "",
                    ] + [i.get("description") or "" for i in licitacion.get("items") or []]))
                    nivel, terminos = _coincidencias(texto, criterio)
                    if not nivel:
                        return
                    for adjudicacion in entrega.get("awards") or []:
                        if not adjudicacion.get("suppliers") or adjudicacion.get("status") in {"cancelled", "unsuccessful"}:
                            continue
                        contrato = contratos.get(str(adjudicacion.get("id")))
                        if not contrato:
                            continue
                        valor = contrato.get("value") or adjudicacion.get("value") or {}
                        hallazgos[(ocid, str(adjudicacion.get("id") or ""))] = {
                            "ocid": ocid, "entidad": (entrega.get("buyer") or {}).get("name"),
                            "descripcion": (licitacion.get("description") or licitacion.get("title") or "")[:300],
                            "nomenclatura": licitacion.get("title"),
                            "fecha": (contrato.get("dateSigned") or adjudicacion.get("date") or "")[:10] or None,
                            "monto": valor.get("amount"), "moneda": valor.get("currency"),
                            "nivel": nivel, "terminos": terminos,
                            "proveedores": [
                                {"id": p.get("id"), "nombre": p.get("name"),
                                 "ruc": _ruc_proveedor(p, entrega.get("parties") or [])}
                                for p in adjudicacion.get("suppliers") or []
                            ],
                        }
                except (httpx.HTTPError, ValueError):
                    avance["errores"] += 1

            await asyncio.gather(*(detalle(ocid) for ocid in ordenados))

        try:
            await asyncio.wait_for(completar(), timeout=MAX_SEGUNDOS_OECE)
        except asyncio.TimeoutError:
            avance["tiempo_agotado"] = 1
    return _agrupar_por_proveedor(hallazgos)


# ------------------------------------------------------------------
# Ejecución en segundo plano por expediente
# ------------------------------------------------------------------

def _guardar(expediente_id: int, **campos: Any) -> None:
    from app.db import Session as AppSession
    from app.models import SugerenciaSeace

    sesion = AppSession()
    try:
        fila = sesion.scalar(select(SugerenciaSeace).where(SugerenciaSeace.expediente_id == expediente_id))
        if fila is None:
            fila = SugerenciaSeace(expediente_id=expediente_id)
            sesion.add(fila)
        for nombre, valor in campos.items():
            setattr(fila, nombre, valor)
        sesion.commit()
    finally:
        sesion.close()


def _texto_requerimiento(expediente_id: int) -> tuple[str, list[str]]:
    from app.db import Session as AppSession
    from app.integrations.erp import get_requirement_detail
    from app.models import Expediente

    sesion = AppSession()
    try:
        expediente = sesion.get(Expediente, expediente_id)
        if expediente is None:
            return "", []
        numero, compania = expediente.requisicion_numero, expediente.compania_socio
    finally:
        sesion.close()
    detalle = get_requirement_detail(numero, compania) or {}
    objeto = detalle.get("objeto") or ""
    if objeto == "Requerimiento sin descripción":
        objeto = ""
    detalles = [d["descripcion"] for d in detalle.get("detalles") or [] if d.get("descripcion")]
    return objeto, detalles


async def _ejecutar(expediente_id: int, meses_elegidos: Optional[int] = None) -> None:
    settings = cfg()
    avance = _avance.setdefault(expediente_id, {})
    avance.update(paginas=0, entregas=0, errores=0, ventanas=0, ventanas_listas=0)
    await asyncio.to_thread(
        _guardar, expediente_id, estado="PROCESANDO", fecha_inicio=datetime.now(),
        fecha_fin=None, mensaje=None,
    )
    try:
        objeto, detalles = await asyncio.to_thread(_texto_requerimiento, expediente_id)
        if not objeto and not detalles:
            await asyncio.to_thread(
                _guardar, expediente_id, estado="ERROR", fecha_fin=datetime.now(),
                mensaje="El requerimiento no tiene descripción en el ERP para buscar similares.",
            )
            return
        try:
            terminos, amplios, con_ia = await asyncio.wait_for(
                terminos_busqueda(objeto, detalles), timeout=5
            )
        except asyncio.TimeoutError:
            terminos, amplios, con_ia = _terminos_sin_ia(objeto, detalles), [], False
        if not terminos:
            await asyncio.to_thread(
                _guardar, expediente_id, estado="ERROR", fecha_fin=datetime.now(),
                mensaje="No se pudieron obtener términos de búsqueda del objeto del requerimiento.",
            )
            return
        await asyncio.to_thread(
            _guardar, expediente_id, terminos=", ".join(terminos + amplios)[:500]
        )
        meses = max(1, min(12, meses_elegidos or settings.seace_sugerencias_meses))
        proveedores = await buscar_proveedores(terminos, amplios, con_ia, meses, avance, objeto)
        resultado = {
            "version_busqueda": 4,
            "proveedores": proveedores,
            "terminos": terminos,
            "terminos_amplios": amplios,
            "con_ia": con_ia,
            "meses": meses,
            "paginas": avance["paginas"],
            "entregas": avance["entregas"],
            "errores": avance["errores"],
            "busqueda_limitada": True,
            "tiempo_agotado": bool(avance.get("tiempo_agotado")),
        }
        await asyncio.to_thread(
            _guardar, expediente_id, estado="LISTO", fecha_fin=datetime.now(),
            resultado_json=json.dumps(resultado, ensure_ascii=False),
            mensaje=(
                f"{avance['errores']} consultas al OECE fallaron; el resultado puede estar incompleto."
                if avance["errores"] else None
            ),
        )
        logger.info(
            "[SEACE] Expediente %s: %s proveedores sugeridos (%s páginas, términos: %s)",
            expediente_id, len(proveedores), avance["paginas"], terminos + amplios,
        )
    except asyncio.CancelledError:
        await asyncio.to_thread(
            _guardar, expediente_id, estado="ERROR", fecha_fin=datetime.now(),
            mensaje="La búsqueda se interrumpió (reinicio del servidor). Vuelva a buscar.",
        )
        raise
    except Exception:
        logger.exception("[SEACE] Falló la búsqueda del expediente %s", expediente_id)
        await asyncio.to_thread(
            _guardar, expediente_id, estado="ERROR", fecha_fin=datetime.now(),
            mensaje="No se pudo completar la búsqueda en el OECE. Intente nuevamente más tarde.",
        )
    finally:
        _tareas.pop(expediente_id, None)


def en_curso(expediente_id: int) -> bool:
    tarea = _tareas.get(expediente_id)
    return tarea is not None and not tarea.done()


def avance(expediente_id: int) -> dict[str, int]:
    return dict(_avance.get(expediente_id) or {})


def lanzar(expediente_id: int, meses: Optional[int] = None) -> bool:
    """Inicia la búsqueda en segundo plano si no hay otra en curso.

    Se puede llamar desde una ruta async (usa el loop actual) o desde una
    síncrona (usa el loop registrado al arrancar). Devuelve True si se lanzó."""
    if not cfg().seace_sugerencias_activo or en_curso(expediente_id):
        return False
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop is not None:
        _tareas[expediente_id] = loop.create_task(_ejecutar(expediente_id, meses))
        return True
    if _loop is None or _loop.is_closed():
        logger.warning("[SEACE] No hay loop registrado para lanzar la búsqueda.")
        return False

    def _crear() -> None:
        if not en_curso(expediente_id):
            _tareas[expediente_id] = _loop.create_task(_ejecutar(expediente_id, meses))

    _loop.call_soon_threadsafe(_crear)
    return True


def cancelar_todas() -> None:
    for tarea in list(_tareas.values()):
        tarea.cancel()

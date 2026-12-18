"""Áreas usuarias vigentes de Spring y equivalencias de nombres históricos.

Los formularios usan las áreas con personal activo del ERP. Las equivalencias
se conservan para comparar documentos anteriores con requerimientos actuales.
"""

import unicodedata
from typing import Optional

# (nombre histórico, sigla, sinónimos) para comparar documentos anteriores.
_AREAS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("Departamento de Tecnologías de la Información y Comunicaciones", "DTIC",
     ("Departamento de TI y Comunicaciones",)),
    ("Gerencia de Inversión Privada", "GIP", ()),
    ("Gerencia de Administración y Finanzas", "GAF", ()),
    ("Gerencia Legal", "", ()),
    ("Gerencia General", "GG", ()),
    ("Imagen Corporativa", "", ("Imagen Institucional",)),
    ("Oficina de Planeamiento y Presupuesto", "OPP", ()),
    ("Área de Seguridad, Salud Ocupacional y Medio Ambiente", "SSOMA", ()),
    ("Gerencia de Operaciones", "", ()),
    ("Departamento de Administración y Logística", "", ()),
    ("Departamento de Post Cierre y Mantenimiento", "", ()),
    ("Departamento de Ingeniería y Proyectos", "", ()),
    ("Departamento de Gestión de Obras", "", ()),
    ("Oficina de Gestión Humana", "", ()),
    ("Oficina de Control Institucional", "OCI", ()),
    ("Relaciones Comunitarias", "", ("Supervisor de Relaciones Comunitarias",)),
    ("Contabilidad", "", ()),
)


def normalizar(texto: Optional[str]) -> str:
    """Minúsculas, sin tildes y con espacios simples (para comparar)."""
    base = unicodedata.normalize("NFD", str(texto or ""))
    base = "".join(ch for ch in base if unicodedata.category(ch) != "Mn")
    return " ".join(base.lower().split())


def nombre_visible(texto: Optional[str]) -> str:
    """Expande una sigla conocida para mostrarla en documentos."""
    valor = str(texto or "").strip()
    return _INDICE.get(normalizar(valor), valor)


# Texto normalizado (nombre, sigla o sinónimo) -> nombre oficial.
_INDICE: dict[str, str] = {}
for _nombre, _sigla, _sinonimos in _AREAS:
    for _clave in (_nombre, _sigla, *_sinonimos):
        if _clave:
            _INDICE.setdefault(normalizar(_clave), _nombre)


def _vigentes() -> list[tuple[str, str]]:
    """Áreas con personal activo en Spring; la consulta se conserva en caché."""
    from app.services.catalogo_areas_spring import obtener

    return obtener()


def area_usuario(dni: Optional[str] = None) -> Optional[str]:
    """Área activa del usuario vinculada por DNI o correo en Spring."""
    from app.services.catalogo_areas_spring import area_de_usuario

    resolucion = area_de_usuario(dni or "")
    if not resolucion:
        return None
    nombre, _codigo = resolucion
    return canonica(nombre) or nombre


def nombres() -> list[str]:
    """Nombres de las áreas vigentes en Spring."""
    return [nombre for nombre, _codigo in _vigentes()]


def opciones() -> list[dict[str, str]]:
    """Opciones del ERP para los formularios de TDR/EETT."""
    items = [
        {"valor": nombre, "etiqueta": nombre}
        for nombre, _codigo in _vigentes()
    ]
    return sorted(items, key=lambda item: normalizar(item["etiqueta"]))


def canonica(texto: Optional[str]) -> Optional[str]:
    """Nombre vigente en Spring; admite sinónimos históricos equivalentes."""
    clave = normalizar(texto)
    if not clave:
        return None
    historica = _INDICE.get(clave)
    for nombre, _codigo in _vigentes():
        if normalizar(nombre) == clave:
            return nombre
        if historica and _INDICE.get(normalizar(nombre)) == historica:
            return nombre
    return None


def es_valida(texto: Optional[str]) -> bool:
    return canonica(texto) is not None


def misma_area(a: Optional[str], b: Optional[str]) -> bool:
    """True si dos textos de área se refieren a la misma área: primero por
    el catálogo (resuelve siglas y sinónimos) y, si alguno no está en él,
    comparando el texto normalizado."""
    na, nb = normalizar(a), normalizar(b)
    if not na or not nb:
        return False
    ca, cb = _INDICE.get(na), _INDICE.get(nb)
    if ca and cb:
        return ca == cb
    return na == nb


def equivalentes(texto: Optional[str]) -> set[str]:
    """Nombres y siglas que identifican la misma área en Spring y en TDR históricos."""
    base = normalizar(texto)
    if not base:
        return set()
    vigentes = _vigentes()
    nombres = {str(texto).strip()}
    for nombre, codigo in vigentes:
        if base in (normalizar(nombre), normalizar(codigo)):
            nombres.update((nombre, codigo))
            base = normalizar(nombre)
            break
    for nombre, sigla, sinonimos in _AREAS:
        if any(misma_area(base, valor) for valor in (nombre, sigla, *sinonimos) if valor):
            nombres.update(valor for valor in (nombre, sigla, *sinonimos) if valor)
    return nombres

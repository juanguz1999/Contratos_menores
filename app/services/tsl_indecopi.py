"""Lista de Servicios de Confianza (TSL) del Perú, publicada por INDECOPI.

La TSL es el registro oficial de las entidades de certificación acreditadas
(RENIEC, UANATACA, Camerfirma, Llama.pe, etc.) con sus certificados. Se usa
como conjunto de raíces de confianza para que la validación local de firmas
(`app.services.firma_digital`) pueda decir si un certificado proviene de una
certificadora acreditada, que es lo que diferencia "Firma íntegra" de
"Firma válida".

Se consulta EN LÍNEA (https://iofe.indecopi.gob.pe/TSL/tsl-pe.xml) y se
conserva solo en memoria durante `firma_tsl_cache_minutes`; no se guarda
nada en disco. Si INDECOPI no responde y no hay copia en memoria, la
validación sigue sin raíces (resultado "Íntegra" con aviso).
"""

from __future__ import annotations

import base64
import logging
import re
import threading
import time

import httpx
from asn1crypto import x509 as asn1_x509

from app.config import cfg

log = logging.getLogger(__name__)

_RE_CERT = re.compile(
    r"<(?:[\w\-]+:)?X509Certificate>\s*([A-Za-z0-9+/=\s]+?)\s*</(?:[\w\-]+:)?X509Certificate>"
)

_lock = threading.Lock()
# En memoria se guardan solo los BYTES (DER) de los certificados, no los
# objetos de asn1crypto: estos decodifican sus campos de forma perezosa y
# no son seguros entre hilos, así que dos validaciones simultáneas que
# compartieran los mismos objetos podían fallar con KeyError. Cada
# validación construye sus propios objetos con `certificados_tsl()`.
_memo: dict = {"hora": 0.0, "certificados": [], "error": None}


def _parsear(xml: str) -> list[bytes]:
    certificados: dict[str, bytes] = {}
    for bloque in _RE_CERT.findall(xml):
        try:
            der = base64.b64decode("".join(bloque.split()))
            cert = asn1_x509.Certificate.load(der)
            # Fuerza la decodificación de las extensiones que usa el
            # validador: un certificado ilegible se descarta aquí y no
            # rompe la validación después.
            cert.key_identifier, cert.authority_key_identifier, cert.subject.native
            certificados.setdefault(cert.sha256.hex(), der)
        except Exception:  # noqa: BLE001 - un certificado corrupto no invalida la lista
            continue
    return list(certificados.values())


def _cargar(ders: list[bytes]) -> list[asn1_x509.Certificate]:
    return [asn1_x509.Certificate.load(der) for der in ders]


def _consultar() -> list[bytes]:
    settings = cfg()
    with httpx.Client(timeout=settings.firma_tsl_timeout) as client:
        response = client.get(settings.firma_tsl_url)
    response.raise_for_status()
    if b"X509Certificate" not in response.content:
        raise ValueError("la respuesta no parece una TSL (sin certificados)")
    certificados = _parsear(response.text)
    if not certificados:
        raise ValueError("la TSL no contiene certificados legibles")
    return certificados


def certificados_tsl() -> tuple[list[asn1_x509.Certificate], str | None]:
    """Devuelve (certificados, error). `error` describe por qué no se pudo
    consultar en línea cuando la lista viene vacía o de la copia en memoria."""
    settings = cfg()
    if not settings.firma_tsl_enabled:
        return [], None

    with _lock:
        vigente = time.time() - _memo["hora"] < settings.firma_tsl_cache_minutes * 60
        if _memo["certificados"] and vigente:
            return _cargar(_memo["certificados"]), None

        try:
            certificados = _consultar()
        except Exception as error:  # noqa: BLE001 - se degrada a la copia en memoria
            detalle = f"{type(error).__name__}: {error}"
            log.warning("No se pudo consultar la TSL de INDECOPI: %s", detalle)
            if _memo["certificados"]:
                # Se reutiliza la última lista consultada y se reintenta en
                # la próxima validación.
                return _cargar(_memo["certificados"]), f"TSL de INDECOPI no disponible ({detalle}); se usó la última consulta en memoria."
            return [], f"TSL de INDECOPI no disponible ({detalle})."

        _memo.update({"hora": time.time(), "certificados": certificados, "error": None})
        log.info("TSL de INDECOPI consultada: %d certificados.", len(certificados))
        return _cargar(certificados), None

"""Validación de firmas digitales de los PDF de TDR / EETT firmados.

Niveles, con el mismo resultado normalizado (ver `validar_pdf`):

1. Validador Firma Perú (oficial, PCM), que verifica la cadena de confianza
   contra la TSL, revocación (CRL/OCSP) y sellos de tiempo:
   a. "Validador - servicio web" desplegado en la red interna de AMSAC, si
      está configurado (API documentado por PCM).
   b. Validador web público apps.firmaperu.gob.pe (ver
      `app.integrations.firmaperu_web`).
2. Validación local con pyHanko (siempre, y respaldo): verifica que el PDF tenga
   firmas, que la firma criptográfica sea correcta y que el documento no se
   haya modificado después de firmar. La confianza del certificado se
   evalúa contra la TSL de INDECOPI consultada en línea (ver
   `app.services.tsl_indecopi`); si la TSL no responde, queda "INTEGRA".

Estados normalizados (`estado`):
  SIN_FIRMA       el PDF no tiene firmas digitales
  VALIDA          firmas íntegras y de confianza (solo lo puede dar Firma
                  Perú o la validación local con raíces configuradas)
  INTEGRA         firmas íntegras; confianza no verificada (local sin raíces)
  INDETERMINADA   íntegras pero con dudas: certificado vencido, raíz fuera de
                  la TSL, no se pudo consultar revocación...
  NO_VALIDA       integridad comprometida (documento modificado tras firmar
                  o firma mal generada)
  NO_VERIFICABLE  no se pudo ejecutar la validación (error, servicio caído)
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx

from app.config import cfg

log = logging.getLogger(__name__)

# pyHanko escribe trazas completas en el log cada vez que no logra armar la
# cadena de confianza; aquí eso es lo esperado (sin raíces configuradas), y
# el resultado ya queda reflejado en `trusted`.
for _nombre in ("pyhanko", "pyhanko_certvalidator", "pyhanko.sign.validation"):
    logging.getLogger(_nombre).setLevel(logging.CRITICAL)

ESTADOS_BLOQUEANTES = {"SIN_FIRMA", "NO_VALIDA"}

ETIQUETAS = {
    "SIN_FIRMA": "Sin firma digital",
    "VALIDA": "Firma válida",
    "INTEGRA": "Firma íntegra (certificadora no comprobada)",
    "INDETERMINADA": "Firma indeterminada",
    "NO_VALIDA": "Firma NO válida",
    "NO_VERIFICABLE": "No se pudo verificar",
}


def _resultado(
    estado: str,
    fuente: str,
    resumen: str,
    firmas: list[dict[str, Any]] | None = None,
    observaciones: list[str] | None = None,
    detalle: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "estado": estado,
        "etiqueta": ETIQUETAS.get(estado, estado),
        "fuente": fuente,
        "resumen": resumen,
        "firmas": firmas or [],
        "observaciones": observaciones or [],
        "fecha_validacion": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        "detalle": detalle or {},
    }


def validar_pdf(raw: bytes, nombre_archivo: str = "documento.pdf") -> dict[str, Any]:
    """Valida las firmas de un PDF. Nunca lanza: ante cualquier error devuelve
    estado NO_VERIFICABLE para que el analista decida.

    1. Siempre corre la validación local. Si no encuentra firmas, se detiene.
       Una clasificación local de modificación se contrasta con Firma Perú:
       el análisis de revisiones de pyHanko puede marcar como sospechosa una
       firma posterior que el validador oficial reconoce como válida.
    2. El veredicto de confianza lo da Firma Perú: el servicio web interno
       (si está configurado) o, si no, el validador web público. Si ninguno
       responde, queda el resultado local (TSL INDECOPI).
    """
    settings = cfg()
    local = _validar_local(raw)
    if local["estado"] == "SIN_FIRMA":
        return local

    avisos: list[str] = []
    consultas = []
    if settings.firmaperu_validador_enabled and settings.firmaperu_validador_credential:
        consultas.append(("el validador Firma Perú (servicio interno)", lambda: _validar_firma_peru(raw, nombre_archivo)))
    if settings.firmaperu_web_enabled:
        consultas.append(("el validador web de Firma Perú", lambda: _validar_firma_peru_web(raw, nombre_archivo)))

    for nombre, consulta in consultas:
        try:
            oficial = consulta()
        except Exception as error:  # noqa: BLE001 - se prueba el siguiente nivel
            log.warning("%s no disponible: %s", nombre, error)
            avisos.append(f"No se pudo consultar {nombre} ({type(error).__name__}).")
            continue
        if oficial["estado"] == "NO_VERIFICABLE":
            avisos.append(f"{nombre.capitalize()} no devolvió un resultado reconocible.")
            continue
        if local["estado"] == "NO_VALIDA" and oficial["estado"] != "VALIDA":
            # No convertir un rechazo local de integridad en un estado apto
            # para continuar cuando el validador oficial no confirma validez.
            continue
        oficial["observaciones"] = avisos + oficial["observaciones"]
        return oficial

    if avisos:
        avisos.append("Se aplicó la validación local contra la TSL de INDECOPI.")
    local["observaciones"] = avisos + local["observaciones"]
    return local


def _validar_firma_peru_web(raw: bytes, nombre_archivo: str) -> dict[str, Any]:
    from app.integrations import firmaperu_web

    r = firmaperu_web.validar(raw, nombre_archivo)
    resultado = _resultado(r["estado"], r["fuente"], r["resumen"], r["firmas"], r["observaciones"], r["detalle"])
    resultado["explicacion"] = r.get("explicacion")
    return resultado


# ============================================================
# NIVEL 1: VALIDADOR FIRMA PERÚ (PCM)
# ============================================================

_MAPA_RESULTADO_FP = {
    "RESULTADO VÁLIDO": "VALIDA",
    "RESULTADO VALIDO": "VALIDA",
    "RESULTADO INDETERMINADO": "INDETERMINADA",
    "RESULTADO NO VÁLIDO": "NO_VALIDA",
    "RESULTADO NO VALIDO": "NO_VALIDA",
    "SIN FIRMAS DIGITALES": "SIN_FIRMA",
}


def _validar_firma_peru(raw: bytes, nombre_archivo: str) -> dict[str, Any]:
    settings = cfg()
    url = f"{settings.firmaperu_validador_url.rstrip('/')}/api/validation"

    with httpx.Client(timeout=settings.firmaperu_validador_timeout) as client:
        response = client.post(
            url,
            data={
                "param": json.dumps({"documentExtension": "pdf"}),
                "credential": settings.firmaperu_validador_credential,
            },
            files={"signed": (nombre_archivo, raw, "application/pdf")},
        )
    response.raise_for_status()
    payload = response.json()

    if payload.get("status") == "error" or payload.get("error_message"):
        raise RuntimeError(payload.get("error_message") or "respuesta de error del validador")

    resultado_fp = str(payload.get("result") or "").strip().upper()
    estado = _MAPA_RESULTADO_FP.get(resultado_fp, "NO_VERIFICABLE")

    firmas = []
    for item in payload.get("listSignatures") or []:
        firmas.append(
            {
                "numero": item.get("number"),
                "firmante": item.get("signer"),
                "estado": item.get("status"),
                "fecha": item.get("date"),
                "formato": item.get("format"),
                "algoritmo": item.get("signatureAlgorithm"),
                "emisor": item.get("issuerDN"),
                "cadena": item.get("chain") or [],
                "raiz_en_tsl": item.get("rootInTsl"),
                "sello_tiempo": item.get("tsaDate"),
                "vigencia": f"{item.get('notBeFore') or '?'} – {item.get('notAfter') or '?'}",
                "errores": item.get("errors") or [],
                "advertencias": item.get("warnings") or [],
                "notas": item.get("notes") or [],
            }
        )

    observaciones = list(payload.get("observations") or [])
    if payload.get("errorMessage"):
        observaciones.append(str(payload["errorMessage"]))

    resumen = (
        f"{payload.get('validSignatures', 0)} de {payload.get('signatures', 0)} firma(s) válida(s). "
        f"{payload.get('integrity') or ''}"
    ).strip()

    return _resultado(
        estado,
        "FIRMA_PERU",
        resumen,
        firmas,
        observaciones,
        {
            "result": payload.get("result"),
            "validationDate": payload.get("validationDate"),
            "trustedSignatures": payload.get("trustedSignatures"),
            "generatedBy": payload.get("generatedBy"),
        },
    )


# ============================================================
# NIVEL 2: VALIDACIÓN LOCAL (pyHanko)
# ============================================================

def _cargar_raices_confianza() -> tuple[list, list[str], str | None]:
    """Raíces de confianza: la TSL de INDECOPI consultada en línea más los
    certificados de la carpeta opcional. Devuelve (raíces, fuentes, aviso)."""
    settings = cfg()
    raices: list = []
    fuentes: list[str] = []

    from app.services import tsl_indecopi

    certificados_tsl, aviso = tsl_indecopi.certificados_tsl()
    if certificados_tsl:
        raices.extend(certificados_tsl)
        fuentes.append(f"TSL de INDECOPI ({len(certificados_tsl)} certificados de certificadoras acreditadas)")

    carpeta = Path(settings.firma_certificados_confianza_dir) if settings.firma_certificados_confianza_dir else None
    if carpeta and carpeta.is_dir():
        from pyhanko.keys import load_certs_from_pemder

        cantidad = 0
        for archivo in sorted(carpeta.iterdir()):
            if archivo.suffix.lower() in {".cer", ".crt", ".pem", ".der"}:
                try:
                    extra = load_certs_from_pemder([str(archivo)])
                    raices.extend(extra)
                    cantidad += len(extra)
                except Exception as error:  # noqa: BLE001
                    log.warning("No se pudo leer el certificado raíz %s: %s", archivo, error)
        if cantidad:
            fuentes.append(f"{cantidad} certificado(s) adicionales configurados")

    return raices, fuentes, aviso


def _nombre_cert(cert) -> str:
    try:
        return cert.subject.native.get("common_name") or cert.subject.human_friendly
    except Exception:  # noqa: BLE001
        return "Firmante desconocido"


def _emisor_cert(cert) -> str:
    """Emisor en forma corta: 'UANATACA CA1 2016 (UANATACA S.A., ES)' en vez
    del nombre distinguido completo con dirección postal."""
    try:
        datos = cert.issuer.native
        nombre = datos.get("common_name") or cert.issuer.human_friendly
        extras = [x for x in (datos.get("organization_name"), datos.get("country_name")) if x]
        return f"{nombre} ({', '.join(extras)})" if extras else nombre
    except Exception:  # noqa: BLE001
        return ""


_FORMATOS = {
    "ETSI.CAdES.detached": "PAdES (ETSI.CAdES.detached)",
    "adbe.pkcs7.detached": "PDF (adbe.pkcs7.detached)",
    "adbe.pkcs7.sha1": "PDF (adbe.pkcs7.sha1)",
    "ETSI.RFC3161": "Sello de tiempo (ETSI.RFC3161)",
}


def _formato_firma(firma) -> str | None:
    try:
        subfilter = str(firma.sig_object.get("/SubFilter") or "").lstrip("/")
    except Exception:  # noqa: BLE001
        return None
    return _FORMATOS.get(subfilter, subfilter or None)


def _validar_local(raw: bytes) -> dict[str, Any]:
    try:
        from io import BytesIO

        from pyhanko.pdf_utils.reader import PdfFileReader
        from pyhanko.sign.validation import validate_pdf_signature
        from pyhanko_certvalidator import ValidationContext
    except ImportError as error:
        return _resultado(
            "NO_VERIFICABLE", "LOCAL",
            f"La librería de validación no está instalada ({error}).",
        )

    try:
        reader = PdfFileReader(BytesIO(raw), strict=False)
        firmas_embebidas = list(reader.embedded_signatures)
    except Exception as error:  # noqa: BLE001
        return _resultado(
            "NO_VERIFICABLE", "LOCAL",
            f"No se pudo leer la estructura del PDF ({type(error).__name__}).",
        )

    if not firmas_embebidas:
        return _resultado(
            "SIN_FIRMA", "LOCAL",
            "El PDF no contiene ninguna firma digital.",
        )

    raices, fuentes_raices, aviso_tsl = _cargar_raices_confianza()
    contexto = ValidationContext(
        trust_roots=raices or None,
        allow_fetching=False,
        revocation_mode="soft-fail",
    )

    firmas: list[dict[str, Any]] = []
    observaciones: list[str] = []
    todas_integras = True
    todas_confiables = bool(raices)
    alguna_indeterminada = False

    for numero, firma in enumerate(firmas_embebidas, start=1):
        try:
            status = validate_pdf_signature(firma, signer_validation_context=contexto)
        except Exception as error:  # noqa: BLE001
            todas_integras = False
            firmas.append({
                "numero": numero,
                "firmante": "Desconocido",
                "estado": "ERROR",
                "errores": [f"No se pudo validar la firma: {type(error).__name__}: {error}"],
            })
            continue

        cert = status.signing_cert
        cubre_todo = str(getattr(status, "coverage", "")).endswith("ENTIRE_FILE")
        # Revisiones incrementales posteriores a la firma: pyHanko clasifica
        # los cambios. Agregar otra firma o rellenar formularios es
        # aceptable; cualquier otro cambio de contenido invalida el documento
        # (mismo criterio que "RESULTADO NO VÁLIDO" en Firma Perú).
        nivel_modificacion = str(getattr(status, "modification_level", "") or "")
        modificado = nivel_modificacion.endswith("OTHER") or getattr(status, "docmdp_ok", None) is False
        integra = bool(status.intact and status.valid) and not modificado

        errores: list[str] = []
        advertencias: list[str] = []
        notas: list[str] = []
        if not status.intact:
            errores.append("Los bytes firmados no coinciden: el documento fue alterado.")
        if not status.valid:
            errores.append("La firma criptográfica no corresponde al documento.")
        if modificado:
            errores.append("El contenido del documento fue modificado después de esta firma.")
        elif not cubre_todo:
            # Lo normal cuando firman varias personas en secuencia: cada
            # firma posterior es una revisión nueva del PDF. No es un
            # problema, solo contexto.
            restantes = len(firmas_embebidas) - numero
            notas.append(
                f"Después de esta firma se añadió {restantes} firma más."
                if restantes == 1
                else f"Después de esta firma se añadieron {restantes} firmas más."
                if restantes > 1
                else "Hay una revisión posterior del PDF que no alteró el contenido firmado."
            )

        confiable = bool(status.trusted) if raices else None
        if raices and not status.trusted:
            alguna_indeterminada = True
            todas_confiables = False
            advertencias.append(
                "El certificado del firmante no encadena a ninguna certificadora "
                "acreditada en la TSL de INDECOPI."
            )
        if not integra:
            todas_integras = False

        fecha_firma = status.signer_reported_dt
        vigencia = ""
        emisor = ""
        if cert is not None:
            try:
                vigencia = (
                    f"{cert.not_valid_before.strftime('%d/%m/%Y')} – "
                    f"{cert.not_valid_after.strftime('%d/%m/%Y')}"
                )
                emisor = _emisor_cert(cert)
                if fecha_firma and not (cert.not_valid_before <= fecha_firma <= cert.not_valid_after):
                    alguna_indeterminada = True
                    advertencias.append("El certificado no estaba vigente en la fecha de firma declarada.")
            except Exception:  # noqa: BLE001
                pass

        correos = []
        nombre_persona = ""
        vigente_ahora = False
        if cert is not None:
            try:
                from datetime import datetime, timezone
                ahora = datetime.now(timezone.utc)
                vigente_ahora = cert.not_valid_before <= ahora <= cert.not_valid_after
                sujeto = cert.subject.native
                nombre_persona = " ".join(str(sujeto.get(k) or "") for k in ("given_name", "surname")).strip()
                if sujeto.get("email_address"):
                    correos.append(sujeto["email_address"])
                for nombre_alt in cert.subject_alt_name_value or []:
                    if nombre_alt.name == "rfc822_name":
                        correos.append(nombre_alt.native)
            except (ValueError, TypeError, AttributeError):
                pass

        firmas.append({
            "correos": correos,
            "nombre_persona": nombre_persona,
            "vigente_ahora": vigente_ahora,
            "numero": numero,
            "firmante": _nombre_cert(cert) if cert is not None else "Desconocido",
            "estado": "ÍNTEGRA" if integra else "NO VÁLIDA",
            "fecha": fecha_firma.strftime("%d/%m/%Y %H:%M:%S%z") if fecha_firma else None,
            "formato": _formato_firma(firma),
            "algoritmo": str(getattr(status, "md_algorithm", "") or "").upper() or None,
            "emisor": emisor or None,
            "cadena": [],
            "confiable": confiable,
            "sello_tiempo": None,
            "vigencia": vigencia or None,
            "errores": errores,
            "advertencias": advertencias,
            "notas": notas,
        })

    if aviso_tsl:
        observaciones.append(aviso_tsl)

    if not todas_integras:
        estado = "NO_VALIDA"
        resumen = "La integridad del documento o de alguna firma está comprometida."
    elif raices and todas_confiables and not alguna_indeterminada:
        estado = "VALIDA"
        resumen = (
            "Todas las firmas son íntegras y sus certificados provienen de "
            "certificadoras acreditadas en la TSL de INDECOPI."
        )
    elif alguna_indeterminada:
        estado = "INDETERMINADA"
        resumen = (
            "El documento no fue alterado tras la firma, pero algún certificado "
            "no es de una certificadora acreditada o no estaba vigente al firmar. Revise el detalle."
        )
    else:
        estado = "INTEGRA"
        resumen = (
            "El documento no fue alterado después de firmar. No se pudo comprobar si "
            "los certificados son de certificadoras acreditadas (la TSL de INDECOPI no respondió)."
        )
        observaciones.append(
            "Compruebe que los firmantes y sus entidades emisoras (RENIEC, UANATACA, etc.) "
            "sean los correctos, o vuelva a validar más tarde."
        )

    return _resultado(
        estado, "LOCAL", resumen, firmas, observaciones,
        {"raices": len(raices), "fuentes_raices": fuentes_raices},
    )

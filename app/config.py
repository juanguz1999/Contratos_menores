"""
Configuración central de Contratos Menores AMSAC.

Los valores se cargan desde el archivo .env ubicado en la raíz
del proyecto. Los secretos no deben escribirse en este archivo.
"""

import logging
import secrets
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """
    Variables de configuración de la aplicación.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        hide_input_in_errors=True,
    )

    # =========================================================
    # APLICACIÓN
    # =========================================================

    app_env: str = "development"
    app_secret_key: str = ""

    # Cero heredado se interpreta como ocho horas; nunca como sesión ilimitada.
    session_max_age_seconds: int = 28800
    # Permanencia renovable en este navegador; la revocación se verifica en SQL.
    session_keep_signed_in: bool = True

    @field_validator("session_max_age_seconds")
    @classmethod
    def _duracion_sesion(cls, value: int) -> int:
        if value != 0 and not 300 <= value <= 60 * 60 * 24 * 30:
            raise ValueError("SESSION_MAX_AGE_SECONDS debe ser 0 o estar entre 300 y 2592000")
        return value


    @model_validator(mode="after")
    def _seguridad_produccion(self):
        if self.app_env.strip().lower() == "production":
            self.app_env = "production"
            if len(self.app_secret_key) < 32:
                raise ValueError("Producción requiere APP_SECRET_KEY explícita de al menos 32 caracteres")
            if not self.app_base_url.startswith("https://"):
                raise ValueError("Producción requiere APP_BASE_URL con HTTPS")
        elif not self.app_secret_key:
            self.app_secret_key = secrets.token_urlsafe(48)
        return self

    # Usada para armar enlaces "Ver expediente" en los correos de aviso.
    # Todos los enlaces de correo se arman con esta URL: en producción debe
    # ser la dirección pública del sistema (no localhost).
    app_base_url: str = "http://localhost:8000"

    @field_validator("app_base_url")
    @classmethod
    def _sin_barra_final(cls, value: str) -> str:
        # Evita enlaces con doble barra ("https://x//expedientes/1").
        return (value or "").strip().rstrip("/")

    upload_dir: Path = Path("./uploads")
    max_pdf_mb: int = 25
    max_excel_mb: int = 20

    # El motor de documentos se instala y publica por separado de la aplicación.
    word_editor_enabled: bool = False
    onlyoffice_public_url: str = ""
    onlyoffice_internal_url: str = ""
    onlyoffice_jwt_secret: str = Field(default="", repr=False)

    # Conversión del Word institucional a PDF, sin reconstruir su diseño.
    libreoffice_path: str = ""
    docx_pdf_timeout_seconds: int = 120


    # Valor de la UIT vigente (S/). El generador de TDR/EETT avisa cuando el
    # monto supera el tope de contrataciones menores (8 UIT). Actualizarlo
    # cada año en .env (UIT_VALOR) sin tocar el código.
    uit_valor: float = 5350

    # Tipo de cambio (venta) US$ -> S/ para ordenar por monto y mostrar el
    # equivalente en soles de los requerimientos en dólares. 0 = usar el
    # último de dbo.TipoCambioMast del ERP Spring.
    tipo_cambio_usd: float = 0

    # =========================================================
    # BASE SQL SERVER PROPIA DE LA APLICACIÓN
    # =========================================================

    app_database_enabled: bool = True

    app_database_server: str = "localhost"
    app_database_port: int = 1433
    app_database_name: str = "BD_CONTRATOS_MENORES"

    app_database_username: str = ""
    app_database_password: str = ""

    app_database_encrypt: str = "yes"
    app_database_trust_server_certificate: str = "yes"
    app_database_connection_timeout: int = 10

    # =========================================================
    # SQLITE, SOLO PARA TRANSICIÓN
    # =========================================================

    # Esta variable se conserva temporalmente para evitar que db.py
    # falle antes de migrarlo completamente a SQL Server.
    # Se eliminará cuando se actualicen db.py y models.py.
    database_url: str = "sqlite:///./data/contratos.db"

    # =========================================================
    # ERP SPRING, SOLO LECTURA
    # =========================================================

    erp_enabled: bool = False

    erp_server: str = ""
    erp_port: int = 1433
    erp_database: str = "BD_SPRING"

    erp_username: str = ""
    erp_password: str = ""

    erp_encrypt: str = "yes"
    erp_trust_server_certificate: str = "yes"
    erp_connection_timeout: int = 10

    erp_requirements_table: str = "dbo.WH_Requisiciones"
    erp_approved_view: str = "dbo.WH_Requisiciones"

    # =========================================================
    # SAFNET (BD_SAFNET en SRVBDCENTER), SOLO LECTURA
    # Fuente de las firmas (pasos de aprobación con fecha y hora) y de los
    # catálogos del formato de requerimiento. Si no está configurado, se
    # usa la copia de BD_SAFNET del servidor del ERP (desactualizada).
    # =========================================================

    safnet_enabled: bool = False
    safnet_server: str = ""
    safnet_port: int = 1433
    safnet_database: str = "BD_SAFNET"
    safnet_username: str = ""
    safnet_password: str = ""

    # =========================================================
    # AMSAC AI
    # =========================================================

    amsac_ai_enabled: bool = False
    amsac_ai_url: str = "http://localhost:8083"
    amsac_ai_path: str = (
        "/api/v1/documentos/comparar-cv-tdr"
    )
    amsac_ai_key: str = ""

    # =========================================================
    # MICROSOFT ENTRA ID
    # =========================================================

    entra_enabled: bool = False
    entra_tenant_id: str = ""
    entra_client_id: str = ""
    entra_client_secret: str = ""
    entra_redirect_uri: str = (
        "http://localhost:8000/auth/callback"
    )

    # =========================================================
    # MICROSOFT GRAPH - ENVÍO DE CORREO (avisos del flujo de aprobación)
    #
    # App de Entra ID independiente de la de login: usa permisos de
    # aplicación (no delegados) para enviar como GRAPH_MAIL_SENDER_EMAIL
    # mediante client credentials, sin que un usuario inicie sesión.
    # =========================================================

    # Al arrancar, aplica las migraciones pendientes de db/migrations
    # (ver app/migraciones.py). AUTO_MIGRAR=false para aplicarlas a mano.
    auto_migrar: bool = True

    graph_mail_enabled: bool = False
    graph_mail_tenant_id: str = ""
    graph_mail_client_id: str = ""
    graph_mail_client_secret: str = ""
    graph_mail_sender_email: str = ""

    # =========================================================
    # JSON.PE, CONSULTA DE RUC
    # =========================================================

    json_pe_enabled: bool = False
    json_pe_api_key: str = ""
    json_pe_ruc_url: str = "https://api.json.pe/api/ruc"

    # =========================================================
    # OECE, PERFIL DE PROVEEDOR / RNP (API pública, sin API key)
    # =========================================================

    oece_enabled: bool = True
    oece_ficha_url: str = "https://eap.oece.gob.pe/ficha-proveedor-cns/1.0/ficha"

    # =========================================================
    # OCR HÍBRIDO (PYMUPDF + PADDLEOCR)
    # =========================================================

    ocr_enabled: bool = True
    ocr_lang: str = "es"
    ocr_min_chars_per_page: int = 40
    ocr_low_confidence_threshold: float = 0.6
    ocr_render_dpi: int = 220
    ocr_max_pages: int = 80

    # Si es False, PaddleOCR nunca se usa (ni se instancia): solo se intentan
    # los proveedores en la nube (Hugging Face y Groq visión). Una página sin
    # ningún proveedor disponible conserva el texto nativo tal cual.
    ocr_local_enabled: bool = True

    # OCR en la nube (Hugging Face Inference API, modelo con visión). Si hay
    # token configurado se intenta primero por ser más rápido; si falla o no
    # hay token, se usa PaddleOCR local automáticamente.
    huggingface_token: str = ""
    ocr_cloud_model: str = "Qwen/Qwen2.5-VL-72B-Instruct"
    ocr_cloud_dpi: int = 150
    ocr_cloud_max_tokens: int = 1800
    ocr_cloud_timeout: int = 60

    # =========================================================
    # GROQ (ANÁLISIS DE DOCUMENTOS CON IA)
    # =========================================================

    groq_enabled: bool = False
    groq_api_key: str = ""
    groq_api_url: str = "https://api.groq.com/openai/v1/chat/completions"
    groq_model: str = "openai/gpt-oss-120b"
    groq_fallback_models: str = ""
    groq_reasoning_effort: str = "low"
    groq_timeout: int = 90
    groq_max_tokens: int = 2500
    groq_temperature: float = 0.15
    groq_retries: int = 2

    # NVIDIA NIM se usa como proveedor independiente de respaldo para
    # evaluaciones estructuradas cuando Groq no puede completar la solicitud.
    nvidia_api_key: str = ""
    nvidia_api_url: str = "https://integrate.api.nvidia.com/v1/chat/completions"
    nvidia_model: str = "nvidia/nemotron-3.5-bolt-e4b"
    nvidia_timeout: int = 25
    nvidia_max_tokens: int = 4096

    # Modelo con visión de Groq, usado como segundo proveedor de OCR en la
    # nube (respaldo de Hugging Face) cuando este falla o se queda sin
    # créditos. Es una cuenta/cuota distinta a la de Hugging Face.
    groq_vision_model: str = "meta-llama/llama-4-scout-17b-16e-instruct"
    groq_vision_max_tokens: int = 1800

    # Límite de tiempo total (OCR + Groq) para el botón "Evaluar con IA".
    # Evita que un documento muy pesado bloquee la solicitud indefinidamente.
    analisis_ia_timeout_seconds: int = 300

    # =========================================================
    # GOOGLE AI STUDIO / GEMINI (OCR DE RESPALDO, TERCER PROVEEDOR)
    # =========================================================

    google_api_key: str = ""
    google_vision_model: str = "gemini-3.6-flash"
    google_vision_max_tokens: int = 1800
    google_timeout: int = 60
    google_retries: int = 1

    # =========================================================
    # GENERACIÓN DE TDR / EETT CON IA
    #
    # Reutiliza la cuenta de Groq (groq_*) como proveedor principal, con
    # sus propios max_tokens/temperature porque redactar un TDR completo
    # necesita respuestas más largas que el análisis de documentos. Si
    # Groq deja campos vacíos o falla, un modelo local Qwen (LAN interna
    # de AMSAC) intenta completar solo esos campos, igual que en el
    # generador standalone original.
    # =========================================================

    tdr_ia_max_tokens: int = 4096
    tdr_ia_temperature: float = 0.6
    tdr_ia_retries: int = 2

    tdr_ia_local_enabled: bool = False
    tdr_ia_local_url: str = "http://198.150.0.200:8083/v1/chat/completions"
    tdr_ia_local_model: str = "qwen2.5-coder-7b"
    tdr_ia_local_timeout: int = 300

    # =========================================================
    # VALIDACIÓN DE FIRMAS DIGITALES (TDR / EETT FIRMADOS)
    #
    # Nivel 1: "Validador - servicio web" de la Plataforma Firma Perú (PCM).
    # No es un servicio en internet: AMSAC lo despliega en un servidor de
    # su red interna (Tomcat) y PCM entrega el vAuthorization.json. Ver
    # https://resources.firmaperu.gob.pe/documentos/validador-servicio-web.pdf
    # Nivel 2 (respaldo, siempre disponible): validación local con pyHanko,
    # que verifica integridad y firmante pero NO la cadena de confianza
    # (RENIEC/TSL) salvo que se indique una carpeta con certificados raíz.
    # =========================================================

    # Validador web público de Firma Perú (la misma página que usa una
    # persona). Se consume con las llamadas AJAX de la página; si PCM la
    # cambia o no responde, se recurre a la validación local.
    firmaperu_web_enabled: bool = True
    firmaperu_web_url: str = "https://apps.firmaperu.gob.pe/web/validador.xhtml"
    firmaperu_web_timeout: int = 120

    firmaperu_validador_enabled: bool = False
    firmaperu_validador_url: str = "http://127.0.0.1:8080/validador"
    firmaperu_validador_credential: str = ""
    firmaperu_validador_timeout: int = 90

    # Raíces de confianza para la validación local: la TSL de INDECOPI
    # (registro oficial de certificadoras acreditadas: RENIEC, UANATACA,
    # Camerfirma, Llama.pe...). Se consulta en línea y se conserva solo en
    # memoria; no se guarda en disco. Con ella, la validación local puede
    # dar "Firma válida" en vez de solo "Firma íntegra".
    firma_tsl_enabled: bool = True
    firma_tsl_url: str = "https://iofe.indecopi.gob.pe/TSL/tsl-pe.xml"
    firma_tsl_cache_minutes: int = 360
    firma_tsl_timeout: int = 30

    # Opcional: carpeta con certificados raíz adicionales (.cer/.crt/.pem)
    # que se suman a los de la TSL.
    firma_certificados_confianza_dir: str = ""

    # =========================================================
    # FIRMA DIGITAL DE LA ORDEN DE SERVICIO (FIRMA PERÚ - COMPONENTE WEB)
    #
    # La orden de servicio la firman en secuencia el analista, el Jefe de
    # Logística y el Gerente, desde el navegador con el firmador de Firma
    # Perú (PCM), que se instala solo en la PC (Windows 10+, Edge
    # recomendado). Ver
    # https://resources.firmaperu.gob.pe/documentos/firmador-componente-web.pdf
    # =========================================================

    # Archivo fwAuthorization.json de respaldo; normalmente se usan las
    # variables FIRMAPERU_FIRMA_* del .env.
    firmaperu_firma_credencial: str = ""
    firmaperu_firma_client_id: str = ""
    firmaperu_firma_client_secret: str = ""
    firmaperu_firma_token_url: str = ""
    # Puerto local del firmador en la PC del usuario (recomendado por PCM).
    firmaperu_firma_puerto: int = 48596
    # URL con la que el firmador de la PC del usuario llega al aplicativo
    # (parámetros, PDF a firmar, sello y subida del firmado). Vacío = APP_BASE_URL.
    firmaperu_firma_url_base: str = ""
    # true: el firmante ubica el sello con el visor de Firma Perú.
    # false: el sello va fijo en su recuadro (firmaperu_firma_posiciones).
    firmaperu_firma_posicion_visual: bool = True
    # Posición fija del sello por paso, "x,y" (en el sistema de coordenadas
    # de Firma Perú), separados por ";" en el orden analista;jefe;gerente.
    firmaperu_firma_posiciones: str = ""
    # Nivel de firma: B (básica) o T (con sello de tiempo; requiere TSA).
    firmaperu_firma_nivel: str = "B"
    firmaperu_firma_tsa_url: str = ""
    firmaperu_firma_tsa_usuario: str = ""
    firmaperu_firma_tsa_clave: str = ""
    # Minutos de validez del enlace de firma de un solo uso.
    firmaperu_firma_minutos: int = 20

    # ReFirma Invoker (RENIEC), alternativa a Firma Perú para firmar la
    # misma orden. Necesita el clientId/clientSecret que RENIEC entregó a la
    # entidad (RENIEC ya no emite nuevos; ver jumanor/refirmainvoker).
    # OJO: por diseño de RENIEC el clientSecret viaja al navegador.
    refirma_client_id: str = ""
    refirma_client_secret: str = ""
    refirma_script_url: str = "https://dsp.reniec.gob.pe/refirma_invoker/resources/js/clientclickonce.js"
    # Posición fija del sello por paso, "x,y" en puntos desde la esquina
    # inferior izquierda, separados por ";" (analista;jefe;gerente). Vacío =
    # se calcula sobre el recuadro "Firma digital" de cada firmante.
    refirma_posiciones: str = ""


    # =========================================================
    # ALERTAS DE PLAZOS Y RESUMEN SEMANAL POR CORREO
    # (ver app/services/alertas.py)
    # =========================================================

    # Días sin movimiento a partir de los cuales un expediente en curso se
    # marca como detenido.
    alerta_dias_detenido: int = 7
    # Días esperando en un nivel de aprobación (o en la verificación de un
    # TDR/EETT) a partir de los cuales se alerta.
    alerta_dias_aprobacion: int = 3
    # Se alerta una subsanación cuyo plazo vence en estos días o menos (o ya
    # venció).
    alerta_dias_subsanacion: int = 2

    # Resumen semanal de alertas por correo (cada lunes). Desactivado por
    # defecto para no enviar correos reales desde un equipo de desarrollo.
    resumen_semanal_activo: bool = False
    # Hora local (0-23) del lunes a partir de la cual se envía el resumen.
    resumen_semanal_hora: int = 8

    # Sincronización diaria con Microsoft 365 (app/services/sincronizacion_entra.py):
    # desactiva a quien dejó la empresa, asigna los roles de firma por cargo y
    # reasigna el jefe que firma los TDR. Hora local (0-23) desde la que corre.
    entra_sync_activo: bool = True
    entra_sync_hora: int = 6

    # Sugerencias de proveedores con adjudicaciones similares en el SEACE
    # (API OCDS del OECE, consultada en línea; app/services/sugerencias_seace.py).
    seace_sugerencias_activo: bool = True
    # Meses hacia atrás que se revisan (cada mes son ~16,000 entregas entre
    # bienes y servicios: más meses, más minutos de búsqueda).
    seace_sugerencias_meses: int = 6
    # Consultas simultáneas a la API del OECE.
    seace_sugerencias_concurrencia: int = 8


@lru_cache
def cfg() -> Settings:
    """
    Devuelve una instancia única de configuración durante
    la ejecución de la aplicación.
    """

    settings = Settings()
    _advertir_configuracion(settings)
    return settings


def _advertir_configuracion(settings: Settings) -> None:
    """Advertencias de arranque sobre valores que suelen olvidarse al
    desplegar. No detienen la aplicación: solo dejan constancia en el log."""
    entorno = (settings.app_env or "").strip().lower()
    base_url = (settings.app_base_url or "").lower()
    if entorno != "development" and (
        "localhost" in base_url or "127.0.0.1" in base_url
    ):
        logger.warning(
            "CONFIGURACIÓN: APP_ENV=%s pero APP_BASE_URL=%s apunta a este mismo "
            "equipo. Los enlaces de los correos de aviso no funcionarán para "
            "los destinatarios. Configure APP_BASE_URL con la dirección pública "
            "con la que los usuarios abren el sistema.",
            settings.app_env,
            settings.app_base_url,
        )

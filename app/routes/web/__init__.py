"""
Rutas web de Contratos Menores AMSAC, un módulo por pantalla.

Todas las rutas se registran en el mismo `router` (definido en `comun`).
Importar los módulos en este orden conserva el orden de registro de las
rutas. Los nombres reexportados abajo son los que otros módulos y las
pruebas usan como `app.routes.web.<nombre>`.
"""

from app.routes.web import (  # noqa: F401  (registran sus rutas)
    comun,
    inicio,
    requerimientos,
    expediente,
    postulantes,
    evaluacion,
    cotizaciones,
    revision,
    orden,
    bandejas,
)
from app.routes.web.comun import (  # noqa: F401
    _AVISO_ERP_NO_DISPONIBLE,
    _TIPOS_DOC_PRINCIPAL,
    _enrich_expedientes,
    _estado_visible,
    _estados_aprobacion,
    _get_or_create_user,
    _le_toca_aprobar,
    _mensaje_error_tecnico,
    _pasos_aprobacion,
    _requisitos_envio_aprobacion_db,
    _tipos_aprobacion_por_expediente,
    _ultimas_decisiones_cierre,
    ctx,
    logger,
    settings,
    templates,
)
from app.routes.web.requerimientos import (  # noqa: F401
    _es_dolares,
    _filtros_requerimientos,
    _marcar_expedientes_de_requerimientos,
    _requerimientos_filtrados,
)
from app.routes.web.expediente import (  # noqa: F401
    _agregar_ultima_actualizacion,
    _buscar_expedientes_texto,
    _consulta_expedientes,
    _enlace_portal,
    _estado_recepcion,
    _recepcion_cerrada,
    _ruc_cache,
    _tiempos_proceso,
)
from app.routes.web.postulantes import (  # noqa: F401
    _ESTADOS_PROVEEDORES_ABIERTOS,
    _guardar_documentos_postor,
    _monto_valido,
    _rechazar_formulario,
    _registrar_documento_pdf,
)
from app.routes.web.evaluacion import (  # noqa: F401
    _contacto_correo,
    _correo_aviso_html,
    _fechas_envio_aprobacion,
    _llegada_nivel,
)
from app.routes.web.cotizaciones import (  # noqa: F401
    _enviar_aviso_registrado,
    _usuario_portal,
)
from app.routes.web.revision import (  # noqa: F401
    _DECISIONES_APROBACION,
    _flash_resultado_correo,
)
from app.routes.web.orden import (  # noqa: F401
    _cargar_seleccion,
)
from app.routes.web.bandejas import (  # noqa: F401
    _ESTADOS_ME_TOCA,
    _SIGUIENTE_PASO,
    _filtros_auditoria,
    _siguiente_paso_expediente,
)
from app.routes.web.comun import router  # noqa: F401

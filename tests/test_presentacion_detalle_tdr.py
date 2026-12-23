"""La consulta compacta no debe ocultar etapas aún pendientes."""
from types import SimpleNamespace
import pytest
from app.services.presentacion_detalle_tdr import para_documento


@pytest.mark.parametrize("estado,confirmados,compacto", [
    ("PENDIENTE_VERIFICACION", False, False), ("OBSERVADO", True, False),
    ("PENDIENTE_FIRMA", True, False), ("CONFORME", False, False),
    ("CONFORME", True, True)])
def test_tramite_completado_se_presenta_como_consulta(estado, confirmados, compacto):
    documento = SimpleNamespace(estado=estado, anexos_confirmados=confirmados)
    assert para_documento(documento).tramite_compacto is compacto

import pytest

from app.services.revision_tdr_vista import fase_documento


@pytest.mark.parametrize("estado,expediente,fase", [
    ("BORRADOR", None, 1),
    ("PENDIENTE_VERIFICACION", None, 2),
    ("OBSERVADO", None, 2),
    ("PENDIENTE_FIRMA", None, 3),
    ("CONFORME", None, 4),
    ("CONFORME", 1, 4),
])
def test_fase_refleja_firmas_completas(estado, expediente, fase):
    assert fase_documento(estado, expediente) == fase

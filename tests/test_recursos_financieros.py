from unittest.mock import patch

import pytest

from app.domain.recursos_financieros import CatalogoFinanciero, RecursoFinanciero
from app.services import recursos_financieros as rf


ROW = RecursoFinanciero('C1', 'Centro QA', 'K1', 'Clasificador QA', 'F1', 'Fuente QA', 'A1', 'Cuenta QA')


def test_ruta_catalogo_no_es_interceptada_por_detalle_documento():
    from starlette.routing import Match
    from app.routes import documentos_tecnicos, tdr_firmado
    ruta = next(route for route in documentos_tecnicos.router.routes
                if route.endpoint == documentos_tecnicos.recursos_financieros)
    scope = {'type': 'http', 'path': ruta.path, 'method': 'GET', 'root_path': ''}
    rutas = [*tdr_firmado.router.routes, *documentos_tecnicos.router.routes]
    primera = next(route for route in rutas if route.matches(scope)[0] == Match.FULL)
    assert primera.endpoint == documentos_tecnicos.recursos_financieros


def test_combinacion_relacionada_y_no_mezclada():
    with patch.object(rf, 'catalogo', return_value=CatalogoFinanciero(2026, (ROW,))):
        rf.validar(('C1', 'K1', 'F1', 'A1', '', ''))
        rf.validar(('C1', '', '', '', '', ''))
        with pytest.raises(ValueError, match='combinación'):
            rf.validar(('C2', 'K1', 'F1', 'A1', '', ''))
        with pytest.raises(ValueError, match='Seleccione'):
            rf.validar(('C1', '', '', '', '', ''), completo=True)


def test_historico_inalterado_no_consulta_spring():
    with patch.object(rf, 'catalogo') as consulta:
        rf.validar(('viejo', 'texto', '', '', '', ''), ('viejo', 'texto', '', '', '', ''))
        rf.validar(('', '', '', '', '', ''))
        consulta.assert_not_called()


def test_proyecto_y_componente_pertenecen_a_la_misma_combinacion():
    from dataclasses import replace
    rows = (replace(ROW, cod_proyecto='P1', componente='X1'),
            replace(ROW, cod_proyecto='P2', componente='X2'))
    with patch.object(rf, 'catalogo', return_value=CatalogoFinanciero(2026, rows)):
        rf.validar(('C1', 'K1', 'F1', 'A1', 'P1', 'X1'), completo=True)
        rf.validar(('C1', 'K1', 'F1', 'A1', '', ''))
        with pytest.raises(ValueError, match='proyecto y componente'):
            rf.validar(('C1', 'K1', 'F1', 'A1', '', ''), completo=True)
        with pytest.raises(ValueError, match='combinación'):
            rf.validar(('C1', 'K1', 'F1', 'A1', 'P1', 'X2'), completo=True)


def test_combinacion_sin_asignacion_no_inventa_proyecto():
    with patch.object(rf, 'catalogo', return_value=CatalogoFinanciero(2026, (ROW,))):
        rf.validar(('C1', 'K1', 'F1', 'A1', '', ''), completo=True)


def test_error_spring_no_expone_detalles_de_conexion(monkeypatch):
    monkeypatch.setattr(rf, '_cache', None)
    with patch.object(rf, 'consultar', side_effect=RuntimeError('detalle técnico privado')):
        with pytest.raises(rf.CatalogoNoDisponible, match='No se pudo consultar') as failure:
            rf.catalogo()
        assert 'privado' not in str(failure.value)


def test_cache_evitar_consultas_repetidas(monkeypatch):
    monkeypatch.setattr(rf, '_cache', None)
    with patch.object(rf, 'consultar', return_value=(ROW,)) as consulta:
        assert rf.catalogo() == rf.catalogo()
        consulta.assert_called_once()


def test_endpoint_rechaza_rol_sin_acceso():
    from fastapi import HTTPException
    from app.routes import documentos_tecnicos as route
    with patch.object(route.permissions, 'require_login', return_value=object()), \
         patch.object(route.permissions, 'puede_cargar_tdr', return_value=False), \
         patch.object(rf, 'catalogo') as consulta:
        with pytest.raises(HTTPException) as failure:
            route.recursos_financieros(None, None)
        assert failure.value.status_code == 403
        consulta.assert_not_called()


def test_endpoint_autorizado_y_fallo_controlado():
    from fastapi import HTTPException
    from app.routes import documentos_tecnicos as route
    with patch.object(route.permissions, 'require_login', return_value=object()), \
         patch.object(route.permissions, 'puede_cargar_tdr', return_value=True), \
         patch.object(rf, 'catalogo', return_value=CatalogoFinanciero(2026, (ROW,))) as consulta:
        assert route.recursos_financieros(None, None).recursos == (ROW,)
        consulta.side_effect = rf.CatalogoNoDisponible('SPRING no disponible')
        with pytest.raises(HTTPException) as failure:
            route.recursos_financieros(None, None)
        assert failure.value.status_code == 503


def test_guardado_convierte_error_a_campo_del_formulario():
    from app.services import documentos_tecnicos as dt
    with patch.object(rf, 'catalogo', return_value=CatalogoFinanciero(2026, (ROW,))):
        with pytest.raises(dt.ErrorDocumento) as failure:
            dt.validar_recursos_financieros({'centro_costo': 'ajeno'})
        assert failure.value.campo == 'centro_costo'

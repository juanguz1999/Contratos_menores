from pathlib import Path

from jinja2 import ChoiceLoader, DictLoader, Environment, FileSystemLoader

from app.services.dashboard_expedientes import Dashboard, Indicador


def test_enlace_de_etapa_conserva_el_historico_del_dashboard():
    templates = Path(__file__).resolve().parents[1] / "app" / "templates"
    layout = DictLoader({"base.html": "{% block content %}{% endblock %}"})
    env = Environment(loader=ChoiceLoader([layout, FileSystemLoader(templates)]))
    template = env.get_template("dashboard_expedientes.html")
    etapa = Indicador("Preparación", 3, "preparacion")
    for global_, enlace in [(True, "/expedientes?anio=todos&etapa="),
                            (False, "/mis-expedientes?etapa=")]:
        panel = Dashboard(global_, 3, (etapa,), 3, 0, 0)
        html = template.render(panel=panel, static_version=lambda _: "test")
        assert enlace + "preparacion" in html
        assert "100,0 %" in html


from tests._qa_datos import BaseQA
from app import permissions
from app.services.dashboard_expedientes import construir


class TestDashboardEjecutivo(BaseQA):
    def test_actividad_y_areas_respetan_el_alcance(self):
        analista = self.usuario(permissions.ANALISTA)
        otro = self.usuario(permissions.ANALISTA)
        propio = self.expediente(analista, analista=analista)
        propio.creador_area = "Área técnica"
        self.expediente(otro, analista=otro)
        self.db.flush()
        panel = construir(self.db, analista)
        assert panel.total == 1
        assert panel.areas == (("Área técnica", 1),)
        assert len(panel.actividad) == 6
        assert sum(altas for _, altas, _ in panel.actividad) == 1
        assert panel.montos == ()
        assert panel.requerimientos == 1
        assert sum(n for _, n in panel.serie_requerimientos) == 1


def test_resumen_spring_cuenta_compras_aprobadas_sin_exigir_expediente(monkeypatch):
    from app.services import dashboard_expedientes as servicio

    def fila(estado, clasificacion, flag, cantidad):
        return dict(Estado=estado, Clasificacion=clasificacion, ComprasAlmacenFlag=flag,
                    ConFechaAprobacion=cantidad)

    filas = [fila("AP", "SER", "C", 12), fila("CO", "BIE", "C", 3),
             fila("AP", "SER", "A", 9), fila("AP", "OTR", "C", 4)]
    monkeypatch.setattr(servicio.erp, "get_requirement_status_summary", lambda: filas)
    assert servicio.resumen_spring() == (("Aprobados", 12), ("Completados", 3))


def test_dashboard_institucional_muestra_areas_spring_sin_expediente():
    from app.integrations.requerimientos_dashboard import AreaRequerimientos

    templates = Path(__file__).resolve().parents[1] / "app" / "templates"
    base = DictLoader({"base.html": "{% block content %}{% endblock %}"})
    env = Environment(loader=ChoiceLoader([base, FileSystemLoader(templates)]))
    areas = (AreaRequerimientos("Logística", 3, 7), AreaRequerimientos("Operaciones", 1, 2))
    panel = Dashboard(True, 0, (), 0, 0, 0, areas_spring=areas,
                      resumen_spring=(("Aprobados", 4), ("Completados", 9)))
    html = env.get_template("dashboard_expedientes.html").render(panel=panel, static_version=lambda _: "")
    assert "Logística" in html and "Operaciones" in html
    assert "<td>3</td><td>7</td><td>10</td>" in html


def test_busqueda_spring_distingue_contexto_ausente_de_consulta_vacia():
    templates = Path(__file__).resolve().parents[1] / "app" / "templates"
    vista = Environment(loader=FileSystemLoader(templates)).get_template("dashboard_compras_detalle.html")
    assert "no está disponible" in vista.render()
    assert "Ningún requerimiento coincide" in vista.render(compras=())

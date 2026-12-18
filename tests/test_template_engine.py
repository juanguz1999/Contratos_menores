from starlette.requests import Request

from app.template_engine import Jinja2Templates


def test_render_compatible_con_rutas_existentes_y_api_nueva(tmp_path):
    (tmp_path / "prueba.html").write_text("Hola {{ dato }}", encoding="utf-8")
    motor = Jinja2Templates(directory=tmp_path)
    request = Request({"type": "http", "headers": []})
    anterior = motor.TemplateResponse("prueba.html", {"request": request, "dato": "QA"})
    nuevo = motor.TemplateResponse(request=request, name="prueba.html", context={"dato": "QA"})
    assert anterior.body == nuevo.body == b"Hola QA"

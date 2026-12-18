"""Contenido sintético amplio para medir el editor sin información real."""
from app.services import plantillas_tecnicas as pt


def populate(data):
    kind = data['datos']['tipo']
    for key, *_ in pt.CAMPOS:
        if key in pt.TABLAS:
            columns = pt.columnas(key, kind)
            if columns:
                data['datos'][key] = [[str(index + 1) if column == 0 else 'Detalle sintético de prueba'
                                      for column in range(len(columns))] for index in range(20)]
        elif key not in pt.CORTOS and key not in pt.NUMERICOS:
            data['datos'][key] = 'Texto sintético para evaluar la respuesta del editor. ' * 40

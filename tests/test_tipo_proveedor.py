from app.tipo_proveedor import tipo_persona


def test_clasifica_ruc_peruano_y_dni():
    assert tipo_persona("20614183331") == "Persona jurídica"
    assert tipo_persona("10404386537") == "Persona natural"
    assert tipo_persona("15000000001") == "Persona natural"
    assert tipo_persona("17000000001") == "Persona natural"
    assert tipo_persona("40438653") == "Persona natural"


def test_no_infiere_tipo_de_ruc_desconocido():
    assert tipo_persona("99000000001") == "Tipo no determinado"
    assert tipo_persona("") == "Tipo no determinado"

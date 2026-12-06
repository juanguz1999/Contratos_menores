# Pruebas pendientes

Estos siete archivos importan `FlujoHTTP` desde `test_documentos_tecnicos.py`, una fixture que no existe en el repositorio ni en su historial disponible:

- `test_editor_ia.py`
- `qa_vistas_adicionales.py`
- `qa_usabilidad_documentos.py`
- `qa_ui_documentos.py`
- `qa_mobile_global.py`
- `qa_editor_ia.py`
- `qa_ayuda_tdr.py`

Se apartaron sin modificar su contenido porque no pueden ejecutarse con esa dependencia ausente. `pytest.ini` excluye esta carpeta de la recolección. Al refactorizar cada módulo, estas pruebas deberán reescribirse sobre la base vigente `tests/_base.py`, comprobando sus expectativas funcionales antes de volver a incluirlas en la suite.

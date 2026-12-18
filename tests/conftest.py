"""Barrera obligatoria: pytest nunca conecta sus pruebas a la base de negocio."""
import os
import tempfile

from database_support import preparar

os.environ["ERP_ENABLED"] = "false"
# Antes de que cfg() se guarde en caché durante la preparación SQL.
_UPLOADS_INICIAL = tempfile.TemporaryDirectory(prefix="cm_pytest_import_")
os.environ["UPLOAD_DIR"] = _UPLOADS_INICIAL.name
preparar()


def pytest_collection_modifyitems(items):
    if os.environ.get("CM_TEST_REVERSE") == "1":
        items.reverse()

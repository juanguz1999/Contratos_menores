"""Comprueba el ALTER real sin modificar las tablas del negocio ni sus datos."""

import secrets

from _qa_datos import BaseQA
from app.migraciones import CARPETA, _sentencias


class MigracionOrganizacion(BaseQA):
    def test_aditiva_repetible_y_sin_inventar_el_origen_de_registros_anteriores(self):
        sufijo = secrets.token_hex(5)
        tablas = {"TdrFirmado": f"QA_Tdr_{sufijo}", "Expediente": f"QA_Exp_{sufijo}"}
        for nombre in tablas.values():
            self.sql(f"CREATE TABLE cm.[{nombre}] (Id INT NOT NULL PRIMARY KEY)")
            self.sql(f"INSERT cm.[{nombre}] (Id) VALUES (1)")
        script = (CARPETA / "2026-12-11_organizacion_creadores.sql").read_text(encoding="utf-8")
        for original, prueba in tablas.items():
            script = script.replace(f"cm.{original}", f"cm.{prueba}")
        for _ in range(2):
            for sentencia in _sentencias(script):
                self.sql(sentencia)
        for tabla in tablas.values():
            self.assertEqual(self.sql(f"SELECT CreadorGerencia, CreadorArea FROM cm.[{tabla}]").one(),
                             (None, None))
            self.sql(f"UPDATE cm.[{tabla}] SET CreadorGerencia=N'Ingeniería', CreadorArea=N'Área QA'")
            self.assertEqual(self.sql(f"SELECT CreadorGerencia, CreadorArea FROM cm.[{tabla}]").one(),
                             ("Ingeniería", "Área QA"))
        # El DDL y las filas de estas tablas se revierten junto con la prueba.

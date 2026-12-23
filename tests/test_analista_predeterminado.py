"""Preferencia administrativa, elegibilidad y conservaci?n de asignaciones."""
from _qa_datos import BaseQA
from app import permissions
from app.models import ConfiguracionAnalistaPredeterminado as Config, Auditoria
from app.services import analista_predeterminado as servicio


class AnalistaPredeterminado(BaseQA):
    def configurar(self, persona):
        fila = self.db.get(Config, 1)
        if fila is None:
            fila = Config(id=1, version=0)
            self.db.add(fila)
        fila.analista_id = persona.id if persona else None
        self.db.flush()

    def test_asigna_nuevo_sin_responsable_y_registra_auditoria(self):
        admin = self.usuario(permissions.ADMIN)
        analista = self.usuario(permissions.ANALISTA)
        self.configurar(analista)
        expediente = self.expediente(admin)
        expediente.analista_responsable_id = None
        assert servicio.asignar_nuevo(self.db, expediente, admin)
        assert expediente.analista_responsable_id == analista.id
        assert any(a.evento == "ANALISTA_ASIGNADO" for a in self.db.new if isinstance(a, Auditoria))
        assert not servicio.asignar_nuevo(self.db, expediente, admin)

    def test_no_reemplaza_responsable_existente(self):
        admin = self.usuario(permissions.ADMIN)
        uno = self.usuario(permissions.ANALISTA)
        dos = self.usuario(permissions.ANALISTA)
        self.configurar(uno)
        expediente = self.expediente(admin)
        expediente.analista_responsable_id = dos.id
        assert not servicio.asignar_nuevo(self.db, expediente, admin)
        assert expediente.analista_responsable_id == dos.id

    def test_desactivado_o_sin_rol_no_se_asigna(self):
        admin = self.usuario(permissions.ADMIN)
        for persona in (self.usuario(permissions.ANALISTA, activo=False), self.usuario(permissions.USUARIO)):
            self.configurar(persona)
            expediente = self.expediente(admin)
            expediente.analista_responsable_id = None
            assert not servicio.asignar_nuevo(self.db, expediente, admin)
        self.configurar(None)
        assert servicio.consultar(self.db).analista_id is None

    def test_solo_admin_y_analistas_elegibles(self):
        persona = self.usuario(permissions.USUARIO)
        admin = self.usuario(permissions.ADMIN)
        with self.assertRaises(PermissionError):
            servicio.guardar(self.db, persona, None, 0)
        with self.assertRaises(ValueError):
            servicio.guardar(self.db, admin, persona.id, 0)

    def test_admin_guarda_cambia_y_desactiva_preferencia(self):
        admin = self.usuario(permissions.ADMIN)
        persona = self.usuario(permissions.ANALISTA)
        actual = servicio.consultar(self.db)
        servicio.guardar(self.db, admin, persona.id, actual.version)
        guardado = servicio.consultar(self.db)
        assert guardado.analista_id == persona.id
        assert guardado.disponible
        with self.assertRaises(ValueError):
            servicio.guardar(self.db, admin, None, actual.version)
        servicio.guardar(self.db, admin, None, guardado.version)
        assert servicio.consultar(self.db).analista_id is None

    def test_pagina_real_admin_incluye_preferencia_y_ruta_guarda(self):
        import re
        import html
        import json
        admin = self.usuario(permissions.ADMIN)
        analista = self.usuario(permissions.ANALISTA)
        cliente = self.cliente(admin.correo)
        respuesta = cliente.get("/admin/asignaciones")
        assert respuesta.status_code == 200
        nodo = re.search(r"id=\"asignaciones-vue\" data-state='([^']+)'", respuesta.text)
        assert nodo
        estado = json.loads(html.unescape(nodo[1]))
        assert "defaultAnalyst" in estado
        assert "version" in estado["defaultAnalyst"]
        resultado = cliente.post("/admin/asignaciones/analista-predeterminado",
            data={"analista_id": str(analista.id), "version": estado["defaultAnalyst"]["version"]},
            follow_redirects=False)
        assert resultado.status_code == 303
        assert servicio.consultar(self.db).analista_id == analista.id

    def test_migracion_real_es_repetible_con_ejecutor_de_arranque(self):
        from pathlib import Path
        from sqlalchemy import text
        from app.migraciones import _sentencias
        script = (Path(__file__).resolve().parents[1] / "db/migrations/2026-12-23_analista_predeterminado.sql").read_text(encoding="utf-8")
        for _ in range(2):
            for sentencia in _sentencias(script):
                self.db.execute(text(sentencia))
        assert self.db.execute(text("SELECT OBJECT_ID('cm.ConfiguracionAnalistaPredeterminado', 'U')")).scalar()

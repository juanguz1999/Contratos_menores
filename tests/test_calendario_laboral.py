"""Regresiones de días hábiles peruanos y su integración con revisiones."""
from datetime import date, datetime, timezone
from unittest.mock import patch

import pytest
from sqlalchemy import select, text

from _qa_datos import BaseQA
from app import permissions
from app.domain.calendario_laboral import CalendarioLaboral, DiaNoLaborable, feriados_nacionales
from app.models import Auditoria, CalendarioExcepcion, TdrRevisionPaso
from app.services import calendario_laboral as servicio, documentos_tecnicos as dt


@pytest.mark.parametrize("inicio,dias,esperado", [
    (datetime(2026, 7, 10, 14, 30), 1, datetime(2026, 7, 13, 14, 30)),
    (datetime(2026, 7, 24, 10), 2, datetime(2026, 7, 30, 10)),
    (datetime(2026, 4, 1, 9), 1, datetime(2026, 4, 6, 9)),
    (datetime(2026, 12, 24, 16), 1, datetime(2026, 12, 28, 16)),
    (datetime(2026, 12, 31, 11), 1, datetime(2027, 1, 4, 11)),
    (datetime(2024, 2, 28, 8), 1, datetime(2024, 2, 29, 8)),
    (datetime(2026, 7, 11, 12), 1, datetime(2026, 7, 13, 12)),
    (datetime(2026, 7, 28, 12), 1, datetime(2026, 7, 30, 12)),
])
def test_vencimiento_excluye_dia_inicial_fines_semana_y_feriados(inicio, dias, esperado):
    assert CalendarioLaboral().sumar(inicio, dias) == esperado


def test_excepcion_local_y_zona_lima():
    calendario = CalendarioLaboral(frozenset({date(2026, 7, 27)}))
    assert calendario.sumar(datetime(2026, 7, 24, 10), 1) == datetime(2026, 7, 30, 10)
    inicio = datetime(2027, 1, 1, 2, tzinfo=timezone.utc)  # 31/12, 21:00 en Lima.
    assert CalendarioLaboral().sumar(inicio, 1) == datetime(2027, 1, 5, 2, tzinfo=timezone.utc)
    assert CalendarioLaboral().transcurridos(date(2026, 7, 24), date(2026, 7, 29)) == 1
    assert calendario.transcurridos(date(2026, 7, 24), date(2026, 7, 29)) == 0


@pytest.mark.parametrize("dias", [0, -1, 366, True, 1.5])
def test_rechaza_plazos_invalidos(dias):
    with pytest.raises(ValueError):
        CalendarioLaboral().sumar(datetime(2026, 1, 1), dias)


@pytest.mark.parametrize("anio,jueves,viernes", [(2024, 28, 29), (2025, 17, 18), (2026, 2, 3)])
def test_catalogo_nacional_y_semana_santa(anio, jueves, viernes):
    dias = feriados_nacionales(anio)
    assert len(dias) == 16
    assert len({d.fecha for d in dias}) == 16
    mes = 3 if anio == 2024 else 4
    assert next(d.fecha for d in dias if d.nombre == "Jueves Santo") == date(anio, mes, jueves)
    assert next(d.fecha for d in dias if d.nombre == "Viernes Santo") == date(anio, mes, viernes)


class CalendarioIntegrado(BaseQA):
    def setUp(self):
        super().setUp()
        self.admin = self.usuario(permissions.ADMIN, "Administrador de calendario")
        self.cliente_admin = self.cliente(self.admin.correo)

    def test_configuracion_admin_controla_rol_y_concurrencia(self):
        cliente = self.cliente_admin
        pagina = cliente.get('/admin/calendario-laboral?anio=2026')
        self.assertEqual(pagina.status_code, 200)
        self.assertIn("Calendario laboral", pagina.text)
        entrada = dict(fecha="2026-07-27", motivo="Disposición institucional de prueba",
                       fuente="https://www.gob.pe/feriados", version="0")
        self.assertEqual(cliente.post('/admin/calendario-laboral', data=entrada).status_code, 303)
        self.assertEqual(cliente.post('/admin/calendario-laboral', data=entrada).status_code, 409)
        self.assertEqual(servicio.vencimiento(self.db, datetime(2026, 7, 24, 10), 1), datetime(2026, 7, 30, 10))
        autor = self.usuario("USUARIO", "Elaborador")
        self.assertEqual(self.cliente(autor.correo).get('/admin/calendario-laboral').status_code, 403)
        self.assertEqual(self.cliente(autor.correo).post('/admin/calendario-laboral', data=entrada).status_code, 403)
        entrada.update(version="1", activo="false")
        self.assertEqual(cliente.post('/admin/calendario-laboral', data=entrada).status_code, 303)
        self.assertEqual(servicio.vencimiento(self.db, datetime(2026, 7, 24, 10), 1), datetime(2026, 7, 27, 10))
        self.assertIsNotNone(self.db.get(CalendarioExcepcion, date(2026, 7, 27)))

    def test_revision_nueva_tiene_plazo_habil_y_alerta_usa_fecha_guardada(self):
        autor = self.usuario("USUARIO", "Elaborador")
        documento = self.tdr(autor)
        with patch.object(dt, 'ahora', return_value=datetime(2026, 7, 24, 10)):
            dt.preparar_pasos(self.db, documento, {})
        self.db.commit()
        pasos = dt.pasos_vigentes(documento)
        self.assertTrue(pasos)
        for paso in pasos:
            self.assertEqual(paso.tipo_plazo, 'HABILES_PE')
            self.assertTrue(CalendarioLaboral().es_habil(paso.vence.date()))
        self.assertIn('hábiles', servicio.etiqueta_plazo(pasos[0]))
        from app.services.revision_tdr_vista import para_pdf
        estado = para_pdf(self.db, documento)
        self.assertTrue(all('hábiles' in p.dayLabel for p in estado.steps))

    def test_calendario_no_recalcula_plazo_ya_notificado(self):
        autor = self.usuario("USUARIO", "Elaborador")
        documento = self.tdr(autor)
        self.db.add(TdrRevisionPaso(tdr_id=documento.id, version=1, orden=1,
            rol='ANALISTA_COMPRAS', dias=1, tipo_plazo='HABILES_PE', estado='PENDIENTE',
            inicio=datetime(2026, 7, 24, 10), vence=datetime(2026, 7, 27, 10)))
        self.db.commit()
        servicio.guardar(self.db, self.admin, DiaNoLaborable(date(2026, 7, 27),
                         'Disposición institucional', 'https://www.gob.pe/feriados'), True, 0)
        self.assertEqual(dt.pasos_vigentes(documento)[0].vence, datetime(2026, 7, 27, 10))
        self.assertEqual(servicio.vencimiento(self.db, datetime(2026, 7, 24, 10), 1), datetime(2026, 7, 30, 10))

    def test_ampliacion_por_http_y_rechazo_de_usuario_sin_rol(self):
        autor = self.usuario("USUARIO", "Elaborador")
        documento = self.tdr(autor, datos_json='{}')
        self.db.add(TdrRevisionPaso(tdr_id=documento.id, version=1, orden=1,
            rol='ANALISTA_COMPRAS', dias=1, tipo_plazo='HABILES_PE', estado='PENDIENTE',
            inicio=datetime(2026, 7, 23, 10), vence=datetime(2026, 7, 24, 10)))
        self.db.commit()
        url = f'/documentos-tecnicos/{documento.id}/ampliar'
        entrada = dict(edicion=documento.edicion, dias=2, motivo='Mayor análisis', rol='ANALISTA_COMPRAS')
        self.assertEqual(self.cliente(autor.correo).post(url, data=entrada).status_code, 403)
        self.assertEqual(self.cliente_admin.post(url, data=entrada).status_code, 303)
        self.db.expire_all()
        self.assertEqual(dt.pasos_vigentes(documento)[0].vence, datetime(2026, 7, 30, 10))

    def test_alerta_revision_no_cuenta_fines_de_semana_ni_fiestas_patrias(self):
        from app.config import cfg
        from app.services.alertas import calcular_alertas
        self.parchar(cfg(), 'alerta_dias_aprobacion', 2)
        autor = self.usuario('USUARIO', 'Elaborador')
        revisor = self.usuario(permissions.ANALISTA, 'Especialidad revisora')
        documento = self.tdr(autor)
        self.db.add(TdrRevisionPaso(tdr_id=documento.id, version=1, orden=1,
            rol=permissions.ANALISTA, dias=2, tipo_plazo='HABILES_PE', estado='PENDIENTE',
            inicio=datetime(2026, 7, 24, 10), vence=datetime(2026, 7, 30, 10)))
        self.db.commit()
        antes = calcular_alertas(self.db, revisor, datetime(2026, 7, 29, 15))
        self.assertFalse(any(a['codigo'] == documento.codigo for a in antes))
        despues = calcular_alertas(self.db, revisor, datetime(2026, 7, 30, 15))
        alerta = next(a for a in despues if a['codigo'] == documento.codigo)
        self.assertEqual(alerta['dias'], 2)
        self.assertIn('2 días hábiles', alerta['detalle'])

    def test_ampliacion_habil_de_plazo_historico_preserva_base_y_audita(self):
        autor = self.usuario("USUARIO", "Elaborador")
        documento = self.tdr(autor, datos_json='{}')
        self.db.add(TdrRevisionPaso(tdr_id=documento.id, version=1, orden=1,
            rol='ANALISTA_COMPRAS', dias=2, estado='PENDIENTE',
            inicio=datetime(2026, 7, 22, 10), vence=datetime(2026, 7, 24, 10)))
        self.db.commit()
        paso = dt.pasos_vigentes(documento)[0]
        self.assertEqual(paso.tipo_plazo, 'CALENDARIO')
        servicio.ampliar(self.db, documento, self.admin, documento.edicion, 2, 'Mayor análisis', paso.rol)
        self.db.commit()
        self.assertEqual(paso.vence, datetime(2026, 7, 30, 10))
        self.assertEqual(paso.dias_habiles_extra, 2)
        self.assertIn('2 días calendario + 2 días hábiles', servicio.etiqueta_plazo(paso))
        evento = self.db.scalar(select(Auditoria).where(Auditoria.evento == 'DOCUMENTO_PLAZO_AMPLIADO',
                                                        Auditoria.entidad_id == str(documento.id)))
        self.assertIn('2026-07-24', evento.detalle)
        self.assertIn('2026-07-30', evento.detalle)

    def test_migracion_es_repetible_y_no_recalcula_historial(self):
        from app.migraciones import CARPETA, _sentencias
        sql = (CARPETA / '2026-12-25_calendario_laboral.sql').read_text(encoding='utf-8')
        for _ in range(2):
            for sentencia in _sentencias(sql):
                self.db.execute(text(sentencia))

    def test_migracion_respeta_tipo_real_usuario_int_y_bigint(self):
        from uuid import uuid4
        from app.migraciones import CARPETA, _sentencias
        original = (CARPETA / '2026-12-25_calendario_laboral.sql').read_text(encoding='utf-8')
        for tipo in ('int', 'bigint'):
            esquema = 'qa_cal_' + uuid4().hex[:12]
            self.db.execute(text(f'CREATE SCHEMA {esquema}'))
            self.db.execute(text(f'CREATE TABLE {esquema}.Usuario (UsuarioId {tipo} PRIMARY KEY)'))
            self.db.execute(text(f'CREATE TABLE {esquema}.TdrRevisionPaso (Id int PRIMARY KEY)'))
            sql = original.replace('cm.', esquema + '.')
            for _ in range(2):
                for sentencia in _sentencias(sql):
                    self.db.execute(text(sentencia))
            real = self.db.scalar(text('SELECT TYPE_NAME(system_type_id) FROM sys.columns '
                "WHERE object_id=OBJECT_ID(:tabla) AND name='ModificadoPorId'"),
                {'tabla': esquema + '.CalendarioExcepcion'})
            self.assertEqual(real, tipo)

    def test_fuente_invalida_y_feriado_nacional_no_se_guardan_como_excepcion(self):
        for fecha, fuente in ((date(2026, 7, 28), 'https://www.gob.pe/feriados'),
                              (date(2026, 7, 27), 'javascript:alert(1)')):
            with self.assertRaises(ValueError):
                servicio.guardar(self.db, self.admin, DiaNoLaborable(fecha, 'Prueba', fuente), True, 0)

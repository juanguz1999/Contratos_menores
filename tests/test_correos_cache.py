"""Concurrencia y degradación del lector de configuración, sin correo ni red reales."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from time import perf_counter, sleep
from unittest import TestCase
from unittest.mock import MagicMock, patch
from sqlalchemy.exc import SQLAlchemyError
from app.domain.plantilla_correo import ConfiguracionCorreo
from app.repositories import correos_config as repo


class CacheCorreos(TestCase):
    def test_25_lectores_con_base_sql_sintetica_real(self):
        from app.db import Session
        with Session() as db:
            esperado = repo.leer(db)
        barrera = Barrier(25)

        def consultar(_):
            barrera.wait(timeout=10)
            return repo.vigente()

        with patch.object(repo, '_cache', None), patch.object(repo, 'leer', wraps=repo.leer) as lectura:
            inicio = perf_counter()
            with ThreadPoolExecutor(max_workers=25) as pool:
                resultados = list(pool.map(consultar, range(25)))
            duracion_ms = (perf_counter()-inicio)*1000
            self.assertEqual(resultados, [esperado]*25)
            self.assertEqual(lectura.call_count, 1)
        print(f'Cache con SQL sintético real: 25 lectores={duracion_ms:.1f} ms; consultas de refresco=1')

    def test_25_lectores_comparten_una_consulta_y_cache_caliente_no_consulta(self):
        barrera = Barrier(25)
        config = ConfiguracionCorreo(True, '<html>QA</html>', 7)

        def leer(_):
            sleep(.02)
            return config

        def consultar(_):
            barrera.wait(timeout=10)
            return repo.vigente()

        with patch.object(repo, '_cache', None), patch('app.db.Session', return_value=MagicMock()), \
             patch.object(repo, 'leer', side_effect=leer) as lectura:
            inicio = perf_counter()
            with ThreadPoolExecutor(max_workers=25) as pool:
                resultados = list(pool.map(consultar, range(25)))
            frio_ms = (perf_counter()-inicio)*1000
            self.assertEqual(resultados, [config]*25)
            self.assertEqual(lectura.call_count, 1)
            inicio = perf_counter()
            for _ in range(10000):
                self.assertEqual(repo.vigente(), config)
            caliente_ms = (perf_counter()-inicio)*1000
            self.assertEqual(lectura.call_count, 1)
        print(f'Cache sintética: 25 lectores={frio_ms:.1f} ms; 10000 lecturas calientes={caliente_ms:.1f} ms; consultas=1')

    def test_fallo_no_repite_consultas_ni_reutiliza_permiso_expirado(self):
        with patch.object(repo, '_cache', (0, ConfiguracionCorreo(True))), \
             patch('app.db.Session', return_value=MagicMock()), \
             patch.object(repo, 'leer', side_effect=SQLAlchemyError('Fallo QA')) as lectura:
            for _ in range(25):
                self.assertFalse(repo.vigente().habilitado)
            self.assertEqual(lectura.call_count, 1)

    def test_refresco_lento_no_bloquea_los_otros_lectores(self):
        with patch.object(repo, '_cache', None), patch.object(repo, 'leer') as lectura:
            with ThreadPoolExecutor(max_workers=1) as pool:
                repo._lock.acquire()
                try:
                    resultado = pool.submit(repo.vigente).result(timeout=2)
                finally:
                    repo._lock.release()
            self.assertFalse(resultado.habilitado)
            lectura.assert_not_called()

    def test_invalidar_fuerza_una_nueva_lectura(self):
        with patch.object(repo, '_cache', None), patch('app.db.Session', return_value=MagicMock()), \
             patch.object(repo, 'leer', side_effect=[ConfiguracionCorreo(True), ConfiguracionCorreo(False)]) as lectura:
            self.assertTrue(repo.vigente().habilitado)
            repo.invalidar()
            self.assertFalse(repo.vigente().habilitado)
            self.assertEqual(lectura.call_count, 2)

"""La caché por evento comparte el mecanismo global y no mezcla configuraciones."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import TestCase
from unittest.mock import MagicMock, patch
from sqlalchemy.exc import SQLAlchemyError
from app.domain.tipos_correo import ConfiguracionTipoCorreo
from app.repositories import tipos_correo as repo


class CacheTipoCorreo(TestCase):
    def test_25_lectores_de_un_tipo_comparten_una_consulta_sql(self):
        from app.db import Session
        with Session() as db:
            esperado = repo.leer(db, 'tdr_revision')
        barrera = Barrier(25)

        def leer(_):
            barrera.wait(timeout=10)
            return repo.vigente('tdr_revision')

        with patch.object(repo, '_cache', {}), patch.object(repo, 'leer', wraps=repo.leer) as consulta:
            with ThreadPoolExecutor(max_workers=25) as pool:
                resultados = list(pool.map(leer, range(25)))
            self.assertEqual(resultados, [esperado]*25)
            self.assertEqual(consulta.call_count, 1)

    def test_cache_y_publicacion_de_un_tipo_no_cambian_otro(self):
        with patch.object(repo, '_cache', {}), patch('app.db.Session', return_value=MagicMock()), \
             patch.object(repo, 'leer', side_effect=lambda db, codigo: ConfiguracionTipoCorreo(codigo)) as consulta:
            repo.vigente('portal_codigo')
            repo.vigente('tdr_revision')
            repo.publicar(ConfiguracionTipoCorreo('portal_codigo', habilitado=False))
            self.assertFalse(repo.vigente('portal_codigo').habilitado)
            self.assertTrue(repo.vigente('tdr_revision').habilitado)
            self.assertEqual(consulta.call_count, 2)

    def test_error_sql_no_se_confunde_con_desactivacion_administrativa(self):
        with patch.object(repo, '_cache', {}), patch('app.db.Session', return_value=MagicMock()), \
             patch.object(repo, 'leer', side_effect=SQLAlchemyError('Fallo QA')) as consulta:
            for _ in range(25):
                config = repo.vigente('tdr_revision')
                self.assertFalse(config.habilitado)
                self.assertFalse(config.disponible)
            self.assertEqual(consulta.call_count, 1)

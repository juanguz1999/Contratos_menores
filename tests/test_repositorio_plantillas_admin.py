from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import pytest

from app.domain.plantillas_admin import EstadoPlantillas, VersionPlantilla
from app.repositories import plantillas_admin as repo


def test_publicaciones_concurrentes_conservan_todas_las_versiones(tmp_path):
    def append(index):
        version = VersionPlantilla(uuid4().hex, 'TDR', f'QA-{index}.docx', 'a' * 64,
                                   '2026-12-21', 1, 'Versión sintética', (), (1, 1, 1))
        with repo.bloqueo():
            state = repo.leer()
            repo.guardar(EstadoPlantillas(state.versiones + (version,), state.activaciones))
    with patch.object(repo, 'cfg', return_value=SimpleNamespace(upload_dir=tmp_path)):
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(append, range(8)))
        assert len(repo.leer().versiones) == 8
        assert len({v.identificador for v in repo.leer().versiones}) == 8


def test_manifiesto_roto_no_se_interpreta_como_plantilla_predeterminada(tmp_path):
    with patch.object(repo, 'cfg', return_value=SimpleNamespace(upload_dir=tmp_path)):
        with repo.bloqueo():
            repo.guardar(EstadoPlantillas())
        assert repo.leer() == EstadoPlantillas()
        (repo.raiz() / 'manifest.json').write_text('{"schema":99}', encoding='utf-8')
        with pytest.raises(ValueError):
            repo.activa('TDR')

"""El contexto runner solo se usa cuando GitHub ya asignó un ejecutor."""
from pathlib import Path

import yaml


def test_uploads_temporales_se_configuran_en_el_paso_de_pruebas():
    workflow = Path(__file__).resolve().parents[1] / '.github/workflows/verificar.yml'
    job = yaml.safe_load(workflow.read_text(encoding='utf-8'))['jobs']['pruebas']
    assert not any('runner.' in str(value) for value in job.get('env', {}).values())
    step = next(step for step in job['steps'] if step.get('run') == 'python -m pytest -q --tb=short')
    assert step['env']['UPLOAD_DIR'] == '${{ runner.temp }}/uploads'

import test from 'node:test';
import assert from 'node:assert/strict';
import { criteriaCounts, hasAiDetails, missingAnalysisMessage } from '../src/expediente_comparacion_analysis.js';

test('una evaluación existente sin comentario de recomendación no se presenta como vacía', () => {
  const provider = {
    evaluated: true,
    criteriaTotal: 20,
    criteria: { uno: 'CUMPLE', dos: 'NO_ACREDITADO', tres: 'NO_CUMPLE' },
    ai: null,
  };

  assert.deepEqual(criteriaCounts(provider), { failed: 1, unproven: 1, pending: 0 });
  assert.equal(hasAiDetails(provider), false);
  assert.match(missingAnalysisMessage(provider), /20 requisitos evaluados/);
  assert.match(missingAnalysisMessage(provider), /no incluyó un comentario/);
});

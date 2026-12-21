import test from 'node:test';
import assert from 'node:assert/strict';
import { distinctTemplateHeadings, templateHeading, templateLineText } from '../src/documentTemplateHeadings.js';

test('distingue tres niveles y retira solo su marcador', () => {
  for (const level of [1, 2, 3]) {
    const line = `${'#'.repeat(level)} Título ${level}`;
    assert.deepEqual(templateHeading(line), { level, text: `Título ${level}` });
    assert.equal(templateLineText(line), `Título ${level}`);
  }
});

test('mantiene títulos padre e hijo con textos semejantes', () => {
  const lines = ['# Condiciones', '## Condiciones técnicas', '### Condiciones específicas'];
  assert.deepEqual(distinctTemplateHeadings(lines), lines);
  assert.deepEqual(distinctTemplateHeadings(['## Personal', '## Personal clave']), ['## Personal', '## Personal clave']);
  assert.deepEqual(distinctTemplateHeadings(['## Personal', '## PERSONAL']), ['## Personal']);
});

test('no convierte listas, marcadores o texto del usuario en títulos', () => {
  for (const line of ['* Item', '- Item', '{{campo}}', 'Texto # interno', '#### Fuera del contrato', undefined]) {
    assert.equal(templateHeading(line), null);
  }
  assert.equal(templateLineText('* Item'), 'Item');
  assert.equal(templateLineText('{{campo}}'), '{{campo}}');
});

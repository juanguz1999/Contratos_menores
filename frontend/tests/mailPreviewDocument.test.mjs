import test from 'node:test';
import assert from 'node:assert/strict';
import { mailPreviewDocument } from '../src/mailPreviewDocument.js';

test('mantiene aislamiento y ajuste del ancho sin modificar el HTML original', () => {
  const original = '<html><body><table width="600"><tr><td>Ejemplo</td></tr></table></body></html>';
  const result = mailPreviewDocument(original);
  assert.ok(result.startsWith('<meta http-equiv="Content-Security-Policy"'));
  assert.ok(result.includes("default-src 'none'"));
  assert.ok(result.includes('img-src data:'));
  assert.ok(result.includes('table{max-width:100%!important}'));
  assert.ok(result.includes(original));
  assert.equal(original.includes('<style>'), false);
});

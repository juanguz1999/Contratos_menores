import test from 'node:test';
import assert from 'node:assert/strict';
import { pdfError, uploadJson } from '../src/documentUpload.js';
import { findingPriority } from '../src/documentReview.js';

test('la validación local conserva tildes y admite nombres PDF con símbolos y extensión en mayúsculas', () => {
  assert.equal(pdfError({ name: 'Conexión – Ñandú ≥ 10 Mbps.PDF', size: 12 }), '');
  assert.equal(pdfError({ name: 'archivo.docx', size: 12 }), 'Seleccione un archivo con extensión .pdf.');
  assert.equal(pdfError({ name: 'vacío.pdf', size: 0 }), 'El archivo está vacío. Seleccione un PDF válido.');
  assert.equal(pdfError({ name: 'grande.pdf', size: 1024 * 1024 + 1 }, 1), 'El archivo supera el límite de 1 MB.');
});

test('los datos JSON y símbolos del servidor se conservan sin reinterpretar su codificación', async () => {
  const data = { ok: true, mensaje: 'PDF válido · Órgano y área · S/ 1 250,50 ± 2 % ≥ 10 °C' };
  assert.deepEqual(await uploadJson('/qa', {}, async () => Response.json(data)), data);
});

test('una página de acceso, un permiso denegado o un HTML no se interpretan como validación correcta', async () => {
  for (const response of [new Response('', { status: 401 }), new Response('', { status: 403 }), new Response('<html>Acceso</html>')]) {
    await assert.rejects(uploadJson('/qa', {}, async () => response), /sesión|permiso|inválida/);
  }
});

test('los errores de tamaño, servidor y conexión tienen mensajes legibles', async () => {
  await assert.rejects(uploadJson('/qa', {}, async () => new Response('', { status: 413 })), /tamaño/);
  await assert.rejects(uploadJson('/qa', {}, async () => Response.json({ detail: 'PDF inválido: está dañado.' }, { status: 422 })), /PDF inválido: está dañado/);
  await assert.rejects(uploadJson('/qa', {}, async () => { throw new TypeError('Failed to fetch'); }), /Sus datos se conservan/);
});

test('la consulta se puede cancelar por cambio de archivo y también tiene un límite de espera', async () => {
  const fetcher = (_, { signal }) => new Promise((resolve, reject) => {
    const abort = () => reject(new DOMException('cancelado', 'AbortError'));
    if (signal.aborted) abort();
    else signal.addEventListener('abort', abort, { once: true });
  });
  const controller = new AbortController();
  const request = uploadJson('/qa', { signal: controller.signal }, fetcher);
  controller.abort();
  await assert.rejects(request, error => error.name === 'AbortError');
  await assert.rejects(uploadJson('/qa', {}, fetcher, 5), error => error.name === 'AbortError');
});

test('la prioridad normaliza espacios y mayúsculas y admite hallazgos sin clasificación', () => {
  assert.equal(findingPriority({ severidad: ' ALTA ' }), 'alta');
  assert.equal(findingPriority({ severidad: 'desconocida' }), 'sin clasificar');
});

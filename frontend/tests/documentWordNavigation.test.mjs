import test from 'node:test';
import assert from 'node:assert/strict';
import { JSDOM } from 'jsdom';
import { createServer } from 'node:http';
import { saveWordDraft } from '../src/documentWordNavigation.js';

globalThis.DOMParser = new JSDOM('').window.DOMParser;
const config = { tid: 6227, edicion: 4, autor_id: 7, word_editor_disponible: true };
const response = (values = config, ok = true) => ({ ok,
  text: async () => `<script type="application/json" id="documento-editor-config">${JSON.stringify(values)}</script>` });
const options = fetcher => ({ userId: 7, documentId: 6227, fetcher });

test('guarda los campos y obtiene la edición confirmada sin depender de fragmentos en la redirección', async () => {
  const data = new FormData();
  data.set('objetivo', '**Contenido que debe conservarse**');
  const result = await saveWordDraft(data, options(async (url, request) => {
    assert.equal(url, '/documentos-tecnicos/guardar');
    assert.equal(request.method, 'POST');
    assert.equal(request.credentials, 'same-origin');
    assert.equal(request.body.get('objetivo'), '**Contenido que debe conservarse**');
    assert.equal(request.body.get('abrir_word'), '1');
    assert.equal(request.body.get('paso_ui'), 'envio');
    return response();
  }));
  assert.deepEqual(result, { tid: 6227, edition: 4 });
});

test('un documento nuevo usa el identificador asignado por el servidor', async () => {
  const result = await saveWordDraft(new FormData(), { ...options(async () => response()), documentId: null });
  assert.deepEqual(result, { tid: 6227, edition: 4 });
});

test('sigue una redirección HTTP 303 real y obtiene la página del borrador guardado', async () => {
  const methods = [];
  const server = createServer(async (request, reply) => {
    methods.push(request.method);
    if (request.method === 'POST') {
      for await (const chunk of request) { /* Consumir los campos antes de redirigir. */ }
      reply.writeHead(303, { Location: '/documentos-tecnicos/6227/editar' }); reply.end();
    } else { reply.writeHead(200, { 'Content-Type': 'text/html' }); reply.end(await response().text()); }
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  try {
    const base = `http://127.0.0.1:${server.address().port}`;
    const result = await saveWordDraft(new FormData(), options((path, init) => fetch(new URL(path, base), init)));
    assert.deepEqual(result, { tid: 6227, edition: 4 });
    assert.deepEqual(methods, ['POST', 'GET']);
  } finally {
    server.closeAllConnections();
    await new Promise(resolve => server.close(resolve));
  }
});

test('un error de validación se muestra sin abrir Word ni consumir los campos', async () => {
  const data = new FormData(); data.set('objetivo', 'Texto pendiente');
  await assert.rejects(saveWordDraft(data, options(async () => response({ ...config, error: 'Revise el plazo.' }, false))), /Revise el plazo/);
  assert.equal(data.get('objetivo'), 'Texto pendiente');
});

test('el error conserva el campo a corregir antes de abrir Word', async () => {
  await assert.rejects(saveWordDraft(new FormData(), options(async () => response({
    ...config, error: 'Seleccione los recursos financieros.', campo_error: 'centro_costo',
  }, false))), error => error.field === 'centro_costo' && /recursos financieros/.test(error.message));
});

test('rechaza respuestas de otro documento, usuario, edición inválida o un motor deshabilitado', async () => {
  for (const change of [{ tid: 99 }, { autor_id: 99 }, { edicion: null }, { tid: 0 }, { word_editor_disponible: false }]) {
    await assert.rejects(saveWordDraft(new FormData(), options(async () => response({ ...config, ...change }))));
  }
});

test('una página de acceso o un fallo de red no se interpretan como guardado confirmado', async () => {
  await assert.rejects(saveWordDraft(new FormData(), options(async () => ({ ok: true, text: async () => '<p>Inicie sesión</p>' }))), /confirmar el guardado/);
  await assert.rejects(saveWordDraft(new FormData(), options(async () => { throw new TypeError('network'); })), /Sus datos siguen/);
  await assert.rejects(saveWordDraft(new FormData(), options(async () => { throw new DOMException('timeout', 'AbortError'); })), /confirmar el guardado a tiempo/);
});

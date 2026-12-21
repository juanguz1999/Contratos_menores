import test from 'node:test';
import assert from 'node:assert/strict';
import { wordRequest } from '../src/documentWordRequest.js';

const url = '/documentos-tecnicos/7/word/abrir';
const json = (status, value) => new Response(JSON.stringify(value), { status, headers: { 'Content-Type': 'application/json' } });

test('recupera una apertura tras 502 HTML y 503 sin cambiar la edición solicitada', async () => {
  const body = new FormData(); body.set('edicion', '4');
  const attempts = [], retries = [], delays = [];
  const responses = [new Response('<h1>Bad gateway</h1>', { status: 502 }), json(503, {}), json(200, { key: 'same-session' })];
  const result = await wordRequest(url, { method: 'POST', body, onRetry: n => retries.push(n) }, {
    fetcher: async (_, options) => { attempts.push(options.body); return responses.shift(); },
    sleep: async ms => delays.push(ms), random: () => 0,
  });
  assert.equal(result.key, 'same-session');
  assert.deepEqual(retries, [2, 3]);
  assert.deepEqual(delays, [500, 1000]);
  assert.ok(attempts.every(value => value === body && value.get('edicion') === '4'));
});

test('limita los fallos persistentes a tres intentos y explica el estado HTTP', async () => {
  let calls = 0;
  await assert.rejects(wordRequest(url, { method: 'POST' }, {
    fetcher: async () => { calls++; return new Response('unavailable', { status: 503 }); }, sleep: async () => {},
  }), /HTTP 503/);
  assert.equal(calls, 3);
});

test('no reintenta permisos, conflictos ni el comando de guardado', async () => {
  for (const [path, status] of [[url, 401], [url, 403], [url, 409], [url.replace('abrir', 'guardar'), 503]]) {
    let calls = 0;
    await assert.rejects(wordRequest(path, { method: 'POST' }, {
      fetcher: async () => { calls++; return json(status, { detail: 'Motivo controlado' }); },
    }), /Motivo controlado/);
    assert.equal(calls, 1);
  }
});

test('una respuesta perdida no confirma ni repite una escritura', async () => {
  let calls = 0;
  await assert.rejects(wordRequest(url, { method: 'POST' }, {
    fetcher: async () => { calls++; throw new TypeError('offline'); },
  }), /no se confirmó/);
  assert.equal(calls, 1);
});

test('rechaza HTML con 200 y redirecciones de sesión', async () => {
  await assert.rejects(wordRequest(url, {}, { fetcher: async () => new Response('<html>Login</html>') }), /respuesta inesperada/);
  await assert.rejects(wordRequest(url, {}, { fetcher: async () => ({ redirected: true }) }), /sesión venció/);
});

test('cancelar el editor detiene los reintentos pendientes', async () => {
  const controller = new AbortController();
  let calls = 0;
  await assert.rejects(wordRequest(url, { signal: controller.signal }, {
    fetcher: async () => { calls++; return json(503, {}); },
    sleep: async () => controller.abort(),
  }), { name: 'AbortError' });
  assert.equal(calls, 1);
});

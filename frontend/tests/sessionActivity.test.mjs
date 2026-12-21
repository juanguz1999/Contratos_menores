import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import vm from 'node:vm';

const source = await readFile(new URL('../../app/static/session_activity.js', import.meta.url), 'utf8');
const context = vm.createContext({ AbortController, setTimeout, clearTimeout });
vm.runInContext(source, context);
const Controller = context.CMSesionActividad;

test('el controlador puede cargarse otra vez tras reemplazar el documento HTML', () => {
  assert.doesNotThrow(() => vm.runInContext(source, context));
});

test('la llamada nativa de fetch conserva el contexto del navegador', async () => {
  vm.runInContext(`globalThis.fetch = function () {
    if (this !== globalThis) throw new Error('Illegal invocation');
    return Promise.resolve({ ok: true, json: async () => ({ usuario: 7, inicio: 1, ahora: 1000, absoluta: 29000, inactividad: 2800 }) });
  }`, context);
  const frames = [];
  const c = new Controller({ tab: { hidden: false }, clock: () => 1000000,
    render: state => frames.push(state), clear: () => {} });
  await c.renew();
  assert.equal(c.deadlines.usuario, 7);
  assert.equal(frames.length, 0);
});

function harness() {
  let time = 1000000, calls = 0;
  const tab = { hidden: false };
  const frames = [];
  const start = 1000;
  const control = new Controller({ tab, clock: () => time, render: state => frames.push(state), clear: () => frames.push(null),
    fetcher: async () => { calls++; return { ok: true, json: async () => ({ usuario: 7, inicio: start,
      ahora: time / 1000, absoluta: start + 8 * 3600, inactividad: time / 1000 + 1800 }) }; } });
  return { control, tab, frames, advance: ms => { time += ms; }, calls: () => calls };
}

test('la sesión persistente no presenta cuenta regresiva y sigue detectando revocación', async () => {
  const h = harness();
  h.control.fetcher = async () => ({ ok: true, json: async () => ({
    usuario: 7, inicio: 1, ahora: 1000, absoluta: null, inactividad: null, persistente: true,
  }) });
  await h.control.renew();
  h.advance(48 * 3600000);
  h.control.paint();
  assert.equal(h.control.expired, false);
  assert.equal(h.frames.at(-1), null);
  h.control.fetcher = async () => ({ status: 401, ok: false });
  await h.control.renew();
  assert.equal(h.control.expired, true);
  assert.equal(h.frames.at(-1).expired, true);
});

test('la actividad después de quince minutos renueva inactividad sin ampliar las ocho horas', async () => {
  const h = harness();
  await h.control.renew();
  const deadline = h.control.deadlines.absoluta;
  h.advance(20 * 60000); h.control.activate(); await h.control.renew();
  assert.equal(h.control.deadlines.absoluta, deadline);
  assert.equal(h.control.expired, false);
  assert.equal(h.calls(), 2);
});

test('una pestaña oculta o sin interacción reciente no emite latidos periódicos', async () => {
  const h = harness(); await h.control.renew();
  h.advance(5 * 60000); h.control.check();
  assert.equal(h.calls(), 1);
  h.tab.hidden = true; h.control.activate(); h.control.check();
  assert.equal(h.calls(), 1);
});

test('al acercarse el límite absoluto avisa que hay que iniciar sesión en otra pestaña', async () => {
  const h = harness(); await h.control.renew();
  h.advance((8 * 60 - 4) * 60000); await h.control.renew(); h.control.paint();
  const state = h.frames.at(-1);
  assert.equal(state.reauth, true);
  assert.equal(state.expired, false);
  assert.equal(state.minutes, 4);
});

test('el cálculo usa la hora del servidor y no una duración reiniciada por cada página', () => {
  const h = harness();
  h.control.accept({ usuario: 7, inicio: 1, ahora: 20000, absoluta: 20200, inactividad: 21800 });
  h.control.paint();
  assert.equal(h.frames.at(-1).minutes, 4);
  h.advance(201000); h.control.paint();
  assert.equal(h.control.expired, true);
});

test('la sesión revocada se avisa sin navegar ni destruir el formulario y puede revalidarse', async () => {
  const h = harness();
  h.control.fetcher = async () => ({ status: 401, ok: false });
  await h.control.renew();
  assert.equal(h.frames.at(-1).expired, true);
  h.advance(31000);
  h.control.fetcher = async () => ({ ok: true, json: async () => ({ usuario: 7, inicio: 900, ahora: 1031, absoluta: 29000, inactividad: 2831 }) });
  await h.control.renew();
  assert.equal(h.control.expired, false);
});

test('un fallo de red y un cambio de cuenta no se anuncian como renovación exitosa', async () => {
  const h = harness();
  h.control.fetcher = async () => { throw new Error('network'); };
  await h.control.renew();
  assert.match(h.frames.at(-1).error, /conexión/);
  h.control.accept({ usuario: 7, inicio: 1, ahora: 1000, absoluta: 20000, inactividad: 2800 });
  assert.equal(h.control.accept({ usuario: 8, inicio: 1, ahora: 1000, absoluta: 20000, inactividad: 2800 }), false);
  assert.equal(h.control.expired, true);
});

test('una respuesta tardía del controlador anterior no muestra avisos después de detenerlo', async () => {
  const h = harness();
  let finish;
  h.control.fetcher = () => new Promise(resolve => { finish = resolve; });
  const pending = h.control.renew();
  h.control.stop();
  finish({ status: 401, ok: false });
  await pending;
  assert.equal(h.frames.length, 0);
});

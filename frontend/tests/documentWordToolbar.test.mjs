import test, { before, after } from 'node:test';
import assert from 'node:assert/strict';
import { createApp } from 'vue';
import { renderToString } from '@vue/server-renderer';
import { createServer } from 'vite';
import vue from '@vitejs/plugin-vue';
import { JSDOM } from 'jsdom';

let server, component;
before(async () => {
  server = await createServer({ configFile: false, plugins: [vue()],
    server: { middlewareMode: true, hmr: false, watch: null } });
  component = (await server.ssrLoadModule('/src/DocumentoWordToolbar.vue')).default;
});
after(async () => { await server?.close(); });
const render = async props => new JSDOM(await renderToString(createApp(component, props))).window.document;

test('al abrir informa de la carga y no ofrece guardar antes de estar listo', async () => {
  const doc = await render({});
  assert.equal(doc.querySelector('[role="status"]').textContent.trim(), 'Abriendo documento…');
  assert.equal(doc.querySelector('button'), null);
  assert.equal(doc.querySelector('h2').textContent, 'Editar documento Word');
});

test('muestra el nombre del archivo como texto y diferencia la sincronización del guardado', async () => {
  const title = '<img src=x onerror=alert(1)>.docx';
  for (const pending of [false, true]) {
    const doc = await render({ title, ready: true, pending });
    assert.equal(doc.querySelector('h2').textContent, title);
    assert.equal(doc.querySelector('img'), null);
    assert.equal(doc.querySelector('[role="status"]').textContent.trim(), pending ? 'Sincronizando…' : 'Editor listo');
    assert.equal(doc.querySelector('button').disabled, false);
  }
});

test('durante el guardado deshabilita el botón y comunica la confirmación pendiente', async () => {
  const doc = await render({ ready: true, busy: true });
  assert.equal(doc.querySelector('[role="status"]').textContent.trim(), 'Confirmando guardado…');
  assert.equal(doc.querySelector('button').disabled, true);
  assert.equal(doc.querySelector('button').getAttribute('aria-busy'), 'true');
});

test('un fallo al abrir permite volver y un fallo durante la edición permite reintentar guardar', async () => {
  for (const ready of [false, true]) {
    const doc = await render({ ready, error: true });
    assert.equal(doc.querySelector('[role="status"]').textContent.trim(), 'Revise el aviso');
    assert.equal(doc.querySelector('button').textContent.trim(), ready ? 'Guardar y volver' : 'Volver al formulario');
  }
});

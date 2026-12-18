import test, { before, after } from 'node:test';
import assert from 'node:assert/strict';
import { createApp } from 'vue';
import { renderToString } from '@vue/server-renderer';
import { createServer } from 'vite';
import vue from '@vitejs/plugin-vue';

let server;
let component;
before(async () => {
  server = await createServer({ configFile: false, plugins: [vue()],
    server: { middlewareMode: true, hmr: false, watch: null } });
  component = (await server.ssrLoadModule('/src/OrganizacionCreador.vue')).default;
});
after(async () => { await server?.close(); });

test('muestra persona, gerencia y área sin necesitar desplegar un panel', async () => {
  const html = await renderToString(createApp(component, { creador: {
    nombre: 'Persona QA', gerencia: 'Gerencia QA', area: 'Departamento QA',
  } }));
  for (const texto of ['Creado por', 'Gerencia del creador', 'Área del creador',
    'Persona QA', 'Gerencia QA', 'Departamento QA']) assert.ok(html.includes(texto));
  assert.ok(!html.includes('<details'));
});

test('explica que no hay un origen histórico y conserva los datos parciales', async () => {
  const html = await renderToString(createApp(component, { creador: { nombre: 'Persona QA', area: 'Área QA' } }));
  assert.ok(html.includes('No registrada al crear'));
  assert.ok(html.includes('Área QA'));
  assert.ok(!html.includes('undefined'));
});

test('escapa nombres del directorio para impedir que se interpreten como HTML', async () => {
  const html = await renderToString(createApp(component, { creador: { nombre: '<script>privado</script>' } }));
  assert.ok(!html.includes('<script>'));
  assert.ok(html.includes('&lt;script&gt;'));
});

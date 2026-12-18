import test, { before, after } from 'node:test';
import assert from 'node:assert/strict';
import { createApp } from 'vue';
import { renderToString } from '@vue/server-renderer';
import { createServer } from 'vite';
import vue from '@vitejs/plugin-vue';
import { readFileSync } from 'node:fs';

let server, component;
before(async () => {
  server = await createServer({ configFile: false, plugins: [vue()],
    server: { middlewareMode: true, hmr: false, watch: null } });
  component = (await server.ssrLoadModule('/src/DocumentoFormattedText.vue')).default;
});
after(async () => { await server?.close(); });

const render = (text, inlineMode = true) => renderToString(createApp(component, { text, inlineMode }));

test('un párrafo del editor continúa la frase sin insertar un bloque ni mostrar metadatos', async () => {
  const html = await render('[[p:a=left]]Jr. Lima **S/N**');
  assert.match(html, /^<span[^>]*de-formatted--inline/);
  assert.match(html, /Jr\. Lima <strong>S\/N<\/strong>/);
  assert.doesNotMatch(html, /<div|<p|\[\[p:/);
});

test('la alineación sola no convierte el texto de una frase en otro párrafo', async () => {
  for (const alignment of ['left', 'center', 'right', 'justify']) {
    const html = await render(`[[p:a=${alignment}]]Texto de la frase`);
    assert.match(html, /^<span[^>]*de-formatted--inline/);
    assert.doesNotMatch(html, /\[\[p:/);
  }
});

test('mantiene párrafos, listas, títulos y formatos de bloque elegidos explícitamente', async () => {
  for (const text of ['Uno\nDos', '[[p:a=left;l=n;d=0;n=1]]1. Uno',
    '[[p:a=left]]• Uno', '[[p:a=left]]## Título', '[[p:a=left;i=2]]Texto',
    '[[p:a=left;h=1]]Texto', '[[p:a=left;b=1]]Texto', '[[p:a=left;s=1.5]]Texto']) {
    const html = await render(text);
    assert.match(html, /^<div/);
    assert.doesNotMatch(html, /\[\[p:/);
  }
});

test('las vistas de apartados completos conservan sus párrafos', async () => {
  const html = await render('[[p:a=right]]Texto independiente', false);
  assert.match(html, /<p style="text-align:right">Texto independiente<\/p>/);
});

test('el texto continuo conserva negritas y escapa HTML ajeno', async () => {
  const html = await render('[[p:a=left]]**Lugar** <script>alert(1)</script>');
  assert.match(html, /<strong>Lugar<\/strong>/);
  assert.match(html, /&lt;script&gt;/);
  assert.doesNotMatch(html, /<script>/);
});

test('el objetivo específico conserva el párrafo en blanco con su alineación', async () => {
  const { objetivo } = JSON.parse(readFileSync(new URL('../../tests/fixtures/objetivo_formato.json', import.meta.url), 'utf8'));
  const html = await render(objetivo, false);
  assert.match(html, /<p style="text-align:justify;min-height:1lh"><\/p>/);
  assert.match(html, /<strong>2\.2 OBJETIVO ESPECIFICO<\/strong>/);
  assert.equal((html.match(/<li/g) || []).length, 2);
  assert.doesNotMatch(html, /\[\[p:/);
});

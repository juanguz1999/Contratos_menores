import test from 'node:test';
import assert from 'node:assert/strict';
import { JSDOM } from 'jsdom';
import { jsonToLegacy, legacyToHtml } from '../src/documentRichCodec.js';
import { ListBackspace, ParagraphFormats } from '../src/documentRichExtensions.js';

const dom = new JSDOM('<!doctype html><html><body></body></html>');
for (const key of ['window', 'document', 'Node', 'HTMLElement', 'DOMParser', 'MutationObserver']) globalThis[key] = dom.window[key];
Object.defineProperty(globalThis, 'navigator', { value: dom.window.navigator, configurable: true });
const { Editor } = await import('@tiptap/core');
const { default: StarterKit } = await import('@tiptap/starter-kit');
const { default: TextAlign } = await import('@tiptap/extension-text-align');

function editorFor(value) {
  return new Editor({ extensions: [StarterKit, TextAlign.configure({ types: ['paragraph', 'heading', 'listItem'] }), ParagraphFormats, ListBackspace], content: legacyToHtml(value) });
}

test('abre listas antiguas y continúa la numeración después de un párrafo', () => {
  const editor = editorFor('1. **OBJETIVO GENERAL**\nDescripción\n\n1. **OBJETIVOS ESPECÍFICOS**\n• Primero');
  const result = jsonToLegacy(editor.getJSON());
  assert.match(result, /^1\. \*\*OBJETIVO GENERAL\*\*/);
  assert.match(result, /2\. \*\*OBJETIVOS ESPECÍFICOS\*\*/);
  assert.match(result, /• Primero/);
  editor.destroy();
});

test('conserva la alineación de varios párrafos al convertir entre formatos', () => {
  const editor = editorFor('Uno\nDos\nTres');
  editor.commands.selectAll();
  editor.commands.setTextAlign('right');
  const saved = jsonToLegacy(editor.getJSON());
  assert.equal((saved.match(/\[\[p:a=right\]\]/g) || []).length, 3);
  assert.match(legacyToHtml(saved), /style="text-align:right"/);
  editor.destroy();
});

test('mantiene sangría, sombreado, bordes e interlineado de un borrador', () => {
  const input = '[[p:a=justify;i=2;s=1.5;h=1;b=1]]Texto con formato';
  const editor = editorFor(input);
  assert.equal(jsonToLegacy(editor.getJSON()), input);
  editor.destroy();
});

test('retroceso sale de una lista en dos pasos', () => {
  const editor = editorFor('1. Título');
  editor.commands.setTextSelection(3);
  editor.view.dom.dispatchEvent(new dom.window.KeyboardEvent('keydown', { key: 'Backspace', bubbles: true, cancelable: true }));
  assert.match(jsonToLegacy(editor.getJSON()), /^\[\[p:i=1\]\]Título$/);
  editor.view.dom.dispatchEvent(new dom.window.KeyboardEvent('keydown', { key: 'Backspace', bubbles: true, cancelable: true }));
  assert.equal(jsonToLegacy(editor.getJSON()), 'Título');
  editor.destroy();
});

test('conserva el formato de un elemento de lista después de reabrirlo', () => {
  const editor = editorFor('• Uno');
  editor.commands.setTextSelection(3);
  editor.commands.updateAttributes('listItem', { indent: 2 });
  const saved = jsonToLegacy(editor.getJSON());
  assert.equal(saved, '[[p:i=2]]• Uno');
  const reopened = editorFor(saved);
  assert.equal(jsonToLegacy(reopened.getJSON()), saved);
  editor.destroy();
  reopened.destroy();
});

test('conserva saltos de línea con la alineación del párrafo', () => {
  const editor = editorFor('Texto');
  editor.commands.setContent('<p style="text-align:right">Primero<br>Segundo</p>');
  const saved = jsonToLegacy(editor.getJSON());
  assert.equal(saved, '[[p:a=right]]Primero\n[[p:a=right]]Segundo');
  editor.destroy();
});

test('guarda explícitamente el formato del texto editado sin negritas elegidas', () => {
  const editor = editorFor('Responsabilidad: texto normal');
  assert.equal(jsonToLegacy(editor.getJSON(), true), '[[p:a=left]]Responsabilidad: texto normal');
  editor.destroy();
});

test('listas nuevas conservan niveles y reinicios al guardar y reabrir', () => {
  const editor = editorFor('');
  editor.commands.setContent('<ol><li><p>Principal</p><ul><li><p>Detalle</p></li></ul></li><li><p>Segundo</p></li></ol><p>Separador</p><ol><li><p>Reinicio</p></li></ol>');
  const saved = jsonToLegacy(editor.getJSON(), true);
  const reopened = editorFor(saved);
  assert.equal(jsonToLegacy(reopened.getJSON(), true), saved);
  const root = reopened.getJSON().content;
  assert.equal(root[0].content[0].content[1].type, 'bulletList');
  assert.equal(root[2].attrs.start, 1);
  editor.destroy();
  reopened.destroy();
});

test('editar un párrafo en blanco no duplica ni elimina la separación de los objetivos', () => {
  const source = '[[p:a=left]]**2.1 OBJETIVO GENERAL**\n[[p:a=justify]]Descripción general\n[[p:a=justify]]\n[[p:a=justify]]**2.2 OBJETIVO ESPECIFICO**\n[[p:a=justify]]Descripción específica';
  const editor = editorFor(source);
  const saved = jsonToLegacy(editor.getJSON(), true);
  assert.equal(saved.split('\n').length, 5);
  assert.equal(saved.split('\n')[2], '');
  const reopened = editorFor(saved);
  assert.equal(jsonToLegacy(reopened.getJSON(), true), saved);
  editor.destroy();
  reopened.destroy();
});

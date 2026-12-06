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

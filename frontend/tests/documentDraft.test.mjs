import test from 'node:test';
import assert from 'node:assert/strict';
import { EditorDraftStore, verifyEditorSession } from '../src/documentDraft.js';

function fixture(options = {}) {
  const data = new Map();
  const storage = { getItem: key => data.get(key), setItem: (key, value) => data.set(key, value), removeItem: key => data.delete(key) };
  const store = new EditorDraftStore({ storage, userId: 7, documentId: 12, edition: 3, now: () => 1000, ...options });
  const snapshot = { tipo: 'TDR', step: 2, chief: '9', response: 'Subsanado', creationKey: 'clave-de-idempotencia-qa',
    values: { finalidad_publica: '[[p:a=justify]]**Texto en negrita**\n1. Uno\n2. Dos', descripcion_servicio_items: [['1', 'Servicio', '1']] } };
  return { data, storage, store, snapshot };
}

test('recupera texto enriquecido, tablas, selección y paso tras recargar la pestaña', () => {
  const { store, snapshot, storage } = fixture();
  assert.equal(store.save(snapshot), true);
  const reopened = new EditorDraftStore({ storage, userId: 7, documentId: 12, edition: 3, now: () => 2000 });
  assert.deepEqual(reopened.read(), snapshot);
});

test('la copia queda aislada por persona, documento y edición', () => {
  const { store, snapshot, storage } = fixture();
  store.save(snapshot);
  for (const options of [{ userId: 8 }, { documentId: 13 }, { edition: 4 }]) {
    assert.equal(new EditorDraftStore({ storage, userId: 7, documentId: 12, edition: 3, now: () => 2000, ...options }).read(), null);
  }
});

test('una copia corrupta, vencida o un almacenamiento bloqueado no rompe el editor', () => {
  const { store, data, snapshot, storage } = fixture();
  data.set(store.key, '{incompleto');
  assert.equal(store.read(), null);
  store.save(snapshot);
  assert.equal(new EditorDraftStore({ storage, userId: 7, documentId: 12, edition: 3, now: () => 13 * 3600000 }).read(), null);
  storage.setItem = () => { throw new Error('QuotaExceededError'); };
  assert.equal(store.save(snapshot), false);
});

test('descartar la copia no altera el documento ni las copias de otra persona', () => {
  const { store, snapshot, storage } = fixture();
  const other = new EditorDraftStore({ storage, userId: 8, documentId: 12, edition: 3, now: () => 1000 });
  store.save(snapshot); other.save(snapshot); store.discard();
  assert.equal(store.read(), null);
  assert.deepEqual(other.read(), snapshot);
});

test('una sesión vencida o una cuenta distinta impiden enviar y conservan la copia', async () => {
  const { store, snapshot } = fixture();
  store.save(snapshot);
  for (const status of [401, 403]) {
    await assert.rejects(verifyEditorSession(7, async () => ({ status, ok: false })), /sesión venció/);
  }
  await assert.rejects(verifyEditorSession(7, async () => ({ ok: true, json: async () => ({ usuario: 8 }) })), /otra cuenta/);
  assert.deepEqual(store.read(), snapshot);
});

test('después de iniciar sesión con la misma cuenta se permite volver a guardar', async () => {
  const data = await verifyEditorSession(7, async (_url, options) => {
    assert.equal(options.credentials, 'same-origin');
    return { ok: true, json: async () => ({ usuario: 7, absoluta: 30000 }) };
  });
  assert.equal(data.usuario, 7);
});

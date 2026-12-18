import test from 'node:test';
import assert from 'node:assert/strict';
import { documentQuery, filterDocuments } from '../src/tdrWorkspace.js';

const items = [
  { id: 1, type: 'TDR', code: 'TDR-001', title: 'Conexión de las sedes', area: 'Ingeniería', status: 'Borrador' },
  { id: 2, type: 'EETT', title: 'Equipos', author: 'Persona QA', status: 'Conforme', optionalPending: true },
  { id: 3, type: 'TDR', title: 'Servicio', status: 'Conforme', optionalPending: false },
  { id: 4, type: 'TDR', title: 'Servicio finalizado', status: 'En expediente', caseId: 9 },
];

test('busca por código, título, área o elaborador sin exigir tildes ni mayúsculas', () => {
  for (const q of ['tdr-001', 'CONEXION', 'ingenieria']) assert.deepEqual(filterDocuments(items, { q }).map(item => item.id), [1]);
  assert.deepEqual(filterDocuments(items, { q: 'persona qa' }).map(item => item.id), [2]);
});

test('combina el tipo y el estado sin mutar el listado original', () => {
  assert.deepEqual(filterDocuments(items, { tipo: 'TDR', estado: 'BORRADOR' }).map(item => item.id), [1]);
  assert.equal(filterDocuments(items, { tipo: 'EETT', q: 'sedes' }).length, 0);
  assert.equal(items.length, 4);
});

test('conforme incluye expedientes y disponible excluye documentos vinculados o pendientes de confirmación', () => {
  assert.deepEqual(filterDocuments(items, { estado: 'CONFORME' }).map(item => item.id), [2, 3, 4]);
  assert.deepEqual(filterDocuments(items, { estado: 'DISPONIBLE' }).map(item => item.id), [3]);
});

test('la consulta del servidor conserva filtros, pagina y bandeja y codifica el texto del usuario', () => {
  const url = new URL(documentQuery({ q: 'A&B #<texto>', tipo: 'TDR', estado: 'OBSERVADO' }, 3), 'https://example.invalid');
  assert.equal(url.pathname, '/tdr-eett');
  assert.equal(url.searchParams.get('q'), 'A&B #<texto>');
  assert.equal(url.searchParams.get('page'), '3');
  assert.equal(url.searchParams.get('tipo'), 'TDR');
  assert.equal(url.searchParams.get('estado'), 'OBSERVADO');
  assert.equal(url.hash, '#bandeja');
  assert.equal(documentQuery({}), '/tdr-eett#bandeja');
});

import test from 'node:test';
import assert from 'node:assert/strict';
import { requestProposal, requestCurrentProposal } from '../src/documentAiProposal.js';

test('rechaza JSON válido con estructura inválida', async () => {
  for (const body of [null, [], { campos: [] }, { campos: {}, pendientes: null }]) {
    await assert.rejects(requestProposal({}, async () => ({ ok: true, json: async () => body })), /respuesta inválida/);
  }
});

test('limita la espera de red y devuelve un error entendible', async () => {
  const fetcher = (_url, options) => new Promise((_resolve, reject) => {
    options.signal.addEventListener('abort', () => reject(new DOMException('Cancelada', 'AbortError')));
  });
  await assert.rejects(requestProposal({}, fetcher, 5), /tardó demasiado/);
});

test('conserva la propuesta y transmite solo el payload esperado', async () => {
  const payload = { tipo: 'TDR', paso: 'objeto', datos: { actividades: '' } };
  const proposal = { campos: { actividades: 'Revisar el alcance.' }, pendientes: [] };
  const result = await requestProposal(payload, async (url, options) => {
    assert.equal(url, '/documentos-tecnicos/ia/completar');
    assert.deepEqual(JSON.parse(options.body), payload);
    assert.equal(options.credentials, 'same-origin');
    return { ok: true, json: async () => proposal };
  });
  assert.deepEqual(result, proposal);
});

test('no aplica una propuesta si se editó el contexto durante la consulta', async () => {
  const current = { denominacion: 'Pedido original', tipo: 'TDR' };
  const fetcher = async () => {
    current.denominacion = 'Pedido corregido por el usuario';
    return { ok: true, json: async () => ({ campos: { actividades: 'Propuesta antigua' }, pendientes: [] }) };
  };
  await assert.rejects(requestCurrentProposal({ datos: { ...current } }, () => ({ ...current }), fetcher), /documento cambió/);
  assert.equal(current.denominacion, 'Pedido corregido por el usuario');
});

test('acepta una propuesta cuyo contexto sigue vigente', async () => {
  const current = { denominacion: 'Pedido original', tipo: 'EETT' };
  const proposal = { campos: { transporte: 'Información de prueba' }, pendientes: [] };
  const result = await requestCurrentProposal({ datos: { ...current } }, () => ({ ...current }), async () => ({ ok: true, json: async () => proposal }));
  assert.deepEqual(result, proposal);
});

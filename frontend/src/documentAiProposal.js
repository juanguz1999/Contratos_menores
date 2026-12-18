export async function requestProposal(payload, fetcher = fetch, timeoutMs = 115000) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetcher('/documentos-tecnicos/ia/completar', {
      method: 'POST', credentials: 'same-origin', signal: controller.signal,
      headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(typeof result?.detail === 'string' ? result.detail : 'No se pudo obtener la propuesta. Sus datos se conservan.');
    if (!result || typeof result.campos !== 'object' || Array.isArray(result.campos) || !result.campos || !Array.isArray(result.pendientes)) {
      throw new Error('La asistencia devolvió una respuesta inválida. Sus datos se conservan.');
    }
    return result;
  } catch (error) {
    if (error?.name === 'AbortError') throw new Error('La asistencia tardó demasiado. Sus datos se conservan; intente nuevamente.');
    if (error instanceof SyntaxError) throw new Error('No se pudo leer la propuesta. Sus datos se conservan; intente nuevamente.');
    throw error;
  } finally {
    clearTimeout(timeout);
  }
}

export async function requestCurrentProposal(payload, readCurrentData, fetcher = fetch) {
  const submitted = JSON.stringify(payload.datos);
  const proposal = await requestProposal(payload, fetcher);
  if (JSON.stringify(readCurrentData()) !== submitted) {
    throw new Error('El contenido del documento cambió durante la consulta. La propuesta anterior no se aplicó; vuelva a solicitarla con los datos actuales.');
  }
  return proposal;
}

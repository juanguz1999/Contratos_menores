/** @typedef {{ tid: number, edition: number }} WordDocumentReference */

function savedConfiguration(response, html) {
  const page = new DOMParser().parseFromString(html, 'text/html');
  const payload = page.getElementById('documento-editor-config');
  let config;
  try { config = payload ? JSON.parse(payload.textContent) : null; }
  catch { throw new Error('No se pudo interpretar la confirmación del guardado. Conserve esta página y vuelva a intentarlo.'); }
  if (config?.error) {
    const failure = new Error(config.error);
    failure.field = config.campo_error || '';
    throw failure;
  }
  if (!response.ok || !config) {
    throw new Error('No se pudo confirmar el guardado para abrir Word. Sus datos siguen en el formulario; revise el aviso o vuelva a intentarlo.');
  }
  return config;
}

/** Guarda el borrador y obtiene su edición confirmada sin abandonar el formulario.
 * @returns {Promise<WordDocumentReference>}
 */
export async function saveWordDraft(data, { userId, documentId, fetcher = (...args) => globalThis.fetch(...args) }) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 45000);
  data.set('abrir_word', '1');
  data.set('paso_ui', 'envio');
  try {
    const response = await fetcher('/documentos-tecnicos/guardar', {
      method: 'POST', body: data, credentials: 'same-origin', cache: 'no-store', signal: controller.signal,
    });
    const config = savedConfiguration(response, await response.text());
    if (!Number.isInteger(config.tid) || config.tid < 1 || !Number.isInteger(config.edicion) || config.edicion < 1
        || config.autor_id !== userId || (documentId && config.tid !== documentId)) {
      throw new Error('El guardado no corresponde a este documento o usuario. Conserve esta página y vuelva a comprobar su sesión.');
    }
    if (!config.word_editor_disponible) throw new Error('La edición Word ya no está disponible. El borrador está guardado.');
    return { tid: config.tid, edition: config.edicion };
  } catch (error) {
    if (error.name === 'AbortError') throw new Error('No se pudo confirmar el guardado a tiempo. Sus datos siguen aquí; compruebe la conexión antes de volver a intentarlo.');
    if (error instanceof TypeError) throw new Error('No se pudo conectar para abrir Word. Sus datos siguen en el formulario; vuelva a intentarlo.');
    throw error;
  } finally { clearTimeout(timeout); }
}

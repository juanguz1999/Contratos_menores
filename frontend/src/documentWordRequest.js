// Reintentos acotados; nunca repetir automáticamente un comando de guardado.
const transient = new Set([429, 500, 502, 503, 504]);
export class WordRequestError extends Error {
  constructor(message, status = 0) {
    super(message);
    this.status = status;
  }
}

function failureMessage(status) {
  if (status === 401) return 'Su sesión venció. Inicie sesión con la misma cuenta en otra pestaña y vuelva a intentar aquí.';
  if (status === 403) return 'No se autorizó esta operación. Compruebe su sesión y sus permisos antes de volver a intentar.';
  if (status === 409) return 'El borrador o la sesión de Word cambió. Vuelva al formulario y compruebe la versión antes de abrir Word otra vez.';
  if (status === 429) return 'El servicio está atendiendo muchas solicitudes. Espere unos segundos y vuelva a intentar.';
  if (transient.has(status)) return `El servicio de Word no respondió correctamente (HTTP ${status}). Puede volver a intentar desde esta pantalla.`;
  return `No se pudo completar la operación de Word (HTTP ${status}). Vuelva al formulario para comprobar su documento.`;
}

export async function wordRequest(path, { method = 'GET', body, signal, onRetry = () => {} } = {},
  { fetcher = globalThis.fetch, sleep = ms => new Promise(resolve => setTimeout(resolve, ms)), random = Math.random } = {}) {
  const retryAllowed = method === 'GET' || path.endsWith('/abrir');
  const deadline = Date.now() + (path.endsWith('/abrir') ? 60000 : 15000);
  for (let attempt = 0; ; attempt += 1) {
    signal?.throwIfAborted();
    const remaining = deadline - Date.now();
    if (remaining <= 0) throw new WordRequestError('Word está tardando en responder. Puede volver a intentar desde esta pantalla.');
    let response;
    try {
      response = await fetcher(path, { method, body, credentials: 'same-origin', cache: 'no-store',
        headers: { Accept: 'application/json', 'X-Sesion-Pasiva': '1' },
        signal: signal ? AbortSignal.any([signal, AbortSignal.timeout(remaining)]) : AbortSignal.timeout(remaining) });
    } catch (error) {
      if (signal?.aborted) throw error;
      throw new WordRequestError('Se interrumpió la conexión con Word. Compruebe su conexión y vuelva a intentar; no se confirmó la operación.');
    }
    if (response.redirected) throw new WordRequestError(failureMessage(401), 401);
    const result = await response.json().catch(() => null);
    if (response.ok) {
      if (!result || typeof result !== 'object' || Array.isArray(result)) {
        throw new WordRequestError('El servidor devolvió una respuesta inesperada. Compruebe su sesión y vuelva a intentar.');
      }
      return result;
    }
    if (!retryAllowed || !transient.has(response.status) || attempt >= 2) {
      throw new WordRequestError(typeof result?.detail === 'string' ? result.detail : failureMessage(response.status), response.status);
    }
    onRetry(attempt + 2);
    const suggested = Number(response.headers.get('Retry-After'));
    const delay = Math.min(2000, Math.max(500 * 2 ** attempt + random() * 250, Number.isFinite(suggested) ? suggested * 1000 : 0));
    await sleep(Math.min(delay, Math.max(0, deadline - Date.now())));
  }
}

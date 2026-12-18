import { computed, onBeforeUnmount, ref, watch } from 'vue';

export function pdfError(file, maxMb = 25) {
  if (!file) return '';
  if (!/\.pdf$/i.test(file.name)) return 'Seleccione un archivo con extensión .pdf.';
  if (!file.size) return 'El archivo está vacío. Seleccione un PDF válido.';
  if (file.size > maxMb * 1024 * 1024) return `El archivo supera el límite de ${maxMb} MB.`;
  return '';
}

export async function uploadJson(url, options = {}, fetcher = fetch, timeoutMs = 45000) {
  const controller = new AbortController();
  const cancel = () => controller.abort();
  if (options.signal?.aborted) controller.abort();
  options.signal?.addEventListener('abort', cancel, { once: true });
  const timer = setTimeout(cancel, timeoutMs);
  try {
    const response = await fetcher(url, { credentials: 'same-origin', cache: 'no-store', ...options,
      headers: { Accept: 'application/json', ...options.headers }, signal: controller.signal });
    if (response.redirected || response.status === 401) throw new Error('Su sesión venció. Inicie sesión en otra pestaña para conservar los datos de este formulario.');
    if (response.status === 403) throw new Error('No tiene permiso para realizar esta acción. Consulte al administrador.');
    if (response.status === 413) throw new Error('El servidor rechazó el tamaño del archivo.');
    const data = await response.json().catch(() => null);
    if (!response.ok) throw new Error([data?.mensaje, data?.error, data?.detail].find(value => typeof value === 'string') || 'No se pudo completar la solicitud. Inténtelo nuevamente.');
    if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error('El servidor devolvió una respuesta inválida. Inténtelo nuevamente.');
    return data;
  } catch (error) {
    if (error instanceof TypeError) throw new Error('No se pudo conectar con el servidor. Sus datos se conservan; intente nuevamente.');
    throw error;
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener('abort', cancel);
  }
}

export function usePdfValidation(file, maxMb) {
  const status = ref('');
  const message = ref('');
  let controller;
  let version = 0;
  async function validate() {
    const current = ++version;
    controller?.abort();
    const selected = file.value;
    message.value = pdfError(selected, maxMb);
    status.value = message.value ? 'bad' : '';
    if (!selected || message.value) return;
    controller = new AbortController();
    status.value = 'wait'; message.value = 'Verificando el documento PDF…';
    const data = new FormData(); data.set('campo', 'file'); data.set('file', selected);
    try {
      const result = await uploadJson('/tdr-eett/validar-firma', { method: 'POST', body: data, signal: controller.signal });
      if (current !== version) return;
      if (typeof result.ok !== 'boolean') throw new Error('No se pudo confirmar la validación. Vuelva a seleccionar el archivo.');
      status.value = result.ok ? 'ok' : 'bad';
      message.value = typeof result.mensaje === 'string' ? result.mensaje : result.ok ? 'PDF válido, sin firmar.' : 'El documento no cumple los requisitos.';
    } catch (error) {
      if (current !== version) return;
      status.value = 'bad';
      message.value = error.name === 'AbortError' ? 'La validación tardó demasiado. Vuelva a seleccionar el archivo para intentarlo otra vez.' : error.message;
    }
  }
  watch(file, validate, { flush: 'sync' });
  onBeforeUnmount(() => { version++; controller?.abort(); });
  return { status, message, validate, blocked: computed(() => ['bad', 'wait'].includes(status.value)) };
}

import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { pdfError, uploadJson } from './documentUpload.js';

export const findingPriority = item => {
  const value = String(item.severidad || '').toLowerCase().trim();
  return ['alta', 'media', 'baja'].includes(value) ? value : 'sin clasificar';
};

export function usePdfReview(file, type, maxMb) {
  const result = ref(null), error = ref(''), modal = ref(false), restored = ref(false);
  const busy = computed(() => result.value?.estado === 'EN_CURSO');
  const progress = computed(() => result.value?.total_bloques
    ? Math.min(99, Math.round((result.value.bloques_revisados || 0) / result.value.total_bloques * 100)) : 0);
  let version = 0, timer, controller;
  function reset() {
    version++; clearTimeout(timer); controller?.abort();
    result.value = null; error.value = ''; modal.value = false; restored.value = false;
  }
  function fail(failure, current) {
    if (current !== version) return;
    error.value = failure.name === 'AbortError' ? 'La consulta tardó demasiado. Puede intentar la revisión nuevamente.' : failure.message;
    result.value = null; modal.value = false;
  }
  function accept(data, token, current) {
    if (current !== version) return;
    if (!['EN_CURSO', 'EXITOSO', 'ERROR', 'SIN_REVISION'].includes(data.estado)) throw new Error('La respuesta de la revisión no es válida.');
    if (data.estado === 'ERROR') throw new Error(data.error || 'La revisión no pudo completarse.');
    if (data.estado === 'EXITOSO' && !Array.isArray(data.hallazgos)) throw new Error('No se pudieron leer los hallazgos de la revisión.');
    if (data.estado === 'EN_CURSO' && (typeof token !== 'string' || !token)) throw new Error('No se recibió el identificador de la revisión.');
    result.value = data;
    if (data.estado === 'EN_CURSO') {
      timer = setTimeout(() => poll(token, current), 4000);
    } else modal.value = false;
  }
  async function poll(token, current) {
    if (current !== version) return;
    try {
      const data = await uploadJson(`/tdr-eett/revision-ia-previa/${encodeURIComponent(token)}`, { signal: controller.signal });
      accept(data, token, current);
    } catch (failure) { fail(failure, current); }
  }
  async function start() {
    if (busy.value) return;
    reset(); const current = version;
    if (!file.value) { error.value = 'Primero seleccione el PDF que desea revisar.'; return; }
    if (pdfError(file.value, maxMb)) { error.value = pdfError(file.value, maxMb); return; }
    if (!type.value) { error.value = 'Primero seleccione si es TDR o EETT.'; return; }
    controller = new AbortController();
    result.value = { estado: 'EN_CURSO' }; modal.value = true;
    const data = new FormData(); data.set('file', file.value); data.set('tipo_documento', type.value);
    try {
      const response = await uploadJson('/tdr-eett/revision-ia-previa', { method: 'POST', body: data, signal: controller.signal });
      if (current === version) await pollStart(response, current);
    } catch (failure) { fail(failure, current); }
  }
  async function pollStart(data, current) {
    if (typeof data.token !== 'string' || !data.token) throw new Error('No se recibió el identificador de la revisión.');
    await poll(data.token, current);
  }
  async function restore() {
    const current = version; controller = new AbortController();
    try {
      const data = await uploadJson('/tdr-eett/revision-ia-previa/ultima', { signal: controller.signal });
      if (current !== version || data.estado === 'SIN_REVISION') return;
      restored.value = true; accept(data, data.token, current);
    } catch { /* La última revisión es opcional; no interrumpe un formulario nuevo. */ }
  }
  watch([file, type], reset, { flush: 'sync' });
  onMounted(restore);
  onBeforeUnmount(reset);
  return { result, error, modal, restored, busy, progress, start };
}

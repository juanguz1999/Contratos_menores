<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue';
import Dialog from 'primevue/dialog';
import DocumentoWordToolbar from './DocumentoWordToolbar.vue';
import { verifyEditorSession } from './documentDraft.js';

const props = defineProps({ tid: { type: Number, required: true }, edition: { type: Number, required: true }, user: { type: Number, required: true } });
const emit = defineEmits(['closed', 'saved']);
const ready = ref(false), busy = ref(false), error = ref(''), pending = ref(false);
const documentTitle = ref('');
let editor, alive = true, lastRenewal = 0;
let readyTimeout = null;
const containerId = `word-document-${props.tid}`;
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));

async function request(action, method = 'GET', body) {
  const response = await fetch(`/documentos-tecnicos/${props.tid}/word/${action}`, {
    method, body, credentials: 'same-origin', cache: 'no-store', headers: { 'X-Sesion-Pasiva': '1' },
    signal: AbortSignal.timeout(action === 'abrir' ? 60000 : 15000),
  });
  const result = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'No se pudo comunicar con el editor de Word.');
  return result;
}
async function activity(event) {
  pending.value = event.data === true;
  if (!pending.value || Date.now() - lastRenewal < 20000) return;
  lastRenewal = Date.now();
  try { await verifyEditorSession(props.user); } catch (failure) { error.value = failure.message; }
}
function loadApi(server) {
  if (window.DocsAPI?.DocEditor) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const script = document.createElement('script');
    const timeout = setTimeout(() => {
      script.remove();
      reject(new Error('El editor Word está tardando en responder. El borrador está guardado. Cierre el editor y vuelva a intentar.'));
    }, 20000);
    script.src = `${server}/web-apps/apps/api/documents/api.js`;
    script.onload = () => {
      clearTimeout(timeout);
      if (window.DocsAPI?.DocEditor) resolve();
      else reject(new Error('El servicio Word no devolvió un editor válido. El borrador permanece guardado.'));
    };
    script.onerror = () => { clearTimeout(timeout); script.remove(); reject(new Error('No se pudo cargar el editor de Word. El borrador permanece guardado.')); };
    document.head.append(script);
  });
}
async function open() {
  try {
    await verifyEditorSession(props.user);
    const body = new FormData(); body.set('edicion', String(props.edition));
    const result = await request('abrir', 'POST', body);
    documentTitle.value = result.config?.document?.title || '';
    await loadApi(result.server);
    await nextTick();
    if (!alive) return;
    readyTimeout = setTimeout(() => { error.value = 'Word no terminó de abrir. El borrador está guardado. Cierre el editor y vuelva a intentar.'; }, 45000);
    editor = new window.DocsAPI.DocEditor(containerId, { ...result.config, width: '100%', height: '100%',
      events: { onDocumentReady: () => { clearTimeout(readyTimeout); error.value = ''; ready.value = true; }, onDocumentStateChange: activity,
        onError: () => { clearTimeout(readyTimeout); error.value = 'El editor encontró un problema. Manténgalo abierto para conservar sus cambios y vuelva a intentar guardar.'; } },
    });
  } catch (failure) { clearTimeout(readyTimeout); error.value = ['TimeoutError', 'AbortError'].includes(failure.name)
    ? 'No se pudo conectar con Word a tiempo. El borrador permanece guardado. Cierre el editor y vuelva a intentar.'
    : failure instanceof TypeError ? 'No se pudo iniciar Word. El borrador permanece guardado. Cierre el editor y vuelva a intentar.' : failure.message; }
}
async function saveAndClose() {
  if (busy.value) return;
  busy.value = true; error.value = '';
  try {
    await verifyEditorSession(props.user);
    const deadline = Date.now() + 45000;
    while (pending.value && Date.now() < deadline && alive) await pause(250);
    if (pending.value) throw new Error('Word todavía está sincronizando. Espere unos segundos y vuelva a guardar.');
    const before = await request('guardar', 'POST');
    if (!before.sin_cambios) {
      let saved = false;
      while (Date.now() < deadline && alive) {
        const status = await request('estado');
        if (status.key !== before.key) throw new Error('La sesión de Word cambió. No cierre el editor hasta comprobar el guardado.');
        if (status.guardados > before.guardados) { saved = true; break; }
        await pause(900);
      }
      if (!saved) throw new Error('No se confirmó el guardado. Mantenga Word abierto y vuelva a intentarlo.');
    }
    ready.value = false;
    emit('saved');
  } catch (failure) { error.value = failure.message; }
  finally { busy.value = false; }
}
function warnUnload(event) {
  if (!ready.value) return;
  event.preventDefault(); event.returnValue = '';
}
onMounted(() => { window.addEventListener('beforeunload', warnUnload); open(); });
onBeforeUnmount(() => { alive = false; clearTimeout(readyTimeout); editor?.destroyEditor(); window.removeEventListener('beforeunload', warnUnload); });
</script>

<template>
  <Dialog :visible="true" modal :closable="false" :close-on-escape="false" class="dw-dialog" :draggable="false" aria-label="Editar documento Word">
    <template #header>
      <DocumentoWordToolbar :title="documentTitle" :ready="ready" :busy="busy" :pending="pending" :error="!!error"
        @save="saveAndClose" @close="emit('closed')" />
    </template>
    <p v-if="error" class="dw-error" role="alert">{{ error }}</p>
    <p v-if="!ready && !error" class="dw-loading" role="status">Preparando el Word editable. Sus datos del formulario ya están guardados.</p>
    <div class="dw-document"><div :id="containerId" /></div>
  </Dialog>
</template>

<style>
.dw-dialog.p-dialog{width:100vw!important;height:100dvh!important;max-height:100dvh!important;margin:0!important;border-radius:0!important;border:0;background:var(--c-surface,#fff);color:var(--c-text,#17263b)}
.dw-dialog .p-dialog-header{flex:none;gap:0;padding:0;border-bottom:1px solid var(--c-border,#dce5ed)}
.dw-dialog .p-dialog-header-actions{display:none}
.dw-dialog .p-dialog-content{display:flex;flex-direction:column;flex:1;padding:0;overflow:hidden;min-height:0}.dw-document{flex:1;min-height:0}.dw-document>div,.dw-document iframe{width:100%;height:100%;border:0}
.dw-error{flex:none;margin:0;padding:12px 20px;background:var(--danger-bg,#fff2ef);color:var(--danger,#a52822);font-size:13px;line-height:1.5}.dw-loading{margin:auto;padding:25px;color:var(--c-muted,#61758b)}
</style>

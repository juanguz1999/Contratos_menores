<script setup>
import { ref } from 'vue';
import Button from 'primevue/button';
import Dialog from 'primevue/dialog';
import { Trash2 } from '@lucide/vue';

const props = defineProps({ item: { type: Object, required: true } });
const emit = defineEmits(['deleted']);
const visible = ref(false), busy = ref(false), error = ref('');
async function removeDraft() {
  if (busy.value) return;
  busy.value = true; error.value = '';
  try {
    const data = new FormData(); data.set('edicion', String(props.item.edition));
    const response = await fetch(`/documentos-tecnicos/${props.item.id}/eliminar-borrador`, {
      method: 'POST', body: data, credentials: 'same-origin', headers: { Accept: 'application/json' },
    });
    const result = await response.json().catch(() => null);
    if (!response.ok || result?.id !== props.item.id) throw new Error(
      typeof result?.detail === 'string' ? result.detail : 'No se pudo confirmar la eliminación. Actualice la lista antes de volver a intentarlo.');
    try { if (props.item.recoveryKey) sessionStorage.removeItem(props.item.recoveryKey); } catch { /* El borrado en servidor ya está confirmado. */ }
    visible.value = false;
    emit('deleted', result);
  } catch (failure) { error.value = failure.message || 'No se pudo conectar. El borrador permanece en la lista.'; }
  finally { busy.value = false; }
}
</script>

<template>
  <Button type="button" text severity="danger" class="tdr-delete-draft" @click="error = ''; visible = true">
    <Trash2 :size="14" aria-hidden="true" /><span>Eliminar borrador</span>
  </Button>
  <Dialog v-model:visible="visible" modal header="Eliminar borrador" class="tdr-delete-dialog" :closable="!busy"
    :close-on-escape="!busy" :draggable="false" :style="{ width: 'min(490px, 94vw)' }">
    <div class="tdr-delete-dialog__document"><span>{{ item.code }}</span><strong>{{ item.title }}</strong></div>
    <p>Se eliminarán este borrador, sus archivos Word y PDF y el historial de sus guardados.</p>
    <p class="tdr-delete-dialog__warning">Esta acción es definitiva y no se puede deshacer.</p>
    <p v-if="error" class="tdr-delete-dialog__error" role="alert">{{ error }}</p>
    <template #footer>
      <Button type="button" label="Conservar borrador" severity="secondary" outlined :disabled="busy" @click="visible = false" />
      <Button type="button" label="Eliminar definitivamente" severity="danger" :loading="busy" :disabled="busy" @click="removeDraft" />
    </template>
  </Dialog>
</template>

<style>
.tw-row__actions .tdr-delete-draft.p-button { display:flex; justify-content:center; align-items:center; gap:7px; min-height:36px; margin-top:4px; padding:7px 10px; color:var(--danger-fg,#b42318); background:transparent; border:0; border-radius:8px; font-size:12px; box-shadow:none; }
.tw-row__actions .tdr-delete-draft.p-button:hover { background:var(--danger-bg,#fdf0ef); }
.tdr-delete-dialog.p-dialog { border:1px solid var(--c-border); border-radius:16px; background:var(--c-surface); color:var(--c-text); overflow:hidden; }
.tdr-delete-dialog .p-dialog-header { padding:22px 24px 16px; border-bottom:1px solid var(--c-border); }
.tdr-delete-dialog .p-dialog-title { font-size:19px; font-weight:750; }
.tdr-delete-dialog .p-dialog-content { padding:20px 24px 6px; }
.tdr-delete-dialog__document { display:grid; gap:6px; padding:14px 16px; border:1px solid var(--c-border); border-radius:10px; background:var(--c-surface-2); }
.tdr-delete-dialog__document span { color:var(--c-muted); font-size:11px; font-weight:650; }
.tdr-delete-dialog__document strong { color:var(--c-text); font-size:14px; line-height:1.45; overflow-wrap:anywhere; }
.tdr-delete-dialog p { margin:16px 0 0; color:var(--c-muted); font-size:13px; line-height:1.6; }
.tdr-delete-dialog p.tdr-delete-dialog__warning { color:var(--danger-fg); font-weight:650; }
.tdr-delete-dialog p.tdr-delete-dialog__error { padding:12px; border-radius:9px; background:var(--danger-bg); color:var(--danger-fg); }
.tdr-delete-dialog .p-dialog-footer { gap:10px; padding:20px 24px 24px; }
.tdr-delete-dialog .p-button { min-height:40px; border-radius:9px; font-size:12px; font-weight:650; }
@media(max-width:520px) { .tdr-delete-dialog .p-dialog-footer { flex-direction:column-reverse; align-items:stretch; } }
</style>

<script setup>
import { computed } from 'vue';
import Button from 'primevue/button';
import { ArrowLeft, Check, CircleAlert, FilePenLine, LoaderCircle, Save } from '@lucide/vue';

const props = defineProps({
  title: { type: String, default: '' },
  ready: { type: Boolean, default: false },
  busy: { type: Boolean, default: false },
  pending: { type: Boolean, default: false },
  error: { type: Boolean, default: false },
});
defineEmits(['save', 'close']);
const status = computed(() => {
  if (props.error) return { label: 'Revise el aviso', icon: CircleAlert, tone: 'warning' };
  if (props.busy) return { label: 'Confirmando guardado…', icon: LoaderCircle, tone: 'working' };
  if (!props.ready) return { label: 'Abriendo documento…', icon: LoaderCircle, tone: 'working' };
  if (props.pending) return { label: 'Sincronizando…', icon: LoaderCircle, tone: 'working' };
  return { label: 'Editor listo', icon: Check, tone: 'ready' };
});
</script>

<template>
  <div class="dw-toolbar" role="group" aria-label="Controles del documento Word">
    <div class="dw-toolbar__identity">
      <span class="dw-toolbar__icon" aria-hidden="true"><FilePenLine :size="24" :stroke-width="1.6" /></span>
      <div class="dw-toolbar__copy">
        <span class="dw-toolbar__eyebrow">EDICIÓN DEL DOCUMENTO</span>
        <h2 :title="title || 'Editar documento Word'">{{ title || 'Editar documento Word' }}</h2>
        <p>Realice sus ajustes y guarde para volver al formulario.</p>
      </div>
    </div>
    <div class="dw-toolbar__actions">
      <span class="dw-toolbar__status" :class="`dw-toolbar__status--${status.tone}`" role="status">
        <component :is="status.icon" :size="14" aria-hidden="true" />{{ status.label }}
      </span>
      <Button v-if="ready" type="button" class="dw-toolbar__save" :disabled="busy" :aria-busy="busy" @click="$emit('save')">
        <LoaderCircle v-if="busy" :size="17" class="dw-toolbar__spinner" aria-hidden="true" />
        <Save v-else :size="17" aria-hidden="true" /><span>Guardar y volver</span>
      </Button>
      <Button v-else-if="error" type="button" class="dw-toolbar__back" severity="secondary" outlined @click="$emit('close')">
        <ArrowLeft :size="16" aria-hidden="true" /><span>Volver al formulario</span>
      </Button>
    </div>
  </div>
</template>

<style scoped>
.dw-toolbar {
  display: flex; align-items: center; justify-content: space-between; gap: 24px;
  width: 100%; min-width: 0; padding: 16px 28px;
  background: var(--c-surface, #fff);
}
.dw-toolbar__identity { display: flex; align-items: center; gap: 14px; min-width: 0; }
.dw-toolbar__icon {
  display: grid; place-items: center; flex: none; width: 46px; height: 50px; border-radius: 12px;
  border: 1px solid var(--c-border, #dce5ed); background: var(--c-surface, #fff); color: var(--c-brand-text, #087f72);
  box-shadow: 0 2px 5px rgb(15 34 56 / 4%);
}
.dw-toolbar__copy { min-width: 0; }
.dw-toolbar__eyebrow { display: block; margin-bottom: 4px; color: var(--c-muted, #61758b); font-size: 9px; font-weight: 750; letter-spacing: .11em; }
.dw-toolbar h2 { overflow: hidden; margin: 0; color: var(--c-text, #17263b); font-size: 17px; font-weight: 750; line-height: 1.3; letter-spacing: -.02em; text-overflow: ellipsis; white-space: nowrap; }
.dw-toolbar__copy p { margin: 4px 0 0; color: var(--c-muted, #61758b); font-size: 12px; line-height: 1.45; }
.dw-toolbar__actions { display: flex; align-items: center; gap: 20px; flex: none; }
.dw-toolbar__status { display: inline-flex; align-items: center; gap: 6px; color: var(--c-muted, #61758b); font-size: 11px; line-height: 1.4; white-space: nowrap; }
.dw-toolbar__status--ready { color: var(--success-fg, #07705f); }
.dw-toolbar__status--warning { color: var(--warning-fg, #8a5a00); }
.dw-toolbar__status--working svg, .dw-toolbar__spinner { animation: dw-toolbar-spin 1.2s linear infinite; }
.dw-toolbar .dw-toolbar__save, .dw-toolbar .dw-toolbar__back { display: inline-flex; align-items: center; justify-content: center; gap: 9px; min-height: 42px; padding: 10px 17px; border-radius: 10px; font-size: 13px; font-weight: 700; }
.dw-toolbar .dw-toolbar__save { border: 1px solid #087f72; background: #087f72; color: #fff; box-shadow: 0 3px 8px rgb(8 127 114 / 14%); }
.dw-toolbar .dw-toolbar__save:enabled:hover { border-color: #06665d; background: #06665d; }
.dw-toolbar .p-button:focus-visible { outline: 3px solid var(--c-brand-text, #087f72); outline-offset: 3px; }
@keyframes dw-toolbar-spin { to { transform: rotate(360deg); } }
@media (max-width: 900px) { .dw-toolbar { gap: 16px; padding: 14px 20px; } .dw-toolbar__actions { gap: 12px; } .dw-toolbar__copy p { max-width: 300px; } }
@media (max-width: 650px) {
  .dw-toolbar { flex-direction: column; align-items: stretch; gap: 13px; padding: 14px 16px; }
  .dw-toolbar__identity { gap: 11px; }
  .dw-toolbar__icon { width: 39px; height: 45px; border-radius: 10px; }
  .dw-toolbar h2 { font-size: 15px; }
  .dw-toolbar__copy p { font-size: 11px; }
  .dw-toolbar__actions { justify-content: space-between; flex-wrap: wrap; gap: 10px; }
  .dw-toolbar__status { font-size: 10px; }
  .dw-toolbar .dw-toolbar__save, .dw-toolbar .dw-toolbar__back { flex: none; min-height: 42px; padding: 10px 12px; font-size: 12px; }
}
@media (prefers-reduced-motion: reduce) { .dw-toolbar__status--working svg, .dw-toolbar__spinner { animation: none; } }
</style>

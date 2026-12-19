<script setup>
import Button from 'primevue/button';
import { ArrowRight, Check, FilePenLine, RotateCcw } from '@lucide/vue';

defineProps({
  manual: { type: Boolean, default: false },
  available: { type: Boolean, default: false },
  busy: { type: Boolean, default: false },
});
defineEmits(['edit', 'reset']);
</script>

<template>
  <section class="de-word-card" aria-label="Edición del documento Word">
    <div class="de-word-card__body">
      <div class="de-word-card__document" aria-hidden="true"><FilePenLine :size="30" :stroke-width="1.5" /></div>
      <div class="de-word-card__copy">
        <div class="de-word-card__meta">
          <span class="de-word-card__label">DOCUMENTO WORD</span>
          <span v-if="manual" class="de-word-card__status"><Check :size="13" aria-hidden="true" /> Cambios conservados</span>
        </div>
        <h3>Últimos ajustes antes de enviar</h3>
        <p>{{ manual ? 'El Word guardado es la versión vigente. Los revisores verán su PDF y podrán indicar la página o el apartado que requiere corrección.' : 'Si guarda cambios en Word, el PDF se generará desde ese archivo. La revisión por campos solo está disponible para las versiones elaboradas desde el formulario.' }}</p>
      </div>
      <Button v-if="available" type="button" class="de-word-card__edit" :disabled="busy" @click="$emit('edit')">
        <span>Editar Word</span><ArrowRight :size="17" aria-hidden="true" />
      </Button>
    </div>
    <div v-if="manual" class="de-word-card__footer">
      <p>¿Prefiere trabajar desde el formulario?</p>
      <Button type="button" class="de-word-card__reset" text severity="secondary" :disabled="busy" @click="$emit('reset')">
        <RotateCcw :size="14" aria-hidden="true" /><span>Volver a editar campos</span>
      </Button>
    </div>
  </section>
</template>

<style scoped>
.de-word-card {
  margin: 0 0 28px;
  overflow: hidden;
  border: 1px solid var(--de-line);
  border-radius: 16px;
  background: var(--de-bg);
  box-shadow: 0 4px 14px rgb(15 34 56 / 3%);
}
.de-word-card__body { display: flex; align-items: center; gap: 20px; padding: 26px 28px; }
.de-word-card__document {
  display: grid; place-items: center; flex: none; width: 58px; height: 68px;
  border: 1px solid color-mix(in srgb, var(--de-accent) 22%, var(--de-bg));
  border-radius: 9px 17px 9px 9px; background: var(--de-bg); color: var(--c-brand-text, var(--de-accent));
  box-shadow: 0 4px 9px rgb(15 34 56 / 5%); transform: rotate(-4deg);
}
.de-word-card__copy { flex: 1; min-width: 0; }
.de-word-card__meta { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; margin-bottom: 8px; }
.de-word-card__label { color: var(--de-muted); font-size: 10px; font-weight: 750; letter-spacing: .09em; }
.de-word-card__status {
  display: inline-flex; align-items: center; gap: 4px; padding: 3px 8px;
  border-radius: 20px; background: var(--success-bg, #e7f6f1);
  color: var(--success-fg, #07705f); font-size: 11px; font-weight: 650; line-height: 1.4;
}
.de-word-card h3 { margin: 0; color: var(--de-ink); font-size: 19px; font-weight: 750; letter-spacing: -.025em; line-height: 1.3; }
.de-word-card__copy p { max-width: 630px; margin: 7px 0 0; color: var(--de-muted); font-size: 13px; line-height: 1.6; }
.de-word-card .de-word-card__edit {
  display: inline-flex; justify-content: center; align-items: center; flex: none; gap: 16px;
  min-height: 44px; padding: 11px 18px; border-radius: 10px; font-size: 13px; font-weight: 700;
  border: 1px solid var(--de-accent); background: var(--de-accent); color: #fff;
  box-shadow: 0 3px 7px color-mix(in srgb, var(--de-accent) 15%, transparent);
}
.de-word-card .de-word-card__edit:not(:disabled):hover {
  border-color: var(--de-accent-dark); background: var(--de-accent-dark); color: #fff;
}
.de-word-card__footer {
  display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 6px 16px;
  padding: 9px 28px; border-top: 1px solid var(--de-line);
  background: color-mix(in srgb, var(--de-bg) 90%, transparent);
}
.de-word-card__footer p { margin: 0; color: var(--de-muted); font-size: 12px; line-height: 1.5; }
.de-word-card .de-word-card__reset {
  display: inline-flex; align-items: center; justify-content: center; gap: 7px;
  min-height: 36px; padding: 7px 0; border-radius: 6px; color: var(--de-ink); font-size: 12px; font-weight: 600;
}
.de-word-card .de-word-card__reset:hover { color: var(--c-brand-text, var(--de-accent)); }
.de-word-card .p-button:focus-visible { outline: 3px solid var(--c-brand-text, var(--de-accent)); outline-offset: 3px; }
@media (max-width: 700px) {
  .de-word-card__body { flex-wrap: wrap; align-items: flex-start; gap: 14px; padding: 20px; }
  .de-word-card__document { width: 43px; height: 54px; }
  .de-word-card__document svg { width: 25px; }
  .de-word-card__copy { flex-basis: calc(100% - 57px); }
  .de-word-card h3 { font-size: 17px; }
  .de-word-card .de-word-card__edit { width: 100%; }
  .de-word-card__footer { padding: 12px 20px; }
}
</style>

<script setup>
import { computed } from 'vue';
import Select from 'primevue/select';
import { Check, FileText, CornerDownRight } from '@lucide/vue';

const props = defineProps({ options: { type: Array, default: () => [] } });
const model = defineModel({ type: String });
const items = computed(() => props.options.map(option => {
  const parts = option.label.split(' › ');
  return { ...option, title: parts.at(-1), context: parts.slice(0, -1).join(' › '),
    level: Math.min(parts.length, 3), general: option.value === 'general',
    heading: option.value.startsWith('apartado_') };
}));
const selected = computed(() => items.value.find(option => option.value === model.value));
</script>

<template>
  <Select v-model="model" input-id="campo" aria-label="Campo de la observación" class="da-select" :options="items" option-label="label"
    option-value="value" filter filter-placeholder="Buscar título o subtítulo…" scroll-height="22rem"
    :filter-fields="['label']" :pt="{ overlay: { class: 'da-select-panel' }, filterInput: { 'aria-label': 'Buscar apartado' } }"
    empty-filter-message="No se encontraron apartados.">
    <template #value>
      <span v-if="selected" class="da-selected"><FileText :size="18" aria-hidden="true" />
        <span><small v-if="selected.context">{{ selected.context }}</small><strong>{{ selected.title }}</strong></span>
      </span>
    </template>
    <template #header><div class="da-panel-heading">Apartado de la observación<small>Elige el título o subtítulo que debe corregirse.</small></div></template>
    <template #option="{ option }">
      <span class="da-option" :class="[`da-level-${option.level}`, { 'da-general': option.general, 'da-title': option.heading && option.level === 1 }]">
        <FileText v-if="option.general || option.level === 1" :size="16" class="da-tree-icon" aria-hidden="true" />
        <CornerDownRight v-else :size="15" class="da-tree-icon" aria-hidden="true" />
        <span class="da-option-copy"><span>{{ option.title }}</span><small v-if="option.context">{{ option.context }}</small></span>
        <span v-if="option.heading" class="da-level">{{ option.level === 1 ? 'Título' : `Nivel ${option.level}` }}</span>
        <Check v-if="option.value === model" :size="16" class="da-check" aria-hidden="true" />
      </span>
    </template>
  </Select>
  <select v-model="model" name="campo" hidden aria-hidden="true" tabindex="-1"><option v-for="option in options" :key="option.value" :value="option.value">{{ option.label }}</option></select>
</template>

<style>
.da-select { width:100%; min-width:0; min-height:50px; border-radius:11px; }
.da-select .p-select-label { display:flex; align-items:center; padding:12px 14px; white-space:normal; }
.da-selected { display:flex; align-items:center; gap:11px; min-width:0; color:var(--c-text); }
.da-selected>svg { flex:none; color:var(--c-brand-text); }
.da-selected>span { display:grid; gap:4px; min-width:0; }
.da-selected strong { font-size:13px; font-weight:600; overflow-wrap:anywhere; }
.da-selected small { color:var(--c-muted); font-size:10px; line-height:1.5; }
.da-select-panel { max-width:calc(100vw - 32px); border:1px solid var(--c-border); border-radius:12px; overflow:hidden; background:var(--c-surface); box-shadow:0 12px 32px #152d4326; }
.da-panel-heading { padding:15px 16px 4px; color:var(--c-text); font-size:13px; font-weight:700; }
.da-panel-heading small { display:block; margin-top:5px; color:var(--c-muted); font-size:11px; font-weight:400; }
.da-select-panel .p-select-header { padding:12px; }
.da-select-panel .p-select-list { padding:5px 8px 8px; }
.da-select-panel .p-select-option { padding:0; border-radius:8px; white-space:normal; }
.da-option { display:flex; align-items:center; gap:9px; width:100%; min-width:0; padding:12px 10px; color:var(--c-text); }
.da-tree-icon { flex:none; color:var(--c-muted); }
.da-option-copy { display:grid; flex:1; gap:4px; min-width:0; font-size:12px; line-height:1.5; overflow-wrap:anywhere; }
.da-option-copy small { font-size:10px; color:var(--c-muted); }
.da-title .da-option-copy>span { font-weight:700; font-size:11px; }
.da-level-2 { padding-left:27px; }
.da-level-3 { padding-left:44px; }
.da-general { border-bottom:1px solid var(--c-border); }
.da-general .da-tree-icon,.da-check { color:var(--c-brand-text); }
.da-level { flex:none; padding:3px 6px; border-radius:5px; background:var(--c-surface-2); color:var(--c-muted); font-size:9px; }
.da-check { flex:none; }
@media(max-width:600px) { .da-option { padding-top:13px; padding-bottom:13px; } .da-level { display:none; } .da-select-panel .p-select-filter { font-size:16px; } }
</style>

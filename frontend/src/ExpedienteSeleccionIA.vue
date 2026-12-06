<script setup>
import { onMounted, ref } from 'vue';
import Button from 'primevue/button';
import ProgressBar from 'primevue/progressbar';
import { Sparkles } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const running = ref(false);
const progress = ref(0);
const detail = ref('');
const status = ref(props.state.status);
onMounted(() => {
  const previous = sessionStorage.getItem(`evaluacion-lote-${props.state.expedienteId}`);
  if (previous) { status.value = previous; sessionStorage.removeItem(`evaluacion-lote-${props.state.expedienteId}`); }
});
async function evaluateAll() {
  if (running.value || props.state.disabled) return;
  const pending = [...document.querySelectorAll('.selection-ai-item[data-eval-pendiente]')];
  if (!pending.length) return;
  running.value = true;
  let completed = 0;
  const failed = [];
  for (const [index, card] of pending.entries()) {
    const name = card.dataset.evalNombre || `Proveedor ${index + 1}`;
    card.classList.add('selection-ai-item-active');
    detail.value = `Proveedor ${index + 1} de ${pending.length} · ${name}`;
    status.value = `Evaluando ${index + 1} de ${pending.length}: ${name}…`;
    progress.value = Math.round(index / pending.length * 100);
    try {
      const response = await fetch(card.dataset.evalUrl, { method: 'POST', credentials: 'same-origin', redirect: 'follow' });
      if (!response.ok) throw new Error('Error del servidor');
      const page = new DOMParser().parseFromString(await response.text(), 'text/html');
      if (!page.getElementById(card.id)?.querySelector('.provider-eval')) throw new Error('Sin resultado');
      completed++;
    } catch { failed.push(name); }
    card.classList.remove('selection-ai-item-active');
    progress.value = Math.round((index + 1) / pending.length * 100);
  }
  const result = `${completed} de ${pending.length} evaluaciones completadas.${failed.length ? ` Revise o reintente: ${failed.join(', ')}.` : ' Revise los resultados antes de seleccionar.'}`;
  sessionStorage.setItem(`evaluacion-lote-${props.state.expedienteId}`, result);
  window.location.assign(`/expedientes/${props.state.expedienteId}?ia_actualizada=${Date.now()}#tab-seleccion`);
}
</script>

<template>
  <section class="exp-selection-ai" aria-labelledby="exp-selection-ai-title"><div class="exp-selection-ai__head"><span class="exp-selection-ai__icon"><Sparkles :size="22" aria-hidden="true" /></span><div class="exp-selection-ai__intro"><span class="exp-selection-ai__eyebrow">HERRAMIENTA DE APOYO</span><h3 id="exp-selection-ai-title">Evaluación con IA</h3><p>Compare el TDR con los documentos de cada proveedor. Revise los resultados antes de decidir.</p></div><span class="exp-selection-ai__optional">Opcional</span></div><div class="exp-selection-ai__body"><div class="exp-selection-ai__toolbar"><Button type="button" class="exp-selection-ai__button" :disabled="state.disabled || running" @click="evaluateAll"><template #icon><Sparkles :size="17" /></template>{{ running ? 'Evaluando proveedores…' : `Evaluar pendientes con IA (${state.readyCount})` }}</Button><span class="exp-selection-ai__status" role="status" aria-live="polite">{{ status }}</span></div><div v-if="state.disabled && state.disabledReason" class="exp-selection-ai__unavailable"><span>{{ state.disabledReason }}</span><a v-if="!state.readyCount" href="#tab-proveedores" data-ir-tab="proveedores">Ir a Proveedores</a></div><div v-if="running" class="exp-selection-ai__progress" role="progressbar" aria-label="Progreso de la evaluación con IA" aria-valuemin="0" aria-valuemax="100" :aria-valuenow="progress"><div><strong>Evaluación en curso</strong><span>{{ detail }}</span><b>{{ progress }}%</b></div><ProgressBar :value="progress" :show-value="false" /></div></div></section>
</template>

<style scoped>
.exp-selection-ai{overflow:hidden;padding:0!important;border-color:color-mix(in srgb,var(--c-brand-text) 28%,var(--c-border))!important;background:var(--c-surface)!important;box-shadow:0 4px 14px rgba(12,30,55,.045)}
.exp-selection-ai__head{display:flex;align-items:flex-start;gap:15px;padding:20px 22px;background:linear-gradient(105deg,color-mix(in srgb,var(--c-brand-text) 12%,white),color-mix(in srgb,#e8f3fa 45%,white));border-bottom:1px solid color-mix(in srgb,var(--c-brand-text) 16%,var(--c-border))}
.exp-selection-ai__icon{display:grid;place-items:center;flex:none;width:44px;height:44px;border-radius:12px;background:#fff;color:var(--c-brand-text);box-shadow:0 2px 8px rgba(12,30,55,.07)}
.exp-selection-ai__intro{flex:1;min-width:0}
.exp-selection-ai__eyebrow{color:var(--c-brand-text);font-size:10px;font-weight:800;letter-spacing:.1em}
.exp-selection-ai__intro h3{margin:3px 0 5px;font-size:19px;line-height:1.25;color:var(--c-text)}
.exp-selection-ai__intro p{margin:0;color:var(--c-text-2);font-size:13px;line-height:1.45}
.exp-selection-ai__optional{flex:none;padding:5px 10px;border:1px solid color-mix(in srgb,var(--c-brand-text) 22%,var(--c-border));border-radius:999px;background:#fff;color:var(--c-brand-text);font-size:11px;font-weight:700}
.exp-selection-ai__body{padding:18px 22px 20px}
.exp-selection-ai__toolbar{margin:0!important;gap:14px}
.exp-selection-ai__button{min-height:42px!important;padding:9px 16px!important;font-weight:700!important}
.exp-selection-ai__status{color:var(--c-text-2);font-size:13px}
.exp-selection-ai__unavailable{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-top:12px;padding:11px 13px;border:1px solid var(--c-border);border-radius:9px;background:var(--c-surface);color:var(--c-text-2);font-size:13px}
.exp-selection-ai__unavailable a{flex:none;color:var(--c-brand-text);font-weight:700}
@media(max-width:650px){.exp-selection-ai__head{padding:17px;flex-wrap:wrap}.exp-selection-ai__optional{margin-left:59px}.exp-selection-ai__body{padding:16px}.exp-selection-ai__unavailable{align-items:flex-start;flex-direction:column}}
</style>

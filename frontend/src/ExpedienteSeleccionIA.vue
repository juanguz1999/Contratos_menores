<script setup>
import { onMounted, ref } from 'vue';
import Button from 'primevue/button';
import { Sparkles } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const running = ref(false);
const progress = ref(0);
const detail = ref('');
const preparing = ref(false);
const documentType = props.state.documentType === 'EETT' ? 'EETT' : 'TDR';
const status = ref(props.state.status);
const actionCount = ref(props.state.readyCount);
onMounted(() => {
  const previous = sessionStorage.getItem(`evaluacion-lote-${props.state.expedienteId}`);
  if (previous) { status.value = previous; sessionStorage.removeItem(`evaluacion-lote-${props.state.expedienteId}`); }
});
async function evaluateAll() {
  if (running.value || props.state.disabled) return;
  const eligible = [...document.querySelectorAll('.selection-ai-item[data-eval-url]')];
  const pending = props.state.rerun
    ? eligible
    : eligible.filter((card) => card.hasAttribute('data-eval-pendiente'));
  actionCount.value = pending.length;
  if (!pending.length) {
    status.value = 'No hay proveedores pendientes con documentos para evaluar.';
    return;
  }
  running.value = true;
  let completed = 0;
  let stopReason = '';
  const failed = [];
  for (const [index, card] of pending.entries()) {
    const name = card.dataset.evalNombre || `Proveedor ${index + 1}`;
    card.classList.add('selection-ai-item-active');
    preparing.value = index === 0 && props.state.needsBase;
    detail.value = preparing.value
      ? `Leyendo el ${documentType} y preparando los requisitos para evaluar a ${name}`
      : `Proveedor ${index + 1} de ${pending.length} · ${name}`;
    status.value = preparing.value
      ? `Leyendo el ${documentType} para fijar los requisitos comunes…`
      : `Evaluando ${index + 1} de ${pending.length}: ${name}…`;
    progress.value = Math.round(index / pending.length * 100);
    try {
      const response = await fetch(card.dataset.evalUrl, { method: 'POST', credentials: 'same-origin', redirect: 'follow' });
      if (!response.ok) throw new Error('Error del servidor');
      const page = new DOMParser().parseFromString(await response.text(), 'text/html');
      const root = page.getElementById('expediente-evaluacion-proveedores-vue');
      const state = root?.dataset.state ? JSON.parse(root.dataset.state) : null;
      const provider = state?.providers?.find((item) => String(item.id) === String(card.id.replace('evaluacion-proveedor-', '')));
      if (provider?.evaluated) completed++;
      else {
        const message = page.querySelector('.flash-stack .flash-text')?.textContent?.trim();
        const reason = message || 'El servidor no confirmó que se guardara el resultado.';
        failed.push({ name, message: reason });
        const errorText = reason.toLocaleLowerCase();
        if (errorText.includes('cuota') || errorText.includes('límite de solicitudes')) {
          stopReason = 'el límite de solicitudes de IA';
        } else if (errorText.includes('no hubo conexión') || errorText.includes('no empezó a responder') || errorText.includes('timeout')) {
          stopReason = 'el servicio de IA no respondió a tiempo';
        }
      }
    } catch (error) {
      failed.push({ name, message: error instanceof Error ? error.message : 'No se pudo confirmar la respuesta del servidor.' });
    }
    card.classList.remove('selection-ai-item-active');
    preparing.value = false;
    progress.value = Math.round((index + 1) / pending.length * 100);
    if (stopReason) break;
  }
  const details = failed.map(({ name, message }) => `${name}: ${message}`).join(' · ');
  const result = `${completed} de ${pending.length} evaluaciones completadas.${stopReason ? ` Lote pausado porque ${stopReason}; quedan ${pending.length - completed} proveedores pendientes. ${details}` : failed.length ? ` Quedaron pendientes ${failed.length}: ${details}` : ' Revise los resultados antes de seleccionar.'}`;
  sessionStorage.setItem(`evaluacion-lote-${props.state.expedienteId}`, result);
  window.location.assign(`/expedientes/${props.state.expedienteId}?ia_actualizada=${Date.now()}#tab-seleccion`);
}
</script>

<template>
  <section class="exp-selection-ai" aria-labelledby="exp-selection-ai-title">
    <div class="exp-selection-ai__head">
      <span class="exp-selection-ai__icon"><Sparkles :size="21" aria-hidden="true" /></span>
      <div class="exp-selection-ai__intro">
        <span class="exp-selection-ai__eyebrow">HERRAMIENTA DE APOYO</span>
        <h3 id="exp-selection-ai-title">Evaluación con IA</h3>
        <p>Compare el TDR con los documentos de cada proveedor. Revise los resultados antes de decidir.</p>
      </div>
      <span class="exp-selection-ai__optional">Opcional</span>
    </div>
    <div class="exp-selection-ai__body">
      <div class="exp-selection-ai__toolbar">
        <Button type="button" class="exp-selection-ai__button" :disabled="state.disabled || running" @click="evaluateAll">
          <template #icon><Sparkles :size="17" /></template>
          {{ running ? 'Evaluando proveedores…' : `${state.rerun ? 'Volver a evaluar con IA' : 'Evaluar pendientes con IA'} (${actionCount})` }}
        </Button>
        <div class="exp-selection-ai__status" role="status" aria-live="polite">
          <span class="exp-selection-ai__status-dot" aria-hidden="true"></span>
          <span>{{ status }}</span>
        </div>
      </div>
      <div v-if="state.disabled && state.disabledReason" class="exp-selection-ai__unavailable">
        <span>{{ state.disabledReason }}</span>
        <a v-if="!state.readyCount" href="#tab-proveedores" data-ir-tab="proveedores">Ir a Proveedores</a>
      </div>
      <div v-if="running" class="exp-selection-ai__progress" role="progressbar" :aria-label="preparing ? `Leyendo el ${documentType}` : 'Progreso de la evaluación con IA'" aria-valuemin="0" aria-valuemax="100" :aria-valuenow="preparing ? undefined : progress">
        <div><strong>{{ preparing ? `Leyendo ${documentType}` : 'Evaluación en curso' }}</strong><span>{{ detail }}</span><b>{{ preparing ? 'Preparando' : `${progress}%` }}</b></div>
        <div class="exp-selection-ai__track" aria-hidden="true">
          <span class="exp-selection-ai__fill" :style="{ width: `${progress}%` }"></span>
          <i class="exp-selection-ai__activity"></i>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.exp-selection-ai{overflow:hidden;padding:0!important;border-color:var(--c-border)!important;background:var(--c-surface)!important;box-shadow:0 5px 18px rgba(12,30,55,.055)}
.exp-selection-ai__head{display:flex;align-items:center;gap:15px;padding:19px 22px;background:var(--c-surface-2)}
.exp-selection-ai__icon{display:grid;place-items:center;flex:none;width:44px;height:44px;border-radius:13px;background:color-mix(in srgb,var(--c-brand-text) 11%,var(--c-surface));color:var(--c-brand-text)}
.exp-selection-ai__intro{flex:1;min-width:0}
.exp-selection-ai__eyebrow{color:var(--c-brand-text);font-size:10px;font-weight:800;letter-spacing:.1em}
.exp-selection-ai__intro h3{margin:3px 0 5px;font-size:19px;line-height:1.25;color:var(--c-text)}
.exp-selection-ai__intro p{margin:0;color:var(--c-text-2);font-size:13px;line-height:1.45}
.exp-selection-ai__optional{flex:none;padding:6px 11px;border:1px solid var(--c-border);border-radius:999px;background:var(--c-surface);color:var(--c-text-2);font-size:11px;font-weight:700}
.exp-selection-ai__body{padding:16px 22px 18px}
.exp-selection-ai__toolbar{display:flex;align-items:center;flex-wrap:wrap;gap:12px 16px;margin:0!important}
.exp-selection-ai__button{min-height:42px!important;padding:9px 16px!important;font-weight:700!important;box-shadow:0 2px 5px rgba(7,52,67,.12)}
.exp-selection-ai__status{display:inline-flex;align-items:center;gap:9px;flex:0 1 auto;min-width:0;max-width:100%;min-height:38px;padding:8px 12px;border:1px solid var(--c-border);border-radius:10px;background:var(--c-surface-2);color:var(--c-text-2);font-size:13px;line-height:1.4;white-space:normal;overflow:visible}
.exp-selection-ai__status>span:last-child{min-width:0;overflow-wrap:anywhere}
.exp-selection-ai__status-dot{width:8px;height:8px;flex:none;border-radius:50%;background:var(--c-brand-text)}
.exp-selection-ai__progress{display:grid;gap:12px;margin-top:16px;padding:15px 16px;border:1px solid color-mix(in srgb,var(--c-brand-text) 20%,var(--c-border));border-radius:12px;background:linear-gradient(115deg,color-mix(in srgb,var(--c-brand-text) 7%,var(--c-surface)),var(--c-surface))}
.exp-selection-ai__progress>div:first-child{display:flex;align-items:center;gap:12px;min-width:0}
.exp-selection-ai__progress strong{color:var(--c-text);font-size:13px}
.exp-selection-ai__progress>div:first-child span{flex:1;min-width:0;color:var(--c-text-2);font-size:12px;line-height:1.45}
.exp-selection-ai__progress b{flex:none;color:var(--c-brand-text);font-size:13px;font-variant-numeric:tabular-nums}
.exp-selection-ai__track{position:relative;height:10px;overflow:hidden;border-radius:999px;background:color-mix(in srgb,var(--c-brand-text) 12%,var(--c-surface))}
.exp-selection-ai__fill{position:absolute;inset:0 auto 0 0;border-radius:inherit;background:linear-gradient(90deg,var(--c-brand-text),#35c7b2);transition:width .35s ease}
.exp-selection-ai__activity{position:absolute;top:0;bottom:0;left:-35%;width:32%;border-radius:inherit;background:linear-gradient(90deg,transparent,rgba(255,255,255,.82),transparent);animation:exp-selection-ai-sweep 1.45s ease-in-out infinite}
@keyframes exp-selection-ai-sweep{to{left:105%}}
.exp-selection-ai__unavailable{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-top:12px;padding:11px 13px;border:1px solid var(--c-border);border-radius:9px;background:var(--c-surface);color:var(--c-text-2);font-size:13px}
.exp-selection-ai__unavailable a{flex:none;color:var(--c-brand-text);font-weight:700}
@media(max-width:650px){.exp-selection-ai__head{padding:16px;align-items:flex-start;gap:12px}.exp-selection-ai__icon{width:40px;height:40px}.exp-selection-ai__optional{margin-left:auto}.exp-selection-ai__body{padding:14px 16px 16px}.exp-selection-ai__toolbar{align-items:stretch;flex-direction:column}.exp-selection-ai__button{width:100%}.exp-selection-ai__status{width:100%;justify-content:flex-start}.exp-selection-ai__progress>div:first-child{align-items:flex-start;flex-wrap:wrap;gap:5px 10px}.exp-selection-ai__progress>div:first-child span{flex-basis:100%;order:1}.exp-selection-ai__unavailable{align-items:flex-start;flex-direction:column}}
@media(prefers-reduced-motion:reduce){.exp-selection-ai__activity{left:50%;width:22%;animation:none;background:rgba(255,255,255,.65)}.exp-selection-ai__fill{transition:none}}
</style>

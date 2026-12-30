<script setup>
import { ref } from 'vue';
import Button from 'primevue/button';
import { Sparkles, TriangleAlert, Award, ArrowRight } from '@lucide/vue';

defineProps({ state: { type: Object, required: true } });
const submitting = ref(false);
</script>

<template>
  <section class="exp-recommend" aria-labelledby="exp-recommend-title">
    <div class="exp-recommend__intro">
      <span class="exp-recommend__icon"><Sparkles :size="20" /></span>
      <div>
        <span class="eyebrow">Apoyo para decidir · opcional</span>
        <h3 id="exp-recommend-title">Recomendación con IA</h3>
        <p>Compare las evaluaciones y cotizaciones. Revise la sugerencia antes de elegir.</p>
      </div>
    </div>
    <div v-if="state.stale" class="exp-recommend__warning" role="note">
      <TriangleAlert :size="18" /> Hay evaluaciones posteriores a esta recomendación. Solicite una nueva para incluirlas.
    </div>
    <div v-if="state.evaluation" class="exp-recommend__result" :class="{ 'is-stale': state.stale }">
      <div class="exp-recommend__result-head">
        <div><span class="eyebrow">Resultado de la comparación</span><h4>{{ state.evaluation.label }}</h4></div>
        <span v-if="state.evaluation.resultLabel" class="eval-badge" :class="state.evaluation.result?.toLowerCase()">{{ state.evaluation.resultLabel }}</span>
      </div>
      <p v-if="state.evaluation.summary">{{ state.evaluation.summary }}</p>
      <div v-if="state.evaluation.provider" class="exp-recommend__provider"><Award :size="18" /><span>Proveedor sugerido <strong>{{ state.evaluation.provider }}</strong></span></div>
      <div class="exp-recommend__meta">Asistido por IA · verifique el resultado<span v-if="state.evaluation.date"> · {{ state.evaluation.date }}</span><a v-if="state.auditUrl" :href="state.auditUrl">Ver historial <ArrowRight :size="14" /></a></div>
    </div>
    <form v-if="state.canRequest" id="eval-form" :action="state.action" method="post" class="exp-recommend__action" @submit="submitting = true">
      <Button id="eval-submit-btn" type="submit" class="exp-recommend__button" :disabled="submitting"><Sparkles :size="18" /><span id="eval-submit-label">{{ state.evaluation ? 'Actualizar recomendación con IA' : 'Solicitar recomendación con IA' }}</span></Button>
      <small id="eval-submit-hint" aria-live="polite"></small>
    </form>
    <div v-if="submitting" class="exp-recommend__progress" role="progressbar" aria-label="Generando recomendación con IA" aria-valuemin="0" aria-valuemax="100">
      <div class="exp-recommend__progress-copy" role="status" aria-live="polite"><strong>Preparando recomendación</strong><span>Comparando evaluaciones y cotizaciones…</span></div>
      <div class="exp-recommend__track" aria-hidden="true"><span /></div>
    </div>
    <p class="exp-recommend__note">La decisión final es suya: verifique los documentos y sustente su elección.</p>
  </section>
</template>

<style scoped>
.exp-recommend{position:relative;overflow:hidden;padding:24px;border:1px solid var(--c-border);border-radius:16px;background:linear-gradient(145deg,var(--c-surface),color-mix(in srgb,var(--c-brand-text) 3%,var(--c-surface)));box-shadow:0 6px 20px rgba(12,30,55,.045)}
.exp-recommend:before{position:absolute;inset:0 auto 0 0;width:4px;background:linear-gradient(180deg,var(--c-brand-text),#35c7b2);content:""}
.exp-recommend__intro{align-items:center;gap:14px}
.exp-recommend__intro>div{min-width:0}
.exp-recommend__intro h3{margin:4px 0 5px;color:var(--c-text);font-size:19px;line-height:1.25}
.exp-recommend__intro p{font-size:13px;line-height:1.5}
.exp-recommend__icon{width:44px;height:44px;border:1px solid color-mix(in srgb,var(--c-brand-text) 15%,var(--c-border));border-radius:13px;background:color-mix(in srgb,var(--c-brand-text) 10%,var(--c-surface));color:var(--c-brand-text)}
.exp-recommend__warning{border:1px solid #f1d89f;font-size:13px;line-height:1.45}
.exp-recommend__result{padding:18px;border-color:var(--c-border);border-radius:13px;background:var(--c-surface-2)}
.exp-recommend__result.is-stale{border-color:#f1d89f}
.exp-recommend__result-head h4{color:var(--c-text);font-size:15px}
.exp-recommend__result>p{margin:12px 0;color:var(--c-text-2);font-size:13px;line-height:1.6}
.exp-recommend__provider{border:1px solid color-mix(in srgb,var(--c-brand-text) 12%,var(--c-border));color:var(--c-brand-text)}
.exp-recommend__meta{align-items:center;font-size:12px}
.exp-recommend__action{gap:0}
.exp-recommend__button{min-height:42px;padding:10px 16px;border-radius:9px;font-weight:700}
.exp-recommend__button:disabled{cursor:progress;opacity:.78}
.exp-recommend__action small:empty{display:none}
.exp-recommend__progress{display:grid;gap:12px;padding:15px 16px;border:1px solid color-mix(in srgb,var(--c-brand-text) 20%,var(--c-border));border-radius:12px;background:linear-gradient(115deg,color-mix(in srgb,var(--c-brand-text) 7%,var(--c-surface)),var(--c-surface))}
.exp-recommend__progress-copy{display:grid;gap:4px}
.exp-recommend__progress-copy strong{color:var(--c-text);font-size:13px}
.exp-recommend__progress-copy span{color:var(--c-text-2);font-size:12px;line-height:1.45}
.exp-recommend__track{position:relative;height:10px;overflow:hidden;border-radius:999px;background:color-mix(in srgb,var(--c-brand-text) 12%,var(--c-surface))}
.exp-recommend__track span{position:absolute;inset:0 auto 0 -35%;width:32%;border-radius:inherit;background:linear-gradient(90deg,transparent,#087f70,#35c7b2,transparent);animation:exp-recommend-sweep 1.45s ease-in-out infinite}
.exp-recommend__note{font-size:12px;line-height:1.5}
@keyframes exp-recommend-sweep{to{left:105%}}
@media(max-width:640px){.exp-recommend{gap:14px;padding:18px}.exp-recommend__intro{align-items:flex-start}.exp-recommend__icon{width:40px;height:40px}.exp-recommend__result{padding:14px}.exp-recommend__result-head{align-items:flex-start;flex-wrap:wrap}.exp-recommend__button{width:100%;justify-content:center}}
@media(prefers-reduced-motion:reduce){.exp-recommend__track span{left:50%;width:22%;animation:none;background:#087f70}}
</style>

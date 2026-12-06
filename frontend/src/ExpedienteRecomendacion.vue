<script setup>
import Button from 'primevue/button';
import { Sparkles, TriangleAlert, Award, ArrowRight } from '@lucide/vue';

defineProps({ state: { type: Object, required: true } });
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
    <div v-if="state.evaluation" class="exp-recommend__result">
      <div class="exp-recommend__result-head">
        <div><span class="eyebrow">Resultado de la comparación</span><h4>{{ state.evaluation.label }}</h4></div>
        <span v-if="state.evaluation.resultLabel" class="eval-badge" :class="state.evaluation.result?.toLowerCase()">{{ state.evaluation.resultLabel }}</span>
      </div>
      <p v-if="state.evaluation.summary">{{ state.evaluation.summary }}</p>
      <div v-if="state.evaluation.provider" class="exp-recommend__provider"><Award :size="18" /><span>Proveedor sugerido <strong>{{ state.evaluation.provider }}</strong></span></div>
      <div class="exp-recommend__meta">Asistido por IA · verifique el resultado<span v-if="state.evaluation.date"> · {{ state.evaluation.date }}</span><a v-if="state.auditUrl" :href="state.auditUrl">Ver historial <ArrowRight :size="14" /></a></div>
    </div>
    <form v-if="state.canRequest" id="eval-form" :action="state.action" method="post" class="exp-recommend__action">
      <Button id="eval-submit-btn" type="submit" class="exp-recommend__button"><Sparkles :size="18" /><span id="eval-submit-label">{{ state.evaluation ? 'Actualizar recomendación con IA' : 'Solicitar recomendación con IA' }}</span></Button>
      <small id="eval-submit-hint" aria-live="polite"></small>
    </form>
    <p class="exp-recommend__note">La decisión final es suya: verifique los documentos y sustente su elección.</p>
  </section>
</template>

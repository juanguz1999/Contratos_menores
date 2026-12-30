<script setup>
import { computed, ref } from 'vue';
import Button from 'primevue/button';
import { Check, X, CircleHelp, Clock3, Minus, FileText, Download, ChevronDown, TriangleAlert } from '@lucide/vue';
import { criteriaCounts, hasAiDetails, missingAnalysisMessage } from './expediente_comparacion_analysis.js';

const props = defineProps({ state: { type: Object, required: true } });
const expanded = ref(false);
const requirements = computed(() => props.state.requirements || []);
const hasData = computed(() => requirements.value.length > 0 || props.state.providers.some(provider => provider.amount || provider.pdf || provider.result));
function explanation(provider) {
  if (provider.result === 'NO_CUMPLE') return 'Al menos un requisito evaluado figura como no cumplido. Abra la evaluación individual para ver el motivo y la evidencia.';
  if (provider.result === 'REQUIERE_VALIDACION') return 'Hay requisitos sin acreditar o pendientes de revisión. El analista debe verificar los documentos y confirmar cada resultado.';
  if (provider.result === 'CUMPLE') return 'Todos los requisitos evaluados figuran como cumplidos. Verifique los documentos antes de seleccionar.';
  return 'Aún no hay un resultado técnico registrado.';
}
function status(value) {
  return { CUMPLE: { icon: Check, label: 'Cumple', cls: 'ok' }, NO_CUMPLE: { icon: X, label: 'No cumple', cls: 'fail' }, NO_ACREDITADO: { icon: CircleHelp, label: 'No acreditado', cls: 'warn' }, REQUIERE_SUBSANACION: { icon: Clock3, label: 'En subsanación', cls: 'info' } }[value] || { icon: Minus, label: value || 'Sin resultado', cls: 'na' };
}
</script>

<template>
  <div v-if="!hasData" class="exp-comparison exp-comparison--empty">
    <div class="section-divider"><span>Comparación de ofertas</span></div>
    <div class="exp-comparison__empty"><FileText :size="20" aria-hidden="true" /><div><strong>Aún no hay ofertas para comparar</strong><p>Los proveedores están registrados, pero todavía no hay montos, cotizaciones ni evaluaciones. Revise sus documentos antes de tomar una decisión.</p><a href="#tab-proveedores" data-ir-tab="proveedores">Revisar proveedores</a></div></div>
  </div>
  <div v-else class="exp-comparison"><div class="section-divider"><span>Comparación de ofertas</span></div><div v-if="state.hasStale" class="notice warning" role="status"><TriangleAlert :size="19" aria-hidden="true" /><span>Hay evaluaciones hechas con listas anteriores. Vuelva a evaluar a todos con la lista común antes de comparar sus resultados.</span></div><div v-if="state.mixedCurrencies" class="notice warning" role="note"><TriangleAlert :size="19" aria-hidden="true" /><span>Hay cotizaciones en soles y dólares. Conviértalas con el tipo de cambio del día antes de comparar montos.</span></div><div class="exp-comparison__legend" aria-label="Leyenda"><span v-for="key in ['CUMPLE','NO_CUMPLE','NO_ACREDITADO','REQUIERE_SUBSANACION']" :key="key"><component :is="status(key).icon" :size="15" :class="status(key).cls" aria-hidden="true" />{{ status(key).label }}</span></div><p class="hint-text exp-comparison__swipe">Deslice horizontalmente para ver a todos los proveedores.</p>
    <div class="exp-comparison__scroll" tabindex="0" role="region" :aria-label="`Cuadro comparativo de ${state.providers.length} proveedores`"><table class="exp-comparison__table"><caption class="sr-only">Comparación de oferta económica, evaluación técnica y requisitos</caption><thead><tr><th scope="col">Criterio</th><th v-for="provider in state.providers" :key="provider.id" scope="col" :class="{ 'exp-comparison__recommended': provider.recommended }"><span v-if="provider.recommended" class="exp-comparison__recommend-label">★ Recomendado por IA</span><span class="exp-comparison__provider"><span class="cc-avatar" aria-hidden="true">{{ provider.name.slice(0, 2).toUpperCase() }}</span><span><strong>{{ provider.name }}</strong><small>RUC {{ provider.code }}</small></span></span></th></tr></thead><tbody><tr class="exp-comparison__section"><th :colspan="state.providers.length + 1" scope="colgroup">Oferta económica</th></tr><tr><th scope="row">Monto cotizado</th><td v-for="provider in state.providers" :key="provider.id"><strong v-if="provider.amount">{{ provider.amount }}</strong><span v-else class="cc-vacio">Sin monto</span><small v-if="provider.lowest && state.providers.length > 1" class="exp-comparison__tag">Menor monto</small></td></tr><tr><th scope="row">Cotización</th><td v-for="provider in state.providers" :key="provider.id"><span v-if="provider.pdf" class="exp-comparison__pdf"><a :href="provider.pdf" target="_blank" rel="noopener"><FileText :size="15" /> Ver PDF</a><a :href="`${provider.pdf}?descargar=1`" :aria-label="`Descargar cotización de ${provider.name}`"><Download :size="15" /></a></span><span v-else class="cc-vacio">Sin PDF</span></td></tr><tr class="exp-comparison__section"><th :colspan="state.providers.length + 1" scope="colgroup">Evaluación técnica</th></tr><tr><th scope="row">Resultado</th><td v-for="provider in state.providers" :key="provider.id"><span v-if="provider.result" class="eval-badge" :class="provider.result.toLowerCase()">{{ provider.resultLabel }}</span><span v-else class="cc-vacio">Sin evaluación</span><p class="exp-comparison__result-help">{{ explanation(provider) }}</p></td></tr><tr v-if="requirements.length"><th scope="row">Requisitos que cumple</th><td v-for="provider in state.providers" :key="provider.id"><template v-if="provider.evaluated"><strong>{{ provider.compliant }}</strong> de {{ provider.criteriaTotal }} evaluados<span class="exp-comparison__bar"><span :style="{ width: `${Math.min(100, provider.compliant * 100 / (provider.criteriaTotal || 1))}%` }" /></span></template><span v-else class="cc-vacio">—</span></td></tr><tr v-if="requirements.length" class="exp-comparison__section exp-comparison__section--toggle"><th :colspan="state.providers.length + 1" scope="colgroup"><Button type="button" text :label="`Requisitos del TDR (${requirements.length})`" :aria-expanded="expanded" class="exp-comparison__requirements-toggle" @click="expanded = !expanded"><template #icon><ChevronDown :size="16" :class="{ 'exp-comparison__rotate': expanded }" /></template></Button></th></tr><template v-if="expanded"><tr v-for="(requirement, index) in requirements" :key="index"><th scope="row"><span class="exp-comparison__number">{{ index + 1 }}</span>{{ requirement }}</th><td v-for="provider in state.providers" :key="provider.id" class="exp-comparison__center"><span v-if="provider.criteria[requirement]" class="exp-comparison__mark" :class="status(provider.criteria[requirement]).cls" :title="status(provider.criteria[requirement]).label"><component :is="status(provider.criteria[requirement]).icon" :size="17" aria-hidden="true" /><span class="sr-only">{{ status(provider.criteria[requirement]).label }}</span></span><span v-else class="cc-vacio">—</span></td></tr></template><template v-if="state.hasAiComparison">
      <tr class="exp-comparison__section"><th :colspan="state.providers.length + 1" scope="colgroup">Resumen para comparar</th></tr>
      <tr>
        <th scope="row">Evaluación y comentario de IA<small class="exp-comparison__label-help">Los resultados técnicos provienen de los requisitos evaluados. Los comentarios proceden de la recomendación con IA.</small></th>
        <td v-for="provider in state.providers" :key="provider.id">
          <div v-if="provider.evaluated" class="exp-comparison__analysis">
            <strong>Evaluación técnica</strong>
            <p>{{ provider.compliant }} de {{ provider.criteriaTotal }} requisitos cumplen</p>
            <div class="exp-comparison__counts">
              <span v-if="criteriaCounts(provider).failed">{{ criteriaCounts(provider).failed }} no cumplen</span>
              <span v-if="criteriaCounts(provider).unproven">{{ criteriaCounts(provider).unproven }} no acreditados</span>
              <span v-if="criteriaCounts(provider).pending">{{ criteriaCounts(provider).pending }} por subsanar</span>
            </div>
            <div class="exp-comparison__ai-detail">
              <strong>Comentario de la recomendación</strong>
              <template v-if="hasAiDetails(provider)">
                <div v-if="provider.ai.strengths.length"><small>A favor</small><ul class="cc-pros"><li v-for="(item, index) in provider.ai.strengths" :key="index">{{ item }}</li></ul></div>
                <div v-if="provider.ai.weaknesses.length"><small>Por revisar</small><ul class="cc-contras"><li v-for="(item, index) in provider.ai.weaknesses" :key="index">{{ item }}</li></ul></div>
                <p v-if="provider.ai.justification">{{ provider.ai.justification }}</p>
              </template>
              <p v-else class="exp-comparison__missing-ai">{{ missingAnalysisMessage(provider) }}</p>
            </div>
          </div>
          <p v-else class="exp-comparison__missing-ai">{{ missingAnalysisMessage(provider) }}</p>
        </td>
      </tr>
    </template></tbody></table></div><p class="hint-text exp-comparison__footnote">Los requisitos muestran el resultado guardado de cada evaluación, incluidas las correcciones del analista.</p></div>
</template>

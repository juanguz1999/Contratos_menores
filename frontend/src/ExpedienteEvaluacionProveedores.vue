<script setup>
import { onBeforeUnmount, onMounted, reactive, ref } from 'vue';
import Button from 'primevue/button';
import Select from 'primevue/select';
import { Sparkles, Check, X, CircleHelp, Clock3, FileText, ChevronDown } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const choices = [
  { label: 'Cumple', value: 'CUMPLE' },
  { label: 'No cumple', value: 'NO_CUMPLE' },
  { label: 'No acreditado', value: 'NO_ACREDITADO' },
  { label: 'Requiere subsanación', value: 'REQUIERE_SUBSANACION' },
];
const reviewChoices = choices.slice(0, 3);
const values = reactive({});
const changed = reactive({});
const resolving = ref(null);
const submitting = ref(false);
for (const provider of props.state.providers) {
  for (const criterion of provider.criteria) {
    values[criterion.id] = { result: criterion.formResult || criterion.result, observation: criterion.formObservation ?? criterion.observation ?? '', deadline: criterion.formDeadline ?? criterion.deadline ?? '' };
  }
}
function markChanged(providerId) { changed[providerId] = true; }
function warnUnsaved(event) {
  if (submitting.value || !Object.values(changed).some(Boolean)) return;
  event.preventDefault();
  event.returnValue = '';
}
onMounted(() => window.addEventListener('beforeunload', warnUnsaved));
onBeforeUnmount(() => window.removeEventListener('beforeunload', warnUnsaved));
function countByResult(criteria, value) { return criteria.filter((criterion) => criterion.result === value).length; }
function resultLabel(value) { return choices.find((choice) => choice.value === value)?.label || value || 'Sin evaluación'; }
function submitReview(event, id) {
  if (!window.confirm('¿Cerrar la subsanación con el resultado seleccionado? Ya no podrá modificarse.')) event.preventDefault();
  else { resolving.value = id; submitting.value = true; }
}
</script>

<template>
  <div class="exp-provider-evaluations selection-ai-list">
    <article v-for="provider in state.providers" :key="provider.id" class="selection-ai-item exp-provider-evaluations__card" :class="{ 'is-no-evidence': !provider.hasEvidence && !provider.evaluated }" :id="`evaluacion-proveedor-${provider.id}`" :data-eval-pendiente="provider.pending ? '' : null" :data-eval-url="provider.canEvaluate ? provider.evaluateUrl : null" :data-eval-nombre="provider.canEvaluate ? provider.name : null">
      <details class="exp-provider-evaluations__details">
      <summary class="exp-provider-evaluations__toggle">
        <span class="exp-provider-evaluations__toggle-icon"><ChevronDown :size="18" aria-hidden="true" /></span>
        <span class="exp-provider-evaluations__toggle-name">{{ provider.name }}</span>
        <span v-if="provider.evaluated" class="exp-provider-evaluations__toggle-count">{{ countByResult(provider.criteria, 'CUMPLE') }} de {{ provider.criteria.length }} requisitos cumplen</span>
        <span v-if="provider.result" class="eval-badge" :class="provider.result.toLowerCase()">{{ resultLabel(provider.result) }}</span>
        <span v-else class="exp-provider-evaluations__provider-state">{{ provider.hasEvidence ? 'Lista para evaluar' : 'Sin documentos' }}</span>
      </summary>
      <div class="exp-provider-evaluations__detail-body">
      <p v-if="provider.stale" class="exp-provider-evaluations__stale" role="status">Esta evaluación usa una lista anterior de requisitos. Vuelva a evaluar al proveedor con la lista común antes de comparar o decidir.</p>
      <div class="exp-provider-evaluations__head">
        <span class="exp-provider-evaluations__provider-icon"><FileText :size="18" aria-hidden="true" /></span>
        <div class="exp-provider-evaluations__provider-title"><span class="eyebrow">Evaluación individual</span><h3>{{ provider.name }}</h3></div>
        <span v-if="provider.result" class="eval-badge" :class="provider.result.toLowerCase()">{{ resultLabel(provider.result) }}</span>
        <span v-else class="exp-provider-evaluations__provider-state" :class="provider.hasEvidence ? 'is-ready' : 'is-missing'">{{ provider.hasEvidence ? 'Lista para evaluar' : 'Sin documentos' }}</span>
      </div>
      <form v-if="provider.evaluated" class="provider-eval-form exp-provider-evaluations__rerun" :action="provider.evaluateUrl" method="post">
        <Button type="submit" size="small" outlined :disabled="!provider.canEvaluate"><Sparkles :size="16" /> <span class="provider-eval-btn-label">Volver a evaluar con IA</span></Button>
        <small v-if="provider.canEvaluate">Compara el TDR con los documentos de sustento. Verifique el resultado.</small>
        <small v-else class="state-error">{{ provider.missingReason }}</small>
        <small class="provider-eval-hint" aria-live="polite"></small>
      </form>
      <div v-else-if="!provider.hasEvidence" class="exp-provider-evaluations__empty">
        <CircleHelp :size="18" aria-hidden="true" />
        <p>Sin documentos de sustento para evaluar con IA. Puede adjuntarlos en Proveedores o continuar sin IA.</p>
        <a href="#tab-proveedores" data-ir-tab="proveedores">Ir a Proveedores</a>
      </div>
      <div v-else-if="!provider.evaluated" class="exp-provider-evaluations__empty is-ready">
        <Sparkles :size="18" aria-hidden="true" />
        <p>Los documentos están listos. Use “Evaluar pendientes con IA” para iniciar la revisión.</p>
      </div>
      <div v-if="provider.evaluated" class="provider-eval" :class="provider.result.toLowerCase()">
        <div v-if="provider.summary" class="exp-provider-evaluations__summary"><span class="exp-provider-evaluations__summary-label">Resumen de la evaluación</span><p>{{ provider.summary }}</p></div>
        <details v-if="provider.criteria.length" class="criterios-toggle">
          <summary><span>Requisitos evaluados</span><b class="exp-provider-evaluations__total">{{ provider.criteria.length }}</b><span class="exp-provider-evaluations__counts"><span class="is-good">{{ countByResult(provider.criteria, 'CUMPLE') }} cumple</span><span class="is-bad">{{ countByResult(provider.criteria, 'NO_CUMPLE') }} no cumple</span><span class="is-pending">{{ countByResult(provider.criteria, 'NO_ACREDITADO') }} no acreditado</span><span class="is-review">{{ countByResult(provider.criteria, 'REQUIERE_SUBSANACION') }} por subsanar</span></span></summary>
          <div class="eval-criteria">
            <div v-for="(criterion, index) in provider.criteria" :key="criterion.id" class="eval-criterion criterio-editable" :class="criterion.result === 'CUMPLE' ? 'ok' : criterion.result === 'REQUIERE_SUBSANACION' ? 'warn' : criterion.result === 'NO_ACREDITADO' ? 'unaccredited' : 'fail'" :id="`criterio-${criterion.id}`">
              <span class="eval-criterion-icon" aria-hidden="true"><Check v-if="criterion.result === 'CUMPLE'" :size="16" /><Clock3 v-else-if="criterion.result === 'REQUIERE_SUBSANACION'" :size="16" /><CircleHelp v-else-if="criterion.result === 'NO_ACREDITADO'" :size="16" /><X v-else :size="16" /></span>
              <div class="criterio-body">
                <span class="exp-provider-evaluations__number">REQUISITO {{ String(index + 1).padStart(2, '0') }}</span><strong>{{ criterion.requirement }}</strong>
                <p v-if="criterion.justification">{{ criterion.justification }}</p>
                <template v-if="provider.editable && criterion.persisted">
                  <input type="hidden" name="criterio_id" :value="criterion.id" :form="`criterios-form-proveedor-${provider.id}`" />
                  <label :for="`resultado-criterio-${criterion.id}`">Resultado</label>
                  <Select :input-id="`resultado-criterio-${criterion.id}`" v-model="values[criterion.id].result" :options="choices" option-label="label" option-value="value" class="exp-provider-evaluations__select" @change="markChanged(provider.id)" />
                  <input type="hidden" :name="`resultado_${criterion.id}`" :value="values[criterion.id].result" :form="`criterios-form-proveedor-${provider.id}`" />
                  <div v-if="values[criterion.id].result === 'REQUIERE_SUBSANACION'" class="exp-provider-evaluations__correction">
                    <label :for="`observacion-criterio-${criterion.id}`">Observación para el proveedor</label>
                    <textarea :id="`observacion-criterio-${criterion.id}`" :name="`observacion_${criterion.id}`" v-model="values[criterion.id].observation" :form="`criterios-form-proveedor-${provider.id}`" required placeholder="Indique qué debe corregir" @input="markChanged(provider.id)"></textarea>
                    <label :for="`plazo-criterio-${criterion.id}`">Plazo de subsanación</label>
                    <input :id="`plazo-criterio-${criterion.id}`" type="date" :name="`plazo_subsanacion_${criterion.id}`" v-model="values[criterion.id].deadline" :form="`criterios-form-proveedor-${provider.id}`" :min="state.today" required @input="markChanged(provider.id)" />
                  </div>
                </template>
                <span v-else class="status" :class="criterion.statusClass">{{ resultLabel(criterion.result) }}</span>
                <div v-if="criterion.correction" class="subsanacion-panel" :id="`subsanacion-${criterion.correction.id}`">
                  <div class="subsanacion-meta"><span class="eyebrow">Subsanación solicitada</span><small>{{ criterion.correction.requested }}<template v-if="criterion.correction.due"> · Plazo: {{ criterion.correction.due }}</template></small></div>
                  <p v-if="criterion.correction.observation && !provider.editable">{{ criterion.correction.observation }}</p>
                  <p v-if="criterion.correction.observedDocument"><FileText :size="14" /> Documento observado: {{ criterion.correction.observedDocument }}</p>
                  <div v-if="criterion.correction.reviewResult" class="subsanacion-resuelta" :class="criterion.correction.reviewResult.toLowerCase()"><b>Resultado de la revisión: {{ resultLabel(criterion.correction.reviewResult) }}</b><p v-if="criterion.correction.replacementDocument">Documento subsanado: {{ criterion.correction.replacementDocument }}</p><p v-if="criterion.correction.reviewObservation">{{ criterion.correction.reviewObservation }}</p></div>
                  <form v-else-if="provider.editable" class="exp-provider-evaluations__review" :action="criterion.correction.action" method="post" enctype="multipart/form-data" @submit="submitReview($event, criterion.correction.id)">
                    <label :for="`subsanacion-archivo-${criterion.correction.id}`">Documento subsanado (PDF, opcional)</label><input :id="`subsanacion-archivo-${criterion.correction.id}`" type="file" name="file" accept="application/pdf,.pdf" :data-max-mb="state.maxPdfMb" />
                    <small>PDF, máx. {{ state.maxPdfMb }} MB</small>
                    <label :for="`subsanacion-resultado-${criterion.correction.id}`">Resultado de la revisión</label><select :id="`subsanacion-resultado-${criterion.correction.id}`" name="resultado_revision" required><option value="" disabled :selected="!criterion.correction.formResult">Seleccione el resultado</option><option v-for="option in reviewChoices" :key="option.value" :value="option.value" :selected="criterion.correction.formResult === option.value">{{ option.label }}</option></select>
                    <label :for="`subsanacion-comentario-${criterion.correction.id}`">Comentario de la revisión (opcional)</label><textarea :id="`subsanacion-comentario-${criterion.correction.id}`" name="observacion_revision" :value="criterion.correction.formObservation"></textarea>
                    <small v-if="criterion.correction.formError" class="state-error" role="alert">{{ criterion.correction.formError }}</small>
                    <Button type="submit" size="small" outlined :disabled="resolving === criterion.correction.id">Cerrar subsanación</Button>
                  </form>
                  <p v-else class="hint-text">{{ state.canManage ? 'La evaluación ya está cerrada: solo lectura.' : 'Pendiente de revisión por el analista a cargo.' }}</p>
                </div>
              </div>
            </div>
          </div>
          <form v-if="provider.editable && provider.criteria.some((criterion) => criterion.persisted)" :id="`criterios-form-proveedor-${provider.id}`" class="exp-provider-evaluations__save" :action="state.saveUrl" method="post" @submit="submitting = true"><small v-if="changed[provider.id]" aria-live="polite">Tiene cambios sin guardar</small><small v-else class="exp-provider-evaluations__saved">Cambie un resultado si necesita corregir la evaluación.</small><small v-if="provider.formError" class="state-error" role="alert">{{ provider.formError }}</small><Button type="submit" class="exp-provider-evaluations__save-button" :disabled="!changed[provider.id] && !provider.formError">Guardar evaluación</Button></form>
          <p v-else-if="state.canManage" class="hint-text">La evaluación está cerrada: solo lectura.</p>
        </details>
        <p v-else class="hint-text">La IA no devolvió el detalle por requisito. Puede volver a evaluarlo o continuar con la selección.</p>
      </div>
      </div>
      </details>
    </article>
  </div>
</template>

<style scoped>
.exp-provider-evaluations__card{padding:0;overflow:hidden}
.exp-provider-evaluations__head{display:flex;align-items:center;gap:12px;padding:16px 19px;border-bottom:1px solid var(--c-border);background:var(--c-surface-2)}
.exp-provider-evaluations__provider-icon{display:grid;place-items:center;flex:none;width:38px;height:38px;border-radius:11px;background:color-mix(in srgb,var(--c-brand-text) 11%,var(--c-surface));color:var(--c-brand-text)}
.exp-provider-evaluations__provider-title{flex:1;min-width:0}
.exp-provider-evaluations__head h3{margin:3px 0 0;font-size:15px;line-height:1.4;overflow-wrap:anywhere}
.exp-provider-evaluations__provider-state{flex:none;padding:5px 9px;border:1px solid var(--c-border);border-radius:999px;background:var(--c-surface);color:var(--c-text-2);font-size:11px;font-weight:700}
.exp-provider-evaluations__provider-state.is-ready{border-color:var(--success-bd);color:var(--success-fg)}
.exp-provider-evaluations__provider-state.is-missing{border-color:var(--warning-bd);color:var(--warning-fg)}
.exp-provider-evaluations__empty{display:flex;align-items:center;gap:10px;margin:0 18px 16px;padding:12px 14px;border:1px solid var(--c-border);border-radius:10px;background:var(--c-surface);color:var(--c-text-2)}
.exp-provider-evaluations__empty>svg{flex:none;color:var(--c-brand-text)}
.exp-provider-evaluations__empty p{flex:1;margin:0;font-size:12px;line-height:1.5}
.exp-provider-evaluations__empty a{flex:none;color:var(--c-brand-text);font-size:12px;font-weight:700;text-decoration:none}
.exp-provider-evaluations__empty a:hover{text-decoration:underline}
.exp-provider-evaluations__empty.is-ready{background:color-mix(in srgb,var(--c-brand-text) 5%,var(--c-surface))}
.exp-provider-evaluations__rerun{display:flex;align-items:center;gap:12px;margin:0;padding:13px 22px;border-bottom:1px solid var(--c-border)}
.exp-provider-evaluations__card .provider-eval{margin:18px 22px 22px;padding:0;border:0;border-radius:0;background:transparent}
.exp-provider-evaluations__summary{padding:16px 18px;border:1px solid var(--warning-bd);border-radius:10px;background:var(--warning-bg)}
.exp-provider-evaluations__summary-label{display:block;color:#85560b;font-size:11px;font-weight:800;letter-spacing:.05em;text-transform:uppercase}
.exp-provider-evaluations__summary p{margin:6px 0 0;color:var(--c-text-2);font-size:13px;line-height:1.55}
.exp-provider-evaluations__card .criterios-toggle{margin-top:18px}
.exp-provider-evaluations__card .criterios-toggle summary{display:flex;align-items:center;flex-wrap:wrap;gap:9px;width:100%;padding:11px 13px;border:1px solid var(--c-border);border-radius:9px;background:var(--c-surface-2);color:var(--c-text);font-size:13px;font-weight:700;text-decoration:none}
.exp-provider-evaluations__card .criterios-toggle summary:hover{text-decoration:none;background:color-mix(in srgb,var(--c-brand-text) 5%,white)}
.exp-provider-evaluations__total{display:inline-grid;place-items:center;min-width:23px;height:23px;padding:0 5px;border-radius:6px;background:#fff;color:var(--c-brand-text)}
.exp-provider-evaluations__counts{display:flex;flex-wrap:wrap;gap:6px;margin-left:auto}
.exp-provider-evaluations__counts span{padding:4px 7px;border-radius:6px;background:#fff;border:1px solid var(--c-border);font-size:11px;font-weight:650;white-space:nowrap}
.exp-provider-evaluations__counts .is-good{color:#08775e}.exp-provider-evaluations__counts .is-bad{color:#ad3434}.exp-provider-evaluations__counts .is-pending{color:#986410}.exp-provider-evaluations__counts .is-review{color:#526398}
.exp-provider-evaluations__card .eval-criteria{gap:10px;margin-top:12px}
.exp-provider-evaluations__card .eval-criterion{gap:13px;padding:16px 17px;border:1px solid var(--c-border);border-radius:10px;background:var(--c-surface)}
.exp-provider-evaluations__card .eval-criterion.ok{border-color:var(--success-bd)}.exp-provider-evaluations__card .eval-criterion.fail{border-color:var(--danger-bd)}.exp-provider-evaluations__card .eval-criterion.warn{border-color:var(--info-bd)}.exp-provider-evaluations__card .eval-criterion.unaccredited{border-color:var(--warning-bd)}
.exp-provider-evaluations__card .eval-criterion.unaccredited .eval-criterion-icon{background:#fff3da;color:#a56c11}
.exp-provider-evaluations__card .criterio-body{flex:1;min-width:0}
.exp-provider-evaluations__number{display:block;margin-bottom:4px;color:var(--c-muted);font-size:10px;font-weight:800;letter-spacing:.08em}
.exp-provider-evaluations__card .eval-criterion strong{font-size:14px;line-height:1.45}
.exp-provider-evaluations__card .eval-criterion p{margin:5px 0 12px;font-size:13px;line-height:1.5}
.exp-provider-evaluations__card .eval-criterion label{display:block;margin-top:12px;font-size:12px;font-weight:700;color:var(--c-text-2)}
.exp-provider-evaluations__card .exp-provider-evaluations__select{max-width:320px;min-height:38px;margin:6px 0 0}
.exp-provider-evaluations__save{display:flex;align-items:center;gap:12px;margin-top:16px;padding:17px 0 0;border-top:1px solid var(--c-border)}
.exp-provider-evaluations__save small{flex:1;color:var(--c-text-2);font-size:12px}
.exp-provider-evaluations__save-button{min-height:40px!important;padding:9px 16px!important;font-weight:700!important}
.exp-provider-evaluations__save-button:disabled{opacity:.7!important;background:var(--c-surface-2)!important;border-color:var(--c-border-strong)!important;color:var(--c-text-2)!important}
@media(max-width:700px){.exp-provider-evaluations__head,.exp-provider-evaluations__rerun{padding:14px}.exp-provider-evaluations__provider-state{font-size:10px}.exp-provider-evaluations__empty{align-items:flex-start;flex-wrap:wrap;margin:0 14px 14px}.exp-provider-evaluations__empty p{flex-basis:calc(100% - 30px)}.exp-provider-evaluations__empty a{margin-left:28px}.exp-provider-evaluations__card .provider-eval{margin:16px}.exp-provider-evaluations__counts{width:100%;margin-left:0}.exp-provider-evaluations__save{align-items:stretch;flex-direction:column}.exp-provider-evaluations__save-button{width:100%}}
</style>

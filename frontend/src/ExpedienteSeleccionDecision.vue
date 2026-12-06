<script setup>
import { computed, ref } from 'vue';
import Button from 'primevue/button';
import Dialog from 'primevue/dialog';
import { Check, AlertTriangle, CalendarDays, UserRound, ShieldCheck, FileText, ArrowLeft } from '@lucide/vue';
const props = defineProps({ state: { type: Object, required: true } });
const s = props.state;
const picked = ref(String(s.form?.candidate || ''));
const amount = ref(String(s.form?.amount || ''));
const rationale = ref(s.form?.rationale || '');
const autoAmount = ref(!amount.value);
const selectionForm = ref(null);
const confirmationVisible = ref(false);
const confirmed = ref(false);
const candidate = computed(() => s.candidates?.find(item => String(item.id) === picked.value));
const hasOffers = computed(() => s.candidates?.some(item => item.rawAmount));
const symbol = computed(() => candidate.value?.symbol || s.symbol || 'S/');
const difference = computed(() => {
  const n = Number(amount.value), base = Number(s.requestAmount);
  if (!amount.value || !Number.isFinite(n) || !base || symbol.value !== s.symbol) return '';
  const pct = (n - base) / base * 100;
  return Math.abs(pct) < .05 ? 'Igual al monto del requerimiento' : `${Math.abs(pct).toFixed(1)} % ${pct > 0 ? 'por encima' : 'por debajo'}`;
});
function pick(item) { picked.value = String(item.id); if (item.rawAmount && autoAmount.value) amount.value = item.rawAmount; }
function useSuggestion() { if (rationale.value.trim() && !window.confirm('¿Reemplazar el sustento escrito por la sugerencia de la IA?')) return; rationale.value = s.suggestion; }
function confirmSelection(event) {
  if (confirmed.value) return;
  event.preventDefault();
  if (candidate.value) confirmationVisible.value = true;
}
function submitSelection() {
  confirmed.value = true;
  confirmationVisible.value = false;
  selectionForm.value?.requestSubmit();
}
const formattedAmount = computed(() => {
  const value = Number(amount.value);
  return Number.isFinite(value) ? `${symbol.value} ${value.toLocaleString('es-PE', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}` : `${symbol.value} ${amount.value}`;
});
</script>

<template>
  <section v-if="s.canSelect" class="exp-decision" aria-labelledby="exp-decision-title"><div class="exp-decision__head"><span class="eyebrow">DECISIÓN FINAL</span><h3 id="exp-decision-title">Seleccione y sustente</h3><p>{{ hasOffers ? 'Revise la comparación y registre una decisión sustentada. La IA es opcional.' : 'Todavía no hay cotizaciones registradas. Si decide continuar, indique el monto y explique el sustento de su elección.' }}</p></div><form ref="selectionForm" :action="s.action" method="post" @submit="confirmSelection"><fieldset><legend><span class="exp-decision__number">1</span> Elija al proveedor</legend><div class="exp-decision__options"><label v-for="item in s.candidates" :key="item.id" :class="['exp-decision__option', { 'is-selected': picked === String(item.id) }]"><input type="radio" name="participante_expediente_id" :value="item.id" :checked="picked === String(item.id)" required @change="pick(item)" /><span class="exp-decision__mark"><Check :size="16" aria-hidden="true" /></span><strong>{{ item.name }}</strong><small>RUC {{ item.code }}</small><b>{{ item.amount }}</b><span class="status" :class="item.result === 'NO_CUMPLE' ? 'warning' : item.result === 'CUMPLE' ? 'ok' : 'neutral'">{{ item.resultLabel }}</span><em v-if="item.recommended">Recomendado por IA</em></label></div><p v-if="candidate?.result === 'NO_CUMPLE'" class="alert-box warning"><AlertTriangle :size="17" aria-hidden="true" /> La evaluación indica que este proveedor no cumple. Explique por qué lo selecciona.</p></fieldset><div class="exp-decision__fields"><label><span class="exp-decision__number">2</span> Confirme el monto<div class="exp-decision__amount"><span>{{ symbol }}</span><input v-model="amount" name="monto_seleccionado" type="text" inputmode="decimal" pattern="^\d+(\.\d{1,2})?$" required placeholder="0.00" @input="autoAmount = false" /></div></label><div class="exp-decision__reference"><small>Monto del requerimiento</small><strong>{{ s.requestAmountText }}</strong><span v-if="difference">{{ difference }}</span></div></div><div class="exp-decision__rationale"><div><label for="seleccion-sustento"><span class="exp-decision__number">3</span> Sustente la decisión</label><Button v-if="s.suggestion" type="button" severity="secondary" outlined size="small" label="Usar sugerencia de IA" @click="useSuggestion" /></div><textarea id="seleccion-sustento" v-model="rationale" name="sustento_seleccion" rows="4" required placeholder="Explique cumplimiento, monto, plazos y experiencia frente a las otras ofertas" /></div><footer><p aria-live="polite">{{ candidate ? `Se seleccionará a ${candidate.name}${amount ? ` por ${symbol} ${amount}` : ''}.` : 'Elija un proveedor para continuar.' }}</p><Button type="submit" label="Registrar selección" /></footer></form></section>
  <Dialog v-model:visible="confirmationVisible" modal header="Confirmar selección" :style="{ width: 'min(460px, 94vw)' }" :closable="true">
    <div class="exp-decision__confirm">
      <p>Revise los datos antes de registrar la decisión:</p>
      <dl>
        <div><dt>Proveedor</dt><dd>{{ candidate?.name }}</dd></div>
        <div><dt>RUC</dt><dd>{{ candidate?.code }}</dd></div>
        <div><dt>Monto seleccionado</dt><dd>{{ formattedAmount }}</dd></div>
      </dl>
      <p v-if="candidate?.result === 'NO_CUMPLE'" class="exp-decision__confirm-warning"><AlertTriangle :size="17" aria-hidden="true" /> La evaluación indica que este proveedor no cumple.</p>
      <p>Al confirmar, el expediente pasará a «Pendiente de orden».</p>
    </div>
    <template #footer>
      <Button type="button" label="Volver a revisar" severity="secondary" text @click="confirmationVisible = false" />
      <Button type="button" label="Confirmar selección" @click="submitSelection" />
    </template>
  </Dialog>
  <section v-if="s.selected" class="exp-decision exp-decision__selected" aria-label="Resultado de la selección">
    <div class="exp-decision__selected-hero">
      <div class="exp-decision__selected-symbol"><Check :size="22" aria-hidden="true" /></div>
      <div class="exp-decision__selected-primary"><span class="eyebrow">DECISIÓN REGISTRADA</span><h3>{{ s.selected.name }}</h3><p>Proveedor elegido para esta contratación</p></div>
      <div class="exp-decision__selected-amount"><small>Monto seleccionado</small><strong>{{ s.selected.amount }}</strong></div>
    </div>
    <dl class="exp-decision__selected-meta">
      <div><CalendarDays :size="18" aria-hidden="true" /><span><dt>Seleccionado el</dt><dd>{{ s.selected.date }}</dd></span></div>
      <div><UserRound :size="18" aria-hidden="true" /><span><dt>Analista responsable</dt><dd>{{ s.selected.analyst }}</dd></span></div>
      <div><ShieldCheck :size="18" aria-hidden="true" /><span><dt>Aprobó el expediente</dt><dd>{{ s.selected.approver }}</dd></span></div>
    </dl>
    <div class="exp-decision__selected-reason"><div class="exp-decision__section-title"><FileText :size="18" aria-hidden="true" /><h4>Sustento de la decisión</h4></div><p>{{ s.selected.rationale || 'No se registró un sustento.' }}</p></div>
    <div v-if="s.selected.others?.length || s.selected.othersText" class="exp-decision__selected-others"><div class="exp-decision__section-title"><h4>Las otras ofertas</h4><span v-if="s.selected.others?.length">{{ s.selected.others.length }} {{ s.selected.others.length === 1 ? 'participante' : 'participantes' }}</span></div><ul v-if="s.selected.others?.length"><li v-for="(other, index) in s.selected.others" :key="index"><div><strong>{{ other.name }}</strong><small>{{ other.result }}</small></div><span v-if="other.amount">{{ other.amount }}</span></li></ul><p v-else>{{ s.selected.othersText }}</p></div>
    <a class="exp-decision__back" href="#tab-proveedores" data-ir-tab="proveedores"><ArrowLeft :size="16" aria-hidden="true" /> Revisar proveedores y documentos</a>
  </section>
</template>

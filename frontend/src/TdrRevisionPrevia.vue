<script setup>
import { toRef } from 'vue';
import Button from 'primevue/button';
import Dialog from 'primevue/dialog';
import ProgressBar from 'primevue/progressbar';
import { Sparkles } from '@lucide/vue';
import DocumentoHallazgos from './DocumentoHallazgos.vue';
import { usePdfReview } from './documentReview';

const props = defineProps({ file: Object, type: String, maxMb: Number, blocked: Boolean });
const { result, error, modal, restored, busy, progress, start } = usePdfReview(toRef(props, 'file'), toRef(props, 'type'), props.maxMb);
</script>

<template>
  <section class="tu-review" aria-labelledby="tdrf-ai-titulo">
    <div class="tu-review__heading"><Sparkles :size="21" aria-hidden="true" /><div><h4 id="tdrf-ai-titulo">Revisión previa del documento con IA</h4><p>Busca posibles contradicciones en el PDF. Es opcional: revise los hallazgos antes de corregir.</p></div></div>
    <Button type="button" id="tdrf-ai-iniciar" class="tu-review__action" :class="{ 'is-busy': busy }" :disabled="!file || blocked || busy" @click="start"><Sparkles :size="18" aria-hidden="true" />{{ busy ? 'Revisando documento…' : 'Evaluar documento con IA' }}</Button>
    <small v-if="!file" class="tu-review__hint">Seleccione primero el PDF para habilitar la revisión.</small>
    <div v-if="busy" class="tu-review__progress" role="status">
      <strong>Analizando el documento</strong><span>{{ result.total_bloques ? `Revisando ${result.bloques_revisados || 0} de ${result.total_bloques} partes del PDF…` : 'Preparando el PDF para analizarlo…' }}</span>
      <ProgressBar :value="progress" :showValue="false" aria-label="Avance de la revisión con IA" /><small>{{ progress }} % · Puede continuar en esta página mientras termina el análisis.</small>
    </div>
    <p v-if="error" class="tu-error" role="alert">{{ error }}</p>
    <DocumentoHallazgos v-if="result?.estado === 'EXITOSO'" :result="result" :restored="restored" />
    <Dialog v-model:visible="modal" header="Revisando el TDR/EETT con IA" modal :draggable="false" :style="{ width:'min(520px, 94vw)' }">
      <p>{{ result?.total_bloques ? `Revisando ${result.bloques_revisados || 0} de ${result.total_bloques} partes del PDF…` : 'Preparando el PDF para analizarlo completo…' }}</p>
      <ProgressBar :value="progress" :showValue="false" aria-label="Avance de la revisión" />
      <template #footer><Button type="button" label="Ver progreso en la página" @click="modal = false" /></template>
    </Dialog>
  </section>
</template>

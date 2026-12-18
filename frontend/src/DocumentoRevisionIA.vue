<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue';
import Button from 'primevue/button';
import { Sparkles } from '@lucide/vue';
import DocumentoHallazgos from './DocumentoHallazgos.vue';

const props = defineProps({ state: { type: Object, required: true } });
const result = ref(null);
const message = ref('Consultando revisiones anteriores…');
const loading = ref(false);
let timer;
async function load() {
  try {
    const response = await fetch(`/tdr-eett/${props.state.id}/revision-ia`, { credentials: 'same-origin', cache: 'no-store' });
    if (!response.ok) throw new Error('No se pudo consultar la revisión.');
    const data = await response.json();
    result.value = data;
    if (data.estado === 'EN_CURSO') {
      loading.value = true;
      message.value = `Revisando ${data.bloques_revisados || 0} de ${data.total_bloques || '…'} partes del PDF.`;
      timer = window.setTimeout(load, 4000);
    } else {
      loading.value = false;
      message.value = data.estado === 'SIN_REVISION' || data.version_actual === false ? 'Aún no se ha revisado esta versión con IA.' : data.estado === 'ERROR' ? `La revisión quedó incompleta: ${data.error || 'no se pudo continuar'}.` : `Revisión completa: ${(data.hallazgos || []).length} posibles hallazgos.`;
    }
  } catch (error) { loading.value = false; message.value = error.message; }
}
async function start() {
  loading.value = true;
  message.value = 'Preparando el PDF para revisarlo…';
  try {
    const response = await fetch(`/tdr-eett/${props.state.id}/revision-ia`, { method: 'POST', credentials: 'same-origin' });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'No se pudo iniciar la revisión.');
    window.clearTimeout(timer);
    await load();
  } catch (error) { loading.value = false; message.value = error.message; }
}
onMounted(load);
onBeforeUnmount(() => window.clearTimeout(timer));
</script>

<template>
  <section id="revision-integral-ia" class="card revision-integral-ia dv-ia-vue"><div class="revision-integral-cab"><div><span class="eyebrow">REVISIÓN OPCIONAL</span><h2>Revisar todo el {{ state.type }} con IA</h2><p>Busca contradicciones y datos incompatibles en el PDF vigente. Revise cada hallazgo antes de corregir el documento; la IA puede equivocarse.</p></div><Button v-if="state.canReview" type="button" :disabled="!state.available || loading" @click="start"><Sparkles :size="16" /> Evaluar PDF actual con IA</Button></div><p class="revision-integral-estado" role="status" aria-live="polite">{{ message }}</p><p v-if="state.canReview && !state.available" class="hint-text">La revisión con IA no está disponible en este momento.</p>
    <DocumentoHallazgos v-if="result && !['SIN_REVISION', 'EN_CURSO', 'ERROR'].includes(result.estado) && result.version_actual !== false" :result="result" />
  </section>
</template>

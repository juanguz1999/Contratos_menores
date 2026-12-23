<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import Button from 'primevue/button';
import { Sparkles } from '@lucide/vue';
import DocumentoHallazgos from './DocumentoHallazgos.vue';

const props = defineProps({ state: { type: Object, required: true } });
const result = ref(null);
const message = ref('Consultando revisiones anteriores…');
const loading = ref(false);
const resultsVisible = ref(true);
const hasResults = computed(() => result.value && !['SIN_REVISION', 'EN_CURSO', 'ERROR'].includes(result.value.estado) && result.value.version_actual !== false);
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
      message.value = data.estado === 'SIN_REVISION' || data.version_actual === false ? 'Aún no se ha revisado esta versión con IA.' : data.estado === 'ERROR' ? `La revisión quedó incompleta: ${data.error || 'no se pudo continuar'}.` : '';
    }
  } catch (error) { loading.value = false; message.value = error.message; }
}
async function start() {
  resultsVisible.value = true;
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
  <section id="revision-integral-ia" class="card revision-integral-ia dv-ia-vue">
    <div class="dv-ia-inline">
      <div class="dv-ia-copy">
        <div class="dv-ia-heading"><Sparkles :size="17" /><strong>Hallazgos de IA</strong></div>
        <p v-if="message" class="revision-integral-estado" role="status" aria-live="polite">{{ message }}</p>
        <p v-if="state.canReview && !state.available" class="hint-text">La revisión con IA no está disponible en este momento.</p>
      </div>
      <div class="dv-ia-actions"><button v-if="hasResults" type="button" class="dv-ia-toggle" :aria-expanded="resultsVisible" aria-controls="revision-ia-resultados" @click="resultsVisible = !resultsVisible">{{ resultsVisible ? 'Ocultar hallazgos' : 'Mostrar hallazgos' }}</button><Button v-if="state.canReview" class="dv-ia-analizar" type="button" :disabled="!state.available || loading" :loading="loading" @click="start"><Sparkles :size="16" /> Revisar con IA</Button></div>
    </div>
    <div v-if="hasResults" id="revision-ia-resultados" v-show="resultsVisible"><DocumentoHallazgos :result="result" /></div>
  </section>
</template>

<style scoped>
.dv-ia-vue { padding:16px 18px; box-shadow:none; }
.dv-ia-inline { display:flex; align-items:center; justify-content:space-between; gap:16px 24px; }
.dv-ia-copy { min-width:0; }
.dv-ia-actions { display:flex; align-items:center; flex-wrap:wrap; gap:9px; flex:none; }
.dv-ia-toggle { padding:8px 10px; border:0; border-radius:7px; background:var(--c-surface-2); color:var(--c-muted); font-size:11px; cursor:pointer; }
.dv-ia-heading { display:flex; align-items:center; gap:8px; color:var(--c-text); font-size:12px; }
.dv-ia-heading>svg { color:var(--c-brand-text); }
.dv-ia-heading strong { font-weight:600; }
.dv-ia-heading small { padding:3px 6px; border-radius:5px; background:var(--c-surface-2); color:var(--c-muted); font-size:10px; }
.dv-ia-copy>p { margin:5px 0 0; color:var(--c-muted); font-size:12px; line-height:1.6; }
.dv-ia-copy>.revision-integral-estado { font-size:11px; }
.dv-ia-vue .dv-ia-analizar { flex:none; min-height:38px; padding:9px 15px; border-radius:9px; font-size:12px; font-weight:600; box-shadow:none; }
@media(max-width:600px) { .dv-ia-inline { flex-direction:column; align-items:flex-start; gap:12px; } }
</style>

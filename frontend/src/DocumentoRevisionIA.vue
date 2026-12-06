<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import Button from 'primevue/button';
import { Sparkles } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const result = ref(null);
const message = ref('Consultando revisiones anteriores…');
const loading = ref(false);
const filter = ref('todos');
const query = ref('');
const limit = ref(10);
let timer;
const priority = item => ['alta', 'media', 'baja'].includes(String(item.severidad || '').toLowerCase()) ? String(item.severidad).toLowerCase() : 'sin clasificar';
const priorityOrder = { alta: 0, media: 1, baja: 2 };
const findings = computed(() => (result.value?.hallazgos || []).slice().sort((a, b) => (priorityOrder[priority(a)] ?? 3) - (priorityOrder[priority(b)] ?? 3)));
const visible = computed(() => findings.value.filter(item => (filter.value === 'todos' || priority(item) === filter.value) && (!query.value || [item.tipo, item.pagina, item.evidencia, item.explicacion, item.sugerencia].some(value => String(value || '').toLocaleLowerCase().includes(query.value.toLocaleLowerCase())))));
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
    <div v-if="result && !['SIN_REVISION', 'EN_CURSO', 'ERROR'].includes(result.estado) && result.version_actual !== false" class="revision-integral-resultados"><div class="dt-ai-resumen"><strong>{{ findings.length }} posibles hallazgos · {{ result.paginas || 'Todas las' }} páginas revisadas</strong><p v-if="result.resumen">{{ result.resumen }}</p></div><template v-if="findings.length"><div class="dt-ai-controles"><div class="dt-ai-filtros" role="group" aria-label="Filtrar hallazgos por prioridad"><Button v-for="option in ['todos', 'alta', 'media', 'baja']" :key="option" type="button" severity="secondary" :outlined="filter !== option" size="small" @click="filter = option; limit = 10">{{ option === 'todos' ? 'Todos' : option }} · {{ option === 'todos' ? findings.length : findings.filter(item => priority(item) === option).length }}</Button></div><input v-model="query" type="search" aria-label="Buscar en los hallazgos" placeholder="Buscar en los hallazgos…" /></div><div class="dt-ai-lista"><details v-for="(item, index) in visible.slice(0, limit)" :key="index" class="dt-ai-hallazgo" :class="`dt-ai-${priority(item)}`"><summary><span class="dt-ai-numero">{{ String(index + 1).padStart(2, '0') }}</span><strong>{{ item.tipo || 'Posible inconsistencia' }}</strong><span class="dt-ai-pagina">{{ item.pagina ? `Pág. ${item.pagina}` : 'Página no indicada' }}</span><span class="dt-ai-prioridad">{{ priority(item) }}</span></summary><div class="dt-ai-cuerpo"><p v-if="item.evidencia"><strong>Evidencia:</strong> {{ item.evidencia }}</p><p v-if="item.explicacion"><strong>Por qué revisarlo:</strong> {{ item.explicacion }}</p><p v-if="item.sugerencia"><strong>Sugerencia:</strong> {{ item.sugerencia }}</p></div></details><p v-if="!visible.length">No hay hallazgos con este filtro.</p></div><div class="dt-ai-pie"><span>Mostrando {{ Math.min(limit, visible.length) }} de {{ visible.length }} hallazgos</span><Button v-if="visible.length > limit" type="button" severity="secondary" text size="small" @click="limit += 10">Mostrar 10 más</Button></div></template><p v-else>La IA no señaló inconsistencias. Revise el PDF de todos modos.</p></div>
  </section>
</template>

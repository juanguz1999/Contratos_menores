<script setup>
import { computed, ref } from 'vue';
import { ArrowLeft, ArrowRight, Download, FolderOpen, ListFilter, Search, X } from '@lucide/vue';
import ExpedienteListItem from './ExpedienteListItem.vue';

const props = defineProps({ state: { type: Object, required: true } });
const q = ref(props.state.query || '');
const year = ref(String(props.state.year));
const status = ref(props.state.status);
const selectedStage = ref(props.state.stage);
const hasFilters = computed(() => !!(props.state.query || props.state.status || props.state.stage || String(props.state.year) !== String(props.state.currentYear)));
const total = computed(() => Number(props.state.pagination.total_items || 0));
const page = computed(() => Number(props.state.pagination.page || 1));
const totalPages = computed(() => Number(props.state.pagination.total_pages || 1));
const pages = computed(() => {
  const start = Math.max(1, Math.min(page.value - 2, totalPages.value - 4));
  return Array.from({ length: Math.min(5, totalPages.value) }, (_, i) => start + i);
});
function urlForPage(number) {
  const params = new URLSearchParams({ anio: String(props.state.year) });
  if (props.state.query) params.set('q', props.state.query);
  if (props.state.status) params.set('estado', props.state.status);
  if (props.state.stage) params.set('etapa', props.state.stage);
  params.set('page', String(number));
  return `/expedientes?${params}`;
}
function submit() {
  const params = new URLSearchParams({ anio: year.value });
  if (q.value.trim()) params.set('q', q.value.trim());
  if (status.value) params.set('estado', status.value);
  if (selectedStage.value) params.set('etapa', selectedStage.value);
  window.location.assign(`/expedientes?${params}`);
}
const emptyTitle = computed(() => {
  if (props.state.query) return 'No hay expedientes que coincidan con la búsqueda';
  if (props.state.status) return `No hay expedientes ${props.state.statusPhrase}${props.state.year !== 'todos' ? ` en ${props.state.year}` : ''}`;
  if (props.state.stage) return `No hay expedientes en la etapa ${props.state.stageName}`;
  return `No hay expedientes en ${props.state.year === 'todos' ? 'ningún año' : props.state.year}`;
});
</script>

<template>
  <div class="exp-listado">
    <header class="exp-hero" aria-label="Bandeja de expedientes">
      <span class="exp-hero__icon" aria-hidden="true"><FolderOpen :size="28" :stroke-width="1.6" /></span>
      <div class="exp-hero__copy"><span class="exp-eyebrow">BANDEJA DE CONTRATACIÓN</span><h2>Encuentre su expediente y siga su avance</h2><p>Consulte el estado, el responsable y los documentos de cada contratación.</p></div>
      <div class="exp-hero__actions"><a href="/mis-expedientes"><FolderOpen :size="17" aria-hidden="true" />Mis expedientes</a><a href="/requerimientos"><Search :size="17" aria-hidden="true" />Ver requerimientos</a></div>
    </header>
    <div v-if="!state.erpAvailable" class="exp-notice" role="status"><strong>No se pudo consultar el ERP Spring.</strong><p>El objeto, el área y el monto pueden aparecer incompletos.<span v-if="state.query"> La búsqueda por objeto o área no está disponible mientras tanto.</span></p></div>
    <section class="exp-filter-panel" aria-label="Consulta de expedientes">
      <div class="exp-filter-panel__heading"><ListFilter :size="18" aria-hidden="true" /><h2>Busque y filtre los expedientes</h2><a v-if="hasFilters" href="/expedientes" class="exp-clear"><X :size="14" aria-hidden="true" />Limpiar filtros</a></div>
      <form class="exp-filtros" aria-label="Filtros de expedientes" @submit.prevent="submit">
        <div class="exp-field exp-field--search"><label for="vue-exp-q">Buscar expediente</label><div class="exp-search"><Search :size="18" aria-hidden="true" /><input id="vue-exp-q" v-model="q" type="search" placeholder="Código, requerimiento, objeto o área"></div></div>
        <div class="exp-field"><label for="vue-exp-year">Año</label><select id="vue-exp-year" v-model="year"><option v-for="value in state.years" :key="value" :value="String(value)">{{ value }}</option><option value="todos">Todos los años</option></select></div>
        <div class="exp-field"><label for="vue-exp-status">Estado</label><select id="vue-exp-status" v-model="status"><option value="">Todos los estados</option><option v-for="value in state.statuses" :key="value.value" :value="value.value">{{ value.label }}</option></select></div>
        <button class="exp-button exp-button--primary" type="submit"><Search :size="16" aria-hidden="true" />Buscar</button>
      </form>
      <nav v-if="state.statusGroups?.length || state.status" class="exp-state-filter" aria-label="Filtrar expedientes por estado">
        <span class="exp-state-filter__label">Ver por estado</span><div class="exp-state-filter__list"><a :href="state.allStatusesUrl" :aria-current="!state.status && !state.stage ? 'page' : undefined" :class="{ active: !state.status && !state.stage }">Todos <b>{{ state.process.total }}</b></a><a v-for="group in state.statusGroups" :key="group.value" :href="group.url" :aria-current="group.active ? 'page' : undefined" :class="{ active: group.active }">{{ group.label }} <b>{{ group.count }}</b></a></div>
      </nav>
    </section>
    <section class="exp-results" aria-labelledby="exp-results-title">
      <header class="exp-resultados-cab"><div><h2 id="exp-results-title"><b>{{ total }}</b> {{ total === 1 ? 'expediente' : 'expedientes' }}</h2><p v-if="total">Mostrando {{ state.pagination.desde }}–{{ state.pagination.hasta }} de {{ total }} · {{ state.year === 'todos' ? 'Todos los años' : `Año ${state.year}` }}<span v-if="state.query"> · «{{ state.query }}»</span><span v-if="state.stage"> · Etapa: {{ state.stageName }}</span></p><p v-else>Resultados de la consulta</p></div><a v-if="total" class="exp-button" :href="state.exportUrl" download><Download :size="16" aria-hidden="true" />Exportar a Excel</a></header>
      <ul v-if="state.items.length" class="exp-items" aria-label="Expedientes registrados"><ExpedienteListItem v-for="item in state.items" :key="item.id" :item="item" /></ul>
      <div v-else class="exp-vacio"><span class="exp-vacio__icon" aria-hidden="true"><FolderOpen :size="30" :stroke-width="1.5" /></span><h3>{{ emptyTitle }}</h3><p>Revise los filtros o consulte los expedientes de otros años.</p><a v-if="!hasFilters" class="exp-button" href="/requerimientos">Ir a Requerimientos<ArrowRight :size="16" aria-hidden="true" /></a><a v-else class="exp-button" href="/expedientes">Limpiar filtros</a></div>
      <nav v-if="totalPages > 1" class="exp-pagination" aria-label="Páginas de expedientes"><span class="exp-pagination__summary">Página {{ page }} de {{ totalPages }}</span><div><a v-if="page > 1" :href="urlForPage(page - 1)" rel="prev" aria-label="Página anterior"><ArrowLeft :size="16" aria-hidden="true" /></a><template v-for="number in pages" :key="number"><span v-if="number === page" class="active" aria-current="page" :aria-label="`Página ${number}`">{{ number }}</span><a v-else :href="urlForPage(number)" :aria-label="`Página ${number}`">{{ number }}</a></template><a v-if="page < totalPages" :href="urlForPage(page + 1)" rel="next" aria-label="Página siguiente"><ArrowRight :size="16" aria-hidden="true" /></a></div></nav>
    </section>
  </div>
</template>

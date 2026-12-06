<script setup>
import { computed, ref } from 'vue';

const props = defineProps({ state: { type: Object, required: true } });
const q = ref(props.state.query);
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
    <div v-if="!state.erpAvailable" class="notice warning" role="status">No se pudo consultar el ERP Spring; el objeto, área y monto pueden aparecer incompletos.<span v-if="state.query"> La búsqueda por objeto o área no está disponible mientras tanto.</span></div>
    <header class="exp-hero ds-page-feature" aria-label="Bandeja de expedientes">
      <div class="exp-hero__copy"><span class="exp-eyebrow">BANDEJA DE CONTRATACIÓN</span><h2>Todos los expedientes, en un solo lugar</h2><p>Consulte el estado de cada contratación y encuentre rápidamente el expediente que necesita.</p><div class="exp-hero__actions"><a href="/mis-expedientes" class="btn">Mis expedientes</a><a href="/requerimientos" class="btn ghost">Ver requerimientos</a></div></div>
      <div class="exp-hero__count" :aria-label="`${state.process.total} expedientes en el año seleccionado`"><strong>{{ state.process.total }}</strong><span>expedientes<br>{{ state.year === 'todos' ? 'de todos los años' : `de ${state.year}` }}</span></div>
    </header>
    <form class="lt-filtros exp-filtros" aria-label="Filtros de expedientes" @submit.prevent="submit">
      <div class="exp-busqueda"><div class="lt-campo lt-campo-buscar"><label for="vue-exp-q">Buscar</label><div class="lt-buscar"><svg class="lt-buscar-ico" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><use :href="'/static/vendor/lucide/icons.svg#lucide-search'" /></svg><input id="vue-exp-q" v-model="q" type="search" placeholder="Código, N.° de requerimiento, objeto o área"></div></div></div>
      <div class="exp-filtros-sec"><div class="lt-campo lt-campo-xs"><label for="vue-exp-year">Año</label><select id="vue-exp-year" v-model="year"><option v-for="value in state.years" :key="value" :value="String(value)">{{ value }}</option><option value="todos">Todos</option></select></div><div class="lt-campo lt-campo-lg"><label for="vue-exp-status">Estado</label><select id="vue-exp-status" v-model="status"><option value="">Todos los estados</option><option v-for="value in state.statuses" :key="value.value" :value="value.value">{{ value.label }}</option></select></div><button class="btn exp-aplicar" type="submit">Mostrar resultados</button></div>
      <div v-if="hasFilters" class="exp-filtros-pie"><a href="/expedientes">Limpiar filtros</a></div>
    </form>
    <nav v-if="state.statusGroups?.length || state.status" class="exp-state-filter" aria-label="Filtrar expedientes por estado">
      <div class="exp-state-filter__title"><strong>Estados de los expedientes</strong><span>Filtre por el estado que aparece en cada expediente.</span></div>
      <div class="exp-state-filter__list"><a :href="state.allStatusesUrl" :aria-current="!state.status && !state.stage ? 'page' : undefined" :class="{ active: !state.status && !state.stage }">Todos <b>{{ state.process.total }}</b></a><a v-for="group in state.statusGroups" :key="group.value" :href="group.url" :aria-current="group.active ? 'page' : undefined" :class="{ active: group.active }">{{ group.label }} <b>{{ group.count }}</b></a></div>
    </nav>
    <div v-if="state.items.length" class="exp-resultados-cab"><div><span class="exp-eyebrow">BANDEJA DE CONTRATACIÓN</span><h2>Expedientes registrados</h2></div><a v-if="total" class="btn ghost rpt-exportar" :href="state.exportUrl" download>Exportar a Excel</a></div>
    <section class="card lt-tabla-card">
      <div v-if="total" class="lt-tabla-bar"><p>{{ total }} expediente{{ total === 1 ? '' : 's' }}<span v-if="state.query || state.status"> encontrado{{ total === 1 ? '' : 's' }}</span><span v-if="state.query"> para «{{ state.query }}»</span><span v-if="state.stage"> en la etapa <b>{{ state.stageName }}</b></span><span v-if="totalPages > 1" class="lt-muted"> · página {{ page }} de {{ totalPages }}</span></p></div>
      <ul v-if="state.items.length" class="exp-items" aria-label="Expedientes registrados"><li v-for="item in state.items" :key="item.id" class="exp-item"><div class="exp-item-head"><div class="exp-item-identidad"><a class="exp-item-code" :href="`/expedientes/${item.id}`">{{ item.codigo }}</a><span class="exp-item-req">Req. {{ item.requisicion }}</span></div><span class="status" :class="item.estado_color">{{ item.estado_texto }}</span></div><div class="exp-item-body"><div class="exp-item-objeto"><template v-if="item.erp_disponible"><strong :title="item.objeto">{{ item.objeto }}</strong><span :title="item.area">{{ item.area }}</span></template><strong v-else>Objeto no disponible</strong></div><div class="exp-item-datos"><div><small>Monto</small><strong>{{ item.monto }}</strong></div><div><small>Analista</small><strong>{{ item.analista }}</strong></div><div><small>Actualizado</small><strong>{{ item.actualizado }}</strong></div></div></div><div v-if="item.correccion_lista" class="exp-item-correccion">Corrección del área usuaria incorporada · pendiente de responder y reenviar a aprobación</div><div class="exp-item-foot"><a class="btn ghost exp-item-action" :href="`/expedientes/${item.id}`">Ver expediente →</a></div></li></ul>
      <div v-else class="empty-state exp-vacio"><strong>{{ emptyTitle }}</strong><p>Revise los filtros o consulte los expedientes de otros años.</p><a v-if="!hasFilters" class="btn" href="/requerimientos">Ir a Requerimientos</a><a v-else class="btn secondary" href="/expedientes">Limpiar filtros</a></div>
    </section>
    <nav v-if="totalPages > 1" class="lt-pag" aria-label="Páginas de expedientes"><a v-if="page > 1" class="lt-pag-btn" :href="urlForPage(page - 1)">‹</a><a v-for="number in pages" :key="number" class="lt-pag-btn" :class="{ active: number === page }" :href="urlForPage(number)" :aria-current="number === page ? 'page' : undefined">{{ number }}</a><a v-if="page < totalPages" class="lt-pag-btn" :href="urlForPage(page + 1)">›</a></nav>
  </div>
</template>

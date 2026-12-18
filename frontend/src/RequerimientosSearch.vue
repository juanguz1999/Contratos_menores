<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue';
import InputText from 'primevue/inputtext';
import Select from 'primevue/select';
import Checkbox from 'primevue/checkbox';
import Button from 'primevue/button';
import { CalendarDays, ChevronDown, Search, SlidersHorizontal } from '@lucide/vue';

const props = defineProps({ options: { type: Object, required: true } });
const q = ref(props.options.q || '');
const clasificacion = ref(props.options.clasificacion || '');
const year = ref(props.options.year || 'todos');
const sort = ref(props.options.sort || 'numero');
const completados = ref(!!props.options.incluir_completados);
const mostrarFiltros = ref(!!props.options.modificados);
const isLoading = ref(false);
function resetLoading() { isLoading.value = false; }
onMounted(() => window.addEventListener('pageshow', resetLoading));
onBeforeUnmount(() => window.removeEventListener('pageshow', resetLoading));
const years = computed(() => [...(props.options.years || []).map(value => ({ label: String(value), value: String(value) })), { label: 'Todos los años', value: 'todos' }]);
const clases = [
  { label: 'Todas', value: '' }, { label: 'Servicios', value: 'SER' },
  { label: 'Bienes', value: 'BIE' }, { label: 'Activos', value: 'ACT' },
  { label: 'Suministros', value: 'SUM' }
];
const ordenes = [
  { label: 'Número: mayor primero', value: 'numero' },
  { label: 'Número: menor primero', value: 'numero_asc' },
  { label: 'Aprobación más reciente', value: 'fecha' },
  { label: 'Monto: mayor primero', value: 'monto' }
];

function buscar() {
  const params = new URLSearchParams();
  if (q.value.trim()) params.set('q', q.value.trim());
  if (clasificacion.value) params.set('clasificacion', clasificacion.value);
  params.set('year', year.value || 'todos');
  params.set('sort', sort.value || 'numero');
  if (completados.value) params.set('incluir_completados', 'true');
  isLoading.value = true;
  window.location.assign('/requerimientos?' + params.toString());
}
</script>

<template>
  <form class="rq-vue-card" role="search" aria-label="Buscar y filtrar requerimientos" @submit.prevent="buscar">
    <div class="rq-vue-search">
      <div class="rq-vue-field rq-vue-query">
        <label class="rq-vue-query-label" for="rq-vue-q">¿Qué requerimiento busca?</label>
        <Search class="rq-vue-query-icon" :size="18" aria-hidden="true" />
        <InputText id="rq-vue-q" v-model="q" type="search" placeholder="Número, descripción, área o solicitante" autocomplete="off" />
      </div>
      <Button class="rq-vue-submit" type="submit" :disabled="isLoading"><Search :size="16" aria-hidden="true" /><span>{{ isLoading ? 'Consultando…' : 'Buscar' }}</span></Button>
      <button type="button" class="rq-vue-toggle" :aria-expanded="mostrarFiltros" aria-controls="rq-vue-more" @click="mostrarFiltros = !mostrarFiltros"><SlidersHorizontal :size="16" aria-hidden="true" /><span>{{ mostrarFiltros ? 'Ocultar filtros' : 'Más filtros' }}</span><ChevronDown :size="14" :class="{ 'is-open': mostrarFiltros }" aria-hidden="true" /></button>
    </div>
    <div class="rq-vue-toolbar">
      <span class="rq-vue-hint"><CalendarDays :size="13" aria-hidden="true" />{{ year === 'todos' ? 'Todos los años' : `Año ${year}` }}</span>
      <span class="rq-vue-hint">{{ completados ? 'Aprobados y completados' : 'Solo aprobados' }}</span>
      <a v-if="options.modificados" class="rq-vue-clear" href="/requerimientos">Limpiar búsqueda y filtros</a>
    </div>
    <div v-if="mostrarFiltros" id="rq-vue-more" class="rq-vue-more">
      <div class="rq-vue-field"><label for="rq-vue-class">Clasificación</label><Select id="rq-vue-class" v-model="clasificacion" :options="clases" option-label="label" option-value="value" /></div>
      <div class="rq-vue-field"><label for="rq-vue-year">Año</label><Select id="rq-vue-year" v-model="year" :options="years" option-label="label" option-value="value" /></div>
      <div class="rq-vue-field"><label for="rq-vue-sort">Ordenar por</label><Select id="rq-vue-sort" v-model="sort" :options="ordenes" option-label="label" option-value="value" /></div>
      <label class="rq-vue-check"><Checkbox v-model="completados" binary input-id="rq-vue-completed" /><span>Incluir completados</span></label>
      <Button type="submit" :label="isLoading ? 'Consultando…' : 'Aplicar filtros'" :disabled="isLoading" outlined />
    </div>
  </form>
</template>

<style>
.rq-vue-card { margin:0; padding:18px 22px 14px; border:0; border-radius:0 0 15px 15px; background:var(--c-surface); box-shadow:none; }
.rq-vue-search { display:grid; grid-template-columns:minmax(0,1fr) auto auto; align-items:center; gap:10px; }
.rq-vue-field { display:grid; gap:7px; min-width:0; }
.rq-vue-field label { color:var(--c-text); font-size:12px; font-weight:600; }
.rq-vue-query { position:relative; }
.rq-vue-card .rq-vue-query-label { position:absolute; width:1px; height:1px; padding:0; overflow:hidden; clip-path:inset(50%); white-space:nowrap; }
.rq-vue-query-icon { position:absolute; top:13px; left:13px; z-index:1; pointer-events:none; color:var(--c-muted); }
.rq-vue-card .p-inputtext,.rq-vue-card .p-select { width:100%; min-width:0; min-height:44px; border:1px solid var(--c-border-strong,var(--c-border)); border-radius:9px; background:var(--c-surface); color:var(--c-text); font-family:inherit; font-size:13px; box-shadow:none; }
.rq-vue-card .rq-vue-query .p-inputtext { padding-left:40px; }
.rq-vue-card .p-inputtext::placeholder { color:var(--c-muted); opacity:1; }
.rq-vue-card .p-button { display:inline-flex; justify-content:center; align-items:center; gap:8px; min-height:44px; border-radius:9px; font-family:inherit; font-size:12px; font-weight:650; }
.rq-vue-card .rq-vue-submit.p-button { min-width:110px; padding-inline:16px; border-color:#087f72; background:#087f72; color:#fff; }
.rq-vue-card .rq-vue-submit.p-button:not(:disabled):hover { border-color:#075e56; background:#075e56; color:#fff; }
.rq-vue-toggle { display:inline-flex; align-items:center; justify-content:center; gap:7px; min-height:44px; padding:10px 13px; border:1px solid var(--c-border); border-radius:9px; background:var(--c-surface); color:var(--c-text-2); font:inherit; font-size:12px; font-weight:650; cursor:pointer; }
.rq-vue-toggle:hover { border-color:var(--c-brand-text); background:var(--c-surface-2); color:var(--c-text); }
.rq-vue-toggle svg { flex:none; }
.rq-vue-toggle .is-open { transform:rotate(180deg); }
.rq-vue-toolbar { display:flex; align-items:center; flex-wrap:wrap; gap:8px 12px; margin-top:11px; }
.rq-vue-hint { display:inline-flex; align-items:center; gap:6px; color:var(--c-muted); font-size:11px; line-height:1.5; }
.rq-vue-hint + .rq-vue-hint::before { content:''; width:3px; height:3px; margin-right:5px; border-radius:50%; background:var(--c-muted); }
.rq-vue-clear { margin-left:auto; color:var(--c-link); font-size:11px; font-weight:600; text-decoration:none; }
.rq-vue-clear:hover { text-decoration:underline; text-underline-offset:3px; }
.rq-vue-more { display:grid; grid-template-columns:1.15fr .8fr 1.5fr auto auto; align-items:end; gap:14px; margin-top:16px; padding-top:16px; border-top:1px solid var(--c-border); }
.rq-vue-check { display:flex; align-items:center; gap:8px; min-height:44px; color:var(--c-text); font-size:12px; white-space:nowrap; cursor:pointer; }
.rq-vue-card :is(input,button,a):focus-visible { outline:2px solid var(--c-brand-text); outline-offset:3px; }
@media(max-width:1050px) { .rq-vue-more { grid-template-columns:repeat(2,minmax(0,1fr)); }.rq-vue-more>.p-button { grid-column:1/-1; } }
@media(max-width:600px) {
  .rq-vue-card { padding:16px; }
  .rq-vue-search { grid-template-columns:minmax(0,1fr) minmax(0,1fr); }
  .rq-vue-query { grid-column:1/-1; }
  .rq-vue-more { grid-template-columns:minmax(0,1fr); }
  .rq-vue-more>.p-button { grid-column:auto; }
  .rq-vue-clear { width:100%; margin-left:0; }
}
@media(max-width:380px) {
  .rq-vue-toggle { padding-inline:10px; }
  .rq-vue-toggle>svg:first-child { display:none; }
}
</style>

<script setup>
import { ref, computed } from 'vue';
import InputText from 'primevue/inputtext';
import Select from 'primevue/select';
import Checkbox from 'primevue/checkbox';
import Button from 'primevue/button';

const props = defineProps({ options: { type: Object, required: true } });
const q = ref(props.options.q || '');
const clasificacion = ref(props.options.clasificacion || '');
const year = ref(props.options.year || 'todos');
const sort = ref(props.options.sort || 'numero');
const completados = ref(!!props.options.incluir_completados);
const mostrarFiltros = ref(!!props.options.modificados);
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
  const loading = document.getElementById('rq-cargando');
  if (loading) { loading.textContent = 'Consultando ERP…'; loading.classList.add('visible'); }
  document.body.classList.add('rq-consultando');
  window.location.assign('/requerimientos?' + params.toString());
}
</script>

<template>
  <form class="rq-vue-card" role="search" aria-label="Buscar y filtrar requerimientos" @submit.prevent="buscar">
    <div class="rq-vue-search">
      <div class="rq-vue-field rq-vue-query">
        <label for="rq-vue-q">¿Qué requerimiento busca?</label>
        <InputText id="rq-vue-q" v-model="q" type="search" placeholder="Número, descripción, área o solicitante" autocomplete="off" />
      </div>
      <Button type="submit" label="Buscar" />
    </div>
    <div class="rq-vue-toolbar">
      <button type="button" class="rq-vue-toggle" :aria-expanded="mostrarFiltros" aria-controls="rq-vue-more" @click="mostrarFiltros = !mostrarFiltros">
        {{ mostrarFiltros ? 'Ocultar filtros' : 'Más filtros' }}
        <span aria-hidden="true">{{ mostrarFiltros ? '↑' : '↓' }}</span>
      </button>
      <span class="rq-vue-hint">Año {{ year === 'todos' ? 'todos' : year }}</span>
      <a v-if="options.modificados" class="rq-vue-clear" href="/requerimientos">Limpiar búsqueda y filtros</a>
    </div>
    <div v-if="mostrarFiltros" id="rq-vue-more" class="rq-vue-more">
      <div class="rq-vue-field"><label for="rq-vue-class">Clasificación</label><Select id="rq-vue-class" v-model="clasificacion" :options="clases" option-label="label" option-value="value" /></div>
      <div class="rq-vue-field"><label for="rq-vue-year">Año</label><Select id="rq-vue-year" v-model="year" :options="years" option-label="label" option-value="value" /></div>
      <div class="rq-vue-field"><label for="rq-vue-sort">Ordenar por</label><Select id="rq-vue-sort" v-model="sort" :options="ordenes" option-label="label" option-value="value" /></div>
      <label class="rq-vue-check"><Checkbox v-model="completados" binary input-id="rq-vue-completed" /><span>Incluir completados</span></label>
      <Button type="submit" label="Aplicar filtros" outlined />
    </div>
  </form>
</template>

<style>
.rq-vue-card{border:1px solid var(--c-border);border-radius:16px;background:var(--c-surface);padding:20px 22px;margin:0 0 20px;box-shadow:0 5px 18px rgba(15,43,76,.05)}
.rq-vue-search{display:flex;align-items:end;gap:12px}.rq-vue-field{display:grid;gap:7px;min-width:0}.rq-vue-field label{font-weight:650;font-size:13px;color:var(--c-text)}.rq-vue-query{flex:1}.rq-vue-card .p-inputtext,.rq-vue-card .p-select{width:100%;min-height:44px;border-radius:10px;font-family:inherit}.rq-vue-card .p-button{min-height:44px;border-radius:10px;font-weight:650;font-family:inherit}.rq-vue-search>.p-button{min-width:124px}.rq-vue-toolbar{display:flex;align-items:center;gap:14px;margin-top:14px}.rq-vue-toggle{border:0;background:none;color:var(--c-link);font:inherit;font-weight:650;cursor:pointer;padding:5px 0}.rq-vue-toggle span{margin-left:6px}.rq-vue-hint{color:var(--c-muted);font-size:13px}.rq-vue-clear{margin-left:auto;font-size:13px;font-weight:650}.rq-vue-more{display:grid;grid-template-columns:1.15fr .7fr 1.5fr auto auto;gap:12px;align-items:end;border-top:1px solid var(--c-border);margin-top:12px;padding-top:16px}.rq-vue-check{display:flex;align-items:center;gap:9px;min-height:44px;white-space:nowrap;cursor:pointer}.rq-vue-card .p-select-overlay{z-index:1100}@media(max-width:850px){.rq-vue-more{grid-template-columns:repeat(2,minmax(0,1fr))}.rq-vue-more>.p-button{grid-column:1/-1}.rq-vue-check{align-self:end}}@media(max-width:600px){.rq-vue-card{padding:16px}.rq-vue-search{display:grid}.rq-vue-search>.p-button{width:100%}.rq-vue-more{grid-template-columns:1fr}.rq-vue-more>.p-button{grid-column:auto}.rq-vue-toolbar{flex-wrap:wrap}.rq-vue-clear{margin-left:0}}
</style>

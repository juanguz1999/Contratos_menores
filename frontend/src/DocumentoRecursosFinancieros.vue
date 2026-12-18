<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import Button from 'primevue/button';

const props = defineProps({ values: { type: Object, required: true }, readonly: Boolean });
const emit = defineEmits(['update-field']);
const records = ref([]), loading = ref(false), error = ref(''), year = ref('');
const keys = ['centro_costo', 'clasificador', 'fuente_financiamiento', 'cuenta_contable', 'cod_proyecto', 'componente'];
const labels = ['Centro de costo', 'Clasificador', 'Fuente de financiamiento', 'Cuenta contable', 'Código de proyecto', 'Componente (etapa)'];
const names = ['centro_nombre', 'clasificador_nombre', 'fuente_nombre', 'cuenta_nombre', 'proyecto_nombre', 'componente_nombre'];
const historical = ref(keys.some(key => !!props.values[key]));
const original = Object.fromEntries(keys.map(key => [key, props.values[key] || '']));
const hasOriginal = Object.values(original).some(Boolean);
let request = null;
function options(index) {
  const rows = records.value.filter(row => keys.slice(0, index).every(key => row[key] === props.values[key]));
  return [...new Map(rows.map(row => [row[keys[index]], {
    code: row[keys[index]], label: row[keys[index]] ? `${row[keys[index]]} · ${row[names[index]] || 'Sin descripción en SPRING'}` : 'Sin asignación en SPRING',
  }])).values()].sort((a, b) => a.label.localeCompare(b.label, 'es'));
}
const choices = computed(() => keys.map((_, index) => options(index)));
function enabled(index) {
  return keys.slice(0, index).every((key, previous) => !!props.values[key]
    || (previous >= 4 && choices.value[previous].length === 1 && choices.value[previous][0].code === ''));
}
function select(index, value) {
  emit('update-field', keys[index], value);
  keys.slice(index + 1).forEach(key => emit('update-field', key, ''));
}
function updateHistorical() {
  historical.value = false;
  keys.forEach(key => emit('update-field', key, ''));
  load();
}
function restoreHistorical() {
  keys.forEach(key => emit('update-field', key, original[key]));
  historical.value = true;
}
async function load() {
  if (loading.value || historical.value || props.readonly) return;
  loading.value = true; error.value = '';
  request = new AbortController();
  const timeout = setTimeout(() => request.abort(), 15000);
  try {
    const response = await fetch('/tdr-eett/catalogos/recursos-financieros', { credentials: 'same-origin', signal: request.signal });
    if (!response.ok) throw new Error(response.status === 403 ? 'Su rol no permite consultar este catálogo.' : 'No se pudo consultar SPRING. Vuelva a intentar.');
    const data = await response.json();
    if (!Array.isArray(data.recursos) || !data.recursos.length) throw new Error('No hay presupuesto aprobado disponible.');
    records.value = data.recursos; year.value = data.anio;
  } catch (failure) { error.value = failure.name === 'AbortError' ? 'SPRING está tardando en responder. Vuelva a intentar.' : failure.message; }
  finally { clearTimeout(timeout); loading.value = false; }
}
onMounted(load);
onBeforeUnmount(() => request?.abort());
</script>

<template>
  <section class="de-financial-catalog" aria-label="Recursos financieros" :aria-busy="loading">
    <p v-if="historical">Se conservan los recursos financieros guardados. Para cambiarlos, seleccione una combinación del presupuesto aprobado.</p>
    <div v-if="historical" class="de-financial-catalog__grid">
      <div v-for="(key, index) in keys" :key="key"><strong>{{ labels[index] }}</strong><p>{{ values[key] || 'Sin indicar' }}</p></div>
    </div>
    <Button v-if="historical && !readonly" type="button" label="Actualizar desde SPRING" severity="secondary" outlined @click="updateHistorical" />
    <template v-if="!historical">
      <Button v-if="hasOriginal" type="button" label="Conservar datos anteriores" severity="secondary" text @click="restoreHistorical" />
      <p v-if="loading" role="status">Consultando el presupuesto aprobado de SPRING…</p>
      <p v-if="error" role="alert">{{ error }}</p>
      <Button v-if="error" type="button" label="Reintentar consulta" severity="secondary" outlined @click="load" />
      <p v-if="year">Presupuesto aprobado {{ year }}. Seleccione primero el centro de costo.</p>
      <div class="de-financial-catalog__grid">
        <div v-for="(key, index) in keys" :key="key" :data-field-key="key">
          <label :for="`finance-${key}`">{{ labels[index] }}</label>
          <select :id="`finance-${key}`" :value="values[key] || ''" :disabled="readonly || loading || !!error || !enabled(index)" @change="select(index, $event.target.value)">
            <option value="">{{ !enabled(index) ? `Primero seleccione ${labels[index - 1].toLowerCase()}` : choices[index].some(choice => choice.code === '') ? 'Sin asignación en SPRING' : 'Seleccione una opción' }}</option>
            <option v-for="choice in choices[index].filter(choice => choice.code)" :key="choice.code" :value="choice.code">{{ choice.label }}</option>
          </select>
          <small v-if="!loading && !error && (index === 0 || values[keys[index - 1]]) && !choices[index].length">Sin opciones relacionadas disponibles.</small>
        </div>
      </div>
    </template>
    <input v-for="key in keys" :key="key" type="hidden" :name="key" :value="values[key] || ''">
  </section>
</template>

<style scoped>
.de-financial-catalog{padding:16px;border:1px solid var(--de-line);border-radius:12px;background:var(--de-bg)}
.de-financial-catalog__grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin:12px 0}
.de-financial-catalog label,.de-financial-catalog strong{display:block;margin-bottom:7px;font-weight:650}
.de-financial-catalog select{width:100%;min-height:44px;padding:8px;border:1px solid var(--de-line);border-radius:8px;background:var(--de-bg);color:var(--de-ink)}
.de-financial-catalog p,.de-financial-catalog small{overflow-wrap:anywhere}
@media(max-width:600px){.de-financial-catalog__grid{grid-template-columns:1fr}}
</style>

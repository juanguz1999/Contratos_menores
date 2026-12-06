<script setup>
import { reactive, ref, computed } from 'vue';
import BackLink from './BackLink.vue';

const props = defineProps({ state: { type: Object, required: true } });
const data = reactive({ ...props.state.data });
const autoValues = reactive({});
const status = ref('');
const statusType = ref('');
const rnp = ref(null);
const loading = ref(false);
const lastQuery = ref('');
const canQuery = computed(() => /^\d{11}$/.test(data.numero_documento || '') && !loading.value);
const otherFields = computed(() => props.state.fields.filter(field => field.key !== 'numero_documento'));
function updateDocument(event) {
  data.numero_documento = event.target.value.replace(/\D/g, '').slice(0, 11);
  status.value = '';
  rnp.value = null;
  lastQuery.value = '';
}
function fill(key, value, force = false) {
  const text = String(value || '').trim();
  if (!text) return;
  if (!force && data[key]?.trim() && data[key]?.trim() !== autoValues[key]) return;
  data[key] = text;
  autoValues[key] = text;
}
async function queryRuc(force = false) {
  const number = data.numero_documento?.trim();
  if (!/^\d{11}$/.test(number) || loading.value || (!force && lastQuery.value === number)) return;
  loading.value = true;
  lastQuery.value = number;
  status.value = 'Consultando información en SUNAT y RNP…';
  statusType.value = '';
  rnp.value = null;
  try {
    const response = await fetch(`/api/proveedores/ruc/${encodeURIComponent(number)}`, { credentials: 'same-origin', headers: { Accept: 'application/json' } });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(result.detail || 'No se encontró información para este RUC.');
    if (number !== data.numero_documento) return;
    fill('razon_social', result.razon_social, true);
    fill('domicilio_legal', result.direccion);
    fill('departamento', result.rnp?.departamento);
    fill('provincia', result.rnp?.provincia);
    fill('distrito', result.rnp?.distrito);
    rnp.value = result.rnp || null;
    status.value = `Datos encontrados${[result.estado, result.condicion].filter(Boolean).length ? `: ${[result.estado, result.condicion].filter(Boolean).join(' · ')}` : ''}. Revise la información antes de guardar.`;
    statusType.value = 'is-ok';
  } catch (error) {
    lastQuery.value = '';
    status.value = error.message || 'No se pudo consultar el RUC en este momento.';
    statusType.value = 'is-error';
  } finally {
    loading.value = false;
  }
}
const rnpNotes = computed(() => {
  if (!rnp.value) return '';
  const notes = [];
  if (!rnp.value.registrado_rnp) notes.push('No figura inscrito en el RNP');
  for (const [key, label] of [['cantidad_sanciones', 'sanción(es) vigente(s)'], ['cantidad_inhabilitaciones_judicial', 'inhabilitación(es) judicial(es)'], ['cantidad_inhabilitaciones_administrativa', 'inhabilitación(es) administrativa(s)'], ['cantidad_penalidades', 'penalidad(es) vigente(s)']]) {
    if (rnp.value[key]) notes.push(`${rnp.value[key]} ${label}`);
  }
  return notes.join(' · ') || 'Consulta realizada con la información disponible del OECE.';
});
</script>

<template>
  <div class="pe-vue-page">
    <BackLink href="/directorio-proveedores" label="Volver al directorio" />
    <div v-if="state.error" class="notice error" role="alert">{{ state.error }}</div>
    <form id="proveedor-editor-vue" class="card dt-proveedor-form" method="post" action="/directorio-proveedores/guardar" data-busy-text="Guardando empresa…">
      <input type="hidden" name="pid" :value="state.pid"><input type="hidden" name="version" :value="state.version">
      <section class="pe-consulta" aria-labelledby="pe-vue-consulta-titulo">
        <div><h2 id="pe-vue-consulta-titulo">Identificación de la empresa</h2><p>Ingrese el RUC para recuperar los datos disponibles y revise la información antes de guardar.</p></div>
        <div class="pe-ruc-row"><div class="pe-ruc-field"><label for="pe-vue-documento">RUC o DNI</label><input id="pe-vue-documento" name="numero_documento" :value="data.numero_documento" :readonly="state.editing" maxlength="20" inputmode="numeric" autocomplete="off" required aria-describedby="pe-vue-ayuda pe-vue-estado" @input="updateDocument" @blur="queryRuc(false)"></div><button class="btn pe-consultar" type="button" :disabled="!canQuery" @click="queryRuc(true)">{{ loading ? 'Consultando…' : 'Consultar RUC' }}</button></div>
        <small id="pe-vue-ayuda" class="hint-text">La consulta automática está disponible para RUC de 11 dígitos. El DNI se registra manualmente.</small>
        <div v-if="status" id="pe-vue-estado" class="pe-ruc-estado" :class="statusType" role="status" aria-live="polite">{{ status }}</div><span v-else id="pe-vue-estado" class="sr-only"></span>
        <div v-if="rnp" class="rnp-status" :class="rnp.apto_contratar ? 'ok' : 'fail'" role="status"><b>{{ rnp.apto_contratar ? 'RNP: apto para contratar con el Estado' : 'RNP: requiere revisión' }}</b><small>{{ rnpNotes }}</small></div>
      </section>
      <div class="pe-fields"><div v-for="field in otherFields" :key="field.key" class="pe-field" :class="{ 'pe-wide': ['razon_social', 'domicilio_legal', 'actividad'].includes(field.key) }"><label :for="`pe-vue-${field.key}`">{{ field.label }}</label><input :id="`pe-vue-${field.key}`" v-model="data[field.key]" :name="field.key" :maxlength="field.max" :required="['razon_social', 'domicilio_legal'].includes(field.key)" :type="field.key === 'correo' ? 'email' : 'text'" :autocomplete="field.key === 'correo' ? 'email' : 'off'" :class="{ 'pe-auto': autoValues[field.key] === data[field.key] }"></div></div>
      <p class="hint-text pe-nota">La consulta no proporciona el representante legal. Complételo para empresas con RUC. Registrar una empresa no acredita una contratación ni reemplaza la verificación vigente durante el expediente.</p>
      <div class="pe-actions"><button class="btn" type="submit">Guardar empresa</button></div>
    </form>
  </div>
</template>

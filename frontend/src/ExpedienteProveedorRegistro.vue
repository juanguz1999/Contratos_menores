<script setup>
import { computed, reactive, ref, onMounted, onBeforeUnmount } from 'vue';
import Button from 'primevue/button';
import Message from 'primevue/message';
import { UserRoundPlus, Search, CheckCircle2, CircleAlert, LoaderCircle } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const form = reactive({ documento: props.state.values.documento || '', nombre: props.state.values.nombre || '', email: props.state.values.email || '', telefono: props.state.values.telefono || '', representante_legal: props.state.values.representante_legal || '', representante_documento: props.state.values.representante_documento || '', domicilio_legal: props.state.values.domicilio_legal || '' });
const open = ref(props.state.open);
const querying = ref(false);
const saving = ref(false);
const status = ref('');
const statusType = ref('info');
const rnp = ref(null);
const existing = ref(null);
const existingError = ref(false);
const rucInput = ref(null);
const formEl = ref(null);
let queried = '';
let requestId = 0;
let submitAfterLookup = false;
function setStatus(message, type = 'info') { status.value = message; statusType.value = type; }
const saveLabel = computed(() => existing.value?.estado === 'EXPEDIENTE' ? 'Actualizar datos' : existing.value?.estado === 'DIRECTORIO' ? 'Vincular proveedor' : 'Guardar proveedor');
const workingLabel = computed(() => existing.value?.estado === 'EXPEDIENTE' ? 'Actualizando datos…' : existing.value?.estado === 'DIRECTORIO' ? 'Vinculando proveedor…' : 'Guardando proveedor…');
async function checkExisting(value, current) {
  if (!props.state.existingUrl) return;
  try {
    const response = await fetch(props.state.existingUrl, { method: 'POST', credentials: 'same-origin', cache: 'no-store', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ruc: value }) });
    const data = await response.json().catch(() => ({}));
    if (!response.ok || !['NUEVO', 'DIRECTORIO', 'EXPEDIENTE'].includes(data.estado)) throw new Error('Consulta no disponible');
    if (current === requestId) { existing.value = data; existingError.value = false; }
  } catch {
    if (current === requestId) { existing.value = null; existingError.value = true; }
  }
}
function onRucInput(event) {
  const value = event.target.value.replace(/\D/g, '').slice(0, 11);
  form.documento = value;
  if (value !== queried) { requestId++; queried = ''; querying.value = false; form.nombre = ''; rnp.value = null; existing.value = null; existingError.value = false; submitAfterLookup = false; setStatus(''); }
}
async function lookup() {
  const value = form.documento.trim();
  if (!/^\d{11}$/.test(value) || value === queried || querying.value) return;
  queried = value;
  const current = ++requestId;
  const identityCheck = checkExisting(value, current);
  querying.value = true;
  setStatus('Consultando la razón social y el RNP…');
  try {
    const response = await fetch(`/api/proveedores/ruc/${encodeURIComponent(value)}`, { credentials: 'same-origin' });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || 'No se encontró el RUC.');
    if (current !== requestId) return;
    form.nombre = data.razon_social || '';
    const representative = data.representante_principal || {};
    if (!form.representante_legal) form.representante_legal = representative.nombre || '';
    if (!form.representante_documento) form.representante_documento = representative.documento || '';
    if (!form.domicilio_legal) form.domicilio_legal = data.direccion || '';
    rnp.value = data.rnp || null;
    setStatus(`${data.tipo_persona || 'Tipo no determinado'}${data.estado ? ` · SUNAT: ${data.estado}` : ''}${data.condicion ? ` · ${data.condicion}` : ''}`, 'success');
  } catch (error) {
    if (current !== requestId) return;
    queried = '';
    submitAfterLookup = false;
    setStatus(error.message || 'No se pudo consultar el RUC.', 'error');
  } finally {
    await identityCheck;
    if (current === requestId) {
      if (existingError.value) queried = '';
      querying.value = false;
      if (submitAfterLookup) { submitAfterLookup = false; if (form.nombre && rnp.value?.apto_contratar !== false) formEl.value?.requestSubmit(); }
    }
  }
}
function submit(event) {
  if (!/^\d{11}$/.test(form.documento)) { event.preventDefault(); setStatus('Ingrese un RUC de 11 dígitos.', 'error'); rucInput.value?.focus(); return; }
  if (querying.value || !form.nombre) { event.preventDefault(); submitAfterLookup = true; if (!querying.value) lookup(); return; }
  if (rnp.value?.apto_contratar === false) { event.preventDefault(); setStatus('Este proveedor no es apto para contratar con el Estado según el RNP.', 'error'); return; }
  if (saving.value) { event.preventDefault(); return; }
  saving.value = true;
}
function resetSaving() { saving.value = false; }
onMounted(() => { window.addEventListener('pageshow', resetSaving); if (/^\d{11}$/.test(form.documento)) lookup(); });
onBeforeUnmount(() => window.removeEventListener('pageshow', resetSaving));
</script>

<template>
  <div class="exp-provider-register">
    <p v-if="state.receptionHint" class="hint-text">{{ state.receptionHint }}</p>
    <details class="agregar-proveedor" :open="open" @toggle="open = $event.target.open">
      <summary><span class="exp-proveedor-summary-icon" aria-hidden="true"><UserRoundPlus :size="19" /></span><span><strong>{{ state.hasCandidates ? 'Registrar otro proveedor' : 'Registrar proveedor' }}</strong><small>Ingrese el RUC para consultar la empresa y comprobar su estado antes de guardarla.</small></span></summary>
      <Message v-if="state.error" severity="error" :closable="false">{{ state.error }}{{ state.truncated ? ' Parte del texto era muy largo y no se pudo conservar; revíselo.' : '' }}</Message>
      <form ref="formEl" id="provider-form" class="provider-form-grid" :action="state.action" method="post" autocomplete="off" data-no-busy @submit="submit">
        <div class="field-group"><label for="provider-ruc">RUC de la empresa</label><div class="ruc-input-wrapper"><Search class="ruc-search-icon" :size="18" aria-hidden="true" /><input id="provider-ruc" ref="rucInput" v-model="form.documento" name="documento" inputmode="numeric" maxlength="11" pattern="\d{11}" required placeholder="11 dígitos" :aria-invalid="!!state.errors.documento" @input="onRucInput" @blur="lookup" /><span v-if="querying" class="ruc-spinner" /></div><small v-if="state.errors.documento" class="hint-text state-error">{{ state.errors.documento }}</small><small id="provider-ruc-status" class="hint-text" aria-live="polite" :class="`state-${statusType}`">{{ status }}</small></div>
        <div class="field-group"><label for="provider-nombre">Razón social</label><input id="provider-nombre" v-model="form.nombre" name="nombre" readonly required placeholder="Se completa al consultar el RUC" /><small class="hint-text">Dato obtenido de la consulta del RUC.</small></div>
        <Message v-if="existing && existing.estado !== 'NUEVO'" class="provider-existing col-span-2" severity="warn" :closable="false" role="status" aria-live="polite">
          <div class="provider-existing__content">
            <strong>{{ existing.estado === 'EXPEDIENTE' ? 'Este RUC ya está registrado en este expediente' : 'Este RUC ya existe en el directorio' }}</strong>
            <span class="provider-existing__name">Registrado como: {{ existing.razon_social }}</span>
            <p>{{ existing.estado === 'EXPEDIENTE' ? 'Revise el registro existente. Al guardar se actualizará la ficha compartida del proveedor.' : 'Al guardar se vinculará el proveedor a este expediente y se actualizará su ficha compartida. Verifique los datos antes de continuar.' }}</p>
            <p v-if="!existing.activo">El proveedor está inactivo en el directorio. Al guardar se reactivará su registro.</p>
            <a v-if="existing.participante_id" class="btn ghost sm" :href="`${state.viewUrl}#proveedor-${existing.participante_id}`">Ver proveedor registrado</a>
          </div>
        </Message>
        <Message v-else-if="existingError" class="provider-existing col-span-2" severity="warn" :closable="false" role="status">No se pudo comprobar el registro existente. Intente consultar nuevamente el RUC antes de guardar.</Message>
        <div v-if="rnp" class="rnp-status col-span-2" :class="rnp.apto_contratar ? 'ok' : 'fail'"><component :is="rnp.apto_contratar ? CheckCircle2 : CircleAlert" :size="18" aria-hidden="true" /><div><strong>{{ rnp.apto_contratar ? 'RNP: apto para contratar con el Estado' : 'RNP: no apto para contratar con el Estado' }}</strong><small v-if="!rnp.registrado_rnp">No inscrito en el RNP</small><small v-if="rnp.cantidad_sanciones">{{ rnp.cantidad_sanciones }} sanción(es)</small><small v-if="rnp.cantidad_inhabilitaciones_administrativa">{{ rnp.cantidad_inhabilitaciones_administrativa }} inhabilitación(es) administrativa(s)</small><details v-for="(items, category) in rnp.antecedentes || {}" :key="category" v-show="items?.length"><summary>{{ String(category).replaceAll('_', ' ') }} ({{ items.length }})</summary><div v-for="(item, index) in items" :key="index" class="rnp-antecedente-item"><strong>{{ item.tipo }}</strong><span v-if="item.resolucion"> · Res. {{ item.resolucion }}</span><span v-if="item.fecha_inicio"> · {{ item.fecha_inicio }} – {{ item.fecha_fin || 'indefinido' }}</span><p v-if="item.motivos?.length">{{ item.motivos.join(' ') }}</p></div></details></div></div>
        <div class="field-group"><label for="provider-email">Correo electrónico</label><input id="provider-email" v-model="form.email" name="email" type="email" placeholder="correo@proveedor.com" /><small class="hint-text">Se usa para notificarle la orden.</small></div>
        <div class="field-group"><label for="provider-telefono">Teléfono</label><input id="provider-telefono" v-model="form.telefono" name="telefono" type="tel" inputmode="numeric" minlength="9" maxlength="9" pattern="[0-9]{9}" @input="form.telefono = form.telefono.replace(/\D/g, '').slice(0, 9)" /><small v-if="state.errors.telefono" class="hint-text state-error">{{ state.errors.telefono }}</small><small class="hint-text">Solo 9 dígitos.</small></div>
        <div class="field-group"><label for="provider-representante">Representante legal</label><input id="provider-representante" v-model="form.representante_legal" name="representante_legal" maxlength="250" /><small class="hint-text">Verifique su vigencia.</small></div>
        <div class="field-group"><label for="provider-representante-documento">Documento del representante</label><input id="provider-representante-documento" v-model="form.representante_documento" name="representante_documento" maxlength="20" /></div>
        <div class="field-group col-span-2"><label for="provider-domicilio">Domicilio legal</label><input id="provider-domicilio" v-model="form.domicilio_legal" name="domicilio_legal" maxlength="500" /><small class="hint-text">Verifique la dirección antes de guardar.</small></div>
        <Button class="col-span-2 btn-save-provider" :class="{ 'is-working': saving || querying }" type="submit" :disabled="saving" :aria-busy="saving || querying">
          <LoaderCircle v-if="saving || querying" class="provider-save-spinner" :size="20" aria-hidden="true" />
          <UserRoundPlus v-else :size="21" aria-hidden="true" />
          <span>{{ saving ? workingLabel : querying ? 'Verificando RUC…' : saveLabel }}</span>
        </Button>
      </form>
    </details>
  </div>
</template>

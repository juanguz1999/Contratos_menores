<script setup>
import { computed, nextTick, ref } from 'vue';
import Button from 'primevue/button';
import Dialog from 'primevue/dialog';
import ProcessIntro from './ProcessIntro.vue';
import CorreoCatalogo from './CorreoCatalogo.vue';
import { mailPreviewDocument } from './mailPreviewDocument.js';

const props = defineProps({ state: { type: Object, required: true } });
const current = ref(props.state);
const html = ref(props.state.html);
const enabled = ref(props.state.habilitado);
const reason = ref('');
const busy = ref(false);
const message = ref('');
const error = ref('');
const preview = ref('');
const previewSource = ref('');
const tone = ref('info');
const confirm = ref(false);
const historySelection = ref('');
const selectedType = ref('general');
const editingType = ref('general');
const subject = ref('__ASUNTO__');
const inherits = ref(true);
const subjectPreview = ref('');
const catalog = props.state.tipos || [];
const groups = [...new Set(catalog.map(item => item.grupo))];
const selectedItem = computed(() => catalog.find(item => item.codigo === editingType.value));
async function chooseType(code) {
  selectedType.value = code;
  await changeType();
  if (!error.value) {
    await nextTick();
    document.getElementById('correo-envio-title')?.scrollIntoView({ block: 'start' });
  }
}
const individual = computed(() => editingType.value !== 'general');
const endpoint = computed(() => individual.value ? `/admin/correos/tipos/${editingType.value}` : '/admin/correos');
const fingerprint = computed(() => JSON.stringify([html.value, individual.value ? subject.value : '', individual.value ? inherits.value : false]));
const changed = computed(() => html.value !== current.value.html || enabled.value !== current.value.habilitado
  || (individual.value && (subject.value !== current.value.asunto || inherits.value !== current.value.hereda)));
const previewStale = computed(() => previewSource.value !== fingerprint.value);
const canSave = computed(() => changed.value && reason.value.trim().length >= 10 && !previewStale.value);
async function request(path, data, method = 'POST') {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 30000);
  try {
    const response = await fetch(path, { method, headers: { 'Content-Type': 'application/json', Accept: 'application/json' }, body: method === 'GET' ? undefined : JSON.stringify(data), signal: controller.signal });
    const result = await response.json().catch(() => ({}));
    if (!response.ok || response.redirected) throw new Error(typeof result.detail === 'string' ? result.detail : 'No se pudo completar. Recargue y compruebe su sesión.');
    return result;
  } finally { clearTimeout(timer); }
}
async function showPreview() {
  if (busy.value) return;
  busy.value = true; error.value = ''; message.value = '';
  try {
    const result = await request(`${endpoint.value}/previsualizar`, { html: html.value, tipo: tone.value, asunto: subject.value });
    preview.value = mailPreviewDocument(result.html);
    previewSource.value = fingerprint.value; subjectPreview.value = result.asunto || '';
  } catch (failure) { error.value = failure.name === 'AbortError' ? 'La vista previa demoró demasiado. Inténtelo nuevamente.' : failure.message; }
  finally { busy.value = false; }
}
async function save() {
  if (busy.value || !canSave.value) return;
  busy.value = true; error.value = ''; message.value = '';
  try {
    const result = await request(endpoint.value, { html: html.value, habilitado: enabled.value, version: current.value.version,
      motivo: reason.value.trim(), asunto: subject.value, hereda: inherits.value });
    current.value = result; reason.value = ''; confirm.value = false;
    html.value = result.html; enabled.value = result.habilitado; subject.value = result.asunto || '__ASUNTO__'; inherits.value = result.hereda ?? true;
    message.value = `Configuración guardada. Versión ${result.version}. Los procesos de envío reciben el cambio en un máximo de 15 segundos.`;
  } catch (failure) { error.value = failure.name === 'AbortError' ? 'La confirmación demoró demasiado. Recargue para comprobar si se guardó antes de reintentar.' : failure.message; }
  finally { busy.value = false; }
}
async function restore() {
  if (busy.value || !historySelection.value) return;
  busy.value = true; error.value = ''; message.value = '';
  try {
    const old = await request(`${endpoint.value}/versiones/${historySelection.value}`, undefined, 'GET');
    html.value = old.html || current.value.predeterminada; enabled.value = old.habilitado;
    if (individual.value) { subject.value = old.asunto; inherits.value = !old.html; }
    message.value = 'Versión cargada en el editor. Previsualice e indique un motivo para publicarla como una nueva versión.';
  } catch (failure) { error.value = failure.name === 'AbortError' ? 'La versión demoró demasiado. Inténtelo nuevamente.' : failure.message; }
  finally { busy.value = false; }
}
async function changeType() {
  if (busy.value) return;
  if (changed.value) {
    selectedType.value = editingType.value;
    error.value = 'Guarde o descarte los cambios antes de elegir otro correo.';
    return;
  }
  busy.value = true; error.value = ''; message.value = '';
  try {
    const code = selectedType.value;
    const data = await request(code === 'general' ? '/admin/correos/configuracion' : `/admin/correos/tipos/${code}`, undefined, 'GET');
    current.value = data; editingType.value = code; html.value = data.html; enabled.value = data.habilitado;
    subject.value = data.asunto || '__ASUNTO__'; inherits.value = data.hereda ?? true;
    reason.value = ''; historySelection.value = ''; preview.value = ''; previewSource.value = ''; subjectPreview.value = '';
  } catch (failure) { selectedType.value = editingType.value; error.value = failure.message; }
  finally { busy.value = false; }
}
function discard() {
  html.value = current.value.html; enabled.value = current.value.habilitado;
  subject.value = current.value.asunto || '__ASUNTO__'; inherits.value = current.value.hereda ?? true;
  reason.value = ''; message.value = 'Cambios locales descartados.'; error.value = '';
}
</script>

<template>
  <div class="correos-admin">
    <ProcessIntro kicker="Administración" title="Correos del sistema" description="Configure cada tipo de correo: activación, asunto, HTML y versiones independientes." />
    <section class="card" aria-label="Catálogo de correos"><CorreoCatalogo :items="catalog" :selected="editingType" :busy="busy" @choose="chooseType" /><details class="quick-navigation"><summary>Ir directamente a un correo · {{ catalog.length }} tipos disponibles</summary>
      <label for="correo-tipo">Correo que desea configurar</label><select id="correo-tipo" v-model="selectedType" :disabled="busy" @change="changeType"><option value="general">Configuración global y diseño predeterminado</option><optgroup v-for="group in groups" :key="group" :label="group"><option v-for="item in catalog.filter(t => t.grupo === group)" :key="item.codigo" :value="item.codigo">{{ item.nombre }}</option></optgroup></select></details>
      <Button v-if="changed" label="Descartar cambios locales" severity="secondary" outlined :disabled="busy" @click="discard" />
    </section>
    <p v-if="error" role="alert" class="notice warning">{{ error }}</p>
    <p v-if="message" role="status" class="notice">{{ message }}</p>
    <section class="card correos-status" aria-labelledby="correo-envio-title">
      <div><span class="editor-step">2 · Ajuste la configuración</span><p class="scope-label">{{ individual ? selectedItem?.grupo : 'Todos los procesos' }}</p><h2 id="correo-envio-title">{{ individual ? current.nombre : 'Configuración general del sistema' }}</h2><p>{{ individual ? current.descripcion : 'Este control afecta a todos los correos. El diseño común se aplica a los tipos que lo heredan.' }}</p><p>Transporte Microsoft Graph: {{ current.transporte_habilitado ? 'habilitado en el servidor' : 'deshabilitado en el servidor; requiere intervención de TI' }}.</p></div>
      <label><input v-model="enabled" type="checkbox" :disabled="busy"> {{ individual ? 'Permitir este tipo de correo' : 'Permitir envíos del sistema' }}</label>
      <p v-if="!individual">La pausa global afecta todos los correos, incluidos los códigos de acceso al portal. Los avisos TDR en cola esperan; los envíos directos no se recuperan automáticamente. Las notificaciones internas siguen disponibles.</p>
      <p v-else>Esta opción solo afecta a «{{ current.nombre }}». Los avisos de este tipo desactivados se omiten; reactivarlos permite los próximos envíos. El interruptor global también debe estar activo.</p>
      <p v-if="individual && current.critico" class="notice warning">Este correo contiene el código de acceso. Si lo desactiva, los proveedores no podrán recibirlo para ingresar al portal.</p>
      <p v-if="individual && current.global_habilitado === false" class="notice warning">El envío global está desactivado. Este correo no saldrá hasta que Administración reactive el interruptor global.</p>
    </section>
    <div class="correos-grid">
      <section class="card" aria-labelledby="correo-editor-title">
        <h2 id="correo-editor-title">{{ individual ? current.nombre : 'Plantilla HTML predeterminada' }} · versión {{ current.version }}</h2>
        <p>Edite el diseño y los textos fijos. Los destinatarios y los datos del proceso se conservan automáticamente.</p>
        <template v-if="individual"><label for="correo-asunto">Asunto</label><input id="correo-asunto" v-model="subject" type="text" maxlength="500" :disabled="busy"><small>Conserve __ASUNTO__ para mantener los datos del mensaje original.</small><label><input v-model="inherits" type="checkbox" :disabled="busy" @change="inherits && (html = current.predeterminada)"> Usar el diseño predeterminado para este tipo</label><p>Desmarque esta opción para editar un HTML exclusivo para este evento.</p></template>
        <details class="advanced-html"><summary>Edición avanzada · código HTML y marcadores</summary><p>Abra esta sección si necesita modificar la estructura del correo. Para cambiar su asunto o activar el envío, use los controles anteriores.</p><details><summary>Marcadores disponibles y alcance</summary><p>Conserve los marcadores de título, párrafos, botón, pie, firma y logo. El sistema los reemplaza; no ejecuta código ni expresiones. __PARRAFOS__ contiene los datos del evento, incluidos códigos de acceso, observaciones y plazos.</p><code v-for="marker in current.marcadores" :key="marker" class="correo-marker">__{{ marker }}__</code></details>
        <label for="correo-html">Código HTML</label>
        <textarea id="correo-html" v-model="html" class="correo-code" rows="24" spellcheck="false" maxlength="100000" :disabled="busy || (individual && inherits)" />
        </details><div class="correo-actions"><Button :label="individual ? 'Cargar diseño predeterminado' : 'Cargar plantilla original'" severity="secondary" outlined :disabled="busy || (individual && inherits)" @click="html = current.predeterminada" /><label for="correo-tone">Ejemplo</label><select id="correo-tone" v-model="tone" :disabled="busy"><option value="info">Información</option><option value="success">Aprobación</option><option value="warning">Observación</option><option value="danger">Rechazo</option></select><Button label="Validar y previsualizar" :loading="busy" :disabled="busy" @click="showPreview" /></div>
      </section>
      <section class="card" aria-labelledby="correo-preview-title"><h2 id="correo-preview-title">Vista previa sin enviar correos</h2><p v-if="previewStale">Valide la versión actual del HTML antes de guardar.</p><p v-if="subjectPreview"><strong>Asunto:</strong> {{ subjectPreview }}</p><iframe v-if="preview" title="Vista previa del correo" :srcdoc="preview" sandbox="" referrerpolicy="no-referrer" class="correo-preview" /><p v-else>La vista previa utiliza datos ficticios. No carga imágenes externas ni permite abrir enlaces.</p><p>La presentación final puede variar entre Outlook y otros clientes de correo.</p></section>
    </div>
    <section class="card publish-card"><span class="editor-step">3 · Revise y publique</span><h2>Guardar la configuración</h2><p>Está modificando <strong>{{ individual ? current.nombre : 'la configuración general de todos los correos' }}</strong>. Primero valide la vista previa; después registre el motivo y confirme.</p><label for="correo-motivo">Motivo del cambio</label><textarea id="correo-motivo" v-model="reason" rows="2" minlength="10" maxlength="500" :disabled="busy" /><p>Entre 10 y 500 caracteres. El cambio queda auditado y exige una vista previa válida.</p><Button label="Revisar y guardar" :disabled="!canSave || busy" @click="confirm = true" /></section>
    <section class="card"><h2>Versiones anteriores</h2><p>Restaurar carga una versión en el editor; solo se publica al guardar. Se muestran las 20 versiones más recientes.</p><label for="correo-history">Versión</label><select id="correo-history" v-model="historySelection" :disabled="busy"><option value="">Seleccione una versión</option><option v-for="item in current.historial" :key="item.version" :value="String(item.version)">Versión {{ item.version }} · {{ item.fecha.slice(0, 10) }} · {{ item.motivo }}</option></select><Button label="Cargar versión" severity="secondary" outlined :disabled="!historySelection || busy" @click="restore" /></section>
    <Dialog v-model:visible="confirm" modal header="Confirmar configuración de correos" :closable="!busy" :close-on-escape="!busy" :style="{ width: '32rem', maxWidth: '95vw' }"><p>{{ enabled ? 'El envío estará permitido si el transporte y el interruptor global están habilitados.' : individual ? 'Se desactivará únicamente este tipo de correo.' : 'Se bloquearán todos los envíos, incluidos los códigos de acceso del portal de proveedores.' }}</p><p>Se publicará la plantilla HTML validada y se registrará el motivo.</p><p v-if="error" role="alert">{{ error }}</p><p v-if="busy" role="status">Guardando configuración…</p><Button label="Confirmar y guardar" :loading="busy" :disabled="busy || !canSave" @click="save" /></Dialog>
  </div>
</template>

<style scoped>
.editor-step{display:block;font-size:.8rem;font-weight:750;color:var(--c-brand-text);text-transform:uppercase;letter-spacing:.05em;margin-bottom:.7rem}.scope-label{font-weight:750}.quick-navigation{margin-top:1rem;padding-top:1rem;border-top:1px solid var(--c-border)}.advanced-html{padding:1rem;background:var(--c-surface-2);border:1px solid var(--c-border);border-radius:.6rem;margin-top:1rem}.publish-card{background:var(--c-surface-2)!important}.correos-admin{display:grid;gap:1.2rem;color:var(--c-text)}.correos-admin .card{padding:1.4rem;background:var(--c-surface);border:1px solid var(--c-border);border-radius:12px;min-width:0}.correos-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:1.2rem;min-width:0}.correos-status{background:var(--c-surface-2)!important}.correos-admin h2{font-size:1.1rem;margin:0 0 .7rem}.correos-admin p{line-height:1.6;color:var(--c-text-2)}.correos-admin label{display:block;margin-block:.8rem .4rem;font-weight:650}.correos-admin textarea,.correos-admin select,.correos-admin input[type=text]{width:100%;padding:.8rem;background:var(--c-surface);color:var(--c-text);border:1px solid var(--c-border);border-radius:8px;font:inherit}.correos-admin .correo-code{font:12px/1.6 Consolas,monospace;tab-size:2;resize:vertical}.correo-actions{display:flex;flex-wrap:wrap;align-items:center;gap:.6rem;margin-top:1rem}.correo-actions select{width:auto}.correo-preview{display:block;box-sizing:border-box;width:100%;max-width:100%;min-width:0;min-height:700px;border:1px solid var(--c-border);background:#fff}.correo-marker{display:inline-block;padding:.3rem;margin:.15rem;background:var(--c-surface-2);border-radius:4px}.correos-admin details{margin-bottom:1rem}.correos-admin summary{cursor:pointer;font-weight:650}@media(max-width:1000px){.correos-grid{grid-template-columns:1fr}.correo-preview{min-height:550px}}
</style>

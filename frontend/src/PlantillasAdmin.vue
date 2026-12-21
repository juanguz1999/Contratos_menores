<script setup>
import { computed, ref } from 'vue';
import Button from 'primevue/button';
import Dialog from 'primevue/dialog';
import ProcessIntro from './ProcessIntro.vue';

const props = defineProps({ state: { type: Array, required: true } });
const state = ref(props.state), tipo = ref('TDR'), busy = ref(false);
const uploadReason = ref(''), activationReason = ref(''), file = ref(null), fileInput = ref(null);
const selected = ref(''), reviewed = ref(false), showPdf = ref(false), confirm = ref(false);
const error = ref(''), message = ref('');
const current = computed(() => state.value.find(item => item.tipo === tipo.value));
const candidate = computed(() => current.value?.versiones.find(item => item.identificador === selected.value));
const dirty = computed(() => file.value || uploadReason.value.trim() || activationReason.value.trim());
const canActivate = computed(() => candidate.value && candidate.value.sha256 !== current.value.vigente
  && reviewed.value && activationReason.value.trim().length >= 10 && !busy.value);
const fileUrl = extension => `/admin/plantillas/${tipo.value}/versiones/${selected.value}/${extension}`;

function choose(value) {
  if (busy.value || value === tipo.value) return;
  if (dirty.value) { error.value = 'Guarde o descarte los cambios pendientes antes de cambiar de tipo.'; return; }
  tipo.value = value; selected.value = ''; reviewed.value = false; showPdf.value = false;
  uploadReason.value = ''; activationReason.value = ''; file.value = null; error.value = ''; message.value = '';
  if (fileInput.value) fileInput.value.value = '';
}
function selectVersion(id) {
  if (activationReason.value.trim() && selected.value !== id) {
    error.value = 'Descarte el motivo pendiente antes de seleccionar otra versión.'; return;
  }
  selected.value = id; reviewed.value = false; showPdf.value = false; activationReason.value = '';
}
function discard() {
  uploadReason.value = ''; activationReason.value = ''; file.value = null; reviewed.value = false;
  if (fileInput.value) fileInput.value.value = '';
  error.value = ''; message.value = 'Cambios pendientes descartados. Las versiones registradas se conservan.';
}
async function request(path, options = {}) {
  const response = await fetch(path, { credentials: 'same-origin', cache: 'no-store',
    ...options, headers: { Accept: 'application/json', ...options.headers }, signal: AbortSignal.timeout(120000) });
  const result = await response.json().catch(() => null);
  if (!response.ok || response.redirected || !result) throw new Error(typeof result?.detail === 'string'
    ? result.detail : 'No se confirmó la operación. Recargue el historial antes de volver a intentar.');
  return result;
}
async function refresh() {
  state.value = await request('/admin/plantillas/estado');
}
async function reload() {
  if (busy.value) return;
  busy.value = true; error.value = '';
  try {
    await refresh(); confirm.value = false; reviewed.value = false;
    message.value = 'Estado actualizado. Revise la versión vigente antes de confirmar una activación.';
  } catch (failure) { error.value = failure.message; }
  finally { busy.value = false; }
}
async function upload() {
  if (busy.value || !file.value || uploadReason.value.trim().length < 10) return;
  if (activationReason.value.trim()) { error.value = 'Descarte el motivo de activación pendiente antes de registrar otra carga.'; return; }
  if (!file.value.name.toLowerCase().endsWith('.docx') || file.value.size > 25 * 1024 * 1024) {
    error.value = 'Adjunte un archivo DOCX de hasta 25 MB.'; return;
  }
  busy.value = true; error.value = ''; message.value = '';
  try {
    const body = new FormData(); body.set('archivo', file.value); body.set('motivo', uploadReason.value.trim());
    const result = await request(`/admin/plantillas/${tipo.value}/versiones`, { method: 'POST', body });
    await refresh(); selectVersion(result.identificador);
    message.value = 'Plantilla validada y registrada. Todavía no está activa: revise el PDF de prueba antes de publicarla.';
    file.value = null; uploadReason.value = ''; if (fileInput.value) fileInput.value.value = '';
  } catch (failure) { error.value = failure.message; }
  finally { busy.value = false; }
}
async function activate() {
  if (!canActivate.value) return;
  busy.value = true; error.value = ''; message.value = '';
  try {
    state.value = await request(fileUrl('activar'), { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ esperada: current.value.vigente, motivo: activationReason.value.trim() }) });
    confirm.value = false; activationReason.value = ''; reviewed.value = false;
    message.value = 'Plantilla activada. Las copias Word editadas y los documentos aprobados se conservan.';
  } catch (failure) { error.value = failure.message; }
  finally { busy.value = false; }
}
</script>

<template>
  <div class="templates-admin">
    <ProcessIntro kicker="Administración" title="Plantillas TDR/EETT" description="Prepare una actualización, compruebe su PDF y actívela cuando esté lista." />
    <div class="types" role="group" aria-label="Tipo de plantilla"><button v-for="item in state" :key="item.tipo" type="button" :aria-pressed="tipo === item.tipo" :disabled="busy" @click="choose(item.tipo)"><strong>{{ item.nombre }}</strong><span>{{ item.identificador ? 'Versión institucional publicada' : 'Plantilla incluida en la aplicación' }}</span></button></div>
    <Button label="Actualizar estado" severity="secondary" outlined :disabled="busy" @click="reload" />
    <p v-if="error" class="notice warning" role="alert">{{ error }}</p><p v-if="message" class="notice success" role="status">{{ message }}</p>
    <Button v-if="dirty" label="Descartar cambios pendientes" severity="secondary" outlined :disabled="busy" @click="discard" />
    <section v-if="current" class="card scope"><h2>Cómo afecta una actualización</h2><p>La activación cambia la plantilla para las nuevas elaboraciones y para los borradores que se vuelvan a guardar desde el formulario. Una versión anterior puede volver a activarse desde el historial.</p><p>Los documentos aprobados y las copias editadas en Word conservan sus archivos. Un borrador anterior puede pedir guardar de nuevo para confirmar la plantilla vigente.</p><a :href="`/admin/plantillas/${tipo}/vigente`">Descargar plantilla vigente para actualizarla</a><details><summary>Marcadores de campos disponibles</summary><p>Conserve los nombres entre llaves y los niveles de esquema de sus títulos. No agregue código, macros ni imágenes vinculadas fuera del archivo.</p><code v-for="marker in current.marcadores" :key="marker">{{ '{' + '{' + marker + '}' + '}' }}</code></details></section>
    <div class="workspace">
      <section class="card"><span class="step">1 · Prepare la actualización</span><h2>Cargar una plantilla Word</h2><p>El archivo se comprueba y genera un PDF con campos vacíos. Cargarlo no sustituye la versión vigente.</p>
        <label for="plantilla-archivo">Archivo DOCX · hasta 25 MB</label><input id="plantilla-archivo" ref="fileInput" type="file" accept=".docx" :disabled="busy" @change="file = $event.target.files[0] || null">
        <label for="plantilla-motivo">Qué cambió en esta versión</label><textarea id="plantilla-motivo" v-model="uploadReason" rows="3" maxlength="500" :disabled="busy" placeholder="Ej. Actualización de títulos y cláusulas institucionales" />
        <Button label="Validar y registrar" :loading="busy" :disabled="busy || !file || uploadReason.trim().length < 10" @click="upload" />
        <p v-if="busy" role="status">Procesando la operación. La validación y el PDF pueden tardar unos segundos…</p>
      </section>
      <section class="card"><span class="step">2 · Elija una versión</span><h2>Versiones conservadas</h2><p>Se muestran las 20 más recientes. Seleccione una para revisarla o volver a publicarla.</p>
        <p v-if="!current?.versiones.length">Todavía no hay cargas administrativas. La primera carga conservará también la plantilla instalada.</p>
        <button v-for="version in current?.versiones || []" :key="version.identificador" type="button" class="version" :aria-pressed="selected === version.identificador" :disabled="busy" @click="selectVersion(version.identificador)"><span><strong>{{ version.nombre }}</strong><small>{{ version.creada.slice(0, 10) }} · {{ version.sha256 === current.vigente ? 'Vigente' : 'Disponible para activar' }}</small></span><span>{{ version.motivo }}</span></button>
      </section>
    </div>
    <section v-if="candidate" class="card"><span class="step">3 · Revise y publique</span><h2>{{ candidate.nombre }}</h2><p>Títulos por nivel: {{ candidate.niveles.join(' / ') }} · {{ candidate.marcadores.length }} marcadores comprobados.</p>
      <div class="actions"><Button label="Ver PDF de prueba" severity="secondary" outlined :disabled="busy" @click="showPdf = !showPdf" /><a :href="fileUrl('pdf')" target="_blank" rel="noopener">Abrir PDF en otra pestaña</a><a :href="fileUrl('docx')">Descargar Word</a></div>
      <iframe v-if="showPdf" :src="fileUrl('pdf')" title="PDF de prueba de la plantilla" referrerpolicy="no-referrer" />
      <p v-if="candidate.sha256 === current.vigente" class="notice success">Esta es la plantilla vigente.</p>
      <template v-else><label class="check"><input v-model="reviewed" type="checkbox" :disabled="busy"> He revisado el PDF, los campos y los niveles de esta plantilla.</label><label for="plantilla-activar-motivo">Motivo de la activación o restauración</label><textarea id="plantilla-activar-motivo" v-model="activationReason" rows="2" maxlength="500" :disabled="busy" /><Button label="Revisar activación" :disabled="!canActivate" @click="confirm = true" /></template>
    </section>
    <section class="card"><h2>Historial de activaciones</h2><p v-if="!current?.historial.length">No se han activado versiones desde esta pantalla.</p><ol><li v-for="(item, index) in current?.historial || []" :key="index"><strong>{{ item.fecha.slice(0, 19).replace('T', ' ') }} UTC</strong> · {{ item.motivo }}</li></ol></section>
    <Dialog v-model:visible="confirm" modal header="Activar plantilla institucional" :closable="!busy" :close-on-escape="!busy" :style="{ width: '34rem', maxWidth: '95vw' }"><p>Se publicará {{ candidate?.nombre }} para {{ current?.nombre }}. Los documentos conservados no se sobrescriben.</p><p v-if="error" role="alert">{{ error }}</p><Button v-if="error" label="Actualizar estado" severity="secondary" outlined :disabled="busy" @click="reload" /><Button label="Confirmar activación" :loading="busy" :disabled="!canActivate" @click="activate" /></Dialog>
  </div>
</template>

<style scoped>
.templates-admin {
  display:grid;
  gap:1.2rem;
  color:var(--c-text)
}
.card {
  margin:0;
  padding:1.4rem;
  border:1px solid var(--c-border);
  border-radius:14px;
  background:var(--c-surface);
  min-width:0
}
.scope {
  background:var(--c-surface-2)
}
h2 {
  font-size:1.2rem;
  margin:.6rem 0
}
p {
  color:var(--c-text-2);
  line-height:1.65
}
.types,.workspace {
  display:grid;
  grid-template-columns:1fr 1fr;
  gap:1rem
}
.types button {
  padding:1rem;
  border:1px solid var(--c-border);
  border-radius:12px;
  background:var(--c-surface);
  color:var(--c-text);
  text-align:left;
  font:inherit;
  cursor:pointer
}
.types button[aria-pressed=true] {
  background:var(--c-text);
  color:var(--c-surface)
}
.types span {
  display:block;
  font-size:.85rem;
  margin-top:.5rem
}
.step {
  font-size:.8rem;
  text-transform:uppercase;
  font-weight:750;
  color:var(--c-brand-text)
}
label {
  display:block;
  font-weight:650;
  margin:1rem 0 .5rem
}
textarea,input[type=file] {
  width:100%;
  max-width:100%;
  box-sizing:border-box;
  border:1px solid var(--c-border);
  border-radius:8px;
  padding:.8rem;
  background:var(--c-surface);
  color:var(--c-text);
  font:inherit
}
textarea {
  margin-bottom:1rem
}
code {
  display:inline-block;
  overflow-wrap:anywhere;
  padding:.3rem;
  margin:.2rem;
  background:var(--c-surface);
  border-radius:4px;
  font-size:.8rem
}
.version {
  display:grid;
  gap:.5rem;
  width:100%;
  text-align:left;
  padding:1rem;
  margin-top:.6rem;
  background:var(--c-surface-2);
  border:1px solid var(--c-border);
  border-radius:9px;
  color:var(--c-text);
  font:inherit;
  cursor:pointer;
  overflow-wrap:anywhere
}
.version[aria-pressed=true] {
  outline:2px solid var(--c-brand-text)
}
.version small {
  display:block;
  color:var(--c-text-2);
  margin-top:.3rem
}
.version>span+span {
  font-size:.85rem;
  color:var(--c-text-2)
}
.actions {
  display:flex;
  gap:1rem;
  align-items:center;
  flex-wrap:wrap;
  margin:1rem 0
}
a {
  color:var(--c-brand-text)
}
iframe {
  width:100%;
  height:650px;
  border:1px solid var(--c-border);
  background:white;
  border-radius:9px
}
.check {
  line-height:1.6
}
li {
  margin:.6rem 0;
  overflow-wrap:anywhere
}
button:focus-visible,input:focus-visible,textarea:focus-visible,summary:focus-visible {
  outline:3px solid var(--c-brand-text);
  outline-offset:3px
}
@media(max-width:800px) {
  .workspace {
  grid-template-columns:1fr
}

}
@media(max-width:450px) {
  .types {
  grid-template-columns:1fr
}
.card {
  padding:1rem
}
iframe {
  height:450px
}

}

</style>

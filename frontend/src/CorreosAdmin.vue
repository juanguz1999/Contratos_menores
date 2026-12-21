<script setup>
import { computed, ref } from 'vue';
import Button from 'primevue/button';
import Dialog from 'primevue/dialog';
import ProcessIntro from './ProcessIntro.vue';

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
const changed = computed(() => html.value !== current.value.html || enabled.value !== current.value.habilitado);
const previewStale = computed(() => previewSource.value !== html.value);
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
    const result = await request('/admin/correos/previsualizar', { html: html.value, tipo: tone.value });
    preview.value = `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:; form-action 'none'; base-uri 'none'">${result.html}`;
    previewSource.value = html.value;
  } catch (failure) { error.value = failure.name === 'AbortError' ? 'La vista previa demoró demasiado. Inténtelo nuevamente.' : failure.message; }
  finally { busy.value = false; }
}
async function save() {
  if (busy.value || !canSave.value) return;
  busy.value = true; error.value = ''; message.value = '';
  try {
    const result = await request('/admin/correos', { html: html.value, habilitado: enabled.value, version: current.value.version, motivo: reason.value.trim() });
    current.value = result; reason.value = ''; confirm.value = false;
    message.value = `Configuración guardada. Versión ${result.version}. Los procesos de envío reciben el cambio en un máximo de 15 segundos.`;
  } catch (failure) { error.value = failure.name === 'AbortError' ? 'La confirmación demoró demasiado. Recargue para comprobar si se guardó antes de reintentar.' : failure.message; }
  finally { busy.value = false; }
}
async function restore() {
  if (busy.value || !historySelection.value) return;
  busy.value = true; error.value = ''; message.value = '';
  try {
    const old = await request(`/admin/correos/versiones/${historySelection.value}`, undefined, 'GET');
    html.value = old.html; enabled.value = old.habilitado;
    message.value = 'Versión cargada en el editor. Previsualice e indique un motivo para publicarla como una nueva versión.';
  } catch (failure) { error.value = failure.name === 'AbortError' ? 'La versión demoró demasiado. Inténtelo nuevamente.' : failure.message; }
  finally { busy.value = false; }
}
</script>

<template>
  <div class="correos-admin">
    <ProcessIntro kicker="Administración" title="Correos del sistema" description="Controle los envíos y personalice la plantilla HTML común de los avisos." />
    <p v-if="error" role="alert" class="notice warning">{{ error }}</p>
    <p v-if="message" role="status" class="notice">{{ message }}</p>
    <section class="card correos-status" aria-labelledby="correo-envio-title">
      <div><h2 id="correo-envio-title">Envío de correos</h2><p>Transporte Microsoft Graph: {{ current.transporte_habilitado ? 'habilitado en el servidor' : 'deshabilitado en el servidor; requiere intervención de TI' }}.</p></div>
      <label><input v-model="enabled" type="checkbox" :disabled="busy"> Permitir envíos del sistema</label>
      <p>La pausa afecta todos los correos, incluidos los códigos de acceso del portal de proveedores. Los avisos TDR en cola esperan; los envíos directos antiguos no se recuperan automáticamente. Las notificaciones internas siguen disponibles.</p>
    </section>
    <div class="correos-grid">
      <section class="card" aria-labelledby="correo-editor-title">
        <h2 id="correo-editor-title">Plantilla HTML común · versión {{ current.version }}</h2>
        <p>Edite estructura, colores y textos fijos. Los asuntos, destinatarios y datos del evento siguen definidos por cada flujo. Los correos con HTML completo propio conservan su diseño.</p>
        <details><summary>Marcadores disponibles y alcance</summary><p>Conserve los marcadores de título, párrafos, botón, pie, firma y logo. El sistema los reemplaza; no ejecuta código ni expresiones.</p><code v-for="marker in current.marcadores" :key="marker" class="correo-marker">__{{ marker }}__</code><p>Las modificaciones se aplican a los avisos comunes generados después de guardar. Los correos ya preparados con HTML completo conservan su contenido.</p></details>
        <label for="correo-html">Código HTML</label>
        <textarea id="correo-html" v-model="html" class="correo-code" rows="24" spellcheck="false" maxlength="100000" :disabled="busy" />
        <div class="correo-actions"><Button label="Cargar plantilla original" severity="secondary" outlined :disabled="busy" @click="html = current.predeterminada" /><label for="correo-tone">Ejemplo</label><select id="correo-tone" v-model="tone" :disabled="busy"><option value="info">Información</option><option value="success">Aprobación</option><option value="warning">Observación</option><option value="danger">Rechazo</option></select><Button label="Validar y previsualizar" :loading="busy" :disabled="busy" @click="showPreview" /></div>
      </section>
      <section class="card" aria-labelledby="correo-preview-title"><h2 id="correo-preview-title">Vista previa sin enviar correos</h2><p v-if="previewStale">Valide la versión actual del HTML antes de guardar.</p><iframe v-if="preview" title="Vista previa del correo" :srcdoc="preview" sandbox="" referrerpolicy="no-referrer" class="correo-preview" /><p v-else>La vista previa utiliza datos ficticios. No carga imágenes externas ni permite abrir enlaces.</p><p>La presentación final puede variar entre Outlook y otros clientes de correo.</p></section>
    </div>
    <section class="card"><h2>Publicar cambios</h2><label for="correo-motivo">Motivo del cambio</label><textarea id="correo-motivo" v-model="reason" rows="2" minlength="10" maxlength="500" :disabled="busy" /><p>Entre 10 y 500 caracteres. El cambio queda auditado y exige una vista previa válida.</p><Button label="Revisar y guardar" :disabled="!canSave || busy" @click="confirm = true" /></section>
    <section class="card"><h2>Versiones anteriores</h2><p>Restaurar carga una versión en el editor; solo se publica al guardar. Se muestran las 20 versiones más recientes.</p><label for="correo-history">Versión</label><select id="correo-history" v-model="historySelection" :disabled="busy"><option value="">Seleccione una versión</option><option v-for="item in current.historial" :key="item.version" :value="String(item.version)">Versión {{ item.version }} · {{ item.fecha.slice(0, 10) }} · {{ item.motivo }}</option></select><Button label="Cargar versión" severity="secondary" outlined :disabled="!historySelection || busy" @click="restore" /></section>
    <Dialog v-model:visible="confirm" modal header="Confirmar configuración de correos" :closable="!busy" :close-on-escape="!busy" :style="{ width: '32rem', maxWidth: '95vw' }"><p>{{ enabled ? 'Los envíos estarán permitidos si el transporte del servidor está habilitado.' : 'Se bloquearán todos los envíos, incluidos los códigos de acceso del portal de proveedores.' }}</p><p>Se publicará la plantilla HTML validada y se registrará el motivo.</p><p v-if="error" role="alert">{{ error }}</p><p v-if="busy" role="status">Guardando configuración…</p><Button label="Confirmar y guardar" :loading="busy" :disabled="busy || !canSave" @click="save" /></Dialog>
  </div>
</template>

<style scoped>
.correos-admin{display:grid;gap:1.2rem;color:var(--c-text)}.correos-admin .card{padding:1.4rem;background:var(--c-surface);border:1px solid var(--c-border);border-radius:12px;min-width:0}.correos-grid{display:grid;grid-template-columns:1fr 1fr;gap:1.2rem;min-width:0}.correos-status{background:var(--c-surface-2)!important}.correos-admin h2{font-size:1.1rem;margin:0 0 .7rem}.correos-admin p{line-height:1.6;color:var(--c-text-2)}.correos-admin label{display:block;margin-block:.8rem .4rem;font-weight:650}.correos-admin textarea,.correos-admin select{width:100%;padding:.8rem;background:var(--c-surface);color:var(--c-text);border:1px solid var(--c-border);border-radius:8px;font:inherit}.correos-admin .correo-code{font:12px/1.6 Consolas,monospace;tab-size:2;resize:vertical}.correo-actions{display:flex;flex-wrap:wrap;align-items:center;gap:.6rem;margin-top:1rem}.correo-actions select{width:auto}.correo-preview{width:100%;min-height:700px;border:1px solid var(--c-border);background:#fff}.correo-marker{display:inline-block;padding:.3rem;margin:.15rem;background:var(--c-surface-2);border-radius:4px}.correos-admin details{margin-bottom:1rem}.correos-admin summary{cursor:pointer;font-weight:650}@media(max-width:1000px){.correos-grid{grid-template-columns:1fr}.correo-preview{min-height:550px}}
</style>

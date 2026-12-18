<script setup>
import { ref } from 'vue';
import { Sparkles } from '@lucide/vue';

const props = defineProps({
  enabled: { type: Boolean, required: true },
  version: { type: Number, required: true },
  available: { type: Boolean, required: true },
});
const enabled = ref(props.enabled), version = ref(props.version);
const saving = ref(false), message = ref(''), error = ref('');
async function toggle() {
  if (saving.value) return;
  saving.value = true; message.value = ''; error.value = '';
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 15000);
  try {
    const response = await fetch('/configuracion/completado-ia', {
      method: 'POST', credentials: 'same-origin', signal: controller.signal,
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ habilitado: !enabled.value, version: version.value }),
    });
    const data = await response.json().catch(() => null);
    if (!response.ok) throw new Error(data?.detail || 'No se pudo guardar. Compruebe su sesión y recargue la página.');
    if (typeof data?.habilitado !== 'boolean' || !Number.isInteger(data?.version)) throw new Error('No se pudo confirmar el cambio. Recargue la página para consultar el estado.');
    enabled.value = data.habilitado; version.value = data.version;
    message.value = `Completado con IA ${enabled.value ? 'habilitado' : 'deshabilitado'}.`;
  } catch (cause) {
    error.value = cause.name === 'AbortError' || cause instanceof TypeError
      ? 'No se pudo confirmar el cambio por un problema de conexión. Recargue la página para consultar el estado.'
      : cause.message;
  } finally { clearTimeout(timeout); saving.value = false; }
}
</script>

<template>
  <article class="completion-setting" aria-labelledby="completion-title" :aria-busy="saving">
    <div class="completion-setting__intro">
      <span class="completion-setting__icon" aria-hidden="true"><Sparkles :size="23" /></span>
      <div><span class="eyebrow">ASISTENCIA AL ELABORAR</span><h3 id="completion-title">Completado con IA de TDR/EETT</h3>
        <p id="completion-description">Permite proponer contenido para los campos vacíos al elaborar un documento. Cada usuario revisa la propuesta antes de guardarla.</p></div>
    </div>
    <div class="completion-setting__control">
      <strong>{{ enabled ? 'Habilitado' : 'Deshabilitado' }}</strong>
      <button type="button" role="switch" :aria-checked="enabled" aria-labelledby="completion-title" aria-describedby="completion-description" :disabled="saving" @click="toggle">
        <span class="completion-setting__track" :class="{ 'is-on': enabled }" aria-hidden="true"><span /></span>
        {{ saving ? 'Guardando…' : enabled ? 'Deshabilitar' : 'Habilitar' }}
      </button>
    </div>
    <p class="completion-setting__scope">Este ajuste solo afecta a «Completar con IA». La revisión de documentos y la evaluación de proveedores conservan su configuración.</p>
    <p v-if="enabled && !available" class="completion-setting__scope">El permiso está habilitado, pero TI debe activar la conexión con IA para que esté disponible.</p>
    <p v-if="message" class="completion-setting__message" role="status">{{ message }}</p>
    <p v-if="error" class="completion-setting__error" role="alert">{{ error }}</p>
  </article>
</template>

<style scoped>
.completion-setting { display:grid; grid-template-columns:minmax(0, 1fr) auto; gap:16px 28px; padding:22px; margin-bottom:24px; border:1px solid var(--c-border); border-radius:12px; background:var(--c-surface); }
.completion-setting__intro { display:flex; align-items:flex-start; gap:14px; }
.completion-setting__icon { display:grid; place-items:center; flex:none; width:44px; height:44px; border-radius:12px; color:var(--c-brand-text); background:var(--c-surface-2); }
.completion-setting .eyebrow { color:var(--c-brand-text); font-size:11px; font-weight:700; }
.completion-setting h3 { margin:4px 0 7px; font-size:18px; }
.completion-setting p { margin:0; color:var(--c-muted); font-size:13px; line-height:1.6; max-width:760px; }
.completion-setting__control { display:flex; flex-direction:column; align-items:flex-end; gap:10px; }
.completion-setting__control strong { font-size:13px; }
.completion-setting button { display:flex; align-items:center; gap:10px; min-height:44px; padding:8px 12px; border:1px solid var(--c-border); border-radius:9px; color:var(--c-text); background:var(--c-surface); cursor:pointer; font:inherit; font-size:13px; font-weight:600; }
.completion-setting button:focus-visible { outline:2px solid var(--c-brand-text); outline-offset:3px; }
.completion-setting button:disabled { opacity:.65; cursor:wait; }
.completion-setting__track { display:block; width:34px; padding:3px; border-radius:16px; background:var(--c-muted); }
.completion-setting__track > span { display:block; width:14px; height:14px; border-radius:50%; background:#fff; transition:transform .15s; }
.completion-setting__track.is-on { background:var(--c-brand-text); }
.completion-setting__track.is-on > span { transform:translateX(14px); }
.completion-setting__scope,.completion-setting__message,.completion-setting__error { grid-column:1/-1; }
.completion-setting .completion-setting__message { color:var(--c-brand-text); font-weight:600; }
.completion-setting .completion-setting__error { color:var(--c-danger, #c0392b); }
@media(max-width:640px) { .completion-setting { grid-template-columns:1fr; padding:16px; } .completion-setting__control { flex-direction:row; align-items:center; justify-content:space-between; } }
</style>

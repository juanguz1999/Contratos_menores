<script setup>
import { ref } from 'vue';
import { BellRing, ShieldCheck } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const enabled = ref(props.state.habilitado);
const version = ref(props.state.version);
const saving = ref(false), message = ref(''), error = ref('');
async function toggle() {
  if (saving.value) return;
  saving.value = true; message.value = ''; error.value = '';
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 10000);
  try {
    const response = await fetch('/admin/flujos/notificaciones-ssoma', {
      method: 'POST', credentials: 'same-origin', signal: controller.signal,
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ habilitado: !enabled.value, version: version.value }),
    });
    const data = await response.json().catch(() => null);
    if (!response.ok) throw new Error(typeof data?.detail === 'string' ? data.detail : 'No se pudo guardar. Recargue la página e inténtelo de nuevo.');
    if (typeof data?.habilitado !== 'boolean' || !Number.isInteger(data?.version)) throw new Error('No se pudo confirmar el estado. Recargue la página.');
    enabled.value = data.habilitado; version.value = data.version;
    message.value = enabled.value ? 'La elección de avisos para SSOMA está habilitada.' : 'Los avisos a SSOMA están deshabilitados.';
  } catch (cause) {
    error.value = cause.name === 'AbortError' || cause instanceof TypeError
      ? 'No se pudo confirmar el cambio por un problema de conexión. Recargue la página para consultar el estado.' : cause.message;
  } finally { clearTimeout(timer); saving.value = false; }
}
</script>

<template>
  <section id="notificaciones-ssoma" class="ssoma-setting" aria-labelledby="ssoma-setting-title" :aria-busy="saving">
    <div class="ssoma-setting__heading"><span class="ssoma-setting__icon" aria-hidden="true"><BellRing :size="23" /></span><div><span class="ssoma-setting__eyebrow">NOTIFICACIONES DEL EXPEDIENTE</span><h2 id="ssoma-setting-title">Aviso de orden de servicio a SSOMA</h2><p id="ssoma-setting-description">Permite que quien revisa como SSOMA elija recibir el aviso al dar conformidad a un TDR.</p></div></div>
    <div class="ssoma-setting__control"><span>{{ enabled ? 'Habilitado' : 'Deshabilitado' }}</span><button type="button" role="switch" :aria-checked="enabled" aria-labelledby="ssoma-setting-title" aria-describedby="ssoma-setting-description" :disabled="saving" @click="toggle"><span class="ssoma-setting__switch" :class="{ 'is-on': enabled }" aria-hidden="true"><span /></span>{{ saving ? 'Guardando…' : enabled ? 'Deshabilitar' : 'Habilitar' }}</button></div>
    <p class="ssoma-setting__scope"><ShieldCheck :size="18" aria-hidden="true" /><span>La elección pertenece al revisor SSOMA de esa versión. Al deshabilitar, se oculta el check y se detienen los correos pendientes que aún no hayan sido procesados.</span></p>
    <p v-if="message" class="ssoma-setting__message" role="status">{{ message }}</p><p v-if="error" class="ssoma-setting__error" role="alert">{{ error }}</p>
  </section>
</template>

<style scoped>
.ssoma-setting { display:grid; grid-template-columns:minmax(0,1fr) auto; gap:20px 28px; margin:24px 0; padding:26px; border:1px solid var(--c-border); border-radius:14px; background:var(--c-surface); }
.ssoma-setting__heading { display:flex; gap:15px; align-items:flex-start; min-width:0; }
.ssoma-setting__icon { display:grid; place-items:center; flex:none; width:46px; height:48px; border:1px solid var(--c-border); border-radius:10px; background:var(--c-surface-2); color:var(--c-brand-text); }
.ssoma-setting__eyebrow { color:var(--c-brand-text); font-size:10px; font-weight:700; letter-spacing:.06em; }
.ssoma-setting h2 { margin:5px 0 8px; font-size:19px; line-height:1.4; color:var(--c-text); }
.ssoma-setting p { margin:0; color:var(--c-muted); font-size:13px; line-height:1.6; }
.ssoma-setting__control { display:flex; flex-direction:column; align-items:flex-end; gap:10px; font-size:12px; font-weight:650; color:var(--c-text); }
.ssoma-setting button { display:inline-flex; align-items:center; justify-content:center; gap:10px; min-height:44px; padding:10px 14px; border:1px solid var(--c-border-strong); border-radius:8px; background:var(--c-surface); color:var(--c-text); font:inherit; cursor:pointer; }
.ssoma-setting button:focus-visible { outline:2px solid var(--c-brand-text); outline-offset:3px; }
.ssoma-setting button:disabled { opacity:.65; cursor:wait; }
.ssoma-setting__switch { width:36px; padding:3px; border-radius:20px; background:var(--c-muted); }
.ssoma-setting__switch > span { display:block; width:14px; height:14px; border-radius:50%; background:#fff; }
.ssoma-setting__switch.is-on { background:var(--c-brand-text); }
.ssoma-setting__switch.is-on > span { transform:translateX(16px); }
.ssoma-setting .ssoma-setting__scope { grid-column:1/-1; display:flex; gap:9px; padding-top:16px; border-top:1px solid var(--c-border); font-size:12px; }
.ssoma-setting__scope svg { flex:none; margin-top:2px; color:var(--c-brand-text); }
.ssoma-setting .ssoma-setting__message { grid-column:1/-1; color:var(--c-brand-text); font-weight:600; }
.ssoma-setting .ssoma-setting__error { grid-column:1/-1; color:var(--danger-fg); }
@media(max-width:680px) { .ssoma-setting { grid-template-columns:1fr; padding:18px; } .ssoma-setting__control { flex-direction:row; justify-content:space-between; align-items:center; } }
@media(max-width:360px) { .ssoma-setting__heading { gap:10px; } .ssoma-setting__icon { width:36px; height:40px; } .ssoma-setting h2 { font-size:17px; } }
</style>

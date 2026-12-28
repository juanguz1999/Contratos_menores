<script setup>
import { ArrowRight, Download, Files, ClipboardCheck, FolderOpen, ShieldCheck } from '@lucide/vue';
const props = defineProps({ state: { type: Object, required: true } });
const loginUrl = props.state.next ? `/auth/login?${new URLSearchParams({ next: props.state.next })}` : '/auth/login';
function noticeClass(level) { return { error: 'danger', warning: 'warning', info: 'info' }[level] || 'success'; }
</script>

<template>
  <div class="signin-shell">
    <section class="signin-brand" aria-labelledby="signin-title">
      <div class="signin-brand-name"><img :src="'/static/img/logo-amsac-blanco.png'" alt="AMSAC" width="54" height="54"><span>Activos Mineros S.A.C.<small>PLATAFORMA INSTITUCIONAL</small></span></div>
      <div class="signin-intro"><span class="signin-eyebrow">GESTIÓN DE CONTRATACIONES</span><h1 id="signin-title">Contratos<br><span>Menores</span></h1><p>Documentos, expedientes y aprobaciones.<br>Todo en un mismo lugar.</p></div>
      <div class="signin-features" aria-label="Módulos de la plataforma"><span><Files :size="18" aria-hidden="true" />TDR / EETT</span><span><FolderOpen :size="18" aria-hidden="true" />Expedientes</span><span><ClipboardCheck :size="18" aria-hidden="true" />Aprobaciones</span></div>
      <div class="signin-brand-footer">AMSAC <span>Contratos Menores</span></div>
    </section>
    <section class="signin-access" aria-labelledby="signin-access-title">
      <div class="signin-access-heading"><span class="signin-access-icon"><ShieldCheck :size="24" aria-hidden="true" /></span><span class="signin-eyebrow">ACCESO CORPORATIVO</span><h2 id="signin-access-title">Bienvenido</h2><p>Ingrese con su cuenta de AMSAC.</p></div>
      <div class="signin-notices" v-if="state.flashes?.length || state.error">
        <div v-for="(item, index) in state.flashes" :key="index" class="notice" :class="noticeClass(item.level)" :role="['error', 'warning'].includes(item.level) ? 'alert' : 'status'">{{ item.message }}</div>
        <div v-if="state.error" class="notice warning" role="alert"><div>{{ state.error }}<div v-if="state.supportCode" class="login-detail">Código para soporte: <b>{{ state.supportCode }}</b></div></div></div>
      </div>
      <a :href="loginUrl" class="signin-microsoft"><svg viewBox="0 0 21 21" width="21" height="21" aria-hidden="true"><path fill="#f25022" d="M1 1h9v9H1z"/><path fill="#00a4ef" d="M1 11h9v9H1z"/><path fill="#7fba00" d="M11 1h9v9h-9z"/><path fill="#ffb900" d="M11 11h9v9h-9z"/></svg><span>Ingresar con Microsoft 365</span><ArrowRight :size="18" aria-hidden="true" /></a>
      <div class="signin-account"><span>Cuenta institucional</span><strong>@amsac.pe</strong></div>
      <div class="signin-install"><Download :size="18" aria-hidden="true" /><div><strong>Su espacio de trabajo, a mano</strong><span>Acceda desde el escritorio o su celular.</span></div><button type="button" class="pwa-install" data-pwa-install>Instalar</button></div>
      <p class="signin-footnote"><ShieldCheck :size="15" aria-hidden="true" /><span>La autenticación se realiza con Microsoft.</span></p>
    </section>
  </div>
</template>

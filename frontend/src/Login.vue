<script setup>
const props = defineProps({ state: { type: Object, required: true } });
const loginUrl = props.state.next ? `/auth/login?${new URLSearchParams({ next: props.state.next })}` : '/auth/login';
function noticeClass(level) { return { error: 'danger', warning: 'warning', info: 'info' }[level] || 'success'; }
</script>

<template>
  <div class="loginbox"><img :src="'/static/img/logo-amsac.png'" alt="AMSAC" class="login-logo"><span class="eyebrow">Sistema integrado de AMSAC</span><h1>Contratos Menores</h1><p>Gestión de expedientes electrónicos y evaluación de contrataciones menores.</p>
    <div v-for="(item, index) in state.flashes" :key="index" class="notice" :class="noticeClass(item.level)" :role="['error', 'warning'].includes(item.level) ? 'alert' : 'status'"><div>{{ item.message }}</div></div>
    <div v-if="state.error" class="notice warning" role="alert"><div>{{ state.error }}<div v-if="state.supportCode" class="login-detail">Código para soporte: <b>{{ state.supportCode }}</b></div></div></div>
    <a :href="loginUrl" class="btn btn-ms"><span class="ms-logo-box" aria-hidden="true"><svg class="ms-logo" viewBox="0 0 21 21" xmlns="http://www.w3.org/2000/svg"><path fill="#f25022" d="M1 1h9v9H1z"/><path fill="#00a4ef" d="M1 11h9v9H1z"/><path fill="#7fba00" d="M11 1h9v9h-9z"/><path fill="#ffb900" d="M11 11h9v9h-9z"/></svg></span>Ingresar con Microsoft 365</a>
    <button type="button" class="btn ghost pwa-install login-install" data-pwa-install>Instalar en este dispositivo</button>
    <small class="login-footer"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><use :href="'/static/vendor/lucide/icons.svg#lucide-lock-keyhole'"/></svg>Utilice su cuenta corporativa <b>@amsac.pe</b> para acceder de forma segura al sistema de Contratos Menores.</small>
  </div>
</template>


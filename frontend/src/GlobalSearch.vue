<script setup>
import { ref } from 'vue';

defineProps({ compact: { type: Boolean, default: false }, placement: { type: String, default: '' } });
const query = ref('');

function submit() {
  const params = new URLSearchParams({ q: query.value.trim(), anio: 'todos' });
  window.location.assign(`/expedientes?${params}`);
}
</script>

<template>
  <form class="global-search" :class="placement" role="search" action="/expedientes" method="get" data-tour="buscador" @submit.prevent="submit">
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><use :href="'/static/vendor/lucide/icons.svg#lucide-search'" /></svg>
    <input v-model="query" type="search" name="q" placeholder="Buscar expediente…" title="Código, N.° de requerimiento, objeto o área" aria-label="Buscar expediente por código, requerimiento, objeto o área" :autocomplete="compact ? 'off' : 'on'">
    <input type="hidden" name="anio" value="todos">
  </form>
</template>

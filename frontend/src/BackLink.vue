<script setup>
import Button from 'primevue/button';
import { ArrowLeft } from '@lucide/vue';

defineProps({ href: { type: String, required: true }, label: { type: String, required: true }, onDark: { type: Boolean, default: false } });
</script>

<template>
  <Button as="a" :href="href" severity="secondary" outlined class="ds-back-button" :class="{ 'ds-back-button--on-dark': onDark }">
    <ArrowLeft :size="17" :stroke-width="2" aria-hidden="true" />
    <span>{{ label }}</span>
  </Button>
</template>

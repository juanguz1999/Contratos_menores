<script setup>
import TdrWorkspace from './TdrWorkspace.vue';
import TdrUpload from './TdrUpload.vue';
defineProps({ state: { type: Object, required: true } });
</script>

<template>
  <TdrUpload v-if="state.uploadOnly" :state="state" />
  <TdrWorkspace v-else :state="state" />
</template>

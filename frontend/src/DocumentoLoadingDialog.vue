<script setup>
import Dialog from 'primevue/dialog';
import ProgressBar from 'primevue/progressbar';

defineProps({ visible: Boolean, title: { type: String, required: true } });
</script>

<template>
  <Dialog :visible="visible" modal :header="title" :closable="false" :close-on-escape="false"
    :dismissable-mask="false" :draggable="false" :style="{ width: 'min(440px, 94vw)' }">
    <div role="status" aria-live="polite" aria-atomic="true" aria-busy="true">
      <p>Estamos procesando su solicitud. Espere a que termine para continuar.</p>
      <ProgressBar mode="indeterminate" :show-value="false" :aria-label="title" />
    </div>
  </Dialog>
</template>

<script setup>
import { onBeforeUnmount, ref } from 'vue';
import Button from 'primevue/button';
import { ExternalLink, Maximize2, Minimize2 } from '@lucide/vue';

defineProps({ document: { type: Object, required: true } });
const expanded = ref(false);
function toggle() { expanded.value = !expanded.value; }
function onKeydown(event) {
  if (event.key === 'Escape' && expanded.value) {
    event.stopImmediatePropagation();
    event.preventDefault();
    expanded.value = false;
  }
}
document.addEventListener('keydown', onKeydown, true);
onBeforeUnmount(() => document.removeEventListener('keydown', onKeydown, true));
</script>

<template>
  <div class="firmas-pdf-reader dv-pdf-visor" :class="{ 'is-expanded': expanded }">
    <div class="firmas-pdf-reader__bar dv-pdf-barra"><strong>{{ document.label }}</strong><div>
      <Button type="button" severity="secondary" outlined size="small" @click="toggle"><Minimize2 v-if="expanded" :size="15" /><Maximize2 v-else :size="15" /> {{ expanded ? 'Cerrar visor' : 'Ampliar visor' }}</Button>
      <Button as="a" :href="document.url" target="_blank" rel="noopener" severity="secondary" outlined size="small"><ExternalLink :size="15" /> Abrir PDF</Button>
    </div></div>
    <iframe :key="document.url" :src="`${document.url}#toolbar=1&navpanes=0`" class="firmas-frame" :title="`PDF ${document.label}`" loading="lazy" />
    <p class="firmas-pdf-reader__mobile"><Button as="a" :href="document.url" target="_blank" rel="noopener"><ExternalLink :size="15" /> Abrir {{ document.label }} en PDF</Button></p>
  </div>
</template>

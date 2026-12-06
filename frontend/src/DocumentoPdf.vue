<script setup>
import { computed, onBeforeUnmount, ref } from 'vue';
import Button from 'primevue/button';
import { ExternalLink, Maximize2, Minimize2 } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const files = computed(() => [
  { name: props.state.type === 'TDR' ? 'Términos de referencia' : 'Especificaciones técnicas', url: props.state.pdf },
  ...(props.state.providerPdf ? [{ name: 'Propuestos o referidos', url: props.state.providerPdf }] : []),
  ...(props.state.extraPdf ? [{ name: 'Documento adicional', url: props.state.extraPdf }] : []),
]);
const selected = ref(0);
const expanded = ref(false);
const current = computed(() => files.value[selected.value] || files.value[0]);
function choose(index) { selected.value = index; }
function toggle() {
  expanded.value = !expanded.value;
  document.body.classList.toggle('dv-pdf-open', expanded.value);
  window.dispatchEvent(new Event('pdfviewerresize'));
}
function onKeydown(event) { if (event.key === 'Escape' && expanded.value) toggle(); }
document.addEventListener('keydown', onKeydown);
onBeforeUnmount(() => { document.removeEventListener('keydown', onKeydown); document.body.classList.remove('dv-pdf-open'); });
</script>

<template>
  <section id="documentos-version" class="dv-archivos dv-pdf-card" aria-labelledby="dv-archivos-titulo">
    <div class="dv-section-heading"><span class="dv-eyebrow">DOCUMENTOS DE ESTA VERSIÓN</span><h2 id="dv-archivos-titulo">Vista previa</h2><p>Consulte el archivo antes de continuar con el proceso.</p></div>
    <div class="dv-pdf-tabs" role="group" aria-label="Seleccione el documento">
      <Button v-for="(file, index) in files" :key="file.url" type="button" :label="file.name" :outlined="selected !== index" size="small" data-pdf-tab :data-pdf-url="file.url" :aria-pressed="selected === index" @click="choose(index)" />
    </div>
    <div class="dv-pdf-visor" :class="{ 'dv-pdf-expanded': expanded }" data-pdf-visor>
      <div class="dv-pdf-barra"><strong>{{ current.name }}</strong><div><Button type="button" severity="secondary" outlined size="small" @click="toggle"><Minimize2 v-if="expanded" :size="15" /><Maximize2 v-else :size="15" /> {{ expanded ? 'Cerrar visor' : 'Ampliar visor' }}</Button><Button as="a" :href="current.url" target="_blank" rel="noopener" severity="secondary" outlined size="small"><ExternalLink :size="15" /> Abrir PDF</Button></div></div>
      <iframe :src="`${current.url}#toolbar=1&navpanes=0`" :title="`PDF ${current.name} ${state.code}`" loading="lazy" />
      <div class="dv-pdf-mobile" data-pdf-mobile><div class="dv-pdf-mobile-tools"><button type="button" class="btn ghost sm" data-pdf-prev aria-label="Página anterior">Anterior</button><span data-pdf-pages aria-live="polite">Cargando PDF…</span><button type="button" class="btn ghost sm" data-pdf-next aria-label="Página siguiente">Siguiente</button></div><div class="dv-pdf-mobile-page"><canvas data-pdf-canvas role="img" aria-label="Página del documento PDF" /></div><div class="dv-pdf-mobile-zoom"><button type="button" class="btn ghost sm" data-pdf-less aria-label="Reducir">−</button><button type="button" class="btn ghost sm" data-pdf-fit>Ajustar al ancho</button><button type="button" class="btn ghost sm" data-pdf-more aria-label="Ampliar">+</button></div><p data-pdf-error hidden>No se pudo mostrar el PDF aquí. Ábralo en otra pestaña.</p></div>
    </div>
  </section>
</template>

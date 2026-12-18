<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import Button from 'primevue/button';
import { ChevronDown, ExternalLink, FileText } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const opened = ref(null);
const optionalCount = computed(() => Number(Boolean(props.state.providerPdf)) + Number(Boolean(props.state.extraPdf)));
const files = computed(() => [
  { title: props.state.type === 'TDR' ? 'Términos de referencia' : 'Especificaciones técnicas', description: 'Documento principal firmado · PDF', url: props.state.pdf },
  { title: 'Formato de proveedores propuestos', description: props.state.providerPdf ? (props.state.providerSigned ? 'Documento opcional firmado · PDF' : 'Documento opcional adjunto · PDF') : 'Documento opcional · No presentado', url: props.state.providerPdf },
  { title: 'Informe de sustento', description: props.state.extraPdf ? 'Documento opcional adjunto · PDF' : 'Documento opcional · No presentado', url: props.state.extraPdf },
]);
function toggle(index) { opened.value = opened.value === index ? null : index; }
function onNavigate(event) {
  if (event.detail?.href === '#documento-consulta' && files.value.length) opened.value = 0;
}
onMounted(() => {
  if (location.hash === '#documento-consulta' && files.value.length) opened.value = 0;
  window.addEventListener('documento:navigate', onNavigate);
});
onBeforeUnmount(() => window.removeEventListener('documento:navigate', onNavigate));
</script>

<template>
  <section id="documento-consulta" class="card dv-final-files" aria-labelledby="dv-final-files-title">
    <div class="dv-final-files__heading">
      <div><span class="dv-final-files__eyebrow">{{ state.linked ? 'EXPEDIENTE GENERADO' : 'DOCUMENTOS OPCIONALES' }}</span><h2 id="dv-final-files-title">{{ state.linked ? 'Documentos del expediente' : 'Documentos opcionales confirmados' }}</h2><p>Consulte el documento principal y los anexos presentados.</p></div>
      <span class="dv-final-files__status">{{ optionalCount }} de 2 opcionales presentados</span>
    </div>
    <div id="documentos-version" class="dv-final-files__list">
      <article v-for="(file, index) in files" :key="index" class="dv-final-files__document" :class="{ 'is-open': opened === index, 'is-missing': !file.url }">
        <Button v-if="file.url" type="button" severity="secondary" outlined class="dv-final-files__item" :aria-expanded="opened === index" :aria-controls="`dv-file-preview-${index}`" @click="toggle(index)">
          <span class="dv-final-files__icon" aria-hidden="true"><FileText :size="18" /></span>
          <span class="dv-final-files__copy"><strong>{{ file.title }}</strong><small>{{ file.description }}</small></span>
          <span class="dv-final-files__action">Ver previsualización <ChevronDown :size="14" aria-hidden="true" /></span>
        </Button>
        <div v-else class="dv-final-files__item dv-final-files__item--missing"><span class="dv-final-files__icon" aria-hidden="true"><FileText :size="18" /></span><span class="dv-final-files__copy"><strong>{{ file.title }}</strong><small>{{ file.description }}</small></span><span class="dv-final-files__missing-label">Opcional</span></div>
        <div v-if="opened === index" :id="`dv-file-preview-${index}`" class="dv-final-files__preview">
          <div class="dv-final-files__preview-bar"><strong>{{ file.title }}</strong><Button as="a" :href="file.url" target="_blank" rel="noopener" severity="secondary" text size="small"><ExternalLink :size="14" /> Abrir PDF</Button></div>
          <iframe :src="`${file.url}#toolbar=1&navpanes=0`" :title="`Previsualización de ${file.title}`" loading="lazy" />
        </div>
      </article>
    </div>
  </section>
</template>

<style scoped>
.dv-final-files__heading {
  padding: clamp(14px, 2vw, 22px);
  border-radius: 12px;
  background: var(--c-surface-2);
  color: var(--c-text);
}
.dv-final-files__heading :is(h2, p, .dv-eyebrow, .dv-final-files__eyebrow) { color: var(--c-text); }
</style>

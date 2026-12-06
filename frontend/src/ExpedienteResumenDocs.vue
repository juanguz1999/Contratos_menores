<script setup>
import { computed, nextTick, onMounted, ref } from 'vue';
import Button from 'primevue/button';
import { ExternalLink, Maximize2, FileText, CircleCheck, CircleMinus } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const documents = props.state.documents || [];
const activeKey = ref(documents.find(item => item.url)?.key || '');
const active = computed(() => documents.find(item => item.key === activeKey.value && item.url));
const viewer = ref(null);
function select(item) {
  if (item.url) activeKey.value = item.key;
}

async function fullscreen() {
  if (viewer.value?.requestFullscreen) await viewer.value.requestFullscreen();
  else if (active.value) window.open(active.value.url, '_blank', 'noopener');
}

onMounted(async () => {
  await nextTick();
  if (active.value) import(/* @vite-ignore */ props.state.mobileScript);
});

</script>

<template>
  <section class="card card-detail exp-docs-vista exp-docs-vue" :id="state.sectionId" data-tour="exp-documentos">
    <span v-if="state.annexAnchor" id="anexos-aprobacion" />
    <div class="cardhead">
      <div><span class="eyebrow">DOCUMENTOS DEL EXPEDIENTE</span><h3>Documentos del requerimiento</h3><p>Seleccione un archivo para revisarlo sin salir del expediente.</p></div>
      <span class="doc-badge" :class="state.type.toLowerCase()">{{ state.type === 'DOCUMENTO_TECNICO' ? 'DOC. TÉCNICO' : state.type }}</span>
    </div>
    <div class="exp-docs-vue__list" role="group" aria-label="Documentos disponibles">
      <button v-for="item in documents" :key="item.key" type="button" class="exp-docs-vue__item" :class="{ 'is-active': activeKey === item.key, 'is-missing': !item.url }" :disabled="!item.url" :aria-pressed="activeKey === item.key && !!item.url" :data-pdf-tab="item.url ? '' : undefined" :data-pdf-url="item.url || undefined" :data-pdf-title="item.title" @click="select(item)">
        <span class="exp-docs-vue__icon"><CircleCheck v-if="item.url" :size="17" /><CircleMinus v-else :size="17" /></span>
        <span class="exp-docs-vue__copy"><strong>{{ item.title }}</strong><small>{{ item.url ? item.help : item.required ? 'Pendiente de adjuntar' : 'No adjuntado · opcional' }}</small></span>
      </button>
    </div>
    <div v-if="active" ref="viewer" class="dv-pdf-visor exp-docs-vue__viewer" data-pdf-visor>
      <div class="dv-pdf-barra"><strong data-pdf-heading><FileText :size="17" aria-hidden="true" /> {{ active.title }}</strong><div><Button type="button" severity="secondary" outlined size="small" @click="fullscreen"><Maximize2 :size="15" aria-hidden="true" /> Ampliar</Button><a class="p-button p-component p-button-outlined p-button-secondary p-button-sm" data-pdf-open :href="active.url" target="_blank" rel="noopener"><ExternalLink :size="15" aria-hidden="true" /> Abrir PDF</a></div></div>
      <iframe :src="`${active.url}#toolbar=1&navpanes=0`" :title="`PDF ${active.title}`" loading="lazy" />
      <div class="dv-pdf-mobile" data-pdf-mobile><div class="dv-pdf-mobile-tools"><button type="button" class="btn ghost sm" data-pdf-prev aria-label="Página anterior">Anterior</button><span data-pdf-pages aria-live="polite">Cargando PDF…</span><button type="button" class="btn ghost sm" data-pdf-next aria-label="Página siguiente">Siguiente</button></div><div class="dv-pdf-mobile-page"><canvas data-pdf-canvas role="img" aria-label="Página del documento PDF" /></div><div class="dv-pdf-mobile-zoom"><button type="button" class="btn ghost sm" data-pdf-less aria-label="Reducir">−</button><button type="button" class="btn ghost sm" data-pdf-fit>Ajustar al ancho</button><button type="button" class="btn ghost sm" data-pdf-more aria-label="Ampliar">+</button></div><p data-pdf-error hidden>No se pudo mostrar el PDF aquí. Ábralo en otra pestaña.</p></div>
    </div>
    <div v-else class="exp-docs-vue__empty"><FileText :size="24" aria-hidden="true" /><strong>Aún no hay documentos para consultar</strong><p>Los archivos aparecerán aquí cuando se adjunten al expediente.</p></div>
    <p v-if="state.signedUrl" class="hint-text exp-firma-validacion">Firma del {{ state.type === 'DOCUMENTO_TECNICO' ? 'documento' : state.type }}: <a :href="state.signedUrl">ver validación</a></p>
  </section>
</template>

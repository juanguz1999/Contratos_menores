<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue';
import Button from 'primevue/button';
import { FileText } from '@lucide/vue';
import DocumentoPdf from './DocumentoPdf.vue';
import DocumentoData from './DocumentoData.vue';

const props = defineProps({ state: { type: Object, required: true } });
const open = ref(Boolean(props.state.dataState?.canReview));
const mounted = ref(false);
async function toggle() {
  open.value = !open.value;
  if (open.value && !mounted.value) {
    mounted.value = true;
    await nextTick();
    if (props.state.mobileScript) import(/* @vite-ignore */ props.state.mobileScript);
  }
}
function onNavigate(event) {
  if (event.detail?.href === '#documento-consulta' && !open.value) toggle();
}
onMounted(async () => {
  if (open.value && !mounted.value) {
    mounted.value = true;
    await nextTick();
    if (props.state.mobileScript) import(/* @vite-ignore */ props.state.mobileScript);
  }
  if (location.hash === '#documento-consulta' && !open.value) toggle();
  window.addEventListener('documento:navigate', onNavigate);
});
onBeforeUnmount(() => window.removeEventListener('documento:navigate', onNavigate));
</script>

<template>
  <section id="documento-consulta" class="dv-consulta-disclosure dv-consulta-vue">
    <Button type="button" severity="secondary" text class="dv-consulta-vue__toggle" :aria-expanded="open" aria-controls="dv-consulta-vue-body" @click="toggle"><span class="dv-consulta-disclosure__icon" aria-hidden="true"><FileText :size="19" /></span><span><strong>Consultar documento</strong><small>{{ state.manualWord ? 'Consulte el PDF generado desde el Word editado.' : 'Abra el PDF o revise los apartados de esta versión.' }}</small></span><span class="dv-consulta-disclosure__action">{{ open ? 'Cerrar consulta' : 'Abrir consulta' }}</span></Button>
    <div v-if="mounted" v-show="open" id="dv-consulta-vue-body"><div v-if="state.manualWord || state.dataState.canReview" class="dv-consulta-intro"><strong>{{ state.manualWord ? 'Versión editada en Word' : '1. Lea el documento' }}</strong><span v-if="state.manualWord">Esta versión se editó en Word. Para solicitar un cambio, indique la página o el título del apartado en su observación.</span><span v-else>Revise el PDF y los apartados registrados. Si encuentra un dato que corregir, use “Observar” junto al campo.</span></div><div class="dv-reading-grid" :class="{ 'dv-reading-grid--pdf': state.manualWord }"><DocumentoPdf :state="state.pdfState" /><DocumentoData v-if="!state.manualWord" :state="state.dataState" /></div><div v-if="state.dataState.canReview" class="dv-consulta-next"><span>¿Terminó de comprobar esta versión?</span><a class="btn" href="#revision-documento">Registrar mi decisión</a></div></div>
  </section>
</template>

<style scoped>
#dv-consulta-vue-body > .dv-reading-grid--pdf { grid-template-columns: minmax(0, 1fr); }
.dv-consulta-vue__toggle.p-button { background: var(--c-surface-2); color: var(--c-text); }
.dv-consulta-vue__toggle.p-button:is(:hover, :focus-visible) { background: var(--c-hover); }
.dv-consulta-vue__toggle :is(strong, small) { color: var(--c-text); }
.dv-consulta-intro,.dv-consulta-next{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:16px 20px;border-top:1px solid var(--c-border)}
.dv-consulta-intro{display:grid;justify-content:start;background:var(--success-bg)}
.dv-consulta-intro strong{color:var(--c-brand-text)}
.dv-consulta-intro span,.dv-consulta-next span{color:var(--c-muted);font-size:13px;line-height:1.5}
#dv-consulta-vue-body>.dv-reading-grid{padding:20px;border-top:1px solid var(--c-border)}
@media(min-width:1061px){
  #dv-consulta-vue-body>.dv-reading-grid{align-items:stretch}
  #dv-consulta-vue-body>.dv-reading-grid :deep(.dv-pdf-card),
  #dv-consulta-vue-body>.dv-reading-grid :deep(.dv-reader){height:clamp(680px,82vh,900px);min-height:0}
  #dv-consulta-vue-body>.dv-reading-grid :deep(.dv-pdf-card){display:flex;flex-direction:column}
  #dv-consulta-vue-body>.dv-reading-grid :deep(.dv-pdf-visor:not(.dv-pdf-expanded)){flex:1;height:auto;min-height:0}
  #dv-consulta-vue-body>.dv-reading-grid :deep(.dv-reader__sections){flex:1;max-height:none;min-height:0}
}
@media(max-width:600px){#dv-consulta-vue-body>.dv-reading-grid{padding:12px}}
@media(max-width:600px){.dv-consulta-next{align-items:stretch;flex-direction:column}.dv-consulta-next .btn{text-align:center}}
</style>

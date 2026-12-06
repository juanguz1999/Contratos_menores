import { createApp } from 'vue';
import PrimeVue from 'primevue/config';
import { primeVueOptions } from './theme';
import DocumentoDetalleOverview from './DocumentoDetalleOverview.vue';
import DocumentoConsulta from './DocumentoConsulta.vue';
import DocumentoFinalFiles from './DocumentoFinalFiles.vue';
import DocumentoRevision from './DocumentoRevision.vue';
import DocumentoFirmas from './DocumentoFirmas.vue';
import DocumentoHistorial from './DocumentoHistorial.vue';
import DocumentoVincular from './DocumentoVincular.vue';
import DocumentoSeguimientoHeading from './DocumentoSeguimientoHeading.vue';
import DocumentoOpcionales from './DocumentoOpcionales.vue';
import DocumentoAcciones from './DocumentoAcciones.vue';

const root = document.getElementById('documento-detalle-vue');
if (root) {
  createApp(DocumentoDetalleOverview, { state: JSON.parse(root.dataset.state || '{}') })
    .use(PrimeVue, primeVueOptions)
    .mount(root);
  root.closest('.dv-documento')?.classList.add('dv-vue-ready');
}
const finalFilesRoot = document.getElementById('documento-final-files-vue');
if (finalFilesRoot) {
  createApp(DocumentoFinalFiles, { state: JSON.parse(finalFilesRoot.dataset.state || '{}') })
    .use(PrimeVue, primeVueOptions)
    .mount(finalFilesRoot);
}
const trackingHeadingRoot = document.getElementById('documento-seguimiento-heading-vue');
if (trackingHeadingRoot) createApp(DocumentoSeguimientoHeading).mount(trackingHeadingRoot);
for (const [id, component] of [['documento-revision-vue', DocumentoRevision], ['documento-firmas-vue', DocumentoFirmas], ['documento-historial-vue', DocumentoHistorial], ['documento-vincular-vue', DocumentoVincular], ['documento-opcionales-vue', DocumentoOpcionales], ['documento-consulta-vue', DocumentoConsulta], ['documento-acciones-vue', DocumentoAcciones]]) {
  const target = document.getElementById(id);
  if (target) createApp(component, { state: JSON.parse(target.dataset.state || '{}') })
    .use(PrimeVue, primeVueOptions)
    .mount(target);
}

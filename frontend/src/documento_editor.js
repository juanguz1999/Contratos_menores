import { createApp } from 'vue';
import PrimeVue from 'primevue/config';
import DocumentoEditor from './DocumentoEditor.vue';
import { primeVueOptions } from './theme';

const root = document.getElementById('documento-editor-vue');
const payload = document.getElementById('documento-editor-config');
if (root && payload) {
  const config = JSON.parse(payload.textContent);
  createApp(DocumentoEditor, { config }).use(PrimeVue, primeVueOptions).mount(root);
}

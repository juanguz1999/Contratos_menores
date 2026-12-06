import { createApp } from 'vue';
import MisExpedientes from './MisExpedientes.vue';

const root = document.getElementById('mx-vue-root');
const fallback = document.getElementById('mx-jinja-fallback');
if (root && fallback) {
  try {
    createApp(MisExpedientes, { state: JSON.parse(root.dataset.state || '{}') }).mount(root);
    root.hidden = false;
    fallback.hidden = true;
    fallback.style.display = 'none';
  } catch (error) {
    console.error('No se pudo cargar Mis expedientes en Vue.', error);
  }
}

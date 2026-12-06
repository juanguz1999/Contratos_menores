import { createApp } from 'vue';
import Avisos from './Avisos.vue';

const root = document.getElementById('ntf-vue-root');
const fallback = document.getElementById('ntf-jinja-fallback');
if (root && fallback) {
  try {
    createApp(Avisos, { state: JSON.parse(root.dataset.state || '{}') }).mount(root);
    root.hidden = false;
    fallback.hidden = true;
    fallback.style.display = 'none';
  } catch (error) {
    console.error('No se pudo cargar Avisos en Vue.', error);
  }
}

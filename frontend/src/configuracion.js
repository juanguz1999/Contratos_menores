import { createApp } from 'vue';
import Integraciones from './Integraciones.vue';

const root = document.getElementById('ig-vue-root');
const fallback = document.getElementById('ig-jinja-fallback');
if (root && fallback) {
  try {
    createApp(Integraciones, { state: JSON.parse(root.dataset.state || '{}') }).mount(root);
    root.hidden = false;
    fallback.hidden = true;
    fallback.style.display = 'none';
  } catch (error) {
    console.error('No se pudo cargar Integraciones en Vue.', error);
  }
}

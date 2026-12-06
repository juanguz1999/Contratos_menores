import { createApp } from 'vue';
import Aprobaciones from './Aprobaciones.vue';

const root = document.getElementById('ap-vue-root');
const fallback = document.getElementById('ap-jinja-fallback');
if (root && fallback) {
  try {
    createApp(Aprobaciones, { state: JSON.parse(root.dataset.state || '{}') }).mount(root);
    root.hidden = false;
    fallback.hidden = true;
    fallback.style.display = 'none';
  } catch (error) {
    console.error('No se pudo cargar Por aprobar en Vue.', error);
  }
}

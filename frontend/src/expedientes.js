import { createApp } from 'vue';
import Expedientes from './Expedientes.vue';

const root = document.getElementById('exp-vue-root');
if (root) {
  try {
    createApp(Expedientes, { state: JSON.parse(root.dataset.state || '{}') }).mount(root);
    root.removeAttribute('aria-busy');
  } catch (error) {
    console.error('No se pudo cargar Expedientes en Vue.', error);
    root.removeAttribute('aria-busy');
    root.textContent = 'No se pudieron cargar los expedientes. Actualice la página para intentar de nuevo.';
  }
}

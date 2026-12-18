import { createApp } from 'vue';
import Aprobaciones from './Aprobaciones.vue';

const root = document.getElementById('ap-vue-root');
if (root) {
  try {
    createApp(Aprobaciones, { state: JSON.parse(root.dataset.state || '{}') }).mount(root);
    root.removeAttribute('aria-busy');
  } catch (error) {
    console.error('No se pudo cargar Por aprobar en Vue.', error);
    root.removeAttribute('aria-busy');
    root.setAttribute('role', 'alert');
    root.textContent = 'No se pudo cargar la bandeja de aprobación. Actualice la página para volver a intentarlo.';
  }
}

import { createApp } from 'vue';
import DirectorioProveedores from './DirectorioProveedores.vue';

const root = document.getElementById('dp-vue-root');
if (root) {
  try {
    createApp(DirectorioProveedores, { state: JSON.parse(root.dataset.state || '{}') }).mount(root);
  } catch (error) {
    console.error('No se pudo cargar el Directorio en Vue.', error);
    root.textContent = 'No se pudo cargar el registro de proveedores. Actualice la página para intentarlo de nuevo.';
  }
}

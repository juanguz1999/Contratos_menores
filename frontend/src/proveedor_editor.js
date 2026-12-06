import { createApp } from 'vue';
import ProveedorEditor from './ProveedorEditor.vue';
import PrimeVue from 'primevue/config';
import { primeVueOptions } from './theme';

const root = document.getElementById('pe-vue-root');
const fallback = document.getElementById('pe-jinja-fallback');
if (root && fallback && root.dataset.state) {
  try {
    createApp(ProveedorEditor, { state: JSON.parse(root.dataset.state) }).use(PrimeVue, primeVueOptions).mount(root);
    root.hidden = false;
    fallback.hidden = true;
    fallback.style.display = 'none';
  } catch (error) {
    console.error('No se pudo cargar el formulario de proveedores en Vue.', error);
  }
}

import { createApp } from 'vue';
import PrimeVue from 'primevue/config';
import RequerimientosPage from './RequerimientosPage.vue';
import { primeVueOptions } from './theme';

const root = document.getElementById('rq-vue-root');
if (root) {
  try {
    const state = JSON.parse(root.dataset.state || '{}');
    const app = createApp(RequerimientosPage, { state });
    app.use(PrimeVue, primeVueOptions);
    app.mount(root);
  } catch (error) {
    console.error('No se pudo cargar la bandeja de requerimientos.', error);
  }
}

import { createApp } from 'vue';
import PrimeVue from 'primevue/config';
import RequerimientosSearch from './RequerimientosSearch.vue';
import { primeVueOptions } from './theme';

const root = document.getElementById('rq-vue-root');
if (root) {
  try {
    const options = JSON.parse(root.dataset.options || '{}');
    const app = createApp(RequerimientosSearch, { options });
    app.use(PrimeVue, primeVueOptions);
    app.mount(root);
  } catch (error) {
    console.error('No se pudieron cargar los filtros Vue.', error);
  }
}

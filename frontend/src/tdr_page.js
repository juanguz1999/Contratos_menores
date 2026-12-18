import { createApp } from 'vue';
import TdrPage from './TdrPage.vue';
import PrimeVue from 'primevue/config';
import { primeVueOptions } from './theme';
const root = document.getElementById('tdr-vue-root');
if (root) {
  try {
    const state = JSON.parse(root.dataset.state);
    const app = createApp(TdrPage, { state });
    app.use(PrimeVue, primeVueOptions);
    app.mount(root);
  } catch (error) {
    console.error('No se pudo mostrar la página TDR/EETT', error);
    root.innerHTML = '<p role="alert">No se pudo cargar la página. Actualice para intentarlo de nuevo.</p>';
  }
}

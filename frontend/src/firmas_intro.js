import { createApp } from 'vue';
import PrimeVue from 'primevue/config';
import { primeVueOptions } from './theme';
import FirmasIntro from './FirmasIntro.vue';

const root = document.getElementById('firmas-vue-root');
if (root) {
  try {
    createApp(FirmasIntro, { state: JSON.parse(root.dataset.state || '{}') }).use(PrimeVue, primeVueOptions).mount(root);
    root.removeAttribute('aria-busy');
  } catch (error) {
    console.error('No se pudo cargar la bandeja de firmas en Vue.', error);
    root.removeAttribute('aria-busy');
    root.textContent = 'No se pudo cargar la bandeja de firmas. Actualice la página para intentar de nuevo.';
  }
}

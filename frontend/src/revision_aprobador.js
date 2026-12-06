import { createApp } from 'vue';
import PrimeVue from 'primevue/config';
import { primeVueOptions } from './theme';
import RevisionAprobador from './RevisionAprobador.vue';

const root = document.getElementById('revision-aprobador-vue');
if (root) createApp(RevisionAprobador, { state: JSON.parse(root.dataset.state || '{}') })
  .use(PrimeVue, primeVueOptions)
  .mount(root);

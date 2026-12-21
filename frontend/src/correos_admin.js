import { createApp } from 'vue';
import PrimeVue from 'primevue/config';
import { primeVueOptions } from './theme';
import CorreosAdmin from './CorreosAdmin.vue';

const root = document.getElementById('correos-admin-vue');
if (root) createApp(CorreosAdmin, { state: JSON.parse(root.dataset.state || '{}') })
  .use(PrimeVue, primeVueOptions).mount(root);

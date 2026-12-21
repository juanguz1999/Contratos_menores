import { createApp } from 'vue';
import PrimeVue from 'primevue/config';
import { primeVueOptions } from './theme';
import PlantillasAdmin from './PlantillasAdmin.vue';

const root = document.getElementById('plantillas-admin-vue');
if (root) createApp(PlantillasAdmin, { state: JSON.parse(root.dataset.state || '[]') }).use(PrimeVue, primeVueOptions).mount(root);

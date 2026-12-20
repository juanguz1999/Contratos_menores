import { createApp } from 'vue';
import PrimeVue from 'primevue/config';
import { primeVueOptions } from './theme';
import FlujosHeading from './FlujosHeading.vue';
import AvisoSSOMASetting from './AvisoSSOMASetting.vue';

const root = document.getElementById('ssoma-config-vue');
if (root) {
  try {
    createApp(AvisoSSOMASetting, { state: JSON.parse(root.dataset.state) }).mount(root);
  } catch (error) {
    root.textContent = 'No se pudo cargar la configuración de avisos SSOMA. Actualice la página.';
  }
}

const heading = document.getElementById('flujos-heading-vue');
if (heading) createApp(FlujosHeading).use(PrimeVue, primeVueOptions).mount(heading);

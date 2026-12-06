import { createApp } from 'vue';
import TdrPage from './TdrPage.vue';
import PrimeVue from 'primevue/config';
import { primeVueOptions } from './theme';
const root = document.getElementById('tdr-vue-root');
if (root) {
  try {
    const app = createApp(TdrPage, { state: JSON.parse(root.dataset.state) });
    app.use(PrimeVue, primeVueOptions);
    app.mount(root);
    for (const url of [root.dataset.validationUrl, root.dataset.aiUrl]) {
      const script = document.createElement('script');
      script.src = url;
      script.async = false;
      document.body.appendChild(script);
    }
  } catch (error) {
    console.error('No se pudo mostrar la página TDR/EETT', error);
    root.innerHTML = '<p role="alert">No se pudo cargar la página. Actualice para intentarlo de nuevo.</p>';
  }
}

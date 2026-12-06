import { createApp } from 'vue';
import Dashboard from './Dashboard.vue';

const root = document.getElementById('mt-vue-root');
const fallback = document.getElementById('mt-jinja-fallback');
if (root && fallback && root.dataset.state) {
  try {
    createApp(Dashboard, { state: JSON.parse(root.dataset.state) }).mount(root);
    root.hidden = false;
    fallback.hidden = true;
    fallback.style.display = 'none';
  } catch (error) {
    console.error('No se pudo cargar Mi trabajo en Vue.', error);
  }
}

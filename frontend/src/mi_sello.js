import { createApp } from 'vue';
import MiSello from './MiSello.vue';

const root = document.getElementById('ms-vue-root');
if (root && root.dataset.state) {
  try {
    createApp(MiSello, { state: JSON.parse(root.dataset.state) }).mount(root);
  } catch (error) {
    console.error('No se pudo cargar Mi firma digital en Vue.', error);
  }
}

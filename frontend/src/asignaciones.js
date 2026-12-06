import { createApp } from 'vue';
import Asignaciones from './Asignaciones.vue';

const root = document.getElementById('asignaciones-vue');
if (root) createApp(Asignaciones, { state: JSON.parse(root.dataset.state) }).mount(root);

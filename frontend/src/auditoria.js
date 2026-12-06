import { createApp } from 'vue';
import Auditoria from './Auditoria.vue';

const root = document.getElementById('auditoria-vue');
if (root) createApp(Auditoria, { state: JSON.parse(root.dataset.state) }).mount(root);

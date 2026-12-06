import { createApp } from 'vue';
import Login from './Login.vue';

const root = document.getElementById('login-vue');
if (root) {
  createApp(Login, { state: JSON.parse(root.dataset.state) }).mount(root);
  const pwa = document.createElement('script');
  pwa.src = '/static/pwa.js';
  document.body.appendChild(pwa);
}

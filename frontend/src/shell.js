import { createApp } from 'vue';
import GlobalSearch from './GlobalSearch.vue';

document.querySelectorAll('[data-vue-global-search]').forEach((root) => {
  const fallback = root.nextElementSibling;
  try {
    createApp(GlobalSearch, { compact: root.dataset.compact === 'true', placement: root.dataset.placement }).mount(root);
    root.hidden = false;
    root.style.display = 'contents';
    if (fallback?.matches('.global-search')) {
      fallback.hidden = true;
      fallback.style.display = 'none';
    }
  } catch (error) {
    console.error('No se pudo cargar la búsqueda global en Vue.', error);
  }
});

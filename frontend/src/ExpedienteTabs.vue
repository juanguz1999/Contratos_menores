<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue';
import { Files, ClipboardCheck, UsersRound, ClipboardList, CircleCheck, Wallet, PackageCheck, LockKeyhole } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const active = ref(props.state.initial || 'resumen');
const icons = { resumen: Files, aprobacion: ClipboardCheck, proveedores: UsersRound, cotizacion: ClipboardList, seleccion: CircleCheck, ficha: Wallet, orden: PackageCheck };
const list = ref(null);

function activate(key, focus = false) {
  const panel = document.getElementById(`tab-${key}`);
  if (!panel?.matches('.tab-panel[data-tab]')) return false;
  active.value = key;
  document.querySelectorAll('.tab-panel[data-tab]').forEach(item => item.classList.toggle('activo', item === panel));
  nextTick(() => {
    const button = document.getElementById(`tabbtn-${key}`);
    button?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    if (focus) button?.focus();
    markOverflow();
  });
  return true;
}
function choose(key, focus = false) {
  if (!activate(key, focus)) return;
  history.replaceState(null, '', `#tab-${key}`);
  const nav = list.value?.closest('.exp-tabs');
  if (nav && window.scrollY > nav.getBoundingClientRect().top + window.scrollY - 8) window.scrollTo({ top: nav.getBoundingClientRect().top + window.scrollY - 8 });
}
function fromHash() {
  const id = decodeURIComponent(location.hash.slice(1));
  if (id.startsWith('tab-') && activate(id.slice(4))) return true;
  const target = id && document.getElementById(id);
  if (!target) return false;
  const panel = target.closest('.tab-panel[data-tab]');
  if (panel) activate(panel.dataset.tab);
  for (let node = target; node; node = node.parentElement) if (node.tagName === 'DETAILS') node.open = true;
  if (!target.classList.contains('tab-panel')) nextTick(() => target.scrollIntoView({ block: 'start' }));
  return true;
}
function onDocumentClick(event) {
  const target = event.target.closest('[data-ir-tab], .stepper .step[data-tab]');
  if (!target) return;
  event.preventDefault();
  choose(target.dataset.irTab || target.dataset.tab);
}
function onKeydown(event) {
  const current = props.state.tabs.findIndex(tab => `tabbtn-${tab.key}` === document.activeElement?.id);
  if (current < 0) return;
  const offset = { ArrowRight: 1, ArrowLeft: -1, Home: -current, End: props.state.tabs.length - current - 1 }[event.key];
  if (offset === undefined) return;
  event.preventDefault();
  const next = (current + offset + props.state.tabs.length) % props.state.tabs.length;
  choose(props.state.tabs[next].key, true);
}
function markOverflow() {
  if (!list.value) return;
  const max = list.value.scrollWidth - list.value.clientWidth;
  list.value.classList.toggle('hay-izq', list.value.scrollLeft > 2);
  list.value.classList.toggle('hay-der', max - list.value.scrollLeft > 2);
}
onMounted(() => {
  document.body.classList.add('pestanas-listas');
  // Las fichas de proveedores se montan después, desde otra raíz Vue.
  nextTick(() => {
    if (!fromHash()) activate(props.state.initial || 'resumen');
    markOverflow();
  });
  window.addEventListener('hashchange', fromHash);
  window.addEventListener('resize', markOverflow);
  document.addEventListener('click', onDocumentClick);
});
onBeforeUnmount(() => {
  window.removeEventListener('hashchange', fromHash);
  window.removeEventListener('resize', markOverflow);
  document.removeEventListener('click', onDocumentClick);
});
</script>

<template>
  <nav class="exp-tabs exp-tabs-vue" aria-label="Secciones del expediente" :data-tab-inicial="state.initial">
    <div ref="list" class="exp-tabs-lista" role="tablist" @scroll.passive="markOverflow" @keydown="onKeydown">
      <a v-for="tab in state.tabs" :id="`tabbtn-${tab.key}`" :key="tab.key" class="exp-tab" :class="{ bloqueada: tab.locked }" :href="`#tab-${tab.key}`" role="tab" :aria-controls="`tab-${tab.key}`" :aria-selected="active === tab.key" :tabindex="active === tab.key ? 0 : -1" :title="tab.locked ? 'Etapa aún no disponible' : undefined" :data-tab="tab.key" @click.prevent="choose(tab.key)"><component :is="icons[tab.key]" class="exp-tab-icono" :size="17" aria-hidden="true" /><span>{{ tab.label }}</span><LockKeyhole v-if="tab.locked" class="tab-candado" :size="14" aria-hidden="true" /><span v-if="tab.locked" class="sr-only">(etapa aún no disponible)</span><span v-if="tab.count" class="tab-contador">{{ tab.count }}</span><span v-if="tab.key === state.initial && !tab.locked" class="tab-punto" title="Etapa actual" aria-hidden="true" /></a>
    </div>
  </nav>
</template>

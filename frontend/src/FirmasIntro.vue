<script setup>
import { computed, nextTick, ref } from 'vue';
import PdfReader from './PdfReader.vue';

const props = defineProps({ state: { type: Object, required: true } });
const tab = ref('pending');
const active = ref(null);
const dialog = ref(null);
const list = computed(() => tab.value === 'pending' ? props.state.pending : props.state.signed);
const current = computed(() => list.value.find(item => item.key === active.value));
const tdrPending = computed(() => props.state.pendingTdr || []);
const pendingCount = computed(() => props.state.pending.length + tdrPending.value.length);

function chooseTab(next) { tab.value = next; }
async function open(item) {
  active.value = item.key;
  await nextTick();
  dialog.value?.showModal();
}
function close() { dialog.value?.close(); }
function keyTab(event) {
  if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
  event.preventDefault();
  const next = event.key === 'Home' ? 'pending' : event.key === 'End' ? 'signed' : tab.value === 'pending' ? 'signed' : 'pending';
  chooseTab(next);
  document.getElementById(next === 'pending' ? 'firmas-tab-pending' : 'firmas-tab-signed')?.focus();
}
</script>

<template>
  <div class="firmas-view">
    <header class="firmas-header card ds-view-hero">
      <div><span class="firmas-eyebrow">BANDEJA DE FIRMAS</span><h2>{{ pendingCount ? `${pendingCount} ${pendingCount === 1 ? 'documento pendiente' : 'documentos pendientes'}` : 'Sin firmas pendientes' }}</h2><p>Revise los documentos que necesitan su firma. Abra uno para ver el PDF y continuar.</p></div>
      <a href="/mi-sello" class="btn ghost">Personalizar mi sello</a>
    </header>
    <p v-if="!state.methods.length" class="notice warning" role="note">La firma digital aún no está configurada. Solicite al administrador que habilite el servicio.</p>
    <nav class="firmas-tabs" role="tablist" aria-label="Documentos por estado de firma" @keydown="keyTab">
      <button id="firmas-tab-pending" type="button" role="tab" :aria-selected="tab === 'pending'" :tabindex="tab === 'pending' ? 0 : -1" :class="{ active: tab === 'pending' }" @click="chooseTab('pending')">Pendientes de mi firma <b>{{ pendingCount }}</b></button>
      <button id="firmas-tab-signed" type="button" role="tab" :aria-selected="tab === 'signed'" :tabindex="tab === 'signed' ? 0 : -1" :class="{ active: tab === 'signed' }" @click="chooseTab('signed')">Firmados por mí <b>{{ state.signed.length }}</b></button>
    </nav>
    <div v-if="!list.length && !(tab === 'pending' && tdrPending.length)" class="firmas-empty card" role="tabpanel"><strong>{{ tab === 'pending' ? 'No tiene firmas pendientes' : 'Aún no hay documentos firmados por usted' }}</strong><p>{{ tab === 'pending' ? 'Cuando llegue su turno, el documento aparecerá aquí.' : 'Sus documentos firmados aparecerán en esta pestaña.' }}</p></div>
    <section v-if="tab === 'pending' && tdrPending.length" class="firmas-list" aria-label="TDR y EETT pendientes de firma">
      <article v-for="item in tdrPending" :key="item.id" class="firmas-row card">
        <div class="firmas-row-main"><span class="firmas-type">TDR/EETT</span><h3>{{ item.title }}</h3><p>{{ item.code }} <span v-if="item.area">{{ item.area }}</span></p></div>
        <div class="firmas-row-meta"><small>Le toca firmar como</small><strong>{{ item.role }}</strong></div>
        <a class="btn firmas-open btn-signature" :href="item.url">Revisar y firmar</a>
      </article>
    </section>
    <section v-if="list.length" class="firmas-list" role="tabpanel" :aria-labelledby="tab === 'pending' ? 'firmas-tab-pending' : 'firmas-tab-signed'" aria-label="Documentos de la bandeja">
      <article v-for="item in list" :key="item.key" class="firmas-row card">
        <div class="firmas-row-main"><span class="firmas-type">{{ item.title }}</span><h3>{{ item.object }}</h3><p>{{ item.code }}<span v-if="item.area"> · {{ item.area }}</span><span v-if="item.supplier"> · {{ item.supplier }}</span></p><a class="firmas-exp-link" :href="item.expedientUrl">Ver expediente ↗</a></div>
        <div class="firmas-row-meta"><small>{{ tab === 'pending' ? 'Le toca firmar como' : 'Documento firmado' }}</small><strong>{{ tab === 'pending' ? item.role : item.date }}</strong><span>{{ item.amount }}</span></div>
        <button type="button" class="btn firmas-open" :class="{ 'btn-signature': tab === 'pending' }" @click="open(item)">{{ tab === 'pending' ? 'Revisar y firmar' : 'Ver documento' }} →</button>
      </article>
    </section>

    <dialog ref="dialog" class="firmas-dialog" aria-labelledby="firmas-dialog-title" @close="active = null" @click="event => { if (event.target === dialog) close(); }">
      <template v-if="current">
        <header class="firmas-dialog-head"><div><span class="firmas-eyebrow">{{ tab === 'pending' ? 'REVISAR Y FIRMAR' : 'DOCUMENTO FIRMADO' }}</span><h2 id="firmas-dialog-title">{{ current.object }}</h2><p>{{ current.title }} · {{ current.code }}<span v-if="current.amount !== 'No disponible'"> · {{ current.amount }}</span></p></div><div class="firmas-dialog-actions"><a class="btn ghost" :href="current.expedientUrl">Ver expediente ↗</a><button type="button" class="firmas-close" aria-label="Cerrar revisión" @click="close">×</button></div></header>
        <div class="firmas-dialog-body"><section class="firmas-doc"><div class="firmas-section-title"><span class="firmas-step">1</span><div><h3>Revise el documento</h3><p>Compruebe el PDF antes de firmar.</p></div></div>
          <PdfReader :key="current.document.url" :document="current.document" />
        </section><aside class="firmas-action"><div class="firmas-section-title"><span class="firmas-step">2</span><div><h3>{{ tab === 'pending' ? 'Firme el documento' : 'Consulte las firmas' }}</h3><p>{{ tab === 'pending' ? `Le corresponde firmar como ${current.role}.` : 'Revise el avance del trámite.' }}</p></div></div>
          <template v-if="tab === 'pending'"><p class="firmas-action-note">Firme después de revisar este documento.</p><button v-for="method in state.methods" :key="method" type="button" class="btn firmas-sign-button" :data-firmar-url="current.signUrl" :data-metodo="method">Firmar con {{ method === 'firmaperu' ? 'Firma Perú' : 'ReFirma' }}</button><p v-if="!state.methods.length" class="firmas-action-note">Firma digital no disponible.</p></template>
          <details class="firmas-steps"><summary>Secuencia de firmas · {{ current.steps.filter(step => step.status === 'FIRMADA').length }} de {{ current.steps.length }}</summary><ol><li v-for="step in current.steps" :key="step.number" :class="{ complete: step.status === 'FIRMADA', current: step.current }"><b>{{ step.role }}</b><span>{{ step.status === 'FIRMADA' ? `Firmó ${step.person}${step.date ? ` · ${step.date}` : ''}` : step.current ? 'Le toca firmar' : 'Pendiente' }}</span></li></ol></details>
        </aside></div>
      </template>
    </dialog>
  </div>
</template>

<script setup>
import { computed, onMounted } from 'vue';
import Button from 'primevue/button';
import Tag from 'primevue/tag';
import { ArrowLeft, ArrowRight, FileText, History, PenLine } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const steps = ['Elaboración', 'Revisión', 'Firmas', 'Confirmar documentos opcionales', 'Generar expediente'];
const phase = computed(() => {
  const state = props.state;
  if (state.status === 'CONFORME') return state.annexesConfirmed ? 5 : 4;
  if (state.status === 'PENDIENTE_FIRMA') return 3;
  return state.status === 'PENDIENTE_VERIFICACION' ? 2 : 1;
});
const headline = computed(() => {
  const s = props.state;
  if (s.status === 'CONFORME' && s.candidate && s.canLink && !s.expedienteId) return 'Listo para generar expediente';
  return ({ CONFORME: 'Documento conforme', OBSERVADO: 'Atienda las observaciones', PENDIENTE_FIRMA: 'Pendiente de firma', PENDIENTE_VERIFICACION: 'En revisión técnica', BORRADOR: 'Continúe la elaboración' })[s.status] || s.statusLabel;
});
const guidance = computed(() => {
  const s = props.state;
  if (s.status === 'CONFORME') {
    if (s.expedienteId) return 'El documento ya forma parte de un expediente.';
    if (s.providerFile && !s.providerSigned) return 'Firme el documento de proveedores para avisar al analista.';
    if (!s.annexesConfirmed) return 'Confirme los documentos opcionales para continuar.';
    return s.candidate ? 'Confirme el requerimiento aprobado en SAFNET y continúe con el expediente.' : 'Compruebe en SAFNET si el requerimiento ya está inscrito y aprobado.';
  }
  return ({ OBSERVADO: 'Revise la observación y envíe una nueva versión.', PENDIENTE_FIRMA: 'Consulte el PDF antes de firmar.', PENDIENTE_VERIFICACION: 'Siga la revisión de cada especialidad.', BORRADOR: 'Guarde su avance y envíe el documento cuando esté listo.' })[s.status] || 'Consulte el estado y los documentos de esta versión.';
});
const action = computed(() => {
  const s = props.state;
  if (s.canEdit) return { label: s.status === 'OBSERVADO' ? 'Corregir documento' : 'Continuar elaboración', href: `/documentos-tecnicos/${s.id}/editar` };
  if (s.canReview) return { label: 'Leer documento', href: '#documento-consulta' };
  if (s.canSign) return { label: 'Ir a la firma', href: '#firma-tdr' };
  if (s.expedienteId) return { label: 'Abrir expediente', href: `/expedientes/${s.expedienteId}` };
  if (s.status === 'CONFORME' && s.canLink && s.annexesConfirmed && (!s.providerFile || s.providerSigned)) return { label: s.candidate ? 'Revisar y generar expediente' : 'Consultar requerimientos', href: s.hasCandidates ? '#dv-vincular-titulo' : '/requerimientos' };
  return null;
});
const priority = computed(() => {
  const s = props.state;
  if (s.expedienteId) return { title: 'Expediente vinculado', detail: 'Abra el expediente para continuar el proceso.' };
  if (s.status === 'CONFORME' && s.candidate && s.canLink) return { title: 'Requerimiento aprobado', detail: s.candidate.objeto, code: s.candidate.numero, score: 'Afinidad 100/100' };
  if (s.status === 'CONFORME' && s.canLink) return { title: 'Verifique el requerimiento en SAFNET', detail: 'No encontramos un requerimiento aprobado con el mismo nombre. Compruebe si ya está inscrito y aprobado.' };
  if (s.canReview) return { title: 'Revisión a su cargo', detail: 'Revise el documento y registre su decisión.' };
  if (s.canSign) return { title: 'Firma a su cargo', detail: 'Compruebe el PDF antes de firmar.' };
  return { title: 'Situación actual', detail: guidance.value };
});
const navigation = computed(() => [
  ...(props.state.hasTracking ? [{ label: 'Seguimiento', href: props.state.hasReviews ? '#documento-revision-vue' : '#seguimiento-documento', icon: PenLine }] : []),
  { label: 'Documento', href: props.state.status === 'PENDIENTE_FIRMA' ? '#documentos-version' : '#documento-consulta', icon: FileText },
  { label: 'Historial', href: '#historial-documento', icon: History },
]);
function navigate(event, href) {
  if (!href.startsWith('#')) return;
  const target = document.querySelector(href);
  if (!target) return;
  event.preventDefault();
  if (target.tagName === 'DETAILS') target.open = true;
  let disclosure = target.parentElement?.closest('details');
  while (disclosure) {
    disclosure.open = true;
    disclosure = disclosure.parentElement?.closest('details');
  }
  target.scrollIntoView({ behavior: 'smooth', block: 'start' });
  history.replaceState(null, '', href);
  window.dispatchEvent(new CustomEvent('documento:navigate', { detail: { href } }));
}
onMounted(() => {
  if (!location.hash) return;
  const target = document.getElementById(decodeURIComponent(location.hash.slice(1)));
  let disclosure = target?.parentElement?.closest('details');
  while (disclosure) {
    disclosure.open = true;
    disclosure = disclosure.parentElement?.closest('details');
  }
});
</script>

<template>
  <div class="dv-overview">
    <section class="dv-overview-main ds-view-hero" aria-label="Estado del documento">
      <div class="dv-overview-top">
        <Button as="a" href="/tdr-eett" severity="secondary" outlined size="small"><ArrowLeft :size="16" /> Volver a documentos</Button>
        <Tag :value="state.statusLabel" severity="contrast" rounded />
      </div>
      <div class="dv-overview-copy">
        <span class="dv-overview-kicker">{{ state.type }} · {{ state.code }}</span>
        <h2 class="dv-overview-title">{{ state.title || headline }}</h2>
        <p><strong>{{ headline }}.</strong> {{ guidance }}</p>
        <Button v-if="action" as="a" :href="action.href" @click="navigate($event, action.href)">{{ action.label }} <ArrowRight :size="17" /></Button>
      </div>
    </section>
    <section class="dv-overview-priority" aria-label="Información para continuar">
      <span class="dv-overview-priority__eyebrow">PARA CONTINUAR</span>
      <h3>{{ priority.title }}</h3>
      <strong v-if="priority.code" class="dv-overview-priority__code">{{ priority.code }} <span>{{ priority.score }}</span></strong>
      <p>{{ priority.detail }}</p>
    </section>
    <section class="dv-overview-facts" aria-label="Datos del documento">
      <div><span>Área usuaria</span><strong>{{ state.area || 'Sin registrar' }}</strong></div>
      <div><span>Elaborado por</span><strong>{{ state.author }}</strong></div>
    </section>
    <nav class="dv-overview-nav" aria-label="Secciones del documento"><a v-for="item in navigation" :key="item.href" :href="item.href" @click="navigate($event, item.href)"><component :is="item.icon" :size="17" />{{ item.label }}</a></nav>
    <section class="dv-overview-flow" aria-label="Etapas del documento">
      <h3>Avance del proceso</h3>
      <ol><li v-for="(step, index) in steps" :key="step" :class="{ current: index + 1 === phase && !state.expedienteId, done: index + 1 < phase || (index === 4 && state.expedienteId) }" :aria-current="index + 1 === phase && !state.expedienteId ? 'step' : undefined"><span>{{ index + 1 < phase || (index === 4 && state.expedienteId) ? '✓' : index + 1 }}</span><strong>{{ step }}</strong></li></ol>
    </section>
  </div>
</template>

<style scoped>
.dv-overview-title {
  font-size: clamp(17px, 1vw + 5px, 21px) !important;
  line-height: 1.35 !important;
  letter-spacing: -.01em !important;
  text-wrap: pretty !important;
  overflow-wrap: break-word;
}
@media (max-width: 760px) {
  .dv-overview-title { font-size: clamp(17px, 3.5vw, 20px) !important; }
  .dv-overview-copy { padding-top: 18px; }
}
@media (max-width: 480px) {
  .dv-overview-title { font-size: 17px !important; line-height: 1.4 !important; }
  .dv-overview-top { align-items: flex-start; flex-wrap: wrap; }
}
</style>

<script setup>
import { computed, onMounted } from 'vue';
import Button from 'primevue/button';
import Tag from 'primevue/tag';
import OrganizacionCreador from './OrganizacionCreador.vue';
import { ArrowLeft, ArrowRight, CircleCheck, FileText, History, PenLine } from '@lucide/vue';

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
  if (s.canSign) return { label: 'Ir a la firma', href: '#firma-tdr', signing: true };
  if (s.expedienteId) return { label: 'Abrir expediente', href: `/expedientes/${s.expedienteId}` };
  if (s.status === 'CONFORME' && s.canLink && s.annexesConfirmed && (!s.providerFile || s.providerSigned)) return { label: s.candidate ? 'Revisar y generar expediente' : 'Consultar requerimientos', href: s.hasCandidates ? '#dv-vincular-titulo' : '/requerimientos' };
  return null;
});
const priority = computed(() => {
  const s = props.state;
  if (s.expedienteId) return { title: 'Expediente generado', detail: 'El documento técnico ya está incorporado al expediente.' };
  if (s.status === 'CONFORME' && s.candidate && s.canLink) return { title: 'Requerimiento aprobado', detail: s.candidate.objeto, code: s.candidate.numero, score: 'Afinidad 100/100' };
  if (s.status === 'CONFORME' && s.canLink) return { title: 'Verifique el requerimiento en SAFNET', detail: 'No encontramos un requerimiento aprobado con el mismo nombre. Compruebe si ya está inscrito y aprobado.' };
  if (s.canReview) return { title: 'Revisión a su cargo', detail: 'Revise el documento y registre su decisión.' };
  if (s.canSign) return { title: 'Firma a su cargo', detail: 'Compruebe el PDF antes de firmar.' };
  return { title: 'Situación actual', detail: guidance.value };
});
const navigation = computed(() => [
  ...(props.state.hasTracking && !props.state.expedienteId ? [{ label: 'Seguimiento', href: props.state.hasReviews ? '#documento-revision-vue' : '#seguimiento-documento', icon: PenLine }] : []),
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
  <div class="dv-overview" :class="{ 'dv-overview--linked': state.expedienteId }">
    <section class="dv-overview-main ds-view-hero" aria-label="Estado del documento">
      <div class="dv-overview-top">
        <Button as="a" href="/tdr-eett" severity="secondary" outlined size="small"><ArrowLeft :size="16" /> Volver a documentos</Button>
        <Tag :value="state.statusLabel" severity="contrast" rounded />
      </div>
      <div class="dv-overview-copy">
        <span class="dv-overview-kicker">{{ state.type }} · {{ state.code }}</span>
        <h2 class="dv-overview-title">{{ state.title || headline }}</h2>
        <p><strong>{{ state.expedienteId ? 'Expediente generado' : headline }}.</strong> <template v-if="state.expedienteId || priority.detail !== guidance"> {{ guidance }}</template></p>
        <Button v-if="action" as="a" :href="action.href" :class="{ 'btn-signature': action.signing }" @click="navigate($event, action.href)">{{ action.label }} <ArrowRight :size="17" /></Button>
      </div>
    </section>
    <section v-if="!state.expedienteId" class="dv-overview-priority" aria-label="Información para continuar">
      <span class="dv-overview-priority__eyebrow">PARA CONTINUAR</span>
      <h3>{{ priority.title }}</h3>
      <strong v-if="priority.code" class="dv-overview-priority__code">{{ priority.code }} <span>{{ priority.score }}</span></strong>
      <p>{{ priority.detail }}</p>
    </section>
    <section v-if="!state.expedienteId" class="dv-overview-flow" aria-labelledby="avance-titulo">
      <header class="flow-heading">
        <h3 id="avance-titulo">Avance del proceso</h3>
        <strong>Etapa {{ phase }} de {{ steps.length }}</strong>
      </header>
      <ol>
        <li v-for="(step, index) in steps" :key="step"
            :class="{ current: index + 1 === phase, done: index + 1 < phase }"
            :aria-current="index + 1 === phase ? 'step' : undefined">
          <span aria-hidden="true"><CircleCheck v-if="index + 1 < phase" :size="18" />{{ index + 1 < phase ? '' : index + 1 }}</span>
          <div>
            <small>{{ index + 1 < phase ? 'Completada' : index + 1 === phase ? (state.status === 'OBSERVADO' ? 'Requiere corrección' : 'En curso') : index === phase ? 'Siguiente' : 'Pendiente' }}</small>
            <strong>{{ step }}</strong>
          </div>
        </li>
      </ol>
    </section>
    <section v-if="state.expedienteId" class="dv-overview-complete" aria-label="Proceso del documento completado">
      <div><CircleCheck :size="21" aria-hidden="true" /><strong>Revisión técnica conforme</strong></div>
      <div><CircleCheck :size="21" aria-hidden="true" /><strong>Firmas completadas</strong></div>
      <div><CircleCheck :size="21" aria-hidden="true" /><strong>Expediente generado</strong></div>
    </section>
    <section class="dv-overview-facts" aria-label="Datos del documento">
      <div><span>Área usuaria</span><strong>{{ state.area || 'Sin registrar' }}</strong></div>
    </section>
    <OrganizacionCreador class="dv-overview-creator" :creador="state.creador" />
    <nav v-if="!state.expedienteId" class="dv-overview-nav" aria-label="Secciones del documento"><a v-for="item in navigation" :key="item.href" :href="item.href" @click="navigate($event, item.href)"><component :is="item.icon" :size="17" />{{ item.label }}</a></nav>
  </div>
</template>

<style scoped>
.dv-overview-flow {
  background: #203e54;
  border-color: #203e54;
  padding: clamp(16px, 2vw, 26px);
}
.flow-heading {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 6px 16px;
  margin-bottom: 16px;
}
.flow-heading h3 { margin: 0; font-size: 20px; color: #fff; }
.flow-heading > strong { color: #deedf5; font-size: 13px; }
.dv-overview-flow li {
  background: #dae4eb;
  color: #243d50;
  border: 1px solid transparent;
  align-items: flex-start;
  padding: 12px;
}
.dv-overview-flow li.current { background: #ffcf70; color: #412c06; border-color: #ffcf70; }
.dv-overview-flow li.current > span { background: #533909; color: #fff; }
.dv-overview-flow li.done { background: #b4dfcf; color: #104938; }
.dv-overview-flow li small { display: block; margin-bottom: 3px; font-size: 12px; }
.dv-overview-flow li strong { font-size: 14px; line-height: 1.4; overflow-wrap: anywhere; }
.dv-overview-priority { background: #0e615d; border-color: #0e615d; }
.dv-overview-priority :is(h3, p, strong, .dv-overview-priority__eyebrow) { color: #fff; }
.dv-overview-priority p { font-size: 14px; }
.dv-overview-facts > div, .dv-overview .dv-overview-creator { background: #dbe8f0; color: #183449; }
.dv-overview-creator :deep(:is(dt, p, .creator-origin__label, .creator-origin__missing)) { color: #345267; }
.dv-overview-creator :deep(:is(strong, dd)), .dv-overview-facts strong { color: #183449; }
.dv-overview-facts span { color: #345267; }
.dv-overview-nav { background: #314d62; border-color: #314d62; }
.dv-overview-nav a { color: #fff; }
.dv-overview-nav a:is(:hover, :focus-visible) { background: #dcebf3; color: #183449; }
@media (max-width: 980px) {
  .dv-overview-flow ol { grid-template-columns: 1fr; }
  .dv-overview-flow li { align-items: center; }
}

.dv-overview-creator{grid-column:1/-1}
.dv-overview-facts{grid-template-columns:1fr}
.dv-overview-complete{grid-column:1/-1;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;padding:14px;border:1px solid var(--c-border);border-radius:14px;background:#205448}
.dv-overview-complete>div{display:flex;align-items:center;gap:10px;min-width:0;padding:12px 14px;border-radius:10px;background:#b4dfcf;color:#104938;font-size:13px}
.dv-overview-complete svg{flex:none}.dv-overview-complete strong{line-height:1.3}
.dv-overview--linked .dv-overview-main{grid-column:1/-1}
.dv-overview--linked .dv-overview-main{min-height:0}
.dv-overview--linked .dv-overview-facts{margin-top:0}
.dv-overview-title {
  font-size: clamp(21px, 1.2vw + 10px, 28px) !important;
  line-height: 1.35 !important;
  letter-spacing: -.01em !important;
  text-wrap: pretty !important;
  overflow-wrap: break-word;
}
@media (max-width: 760px) {
  .dv-overview-complete{grid-template-columns:1fr}
  .dv-overview-title { font-size: clamp(20px, 3.5vw, 24px) !important; }
  .dv-overview-copy { padding-top: 18px; }
}
@media (max-width: 480px) {
  .dv-overview-title { font-size: 20px !important; line-height: 1.35 !important; }
  .dv-overview-top { align-items: flex-start; flex-wrap: wrap; }
}
</style>

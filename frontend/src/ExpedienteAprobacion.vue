<script setup>
import { computed, onMounted, ref } from 'vue';
import Button from 'primevue/button';
import Dialog from 'primevue/dialog';
import DocumentoCorreccionAnterior from './DocumentoCorreccionAnterior.vue';
import { Check, Clock3, AlertTriangle, ArrowRight, ChevronDown, ClipboardCheck, UserRound, UsersRound } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const response = ref('');
const observationThread = ref(null);
onMounted(() => {
  if (location.hash === '#observaciones-aprobacion' && observationThread.value) {
    observationThread.value.scrollIntoView({ block: 'start' });
  }
});
const levels = computed(() => props.state.levels || []);
const requirements = computed(() => props.state.requirements || []);
const isPreparing = computed(() => props.state.status === 'PENDIENTE_ENVIO_APROBACION');
const heading = computed(() => isPreparing.value && props.state.block ? "Configuración pendiente" : props.state.heading);
const isPending = computed(() => props.state.status === 'PENDIENTE_APROBACION');
const buttonText = computed(() => props.state.returned ? 'Volver a enviar a aprobación' : 'Enviar a aprobación');
const pending = computed(() => requirements.value.filter(item => !item.done));
const firstApprovers = computed(() => levels.value[0]?.people?.map(person => person.name).filter(Boolean).join(', ') || 'Primer nivel de aprobación');
function requirementDetail(item) {
  if (!item.done) return item.missing ? `Falta ${item.missing}.` : 'Pendiente de completar.';
  if (item.code === 'documento_tecnico') return 'Documento adjuntado al expediente.';
  if (item.code === 'formato_requerimiento') return 'Las tres firmas requeridas están registradas en el ERP.';
  return 'Requisito completado.';
}
const approvedLevels = computed(() => levels.value.filter(level => level.status === 'aprobado').length);
const routeProgress = computed(() => levels.value.length ? Math.round(approvedLevels.value / levels.value.length * 100) : 0);
const routeExpanded = ref(true);
const confirmVisible = ref(false);
const confirmKind = ref('send');
let pendingForm = null;
let confirmed = false;
function confirmAction(event, kind) {
  if (confirmed) return;
  event.preventDefault();
  pendingForm = event.currentTarget;
  confirmKind.value = kind;
  confirmVisible.value = true;
}
function confirmSubmit() {
  if (!pendingForm) return;
  confirmed = true;
  confirmVisible.value = false;
  pendingForm.requestSubmit();
}
</script>

<template>
  <section id="seccion-aprobacion" class="card card-detail exp-approval" data-tour="exp-aprobacion">
    <header class="exp-approval__header">
      <div class="exp-approval__icon"><UsersRound :size="22" aria-hidden="true" /></div>
      <div><h2>Aprobación del expediente</h2><p v-if="!state.returned">Consulte la ruta de aprobación y los requisitos de envío.</p></div>
      <span class="status" :class="isPending ? 'info' : state.status === 'CANCELADO' || (isPreparing && (state.block || state.returned)) ? 'warning' : 'ok'">{{ heading }}</span>
    </header>

    <div v-if="state.returned && isPreparing" id="observaciones-aprobacion" ref="observationThread" class="exp-approval__returned">
      <div class="exp-approval__returned-grid" :class="{ 'has-correction': (state.canManage || state.canCorrect) && state.correction?.signed }">
        <div class="exp-approval__returned-main">
          <header class="exp-observation__header">
            <span class="exp-observation__icon"><AlertTriangle :size="18" aria-hidden="true" /></span>
            <div>
              <h3>Observación y respuesta</h3>
              <p>{{ state.returned.by }}<span v-if="state.returned.level"> · Nivel {{ state.returned.level }}</span><span v-if="state.returned.date"> · {{ state.returned.date }}</span></p>
            </div>
          </header>
          <div class="exp-observation__message exp-observation__bubble">
            <strong>Cambio solicitado</strong>
            <p>{{ state.returned.note || 'La devolución se registró sin un detalle de corrección.' }}</p>
          </div>
          <a v-if="state.canManage" class="exp-approval__returned-link" href="#tab-resumen" data-ir-tab="resumen">Revisar documentos <ArrowRight :size="16" aria-hidden="true" /></a>
        </div>
        <div v-if="(state.canManage || state.canCorrect) && state.correction?.signed" class="exp-approval__returned-side">
          <template v-if="state.correction.pending"><span class="exp-approval__returned-kicker">CORRECCIÓN EN CURSO</span><h4>Esperando al área usuaria</h4><p>{{ state.correction.code }} · {{ state.correction.pending.status }}. La nueva versión debe terminar su revisión y firma.</p><a :href="state.correction.pending.url">Ver nueva versión <ArrowRight :size="15" aria-hidden="true" /></a></template>
          <template v-else-if="state.correction.applied"><span class="exp-approval__returned-kicker">NUEVA VERSIÓN RECIBIDA</span><h4>Revise los cambios</h4><p>{{ state.correction.code }} · versión {{ state.correction.applied.version }} · {{ state.correction.applied.date }}</p><p v-if="state.correction.applied.test">Versión de prueba sin firmas digitales reales.</p><a href="#seccion-documentos">Ver documentos <ArrowRight :size="15" aria-hidden="true" /></a></template>
          <form v-else :action="state.urls.correct" method="post" @submit="confirmAction($event, 'correct')"><span class="exp-approval__returned-kicker">SI DEBE CAMBIAR EL TDR/EETT</span><h4>Solicite una nueva versión</h4><p>El área usuaria corregirá el documento firmado y sus anexos. Si basta una aclaración, responda sin solicitarla.</p><Button type="submit" label="Solicitar al área usuaria" severity="secondary" outlined /></form>
        </div>
      </div>
      <div v-if="state.canManage || state.canSend" class="exp-approval__returned-response">
        <div class="exp-approval__returned-response-head"><h4>Respuesta a la observación</h4></div>
        <ul v-if="pending.length" class="exp-approval__checklist"><li v-for="item in pending" :key="item.code" class="is-missing"><Clock3 :size="17" aria-hidden="true" /><span>{{ item.label }}</span><a v-if="state.canManage" :href="item.url">{{ item.code === 'formato_requerimiento' ? 'Ver formato' : 'Adjuntar' }}</a></li></ul>
        <p v-if="state.correction?.pending" class="exp-approval__returned-wait">La respuesta se habilitará cuando el área usuaria complete la nueva versión.</p>
        <p v-else-if="state.block" class="alert-box warning">{{ state.block }} <a v-if="state.isAdmin" href="/admin/flujos#flujo-expediente">Configurar aprobadores</a></p>
        <form v-else-if="state.canSend && state.ready" :action="state.urls.send" method="post" @submit="confirmAction($event, 'send')">
          <label for="respuesta-observacion">¿Cómo atendió la observación? <span aria-hidden="true">*</span></label>
          <textarea id="respuesta-observacion" v-model="response" name="respuesta_observacion" maxlength="2000" required placeholder="Describa el documento adjuntado o la aclaración realizada…"></textarea>
          <div class="exp-approval__returned-form-foot"><small>Indique solo cambios realizados. La aprobación comenzará de nuevo en el nivel 1.</small><Button type="submit" label="Volver a enviar a aprobación" data-busy-text="Enviando…" /></div>
        </form>
        <p v-else-if="state.canSend" class="exp-approval__returned-wait">Complete los documentos pendientes para poder reenviar.</p>
        <p v-else class="exp-approval__returned-wait">La persona que envió el expediente atenderá la observación y lo volverá a enviar.</p>
      </div>
      <div v-else class="exp-observation__owner">
        <Clock3 :size="16" aria-hidden="true" />
        <span>Pendiente de respuesta<span v-if="state.returnRecipient"> · {{ state.returnRecipient }}</span></span>
      </div>
    </div>

    <DocumentoCorreccionAnterior
      v-for="(thread, index) in state.threads || []"
      :key="index"
      :attention="thread"
      :pending="!state.returned && index === state.threads.length - 1"
    />

    <div v-if="isPreparing || isPending" class="exp-approval__journey">
      <header class="exp-approval__journey-head">
        <div><h3>Quiénes aprobarán el expediente</h3><p>{{ state.returned ? 'La ruta comenzará de nuevo cuando reenvíe el expediente.' : 'Las decisiones se registran en el orden mostrado.' }}</p></div>
        <div class="exp-approval__journey-actions"><div v-if="levels.length" class="exp-approval__journey-progress"><span class="exp-approval__journey-ring" :style="{ '--progress': `${routeProgress}%` }"><strong>{{ approvedLevels }}<small>/{{ levels.length }}</small></strong></span><div><strong>{{ approvedLevels }} de {{ levels.length }} niveles aprobados</strong><span class="exp-approval__journey-track"><span :style="{ width: `${routeProgress}%` }"></span></span></div></div><Button type="button" severity="secondary" text class="exp-approval__journey-toggle" :aria-expanded="routeExpanded" aria-controls="exp-approval-route-steps" @click="routeExpanded = !routeExpanded">{{ routeExpanded ? 'Ocultar aprobadores' : 'Ver aprobadores' }} <ChevronDown :size="16" :class="{ rotated: routeExpanded }" aria-hidden="true" /></Button></div>
      </header>
      <div v-if="routeExpanded" id="exp-approval-route-steps" class="exp-approval__journey-body"><ol v-if="levels.length" class="exp-approval__journey-steps" :class="{ 'is-single': levels.length === 1 }" :style="{ '--approval-count': Math.min(levels.length, 4) || 1 }">
        <li v-for="level in levels" :key="level.number" :class="['exp-approval__journey-step', { 'is-current': (isPending && level.status === 'en_curso') || (state.returned && level.number === levels[0]?.number), 'is-approved': level.status === 'aprobado' }]">
          <div class="exp-approval__journey-marker"><Check v-if="level.status === 'aprobado'" :size="21" aria-hidden="true" /><ClipboardCheck v-else-if="(isPending && level.status === 'en_curso') || (state.returned && level.number === levels[0]?.number)" :size="20" aria-hidden="true" /><Clock3 v-else :size="19" aria-hidden="true" /></div>
          <div class="exp-approval__journey-card">
            <div class="exp-approval__journey-card-top"><span>NIVEL {{ level.number }}</span><span class="exp-approval__journey-state">{{ level.status === 'aprobado' ? 'Aprobado' : state.returned ? 'Pendiente de reenvío' : level.status === 'en_curso' && isPending ? 'En turno' : isPreparing ? 'Pendiente de envío' : 'En espera' }}</span></div>
            <div class="exp-approval__journey-card-body"><strong>{{ level.role || (level.people.length === 1 ? 'Aprobador' : 'Aprobadores') }}</strong><ul><li v-for="(person, index) in level.people" :key="index"><UserRound :size="15" aria-hidden="true" />{{ person.name }}<span v-if="person.approved" class="sr-only"> (aprobó)</span></li></ul><p>{{ level.status === 'aprobado' ? 'Decisión registrada.' : state.returned ? 'Se avisará cuando se reenvíe el expediente.' : level.status === 'en_curso' && isPending ? 'Le corresponde revisar el expediente.' : 'Se habilitará al completar el nivel anterior.' }}</p></div>
          </div>
        </li>
      </ol>
      <p v-else class="alert-box warning">No hay aprobadores configurados en Administración &gt; Flujos de aprobación.</p>
      <div v-if="isPending && state.canReview" class="exp-approval__journey-footer"><a class="btn" :href="state.urls.review">Revisar y decidir <ArrowRight :size="16" aria-hidden="true" /></a></div></div>
    </div>

    <div v-if="isPreparing && !state.returned" class="exp-approval__send">
      <div class="exp-approval__section-head"><div class="exp-approval__verification-title"><ClipboardCheck :size="20" aria-hidden="true" /><h3>Enviar expediente a aprobación</h3></div><span v-if="pending.length" class="status warning">{{ pending.length }} pendientes</span></div>
      <ul v-if="requirements.length" class="exp-approval__checklist exp-approval__verification"><li v-for="item in requirements" :key="item.code" :class="item.done ? 'is-done' : 'is-missing'"><span class="exp-approval__verification-icon"><Check v-if="item.done" :size="18" aria-hidden="true" /><Clock3 v-else :size="18" aria-hidden="true" /></span><span class="exp-approval__verification-copy"><strong>{{ item.label }}</strong><small>{{ requirementDetail(item) }}</small></span><a :href="item.url">{{ item.done ? 'Revisar' : item.code === 'formato_requerimiento' ? 'Ver formato' : 'Adjuntar' }}</a></li></ul>
      <p v-for="item in requirements.filter(item => item.code === 'formato_requerimiento' && !item.done && item.notice)" :key="item.code" class="alert-box warning" role="status">{{ item.notice }}</p>
      <div v-if="state.attachments?.length" class="exp-approval__attachments">
        <h4>Otros documentos adjuntos ({{ state.attachments.length }})</h4>
        <ul class="exp-approval__checklist exp-approval__verification">
          <li v-for="file in state.attachments" :key="file.id" class="is-done">
            <span class="exp-approval__verification-icon"><Check :size="18" aria-hidden="true" /></span>
            <span class="exp-approval__verification-copy"><strong>{{ file.label }}</strong><small>{{ file.name }}</small></span>
            <a :href="file.url" target="_blank" rel="noopener">Revisar</a>
          </li>
        </ul>
      </div>
      <template v-if="state.canSend">
        <p v-if="state.correction?.pending" class="exp-approval__hint">Esperando revisión y firma del TDR/EETT.</p>
        <div v-else-if="state.block" class="exp-approval__block" role="status"><span class="exp-approval__block-icon" aria-hidden="true"><AlertTriangle :size="22" /></span><div><span class="exp-approval__block-kicker">ENVÍO BLOQUEADO</span><strong>Revise la configuración de aprobadores</strong><p>{{ state.block }}</p></div><a v-if="state.isAdmin" class="btn" href="/admin/flujos#flujo-expediente">Configurar aprobadores <ArrowRight :size="16" aria-hidden="true" /></a><span v-else class="exp-approval__block-owner">Responsable<strong>Administración</strong></span></div>
        <form v-else-if="state.ready" class="exp-approval__send-ready" :action="state.urls.send" method="post" @submit="confirmAction($event, 'send')">
          <div v-if="state.returned" class="field-group"><label for="respuesta-observacion">¿Cómo atendió la observación? *</label><p class="hint-text">Revise o actualice los documentos antes de responder. Indique lo que realmente hizo.</p><textarea id="respuesta-observacion" v-model="response" name="respuesta_observacion" maxlength="2000" required placeholder="Ejemplo: Se incorporó el informe de sustento en la nueva versión…"></textarea></div>
          <div v-else class="exp-approval__send-ready-copy"><strong>Recibirá el expediente: {{ firstApprovers }}</strong><span>Revisará los documentos y podrá aprobarlos o solicitar correcciones. Después continuará la ruta mostrada arriba.</span></div><Button type="submit" :label="buttonText" data-busy-text="Enviando…" />
        </form>
        <p v-else-if="!state.correction?.pending && !state.block" class="exp-approval__hint" role="status">No se puede enviar todavía. {{ pending.map(item => item.missing || item.label).join(' y ') }}. Complete lo pendiente en Resumen y documentos.</p>
      </template>
      <p v-else-if="!state.analyst" class="exp-approval__hint">Falta asignar analista. El administrador debe asignarlo para poder enviar el expediente.</p>
      <p v-else class="exp-approval__hint">El área usuaria o el analista a cargo aún no envía este expediente a aprobación.</p>
    </div>

    <div v-if="!isPreparing && !isPending" class="exp-approval__result"><Check v-if="state.status !== 'CANCELADO'" :size="23" aria-hidden="true" /><AlertTriangle v-else :size="23" aria-hidden="true" /><div><strong>{{ state.heading }}</strong><p>{{ state.status === 'CANCELADO' ? 'Consulte el historial para ver las decisiones registradas.' : 'La aprobación terminó. El proceso continúa en las siguientes pestañas.' }}</p></div></div>
    <details v-if="state.reviews?.length" class="exp-approval__history" :open="state.status === 'CANCELADO'"><summary>Historial de aprobación ({{ state.reviews.length }})</summary><ol><li v-for="(review, index) in state.reviews" :key="index"><span class="status" :class="review.decisionClass">{{ review.decision }}</span><div><strong>{{ review.by }}<span v-if="review.level"> · nivel {{ review.level }}</span></strong><small>{{ review.date }}</small><div v-if="review.note" class="exp-observation__message">
                  <strong>{{ review.decisionClass === 'devuelto' || review.decisionClass === 'devuelto_con_observaciones' || review.decisionClass === 'devolver_con_observaciones' ? 'Cambio solicitado' : review.decisionClass === 'rechazado' ? 'Motivo del rechazo' : 'Comentario del aprobador' }}</strong>
                  <p>{{ review.note }}</p>
                </div></div></li></ol></details>
    <Dialog v-model:visible="confirmVisible" modal :header="confirmKind === 'send' ? 'Confirmar envío a aprobación' : 'Confirmar solicitud de corrección'" :style="{ width: 'min(500px, 94vw)' }">
      <p v-if="confirmKind === 'send'">Se enviará el expediente <strong>{{ state.code }}</strong> a aprobación y se avisará a los aprobadores del nivel 1.</p>
      <p v-else>Se abrirá una nueva versión del TDR/EETT para que el área usuaria la corrija, revise y firme.</p>
      <template #footer><Button type="button" label="Cancelar" severity="secondary" text @click="confirmVisible = false" /><Button type="button" :label="confirmKind === 'send' ? 'Sí, enviar a aprobación' : 'Sí, solicitar corrección'" @click="confirmSubmit" /></template>
    </Dialog>
  </section>
</template>

<style scoped>
.exp-approval__block{display:flex;align-items:center;gap:14px;padding:18px 20px;margin-top:18px;border:0;border-radius:12px;background:color-mix(in srgb,var(--warning-bg) 60%,var(--c-surface));color:var(--c-text)}
.exp-approval__block-icon{display:grid;place-items:center;flex:none;width:40px;height:40px;border-radius:12px;background:var(--warning-bg-2);color:var(--warning-fg)}
.exp-approval__block>div{flex:1;min-width:0}.exp-approval__block strong{font-size:14px;color:var(--warning-fg)}.exp-approval__block p{max-width:900px;margin:7px 0 0;font-size:13px;font-weight:400;line-height:1.65;color:var(--c-text-2)}.exp-approval__block-help{font-size:12px;color:var(--c-text-2)}.exp-approval__block-owner{flex:none;font-size:11px;padding:8px 12px;border-radius:8px;background:var(--warning-bg-2);color:var(--warning-fg)}.exp-approval__block>.btn{flex:none;gap:7px;font-size:12px}
@media(max-width:700px){.exp-approval__block{flex-wrap:wrap}.exp-approval__block>div{flex-basis:calc(100% - 54px)}.exp-approval__block>.btn,.exp-approval__block-owner{margin-left:54px}}

.exp-approval__send-ready{display:flex;align-items:center;justify-content:space-between;gap:16px;margin-top:24px;padding:18px 20px;border:1px solid color-mix(in srgb,var(--success-fg) 42%,var(--c-border));border-radius:12px;background:var(--success-bg)}
.exp-approval__send-ready-copy{display:grid;gap:5px}.exp-approval__send-ready-copy strong{font-size:13px;color:var(--success-fg)}.exp-approval__send-ready-copy span{font-size:12px;color:var(--c-text-2)}.exp-approval__send-ready .p-button{flex:none;padding:12px 18px;border-radius:10px;font-weight:650}
@media(max-width:600px){.exp-approval__send-ready{align-items:stretch;flex-direction:column}}
.exp-approval__verification-description{margin:8px 0 0;font-size:13px;line-height:1.6;color:var(--c-text-2)}
.exp-approval__verification-copy{display:grid;gap:5px;flex:1;min-width:0}.exp-approval__verification-copy strong{font-size:13px;color:var(--c-text)}.exp-approval__verification-copy small{font-size:12px;line-height:1.5;color:var(--c-text-2)}.exp-approval__verification li>a{font-size:12px;color:var(--c-link);margin-left:auto;flex:none}
.exp-approval__verification-title{display:flex;align-items:center;gap:10px;color:var(--c-text)}
.exp-approval__verification-title svg{color:var(--c-brand-text)}
.exp-approval__verification-title h3{margin:0;font-size:16px}
.exp-approval__verification{gap:12px;margin:16px 0 0}
.exp-approval__verification li{gap:12px;min-height:76px;border:1px solid color-mix(in srgb,var(--c-text-2) 32%,var(--c-border))!important;border-radius:12px;padding:16px!important;background:var(--c-surface)!important;color:var(--c-text)!important;font-size:13px;box-shadow:0 2px 5px rgb(0 0 0 / 4%)}
.exp-approval__verification li.is-missing{border-color:color-mix(in srgb,var(--warning-fg) 45%,var(--c-border))!important}
.exp-approval__attachments{margin-top:24px;padding-top:20px;border-top:1px solid var(--c-border)}
.exp-approval__attachments h4{margin:0;font-size:14px;line-height:1.5;color:var(--c-text)}
.exp-approval__attachments .exp-approval__verification{margin-top:12px}
.exp-approval__verification-copy small{overflow-wrap:anywhere}
.exp-approval__verification li>a{display:inline-flex;align-items:center;justify-content:center;min-height:36px;padding:6px 12px;border:1px solid color-mix(in srgb,var(--c-link) 40%,var(--c-border));border-radius:8px;text-decoration:none;font-weight:650;background:var(--c-surface-2)}
.exp-approval__verification li>a:hover{border-color:var(--c-link);background:color-mix(in srgb,var(--c-link) 10%,var(--c-surface))}
.exp-approval__verification li>a:focus-visible{outline:2px solid var(--c-link);outline-offset:3px}
.exp-approval__verification-icon{display:grid;place-items:center;width:30px;height:30px;flex:none;border-radius:50%;background:var(--success-bg);color:var(--success-fg)}
.exp-approval__verification .is-missing .exp-approval__verification-icon{background:var(--warning-bg);color:var(--warning-fg)}
.exp-approval__block{margin-top:20px;padding:22px;background:var(--warning-bg)}
.exp-approval__block-kicker{display:block;margin-bottom:7px;font-size:10px;letter-spacing:.08em;font-weight:650;color:var(--warning-fg)}
.exp-approval__block-icon{width:44px;height:44px;border-radius:14px}
.exp-approval__block-owner{display:grid;gap:5px;min-width:130px;background:transparent!important;color:var(--c-text-2)!important;font-size:10px}
.exp-approval__block-owner strong{font-size:12px;color:var(--c-text)}
.exp-approval__returned{overflow:hidden;border:1px solid var(--c-border);border-radius:16px;background:var(--c-surface)}
.exp-approval__returned-grid{display:grid;grid-template-columns:minmax(0,1fr)}
.exp-approval__returned-grid.has-correction{grid-template-columns:minmax(0,1.5fr) minmax(240px,1fr)}
.exp-approval__returned-main{min-width:0;padding:clamp(16px,2vw,24px);background:color-mix(in srgb,var(--warning-bg) 55%,var(--c-surface))}
.exp-approval__returned-label,.exp-approval__returned-kicker{display:flex;align-items:center;gap:8px;color:var(--warning-fg);font-size:11px;font-weight:750;letter-spacing:.075em}
.exp-approval__returned-first{display:grid;place-items:center;width:25px;height:25px;border-radius:50%;background:#ffebba;color:#805500;font-size:12px;letter-spacing:0}
.exp-approval__returned-main h3{max-width:700px;margin:18px 0 8px;color:var(--c-text);font-size:clamp(19px,1.7vw,25px);font-weight:700;line-height:1.35;letter-spacing:-.02em}
.exp-approval__returned-main p{margin:0;color:var(--c-muted);font-size:13px}
.exp-approval__returned-link,.exp-approval__returned-side a{display:inline-flex;align-items:center;gap:7px;margin-top:22px;color:var(--c-brand-text);font-size:13px;font-weight:700;text-decoration:none}
.exp-approval__returned-link:hover,.exp-approval__returned-side a:hover{text-decoration:underline}
.exp-approval__returned-side{display:flex;flex-direction:column;justify-content:center;min-width:0;padding:clamp(20px,2.2vw,30px);border-left:1px solid var(--c-border);background:var(--c-surface-2)}
.exp-approval__returned-side form{display:block;margin:0}
.exp-approval__returned-side .exp-approval__returned-kicker{color:var(--c-brand-text)}
.exp-approval__returned-side h4,.exp-approval__returned-response h4{margin:8px 0;color:var(--c-text);font-size:17px;line-height:1.3}
.exp-approval__returned-side p{max-width:420px;margin:0 0 16px;color:var(--c-text-2);font-size:13px;line-height:1.55}
.exp-approval__returned-side :deep(.p-button){border-color:var(--c-brand-text);color:var(--c-brand-text);font-size:13px;font-weight:700}
.exp-approval__returned-side :deep(.p-button:hover){background:var(--c-hover)}
.exp-approval__returned-response{padding:clamp(20px,2.5vw,34px);border-top:1px solid var(--c-border)}
.exp-approval__returned-response-head{display:flex;align-items:center;gap:13px;margin-bottom:19px}
.exp-approval__returned-number{display:grid;place-items:center;flex:none;width:34px;height:34px;border-radius:50%;background:#e5f3f0;color:var(--c-brand-text);font-weight:750}
.exp-approval__returned-response .exp-approval__returned-kicker{color:var(--c-brand-text)}
.exp-approval__returned-response h4{margin:3px 0 0}
.exp-approval__returned-response form{width:100%;max-width:none}
.exp-approval__returned-response label{display:block;margin-bottom:8px;color:var(--c-text);font-size:13px;font-weight:700}
.exp-approval__returned-response textarea{display:block;width:100%;min-height:100px;padding:13px 15px;border:1px solid var(--c-input-border);border-radius:10px;background:var(--c-surface);color:var(--c-text);line-height:1.5;resize:vertical}
.exp-approval__returned-response textarea:focus{outline:2px solid var(--c-brand-text);outline-offset:2px}
.exp-approval__returned-form-foot{display:flex;align-items:center;justify-content:flex-end;gap:18px;margin-top:14px;flex-wrap:wrap}
.exp-approval__returned-form-foot small,.exp-approval__returned-wait{color:var(--c-muted);font-size:12px;line-height:1.5}
.exp-approval__returned-response .exp-approval__checklist{max-width:900px;margin-bottom:17px}
.exp-approval__route--collapsed{border:0;border-top:1px solid #e2eaed;border-radius:0;padding:2px 0 0;background:transparent}
.exp-approval__route--collapsed summary{font-size:13px}
.exp-approval__history{padding-top:12px}
.exp-approval__history summary{color:#56697e;font-size:13px;font-weight:650}
.exp-approval__history ol{margin:14px 0 0}
.exp-approval__history li{align-items:flex-start;gap:14px;padding:13px 15px;background:#fafbfc}
.exp-approval__history li>.status{flex:none;display:inline-flex;align-items:center;min-height:26px;width:auto;max-width:240px;padding:4px 10px;border-radius:999px;font-size:11px;line-height:1.2;white-space:normal}
.exp-approval__history li div{min-width:0}
.exp-approval__history li p{margin:5px 0 0;color:#34465a;font-size:13px}
.exp-approval__journey{overflow:hidden;border:1px solid #dbe5e7;border-radius:16px;background:#fff}
.exp-approval__journey-head{display:flex;align-items:center;justify-content:space-between;gap:20px;padding:20px 24px;border-bottom:1px solid #e3eaee}
.exp-approval__journey-head h3{margin:5px 0 3px;color:#16263a;font-size:18px}
.exp-approval__journey-head p{margin:0;color:#697786;font-size:12px}
.exp-approval__journey-progress{display:grid;gap:8px;min-width:180px;padding:11px 13px;border:1px solid #e0e9ef;border-radius:11px;background:#f8fafb;color:#293b50;font-size:11px}
.exp-approval__journey-track{height:5px;overflow:hidden;border-radius:8px;background:#e3e9ee}
.exp-approval__journey-track>span{display:block;height:100%;border-radius:8px;background:#007f70}
.exp-approval__journey-steps{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:18px;list-style:none;margin:0;padding:24px}
.exp-approval__journey-step{min-width:0;position:relative;padding-top:43px}
.exp-approval__journey-step:not(:last-child)::after{position:absolute;top:21px;left:calc(50% + 23px);width:calc(100% + 18px - 46px);height:2px;background:#dce7eb;content:''}
.exp-approval__journey-marker{position:absolute;top:0;left:50%;z-index:1;display:grid;place-items:center;width:42px;height:42px;transform:translateX(-50%);border:1px solid #d8e4e9;border-radius:50%;background:#fff;color:#8290a2;font-weight:700}
.exp-approval__journey-step.is-current .exp-approval__journey-marker{border-color:#007f70;background:#e7f5f1;color:#007f70}
.exp-approval__journey-step.is-approved .exp-approval__journey-marker{border-color:#b9e1d7;background:#e7f5f1;color:#007f70}
.exp-approval__journey-card{height:100%;overflow:hidden;border:1px solid #dce5eb;border-radius:12px;background:#fff;box-shadow:0 4px 14px rgba(21,43,57,.04)}
.exp-approval__journey-step.is-current .exp-approval__journey-card{border-color:#82c9bc}
.exp-approval__journey-card-top{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:10px 14px;border-bottom:1px solid #e5ebef;background:#f8fafb;color:#62758b;font-size:10px;font-weight:750;letter-spacing:.045em}
.exp-approval__journey-step.is-current .exp-approval__journey-card-top{background:#e8f6f2;color:#007668}
.exp-approval__journey-state{padding:4px 8px;border:1px solid #e0e8ec;border-radius:999px;background:#fff;color:#64758a;font-size:10px;font-weight:650;letter-spacing:0;white-space:nowrap}
.exp-approval__journey-step.is-current .exp-approval__journey-state{border-color:#c6e9df;color:#007668}
.exp-approval__journey-card-body{padding:15px 16px 17px}
.exp-approval__journey-card-body>strong{color:#182536;font-size:14px}
.exp-approval__journey-card-body ul{display:grid;gap:5px;list-style:none;margin:8px 0 0;padding:0;color:#52657b;font-size:13px}
.exp-approval__journey-card-body li::before{content:'•';margin-right:8px;color:#008675}
.exp-approval__journey-footer{display:flex;justify-content:flex-end;padding:0 24px 20px}
@media(max-width:800px){.exp-approval__returned-grid.has-correction{grid-template-columns:1fr}.exp-approval__returned-side{border-left:0;border-top:1px solid var(--c-border)}}
@media(max-width:640px){.exp-approval__returned-form-foot{align-items:stretch;flex-direction:column}.exp-approval__returned-form-foot :deep(.p-button){width:100%;justify-content:center}.exp-approval__history li{flex-direction:column}}
@media(max-width:600px){.exp-approval__journey-head{align-items:stretch;flex-direction:column}.exp-approval__journey-steps{grid-template-columns:1fr;padding:18px}.exp-approval__journey-step:not(:last-child)::after{display:none}}
.exp-approval__journey-head{padding:20px 22px}
.exp-approval__journey-actions{display:flex;align-items:center;gap:16px;flex:none}
.exp-approval__journey-progress{display:flex;align-items:center;gap:10px;min-width:185px;padding:9px 11px}
.exp-approval__journey-progress>div{display:grid;gap:6px;min-width:0}
.exp-approval__journey-ring{display:grid;place-items:center;flex:none;width:40px;height:40px;border-radius:50%;background:conic-gradient(#007f70 var(--progress),#e3e9ee 0)}
.exp-approval__journey-ring::before{grid-area:1/1;width:33px;height:33px;border-radius:50%;background:#fff;content:''}
.exp-approval__journey-ring strong{z-index:1;grid-area:1/1;color:#193047;font-size:11px}.exp-approval__journey-ring small{font-size:9px;font-weight:500}
.exp-approval__journey-toggle.p-button{display:inline-flex;align-items:center;gap:5px;padding:8px;color:#007d70;font-size:11px;white-space:nowrap}
.exp-approval__journey-toggle svg{transition:transform .2s}.exp-approval__journey-toggle svg.rotated{transform:rotate(180deg)}
.exp-approval__journey-body{border-top:1px solid #e3eaee;padding:20px 22px 18px}
.exp-approval__journey-steps{grid-template-columns:repeat(var(--approval-count),minmax(0,1fr));gap:16px;padding:0}
.exp-approval__journey-steps.is-single{grid-template-columns:minmax(0,480px);justify-content:center}
.exp-approval__journey-step{display:flex;flex-direction:column;align-items:stretch;gap:10px;padding-top:0}
.exp-approval__journey-step:not(:last-child)::after{top:23px;left:50%;width:calc(100% + 16px);height:2px}
.exp-approval__journey-marker{position:relative;top:auto;left:auto;z-index:1;width:48px;height:48px;margin:0 auto;transform:none;border:4px solid #fff;background:#f6f8fa;box-shadow:0 0 0 1px #dce5eb}
.exp-approval__journey-step.is-current .exp-approval__journey-marker{box-shadow:0 0 0 1px #007f70}
.exp-approval__journey-card{min-height:150px;border-top:3px solid #cbd6de;box-shadow:0 6px 18px rgba(15,34,56,.045)}
.exp-approval__journey-step.is-current .exp-approval__journey-card{border-top-color:#007f70}
.exp-approval__journey-step.is-approved .exp-approval__journey-card{border-top-color:#007f70}
.exp-approval__journey-card-top{margin:0 0 12px;padding:10px 16px}
.exp-approval__journey-card-body{padding:0 16px 14px}
.exp-approval__journey-card-body ul{gap:7px}
.exp-approval__journey-card-body li{display:flex;align-items:center;gap:7px;overflow-wrap:anywhere}
.exp-approval__journey-card-body li::before{display:none}
.exp-approval__journey-card-body p{margin:9px 0 0;color:#697786;font-size:11px;line-height:1.4}
.exp-approval__journey-footer{align-items:center;justify-content:space-between;gap:16px;margin-top:18px;padding:16px 0 0;border-top:1px solid var(--c-border)}
.exp-approval__journey-footer p{margin:0;color:var(--c-muted);font-size:11px;line-height:1.45}
@media(max-width:950px){.exp-approval__journey-head{align-items:flex-start;flex-direction:column}.exp-approval__journey-actions{width:100%;justify-content:space-between}}
@media(max-width:700px){.exp-approval__journey-head,.exp-approval__journey-body{padding:16px}.exp-approval__journey-steps,.exp-approval__journey-steps.is-single{grid-template-columns:1fr;gap:12px}.exp-approval__journey-step{display:grid;grid-template-columns:42px minmax(0,1fr);align-items:center;gap:10px}.exp-approval__journey-step:not(:last-child)::after{top:42px;left:20px;width:2px;height:calc(100% + 12px)}.exp-approval__journey-marker{width:42px;height:42px;margin:0}.exp-approval__journey-card{min-height:0}}
@media(max-width:420px){.exp-approval__journey-actions{align-items:flex-start;flex-direction:column;gap:5px}.exp-approval__journey-progress{min-width:0}}
/* Mismas medidas y colores del recorrido de DocumentoFirmas.vue. */
.exp-approval__journey{border:1px solid color-mix(in srgb,var(--c-brand-text) 42%,var(--c-border));border-radius:14px;background:var(--c-surface);box-shadow:0 2px 5px rgba(15,34,56,.045)}
.exp-approval__journey .eyebrow{color:var(--c-brand-text)}
.exp-approval__journey-head{padding:20px 22px}
.exp-approval__journey-head h3{margin:5px 0;font-size:18px;line-height:1.3;color:var(--c-text)}
.exp-approval__journey-head p{color:var(--c-muted);font-size:12px;line-height:1.45}
.exp-approval__journey-progress{margin:0;min-width:185px;border-color:var(--c-border);background:var(--c-surface-2)}
.exp-approval__journey-progress strong{font-size:11px}
.exp-approval__journey-track{background:var(--c-border)}
.exp-approval__journey-track>span{background:var(--c-brand-text)}
.exp-approval__journey-ring{background:conic-gradient(var(--c-brand-text) var(--progress),var(--c-border) 0)}
.exp-approval__journey-toggle.p-button{color:var(--c-brand-text)}
.exp-approval__journey-body{border-top:1px solid var(--c-border);padding:20px 22px 18px}
.exp-approval__journey-steps{gap:16px}
.exp-approval__journey-step:not(:last-child)::after{background:var(--c-border-strong)}
.exp-approval__journey-step.is-approved:not(:last-child)::after{background:var(--c-brand-text)}
.exp-approval__journey-marker{flex:none;box-sizing:border-box;aspect-ratio:1;width:48px;height:48px;min-width:48px;min-height:48px;background:var(--c-surface-2);color:var(--c-muted);box-shadow:0 0 0 1px var(--c-border)}
.exp-approval__journey-step.is-current .exp-approval__journey-marker{background:var(--success-bg);color:var(--c-brand-text);box-shadow:0 0 0 1px var(--c-brand-text)}
.exp-approval__journey-step.is-approved .exp-approval__journey-marker{background:var(--c-brand-text);color:white;box-shadow:0 0 0 1px var(--c-brand-text)}
.exp-approval__journey-card{height:auto;min-height:150px;padding:0 16px 14px;border:1px solid var(--c-border);border-top:3px solid var(--c-border-strong);border-radius:12px;background:var(--c-surface);box-shadow:0 6px 18px rgba(15,34,56,.045)}
.exp-approval__journey-step.is-current .exp-approval__journey-card{border-color:var(--c-border);border-top-color:var(--c-brand-text);box-shadow:0 7px 20px rgba(15,34,56,.07)}
.exp-approval__journey-step.is-approved .exp-approval__journey-card{border-top-color:var(--success-fg)}
.exp-approval__journey-card-top{margin:0 -16px 12px;padding:10px 16px;border-bottom:1px solid var(--c-border);background:var(--c-surface);color:var(--c-muted);font-size:10px;font-weight:750;letter-spacing:.04em}
.exp-approval__journey-step.is-current .exp-approval__journey-card-top{background:var(--success-bg);color:var(--c-brand-text)}
.exp-approval__journey-state{border-color:var(--c-border);background:var(--c-surface);color:var(--c-muted);font-size:10px}
.exp-approval__journey-step.is-current .exp-approval__journey-state,.exp-approval__journey-step.is-approved .exp-approval__journey-state{color:var(--c-brand-text)}
.exp-approval__journey-card-body{padding:0}
.exp-approval__journey-card-body>strong{color:var(--c-text);font-size:16px;line-height:1.3}
.exp-approval__journey-card-body ul{margin:8px 0 0;color:var(--c-text-2);font-size:12px;font-weight:650}
.exp-approval__journey-card-body p{color:var(--c-muted);font-size:11px;line-height:1.4}
@media(max-width:950px){.exp-approval__journey-steps{gap:10px}.exp-approval__journey-card{padding-inline:12px}.exp-approval__journey-card-top{margin-inline:-12px;padding-inline:12px}}
@media(max-width:700px){.exp-approval__journey-head,.exp-approval__journey-body{padding:16px}.exp-approval__journey-steps{gap:12px}.exp-approval__journey-marker{width:42px;height:42px;min-width:42px;min-height:42px}.exp-approval__journey-card{min-height:0}}
.exp-observation__header {
  display: flex;
  align-items: flex-start;
  gap: 12px;
}
#observaciones-aprobacion { scroll-margin-top: 1rem; }
.exp-observation__icon {
  display: grid;
  place-items: center;
  flex: 0 0 36px;
  height: 36px;
  border-radius: 9px;
  background: var(--warning-bg);
  color: var(--warning-fg);
}
.exp-approval .exp-observation__header h3,
.exp-approval .exp-observation__header p {
  margin: 0;
}
.exp-approval .exp-observation__header h3 {
  font-size: 1.15rem;
  color: var(--c-text);
}
.exp-approval .exp-observation__header p {
  margin-top: 3px;
  color: var(--c-text-2);
}
.exp-observation__owner {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 11px clamp(16px, 2vw, 24px);
  border-top: 1px solid var(--c-border);
  color: var(--c-text-2);
  background: var(--c-surface);
  font-size: .85rem;
}
.exp-observation__owner svg { flex-shrink: 0; }
.exp-observation__message {
  min-width: 0;
  margin-block: 12px;
  padding: 12px 14px;
  border: 1px solid var(--c-border);
  border-radius: 9px;
  background: var(--c-surface);
}
.exp-approval .exp-observation__message > strong {
  font-size: .8rem;
  color: var(--c-text-2);
}
.exp-approval .exp-observation__message > p {
  margin: 5px 0 0;
  color: var(--c-text);
  line-height: 1.6;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.exp-approval .exp-observation__bubble {
  width: fit-content;
  max-width: min(100%, 65ch);
  border: 0;
  border-radius: 0 14px 14px;
  background: color-mix(in srgb, var(--warning-bg) 82%, var(--c-surface));
}
.exp-approval__returned-response form {
  margin-inline-start: auto;
  max-width: 65ch;
}
</style>

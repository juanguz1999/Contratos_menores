<script setup>
import { ref, nextTick } from 'vue';
import Button from 'primevue/button';
import { CalendarClock, ArrowRight, Send, LockKeyhole } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const deadline = ref(props.state.dateValue || '');
const reason = ref(props.state.reasonValue || '');
const pending = ref(false);
const confirmation = ref('');
const confirmButton = ref(null);
let confirmationTarget = null;
let allowedForm = null;
function confirmAction(event, message) {
  const form = event.currentTarget?.tagName === 'FORM' ? event.currentTarget : event.currentTarget?.closest('form');
  if (allowedForm === form) { pending.value = true; return; }
  event.preventDefault();
  confirmationTarget = { form, submitter: event.submitter || (event.currentTarget?.tagName === 'BUTTON' ? event.currentTarget : null) };
  confirmation.value = message;
  nextTick(() => confirmButton.value?.focus());
}
function cancelConfirmation() { confirmation.value = ''; confirmationTarget = null; }
function acceptConfirmation() {
  const target = confirmationTarget;
  cancelConfirmation();
  if (!target?.form) return;
  allowedForm = target.form;
  target.form.requestSubmit(target.submitter || undefined);
  allowedForm = null;
}
function submitDate() { pending.value = true; }
function plural(n) { return n === 1 ? 'proveedor' : 'proveedores'; }
</script>

<template>
  <section class="exp-reception" :class="state.closed ? 'is-closed' : 'is-open'" id="recepcion-cotizaciones">
    <div class="exp-reception__head"><span class="exp-reception__icon"><CalendarClock :size="20" aria-hidden="true" /></span><div><h3>Recepción de cotizaciones</h3><p>{{ state.closed ? `Cerrada${state.closedAt ? ` el ${state.closedAt}` : state.expired ? ' · Plazo vencido' : ''}` : state.deadlineText ? `Abierta hasta el ${state.deadlineText}` : 'Defina un plazo para invitar a cotizar.' }}</p></div><span class="status" :class="state.closed ? 'warning' : state.deadlineText ? 'info' : 'neutral'">{{ state.closed ? 'Cerrada' : state.deadlineText ? 'Abierta' : 'Sin plazo' }}</span></div>
    <div v-if="!state.closed || !state.selected" class="exp-reception__metrics"><div><strong>{{ state.total }}</strong><span>Registrados</span></div><div><strong>{{ state.invited }}</strong><span>Con invitación vigente</span></div><div><strong>{{ state.quoted }}</strong><span>Cotizaron por el portal</span></div></div>
    <p v-else class="exp-reception__completed">La recepción terminó. Consulte cada participante y abra el historial si necesita revisar los envíos.</p>
    <div v-if="state.closed && !state.selected" class="exp-reception__next"><div><strong>Ya puede comparar las ofertas</strong><p>La evaluación con IA es opcional antes de registrar su decisión.</p></div><a class="btn btn-sm" href="#tab-seleccion" data-ir-tab="seleccion">Ir a Selección <ArrowRight :size="16" /></a></div>
    <p v-if="state.blocked" class="exp-reception__pending">Aún no cotizan: {{ state.pendingNames.join(', ') }}. La selección se habilita cuando todos coticen, venza el plazo o cierre la recepción.</p>
    <div v-if="state.canManage" class="exp-reception__actions" :class="{ 'is-single': state.closed }"><div class="exp-reception__action"><strong>Plazo de cotización</strong><small>{{ state.closed ? 'Defina una nueva fecha para volver a recibir cotizaciones.' : 'La misma fecha se aplica a todos los invitados.' }}</small><form :action="state.urls.deadline" method="post" @submit="submitDate"><label for="recepcion-fecha-limite">{{ state.closed ? 'Nuevo plazo' : 'Fecha y hora límite' }}</label><input id="recepcion-fecha-limite" v-model="deadline" type="datetime-local" name="fecha_limite" required :aria-invalid="!!state.dateError" /><small v-if="state.dateError" class="state-error">{{ state.dateError }}</small><template v-if="state.closed || state.deadlineText"><label for="recepcion-justificacion">Justificación para ampliar o reabrir el plazo</label><textarea id="recepcion-justificacion" v-model="reason" name="justificacion" required minlength="10" maxlength="2000" rows="3" placeholder="Explique por qué se requiere extender o reabrir el plazo" :aria-invalid="!!state.reasonError" /><small v-if="state.reasonError" class="state-error">{{ state.reasonError }}</small></template><div class="exp-reception__buttons"><Button type="submit" :label="state.closed ? 'Reabrir con este plazo' : state.deadlineText ? 'Ampliar plazo' : 'Fijar plazo'" :disabled="pending" /><Button v-if="state.inviteWithDeadline" type="submit" :formaction="state.urls.inviteAll" :label="`Invitar a todos (${state.uninvitedNames.length})`" severity="secondary" :disabled="pending" @click="confirmAction($event, `¿Enviar la invitación a ${state.uninvitedNames.length} ${plural(state.uninvitedNames.length)} con este plazo?`)" /><Button v-if="state.resendWithDeadline" type="submit" :formaction="state.urls.resendAll" :label="`Reenviar pendientes (${state.pendingNames.length})`" severity="secondary" :disabled="pending" @click="confirmAction($event, `¿Reenviar la invitación a ${state.pendingNames.length} ${plural(state.pendingNames.length)} con este plazo?`)" /></div></form></div>
    <div v-if="!state.closed" class="exp-reception__action exp-reception__invitation-action"><div class="exp-reception__invitation-heading"><strong>Invitaciones</strong><span>{{ state.uninvitedNames.length }} sin invitar · {{ state.pendingNames.length }} pendientes</span></div><p v-if="state.inviteWithDeadline" class="exp-reception__invitation-hint">Fije el plazo para habilitar las invitaciones.</p><ul v-if="state.uninvitedNames.length" class="exp-reception__invitation-list" aria-label="Proveedores sin invitar"><li v-for="name in state.uninvitedNames.slice(0, 4)" :key="name">{{ name }}</li><li v-if="state.uninvitedNames.length > 4" class="exp-reception__invitation-more">+{{ state.uninvitedNames.length - 4 }} más</li></ul><ul v-else-if="state.pendingNames.length" class="exp-reception__invitation-list" aria-label="Proveedores pendientes de cotizar"><li v-for="name in state.pendingNames.slice(0, 4)" :key="name">{{ name }}</li><li v-if="state.pendingNames.length > 4" class="exp-reception__invitation-more">+{{ state.pendingNames.length - 4 }} más</li></ul><div class="exp-reception__buttons"><form v-if="state.uninvitedNames.length && !state.inviteWithDeadline" :action="state.urls.inviteAll" method="post" @submit="confirmAction($event, `¿Invitar a ${state.uninvitedNames.length} ${plural(state.uninvitedNames.length)}?`)"><Button type="submit" :disabled="pending" :label="`Invitar a todos (${state.uninvitedNames.length})`"><template #icon><Send :size="16" /></template></Button></form><form v-if="state.pendingNames.length && state.deadlineText" :action="state.urls.resendAll" method="post" @submit="confirmAction($event, `¿Reenviar la invitación a ${state.pendingNames.length} ${plural(state.pendingNames.length)}?`)"><Button type="submit" severity="secondary" :disabled="pending" :label="`Reenviar pendientes (${state.pendingNames.length})`" /></form><span v-if="!state.uninvitedNames.length && !state.pendingNames.length" class="hint-text">No hay invitaciones pendientes.</span></div></div>
    <form v-if="!state.closed && state.deadlineText" class="exp-reception__close" :action="state.urls.close" method="post" @submit="confirmAction($event, '¿Cerrar ahora la recepción? Después del cierre no se aceptarán nuevas cotizaciones ni invitaciones. Podrá reabrirla con un nuevo plazo.')"><LockKeyhole :size="18" aria-hidden="true" /><span>¿Terminó la recepción? Ciérrela para continuar con la evaluación.</span><button type="submit" class="exp-reception__close-button" :disabled="pending"><LockKeyhole :size="16" aria-hidden="true" />{{ pending ? 'Cerrando…' : 'Cerrar recepción' }}</button></form></div>
    <Teleport to="body"><div v-if="confirmation" class="exp-reception-modal" @click.self="cancelConfirmation" @keydown.esc="cancelConfirmation"><div class="exp-reception-modal__dialog" role="alertdialog" aria-modal="true" aria-labelledby="exp-reception-modal-title" aria-describedby="exp-reception-modal-message"><span class="exp-reception-modal__icon"><LockKeyhole :size="21" aria-hidden="true" /></span><h3 id="exp-reception-modal-title">Confirme la acción</h3><p id="exp-reception-modal-message">{{ confirmation }}</p><div class="exp-reception-modal__actions"><button type="button" class="exp-reception-modal__cancel" @click="cancelConfirmation">Cancelar</button><button ref="confirmButton" type="button" class="exp-reception-modal__confirm" @click="acceptConfirmation">Confirmar</button></div></div></div></Teleport>
  </section>
</template>

<style scoped>
.exp-reception__head{display:flex;align-items:center;gap:12px;padding:4px 0 17px;border-bottom:1px solid var(--c-border)}
.exp-reception__head>div{min-width:0;flex:1}
.exp-reception__head h3{margin:0 0 3px;font-size:16px;font-weight:750;letter-spacing:-.01em}
.exp-reception__head p{margin:0;color:var(--c-muted);font-size:13px}
.exp-reception__icon{display:grid;place-items:center;flex:none;width:42px;height:42px;border:1px solid var(--c-border);border-radius:12px;background:var(--success-bg);color:var(--success-fg)}
.exp-reception__head .status{flex:none}
.exp-reception__metrics{gap:10px;margin:16px 0}
.exp-reception__metrics>div{position:relative;min-height:76px;padding:13px 15px;border:1px solid var(--c-border);border-radius:11px;background:var(--c-surface);box-shadow:0 2px 7px rgba(20,44,66,.035)}
.exp-reception__metrics>div:before{display:none}
.exp-reception__metrics>div:nth-child(1){background:linear-gradient(135deg,var(--c-surface),color-mix(in srgb,#087f72 7%,var(--c-surface)))}
.exp-reception__metrics>div:nth-child(2):before{background:#3979b8}
.exp-reception__metrics>div:nth-child(2){background:linear-gradient(135deg,var(--c-surface),color-mix(in srgb,#3979b8 8%,var(--c-surface)))}
.exp-reception__metrics>div:nth-child(3):before{background:#168e79}
.exp-reception__metrics>div:nth-child(3){background:linear-gradient(135deg,var(--c-surface),color-mix(in srgb,#168e79 10%,var(--c-surface)))}
.exp-reception__metrics>div strong{display:block;font-size:22px;line-height:1.15;font-variant-numeric:tabular-nums}
.exp-reception__metrics>div span{display:block;margin-top:4px;color:var(--c-muted);font-size:12px;line-height:1.35}
.exp-reception__actions{align-items:stretch;gap:12px}
.exp-reception__action{min-width:0;padding:16px;border:1px solid var(--c-border);border-radius:11px;background:var(--c-surface);box-shadow:0 2px 7px rgba(20,44,66,.035)}
.exp-reception__action>strong{display:block;font-size:14px}
.exp-reception__action>small{display:block;margin-top:4px;color:var(--c-muted);line-height:1.45}
.exp-reception__action form{margin-top:13px}
.exp-reception__action label{display:block;margin-bottom:6px;font-size:12px;font-weight:700}
.exp-reception__action input[type="datetime-local"]{width:100%;min-height:42px;padding:8px 10px;border:1px solid var(--c-border-strong);border-radius:8px;background:var(--c-surface);color:var(--c-text);font:inherit}
.exp-reception__action textarea{width:100%;resize:vertical;padding:8px 10px;border:1px solid var(--c-border-strong);border-radius:8px;background:var(--c-surface);color:var(--c-text);font:inherit}
.exp-reception__buttons{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
.exp-reception__invitation-action{border-color:color-mix(in srgb,#3979b8 25%,var(--c-border));background:linear-gradient(145deg,color-mix(in srgb,#3979b8 8%,var(--c-surface)),var(--c-surface))}
.exp-reception__invitation-heading strong{color:var(--c-link)}
.exp-reception__action .exp-reception__buttons .p-button:not(.p-button-secondary){box-shadow:0 2px 5px rgba(0,105,91,.14)}
.exp-reception__close{display:flex;align-items:center;gap:11px;margin-top:14px;padding:13px 15px;border:1px solid var(--warning-bd,var(--c-border));border-radius:10px;background:var(--warning-bg);color:var(--warning-fg)}
.exp-reception__close>span{flex:1;font-size:13px;line-height:1.45}
.exp-reception__invitation-heading{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
.exp-reception__invitation-heading span{color:var(--c-muted);font-size:12px}
.exp-reception__invitation-hint{margin:12px 0 0;padding:9px 11px;border-radius:8px;background:var(--c-surface-alt,var(--c-bg));color:var(--c-text-2);font-size:13px}
.exp-reception__invitation-list{display:grid;gap:0;max-height:142px;overflow:auto;margin:10px 0 0;padding:0;list-style:none}
.exp-reception__invitation-list li{padding:7px 0;border-top:1px solid var(--c-border);font-size:13px;overflow-wrap:anywhere}
.exp-reception__invitation-list li:first-child{border-top:0}
.exp-reception__invitation-list .exp-reception__invitation-more{color:var(--c-muted);font-weight:700}
.exp-reception__close-button{display:inline-flex;align-items:center;justify-content:center;gap:8px;flex:none;min-height:42px;padding:10px 16px;border:1px solid #a56b14;border-radius:9px;background:#fff7e8;color:#754609;font:inherit;font-size:14px;font-weight:700;line-height:1.2;white-space:nowrap;cursor:pointer;transition:background .15s,box-shadow .15s}
.exp-reception__close-button:hover:not(:disabled){background:#ffebc4;box-shadow:0 3px 9px rgba(117,70,9,.12)}
.exp-reception__close-button:focus-visible{outline:3px solid rgba(165,107,20,.3);outline-offset:2px}
.exp-reception__close-button:disabled{opacity:.6;cursor:wait}
.exp-reception{padding:20px;border:1px solid #abc9dc;border-radius:16px;background:linear-gradient(135deg,#e4f0fb 0%,#e8f5f1 55%,#dcefe8 100%);box-shadow:0 7px 20px rgba(20,44,66,.08)}
.exp-reception__head{padding:2px 0 18px;border-bottom-color:#c1d5e2}
.exp-reception__icon{border-color:#b7ded2;background:#d5efe7;color:#007d6d}
.exp-reception__action{background:linear-gradient(145deg,#f1f7fc,#eaf3fa);border-color:#c0d5e4;box-shadow:0 3px 10px rgba(30,70,100,.06)}
.exp-reception__actions.is-single{grid-template-columns:1fr}
.exp-reception__actions.is-single .exp-reception__action{max-width:none}
.exp-reception__invitation-action{background:linear-gradient(145deg,#e0edfb,#edf5fd);border-color:#a9c8e5}
.exp-reception__metrics>div{box-shadow:0 3px 9px rgba(20,44,66,.06)}
.exp-reception__metrics>div:nth-child(1){background:linear-gradient(140deg,#cdece1,#e4f6ef)}
.exp-reception__metrics>div:nth-child(2){background:linear-gradient(140deg,#d1e5fb,#e5f0fc)}
.exp-reception__metrics>div:nth-child(3){background:linear-gradient(140deg,#c9eadc,#e1f4e9)}
.exp-reception__metrics>div strong{color:#12304a}
.exp-reception__next{border:1px solid #a8d7ca;background:linear-gradient(110deg,#d3eee6,#e4f2fb);box-shadow:0 3px 10px rgba(13,89,82,.07)}
.exp-reception__close{background:linear-gradient(110deg,#ffedc2,#fff4dc);border-color:#dfb65c}
:root[data-theme="dark"] .exp-reception{border-color:#426078;background:linear-gradient(135deg,#18344a 0%,#17433f 58%,#1d4d42 100%);color:#edf6fb}
:root[data-theme="dark"] .exp-reception__head{border-bottom-color:#426078}
:root[data-theme="dark"] .exp-reception__icon{border-color:#347e70;background:#21594f;color:#8be2ce}
:root[data-theme="dark"] .exp-reception__action{background:linear-gradient(145deg,#20394b,#244557);border-color:#45637a}
:root[data-theme="dark"] .exp-reception__invitation-action{background:linear-gradient(145deg,#214662,#245353)}
:root[data-theme="dark"] .exp-reception__metrics>div{border-color:#426078}
:root[data-theme="dark"] .exp-reception__metrics>div:nth-child(1){background:#20594d}
:root[data-theme="dark"] .exp-reception__metrics>div:nth-child(2){background:#254e70}
:root[data-theme="dark"] .exp-reception__metrics>div:nth-child(3){background:#216052}
:root[data-theme="dark"] .exp-reception__metrics>div strong{color:#f5fbff}
:root[data-theme="dark"] .exp-reception__next{border-color:#347e70;background:linear-gradient(110deg,#1b5148,#224760)}
:root[data-theme="dark"] .exp-reception__close{background:linear-gradient(110deg,#51401f,#4b3921);border-color:#a17a34;color:#ffdf98}
@media(max-width:700px){.exp-reception__head{flex-wrap:wrap}.exp-reception__head .status{margin-left:54px}.exp-reception__metrics{grid-template-columns:1fr}.exp-reception__metrics>div{min-height:0}.exp-reception__actions{grid-template-columns:1fr}.exp-reception__close{align-items:flex-start;flex-wrap:wrap}.exp-reception__close-button{width:100%}}
.exp-reception-modal{position:fixed;inset:0;z-index:10000;display:grid;place-items:center;padding:20px;background:rgba(9,24,44,.58)}
.exp-reception-modal__dialog{width:min(100%,480px);padding:25px;border:1px solid var(--c-border);border-radius:16px;background:#fff;box-shadow:0 24px 70px rgba(9,24,44,.24)}
.exp-reception-modal__icon{display:grid;place-items:center;width:42px;height:42px;border-radius:12px;background:#fff3db;color:#93600d}
.exp-reception-modal__dialog h3{margin:16px 0 8px;font-size:20px;color:var(--c-text)}
.exp-reception-modal__dialog p{margin:0;color:var(--c-text-2);font-size:14px;line-height:1.55}
.exp-reception-modal__actions{display:flex;justify-content:flex-end;gap:9px;margin-top:24px}
.exp-reception-modal__actions button{min-height:39px;padding:8px 16px;border-radius:8px;font:inherit;font-weight:700;cursor:pointer}
.exp-reception-modal__cancel{border:1px solid var(--c-border-strong);background:#fff;color:var(--c-text)}
.exp-reception-modal__confirm{border:1px solid var(--c-brand-text);background:var(--c-brand-text);color:#fff}
.exp-reception-modal__actions button:focus-visible{outline:3px solid rgba(0,125,111,.3);outline-offset:2px}
</style>

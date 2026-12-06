<script setup>
import { ref, nextTick } from 'vue';
import Button from 'primevue/button';
import { CalendarClock, ArrowRight, Send, LockKeyhole } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const deadline = ref(props.state.dateValue || '');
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
  <section class="exp-reception" id="recepcion-cotizaciones">
    <div class="exp-reception__head"><span class="exp-reception__icon"><CalendarClock :size="20" aria-hidden="true" /></span><div><span class="eyebrow">COTIZACIONES</span><h3>Recepción de cotizaciones</h3><p>{{ state.closed ? `Cerrada${state.closedAt ? ` el ${state.closedAt}` : state.expired ? ' · Plazo vencido' : ''}` : state.deadlineText ? `Abierta hasta el ${state.deadlineText}` : 'Defina un plazo para invitar a cotizar.' }}</p></div><span class="status" :class="state.closed ? 'warning' : state.deadlineText ? 'info' : 'neutral'">{{ state.closed ? 'Cerrada' : state.deadlineText ? 'Abierta' : 'Sin plazo' }}</span></div>
    <div v-if="!state.closed || !state.selected" class="exp-reception__metrics"><div><strong>{{ state.total }}</strong><span>Registrados</span></div><div><strong>{{ state.invited }}</strong><span>Con invitación vigente</span></div><div><strong>{{ state.quoted }}</strong><span>Cotizaron por el portal</span></div></div>
    <p v-else class="exp-reception__completed">La recepción terminó. Consulte cada participante y abra el historial si necesita revisar los envíos.</p>
    <div v-if="state.closed && !state.selected" class="exp-reception__next"><div><strong>Ya puede comparar las ofertas</strong><p>La evaluación con IA es opcional antes de registrar su decisión.</p></div><a class="btn btn-sm" href="#tab-seleccion" data-ir-tab="seleccion">Ir a Selección <ArrowRight :size="16" /></a></div>
    <p v-if="state.blocked" class="exp-reception__pending">Aún no cotizan: {{ state.pendingNames.join(', ') }}. La selección se habilita cuando todos coticen, venza el plazo o cierre la recepción.</p>
    <div v-if="state.canManage" class="exp-reception__actions"><div class="exp-reception__action"><strong>Plazo de cotización</strong><small>{{ state.closed ? 'Defina una nueva fecha para volver a recibir cotizaciones.' : 'La misma fecha se aplica a todos los invitados.' }}</small><form :action="state.urls.deadline" method="post" @submit="submitDate"><label for="recepcion-fecha-limite">{{ state.closed ? 'Nuevo plazo' : 'Fecha y hora límite' }}</label><input id="recepcion-fecha-limite" v-model="deadline" type="datetime-local" name="fecha_limite" required :aria-invalid="!!state.dateError" /><small v-if="state.dateError" class="state-error">{{ state.dateError }}</small><div class="exp-reception__buttons"><Button type="submit" :label="state.closed ? 'Reabrir con este plazo' : state.deadlineText ? 'Ampliar plazo' : 'Fijar plazo'" :disabled="pending" /><Button v-if="state.inviteWithDeadline" type="submit" :formaction="state.urls.inviteAll" :label="`Invitar a todos (${state.uninvitedNames.length})`" severity="secondary" :disabled="pending" @click="confirmAction($event, `¿Enviar la invitación a ${state.uninvitedNames.length} ${plural(state.uninvitedNames.length)} con este plazo?`)" /><Button v-if="state.resendWithDeadline" type="submit" :formaction="state.urls.resendAll" :label="`Reenviar pendientes (${state.pendingNames.length})`" severity="secondary" :disabled="pending" @click="confirmAction($event, `¿Reenviar la invitación a ${state.pendingNames.length} ${plural(state.pendingNames.length)} con este plazo?`)" /></div></form></div>
    <div v-if="!state.closed" class="exp-reception__action"><strong>Invitaciones</strong><small>{{ state.uninvitedNames.length }} sin invitar · {{ state.pendingNames.length }} pendientes de cotización</small><div class="exp-reception__buttons"><form v-if="state.uninvitedNames.length && !state.inviteWithDeadline" :action="state.urls.inviteAll" method="post" @submit="confirmAction($event, `¿Invitar a ${state.uninvitedNames.length} ${plural(state.uninvitedNames.length)}?`)"><Button type="submit" :disabled="pending" :label="`Invitar a todos (${state.uninvitedNames.length})`"><template #icon><Send :size="16" /></template></Button></form><form v-if="state.pendingNames.length && state.deadlineText" :action="state.urls.resendAll" method="post" @submit="confirmAction($event, `¿Reenviar la invitación a ${state.pendingNames.length} ${plural(state.pendingNames.length)}?`)"><Button type="submit" severity="secondary" :disabled="pending" :label="`Reenviar pendientes (${state.pendingNames.length})`" /></form><span v-if="!state.uninvitedNames.length && !state.pendingNames.length" class="hint-text">No hay invitaciones pendientes.</span></div></div>
    <form v-if="!state.closed && state.deadlineText" class="exp-reception__close" :action="state.urls.close" method="post" @submit="confirmAction($event, '¿Cerrar ahora la recepción? Después del cierre no se aceptarán nuevas cotizaciones ni invitaciones. Podrá reabrirla con un nuevo plazo.')"><LockKeyhole :size="18" aria-hidden="true" /><span>¿Terminó la recepción? Ciérrela para continuar con la evaluación.</span><button type="submit" class="exp-reception__close-button" :disabled="pending"><LockKeyhole :size="16" aria-hidden="true" />{{ pending ? 'Cerrando…' : 'Cerrar recepción' }}</button></form></div>
    <Teleport to="body"><div v-if="confirmation" class="exp-reception-modal" @click.self="cancelConfirmation" @keydown.esc="cancelConfirmation"><div class="exp-reception-modal__dialog" role="alertdialog" aria-modal="true" aria-labelledby="exp-reception-modal-title" aria-describedby="exp-reception-modal-message"><span class="exp-reception-modal__icon"><LockKeyhole :size="21" aria-hidden="true" /></span><h3 id="exp-reception-modal-title">Confirme la acción</h3><p id="exp-reception-modal-message">{{ confirmation }}</p><div class="exp-reception-modal__actions"><button type="button" class="exp-reception-modal__cancel" @click="cancelConfirmation">Cancelar</button><button ref="confirmButton" type="button" class="exp-reception-modal__confirm" @click="acceptConfirmation">Confirmar</button></div></div></div></Teleport>
  </section>
</template>

<style scoped>
.exp-reception__close-button{display:inline-flex;align-items:center;justify-content:center;gap:8px;flex:none;min-height:42px;padding:10px 16px;border:1px solid #a56b14;border-radius:9px;background:#fff7e8;color:#754609;font:inherit;font-size:14px;font-weight:700;line-height:1.2;white-space:nowrap;cursor:pointer;transition:background .15s,box-shadow .15s}
.exp-reception__close-button:hover:not(:disabled){background:#ffebc4;box-shadow:0 3px 9px rgba(117,70,9,.12)}
.exp-reception__close-button:focus-visible{outline:3px solid rgba(165,107,20,.3);outline-offset:2px}
.exp-reception__close-button:disabled{opacity:.6;cursor:wait}
@media(max-width:700px){.exp-reception__close-button{width:100%}}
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

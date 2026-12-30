<script setup>
import { ref, nextTick } from 'vue';
import Button from 'primevue/button';
import { PenLine, Trash2, Send, Copy, Clock3, Check, X } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true }, mode: { type: String, default: 'quotation' } });
const editing = ref(false);
const email = ref(props.state.email || '');
const phone = ref(props.state.phone || '');
const editEmail = ref(null);
const copied = ref(false);
const busy = ref(false);
function toggleEdit() { editing.value = !editing.value; if (editing.value) nextTick(() => editEmail.value?.focus()); }
function cancelEdit() { email.value = props.state.email || ''; phone.value = props.state.phone || ''; editing.value = false; }
function confirmRemove(event) { if (!confirm(`¿Eliminar a ${props.state.name} del expediente? También se borrarán sus documentos. Esta acción no se puede deshacer.`)) event.preventDefault(); else busy.value = true; }
function confirmInvite(event) {
  if (!props.state.email) { event.preventDefault(); alert(`${props.state.name} no tiene correo registrado. Edítelo antes de invitarlo.`); return; }
  if (props.state.invitedAt && !confirm(`¿Volver a enviar la invitación a ${props.state.name} (${props.state.email})?`)) { event.preventDefault(); return; }
  busy.value = true;
}
async function copyLink() { try { await navigator.clipboard.writeText(props.state.portalLink); copied.value = true; setTimeout(() => copied.value = false, 1500); } catch { copied.value = false; } }
</script>

<template>
  <div class="exp-provider-head"><div class="provider-card-top"><div><strong>{{ state.name }}</strong><small class="exp-provider-head__meta"><span class="provider-tag">{{ state.code.length === 8 ? 'DNI' : 'RUC' }} {{ state.code }}</span><span v-if="state.personType" class="provider-tag">{{ state.personType }}</span><span v-if="state.email">{{ state.email }}</span><span v-if="state.phone">{{ state.phone }}</span></small></div><div class="provider-card-actions"><span class="provider-status-badge" :class="state.status.toLowerCase()">{{ state.statusLabel }}</span><Button v-if="mode === 'registration' && state.canEdit" type="button" outlined size="small" label="Editar contacto" :aria-expanded="editing" :aria-controls="`provider-edit-${state.id}`" @click="toggleEdit"><template #icon><PenLine :size="15" /></template></Button><form v-if="mode === 'registration' && state.canDelete" :action="state.urls.delete" method="post" @submit="confirmRemove"><Button type="submit" severity="danger" text size="small" label="Eliminar" :disabled="busy" :aria-label="`Eliminar a ${state.name} del expediente`"><template #icon><Trash2 :size="15" /></template></Button></form></div></div>
    <div v-if="mode === 'quotation' && state.receptionEnabled" class="provider-invitar"><small v-if="state.quotedAt" class="hint-text">Cotizó por el portal el {{ state.quotedAt }}.</small><small v-else-if="state.invitedAt" class="hint-text">Invitado el {{ state.invitedAt }}; aún no envía su cotización.</small><small v-else-if="state.canInvite" class="hint-text">Aún no se le invitó a cotizar.</small><span v-if="state.invitedAt && state.deadlineText" class="provider-plazo" :class="{ vencido: state.receptionClosed }"><Clock3 :size="14" aria-hidden="true" />{{ state.receptionClosed ? 'Recepción cerrada' : `Plazo: hasta el ${state.deadlineText}` }}</span><form v-if="state.canInvite && !state.receptionClosed" class="provider-invitar-form" :action="state.urls.invite" method="post" @submit="confirmInvite"><label v-if="!state.deadlineText" class="provider-invitar-plazo"><span>Plazo para cotizar (para todos)</span><input type="datetime-local" name="fecha_limite" required :value="state.dateValue" /></label><Button type="submit" severity="secondary" size="small" :label="state.invitedAt ? 'Reenviar invitación' : 'Invitar a cotizar'" :disabled="busy"><template #icon><Send :size="15" /></template></Button></form></div>
    <div v-if="mode === 'quotation' && state.portalLink && state.canManage" class="provider-enlace"><input type="text" readonly :value="state.portalLink" :aria-label="`Enlace del portal para ${state.name}`" @click="$event.target.select()" /><Button type="button" outlined size="small" :label="copied ? 'Copiado' : 'Copiar enlace'" @click="copyLink"><template #icon><Copy :size="15" /></template></Button></div>
    <form v-if="state.canEdit && editing" :id="`provider-edit-${state.id}`" class="provider-edit-form exp-provider-head__edit" :action="state.urls.edit" method="post" @submit="busy = true"><div class="field-group"><label :for="`provider-edit-email-${state.id}`">Correo electrónico</label><input :id="`provider-edit-email-${state.id}`" ref="editEmail" v-model="email" type="email" name="email" placeholder="correo@proveedor.com" /><small class="hint-text">Se usa para notificarle la orden.</small></div><div class="field-group"><label :for="`provider-edit-telefono-${state.id}`">Teléfono</label><input :id="`provider-edit-telefono-${state.id}`" v-model="phone" type="tel" inputmode="numeric" name="telefono" minlength="9" maxlength="9" pattern="[0-9]{9}" @input="phone = phone.replace(/\D/g, '').slice(0, 9)" /></div><div class="provider-edit-actions"><Button type="submit" severity="secondary" size="small" label="Guardar cambios" :disabled="busy"><template #icon><Check :size="15" /></template></Button><Button type="button" text size="small" label="Cancelar" @click="cancelEdit"><template #icon><X :size="15" /></template></Button></div></form>
  </div>
</template>

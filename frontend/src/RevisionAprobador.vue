<script setup>
import { computed, nextTick, ref } from 'vue';
import Button from 'primevue/button';
import Dialog from 'primevue/dialog';
import Tag from 'primevue/tag';
import Textarea from 'primevue/textarea';
import { ArrowUpRight, Check, CircleAlert, FileText, Maximize2, Minus, RotateCcw, X } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const docs = computed(() => props.state.documents || []);
const reviewDocs = computed(() => docs.value.filter(doc => doc.url || doc.required));
const absentOptionalDocs = computed(() => docs.value.filter(doc => !doc.url && !doc.required));
const activeKey = ref(docs.value.find(doc => doc.url)?.key || null);
const activeDoc = computed(() => docs.value.find(doc => doc.key === activeKey.value) || null);
const missingFormat = computed(() => !props.state.notSent && docs.value.some(doc => doc.key === 'formato' && !doc.url));
const choice = ref(props.state.draft?.decision || '');
const observation = ref(props.state.draft?.observaciones || '');
const confirmation = ref(false);
const fullscreen = ref(false);
const form = ref(null);
const confirmed = ref(false);
const requiresObservation = computed(() => choice.value && choice.value !== 'APROBAR');
const actionText = computed(() => ({ APROBAR: `Aprobar nivel ${props.state.currentLevel}`, DEVOLVER_CON_OBSERVACIONES: 'Devolver al analista', RECHAZAR: 'Rechazar expediente' })[choice.value] || 'Elija una decisión');
const confirmationText = computed(() => {
  const code = props.state.code;
  if (choice.value === 'APROBAR') return `¿Aprobar el expediente ${code} en el nivel ${props.state.currentLevel}? ${props.state.lastLevel ? 'Es el último nivel: el analista podrá cotizar.' : 'Pasará al siguiente nivel de aprobación.'}`;
  if (choice.value === 'DEVOLVER_CON_OBSERVACIONES') return `¿Devolver el expediente ${code} al analista? La aprobación empezará de nuevo desde el nivel 1.`;
  return `¿Rechazar el expediente ${code}? Quedará cerrado y no se podrá continuar.`;
});
const phaseTitle = computed(() => {
  const s = props.state;
  if (s.inApproval) return `Nivel ${s.currentLevel} de ${s.totalLevels} en curso`;
  if (s.notSent) return 'Aún no enviado a aprobación';
  if (s.status === 'CANCELADO') return s.rejected ? 'Expediente rechazado' : 'Expediente cancelado';
  if (['PENDIENTE_REGISTRO_PROVEEDORES','PENDIENTE_EVALUACION','EN_EVALUACION','PENDIENTE_CUADRO_COMPARATIVO','PENDIENTE_VALIDACION_TECNICA','PENDIENTE_ORDEN','ORDEN_EMITIDA','ORDEN_NOTIFICADA','CULMINADO'].includes(s.status)) return 'Expediente aprobado';
  return s.statusLabel;
});
function statusText(doc) {
  if (doc.url) return doc.key === 'tecnico' && props.state.technicalId ? 'Firmado y verificado' : doc.required ? 'Adjuntado' : 'Opcional adjunto';
  return doc.required ? (props.state.notSent ? 'Pendiente' : 'Falta') : 'Opcional: no adjuntado';
}
function choose(value) { choice.value = value; if (value !== 'APROBAR') nextTick(() => document.getElementById('observaciones')?.focus()); }
function submit(event) {
  if (requiresObservation.value && !observation.value.trim()) {
    event.preventDefault();
    const field = document.getElementById('observaciones');
    field?.setCustomValidity('Escriba una observación; no puede quedar en blanco.');
    field?.reportValidity(); field?.focus();
    return;
  }
  if (!confirmed.value) { event.preventDefault(); confirmation.value = true; }
}
function confirmDecision() { confirmed.value = true; confirmation.value = false; nextTick(() => form.value?.requestSubmit()); }
</script>

<template>
  <div class="ra-page">
    <div v-if="!state.erpAvailable" class="ra-alert ra-alert--warning" role="status"><CircleAlert :size="18" /><span>No se pudo consultar Spring. El objeto, el área, el monto y el formato de requerimiento pueden no estar disponibles.</span></div>
    <section class="ra-hero" aria-labelledby="ra-title">
      <div class="ra-hero__top"><Tag :value="state.statusLabel" :severity="state.statusTone === 'ok' ? 'success' : state.statusTone === 'warning' ? 'warn' : 'info'" rounded /><span class="ra-hero__code">{{ state.code }}</span><Button as="a" :href="`/expedientes/${state.id}`" severity="secondary" text size="small"><FileText :size="16" /> Ver expediente</Button></div>
      <h2 id="ra-title">{{ state.object }}</h2>
      <dl class="ra-facts"><div class="ra-fact--primary"><dt>Monto estimado</dt><dd>{{ state.amount }}</dd></div><div class="ra-fact--primary"><dt>Área usuaria</dt><dd>{{ state.area }}</dd></div><div class="ra-fact--primary"><dt>Requerimiento</dt><dd>{{ state.requirement }}</dd></div></dl><dl class="ra-people"><div><dt>Requerimiento elaborado por</dt><dd>{{ state.requester }}</dd></div><div><dt>Analista a cargo</dt><dd>{{ state.analyst }}</dd></div></dl>

    </section>
    <div class="ra-layout">
      <div class="ra-main">
        <div v-if="state.reply" class="ra-alert" role="note"><strong>Respuesta del analista a las observaciones</strong><p>{{ state.reply }}</p></div>
        <section class="ra-card ra-docs" aria-labelledby="ra-docs-title"><header class="ra-section-head"><div><h2 id="ra-docs-title">Documentos para revisar</h2><p>Seleccione el archivo que desea consultar.</p></div></header>
          <div v-if="missingFormat" class="ra-alert ra-alert--warning" role="alert">No existe una copia archivada del requerimiento. Devuelva el expediente para que el analista lo reenvíe con el formato archivado.</div>
          <div class="ra-doc-list" role="tablist" aria-label="Documentos del expediente"><button v-for="doc in reviewDocs" :key="doc.key" type="button" role="tab" class="ra-doc-option" :class="{ active: activeKey === doc.key, missing: !doc.url, required: doc.required && !doc.url && !state.notSent }" :disabled="!doc.url" :aria-selected="activeKey === doc.key" @click="activeKey = doc.key"><span class="ra-doc-icon"><Check v-if="doc.url" :size="16" /><CircleAlert v-else-if="doc.required && !state.notSent" :size="16" /><Minus v-else :size="16" /></span><span><strong>{{ doc.title }}</strong><small>{{ statusText(doc) }}</small></span><span v-if="activeKey === doc.key" class="ra-doc-selected">Seleccionado</span></button></div>
          <div v-if="absentOptionalDocs.length" class="ra-doc-optional"><span class="ra-doc-optional__label">Opcionales sin adjuntar</span><ul><li v-for="doc in absentOptionalDocs" :key="doc.key" class="ra-doc-unavailable"><Minus :size="14" aria-hidden="true" /><span>{{ doc.title }}</span></li></ul></div>
          <div v-if="activeDoc?.url" class="ra-preview" role="tabpanel" :aria-label="`Vista previa de ${activeDoc.title}`"><div class="ra-preview__bar"><strong>{{ activeDoc.title }}</strong><div><Button type="button" severity="secondary" outlined size="small" @click="fullscreen = true"><Maximize2 :size="14" /> Ampliar</Button><Button as="a" :href="activeDoc.url" target="_blank" rel="noopener" severity="secondary" outlined size="small"><ArrowUpRight :size="14" /> Abrir PDF</Button></div></div><iframe :key="activeDoc.url" :src="`${activeDoc.url}#toolbar=1&navpanes=0`" :title="`PDF ${activeDoc.title}`" loading="lazy" /><p class="ra-preview__mobile"><Button as="a" :href="activeDoc.url" target="_blank" rel="noopener">Abrir {{ activeDoc.title }} en PDF <ArrowUpRight :size="16" /></Button></p></div>
          <div v-else class="ra-empty">Aún no hay documentos disponibles para revisar.</div>
        </section>
        <section v-if="state.history.length" class="ra-card ra-history"><header class="ra-section-head"><div><span class="ra-kicker">HISTORIAL</span><h2>Decisiones registradas</h2></div></header><ol><li v-for="(entry, index) in state.history" :key="index"><Tag :value="entry.label" :severity="entry.decision === 'APROBADO' ? 'success' : entry.decision === 'RECHAZADO' ? 'danger' : 'warn'" /><div><strong>{{ entry.name }}<span v-if="entry.level"> · nivel {{ entry.level }}</span></strong><small>{{ entry.date }}</small><p v-if="entry.observation">{{ entry.observation }}</p></div></li></ol></section>
        <section v-if="state.items?.length" class="ra-card ra-items" aria-labelledby="ra-items-title">
          <header class="ra-section-head"><div><h2 id="ra-items-title">Ítems del requerimiento <small>({{ state.items.length }})</small></h2></div></header>
          <ol><li v-for="(item, index) in state.items" :key="item.secuencia ?? index"><span class="ra-items__number">{{ item.secuencia ?? index + 1 }}</span><div><strong>{{ item.descripcion || 'Sin descripción' }}</strong><small>Cantidad: {{ item.cantidad ?? '—' }} · Unidad: {{ item.unidad || '—' }}</small></div></li></ol>
        </section>
      </div>
      <aside class="ra-side"><section class="ra-card ra-decision" aria-labelledby="ra-decision-title"><header class="ra-decision-head"><span class="ra-decision-head__icon"><FileText :size="21" aria-hidden="true" /></span><div><span class="ra-kicker">{{ state.canDecide ? `Nivel ${state.currentLevel} de ${state.totalLevels} · Su turno` : 'APROBACIÓN ESCALONADA' }}</span><h2 id="ra-decision-title">{{ state.canDecide ? 'Su decisión' : phaseTitle }}</h2></div></header>
        <div v-if="state.inApproval && state.blocked" class="ra-alert ra-alert--warning" role="note"><strong>No puede decidir sobre este expediente</strong><p>{{ state.blockReason || 'El analista responsable no puede aprobar su propio expediente.' }}</p></div>
        <div v-else-if="state.inApproval && state.alreadyApproved" class="ra-alert" role="status">Ya registró su aprobación. El expediente sigue por los demás niveles.</div>
        <form v-else-if="state.canDecide" id="decision-form" ref="form" :action="`/expedientes/${state.id}/decision-aprobacion`" method="post" @submit="submit"><fieldset><legend class="sr-only">Decisión sobre el expediente {{ state.code }}</legend><div class="ra-choices"><label v-for="item in [{ value: 'APROBAR', title: 'Aprobar', text: state.lastLevel ? 'Es el último nivel: el analista podrá cotizar.' : 'Pasa al siguiente nivel.', icon: Check }, { value: 'DEVOLVER_CON_OBSERVACIONES', title: 'Devolver con observaciones', text: 'Se devuelve a quien lo envió para que corrija y reenvíe. Vuelve al nivel 1.', icon: RotateCcw }, { value: 'RECHAZAR', title: 'Rechazar', text: 'El expediente se cierra y no continúa.', icon: X }]" :key="item.value" class="ra-choice" :data-decision="item.value" :class="{ selected: choice === item.value, disabled: item.value === 'APROBAR' && state.missingRequired.length }"><input type="radio" name="decision" :value="item.value" :checked="choice === item.value" :disabled="item.value === 'APROBAR' && state.missingRequired.length" required @change="choose(item.value)" /><span class="ra-choice__icon"><component :is="item.icon" :size="19" aria-hidden="true" /></span><span class="ra-choice__text"><strong>{{ item.title }}</strong><small>{{ item.value === 'APROBAR' && state.missingRequired.length ? `No puede aprobar: falta ${state.missingRequired.join(', ')}.` : item.text }}</small></span></label></div><label class="ra-observation" for="observaciones">Observaciones <span>{{ requiresObservation ? 'Obligatorias' : 'Opcionales al aprobar' }}</span></label><Textarea id="observaciones" v-model="observation" name="observaciones" rows="4" :required="!!requiresObservation" :placeholder="choice === 'DEVOLVER_CON_OBSERVACIONES' ? 'Describa qué debe corregir el analista.' : choice === 'RECHAZAR' ? 'Explique el motivo del rechazo.' : 'Agregue una nota si lo necesita.'" @input="$event.target.setCustomValidity('')" /><Button id="confirm-decision-btn" type="submit" :disabled="!choice" :severity="choice === 'RECHAZAR' ? 'danger' : undefined" class="ra-submit">{{ actionText }}</Button></fieldset></form>
        <div v-else-if="state.notSent" class="ra-alert">El analista aún no envía el expediente. Recibirá un aviso cuando llegue su turno.</div>
        <div v-else-if="state.inApproval && state.isApprover" class="ra-alert">Todavía no es su turno. Recibirá un correo cuando corresponda decidir.</div>
        <p v-else-if="!state.inApproval && !state.rejected" class="ra-context">Consulte el avance y las decisiones registradas.</p>
        <div v-if="state.levels.length" class="ra-levels"><h3>Niveles de aprobación</h3><ol><li v-for="level in state.levels" :key="level.number"><span class="ra-level-mark">{{ level.status === 'aprobado' ? '✓' : level.number }}</span><div><strong>Nivel {{ level.number }}</strong><Tag :value="level.status === 'aprobado' ? 'Aprobado' : level.status === 'en_curso' ? 'En curso' : 'En espera'" :severity="level.status === 'aprobado' ? 'success' : level.status === 'en_curso' ? 'info' : 'secondary'" /><span v-if="level.role" class="ra-level-role">{{ level.role }}</span><small v-for="person in level.people" :key="person.name">{{ person.name }}{{ person.approved ? ' · aprobó' : '' }}</small></div></li></ol></div>
      </section>

      </aside>
    </div>
    <Dialog v-model:visible="fullscreen" modal :header="activeDoc?.title || 'Documento'" class="ra-fullscreen"><iframe v-if="fullscreen && activeDoc?.url" :src="`${activeDoc.url}#toolbar=1&navpanes=0`" :title="`PDF ${activeDoc.title} ampliado`" /></Dialog>
    <Dialog v-model:visible="confirmation" modal header="Confirme su decisión" :style="{ width: 'min(480px, 94vw)' }"><p>{{ confirmationText }}</p><template #footer><Button type="button" severity="secondary" text @click="confirmation = false">Volver</Button><Button type="button" :severity="choice === 'RECHAZAR' ? 'danger' : undefined" @click="confirmDecision">{{ actionText }}</Button></template></Dialog>
  </div>
</template>

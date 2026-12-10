<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import Button from 'primevue/button';
import { ChevronDown, Clock3, FileClock, History } from '@lucide/vue';
import DocumentoRevisionIA from './DocumentoRevisionIA.vue';

const props = defineProps({ state: { type: Object, required: true } });
const open = ref(false);
const activeEdition = ref(null);
const activeEvents = ref(false);
const editionsLabel = computed(() => `${props.state.editions.length} ${props.state.editions.length === 1 ? 'edición registrada' : 'ediciones registradas'}`);
function toggleEdition(index) { activeEdition.value = activeEdition.value === index ? null : index; }
function onNavigate(event) { if (event.detail?.href === '#historial-documento') open.value = true; }
onMounted(() => window.addEventListener('documento:navigate', onNavigate));
onBeforeUnmount(() => window.removeEventListener('documento:navigate', onNavigate));
</script>

<template>
  <section id="historial-documento" class="dv-secondary-disclosure dv-secondary-vue">
    <Button type="button" severity="secondary" text class="dv-secondary-vue__toggle" :aria-expanded="open" aria-controls="dv-secondary-vue-body" @click="open = !open">
      <span class="dv-secondary-disclosure__icon" aria-hidden="true"><Clock3 :size="19" /></span><span><strong>Historial y herramientas</strong><small>Consulte los cambios, eventos y la revisión opcional con IA cuando los necesite.</small></span><span class="dv-secondary-disclosure__action">{{ open ? 'Ocultar' : 'Mostrar' }}</span><ChevronDown :size="17" class="dv-secondary-vue__chevron" :class="{ 'is-open': open }" aria-hidden="true" />
    </Button>
    <div v-if="open" id="dv-secondary-vue-body" class="dv-secondary-disclosure__body">
      <DocumentoRevisionIA :state="{ id: state.id, type: state.type, canReview: state.canReviewIA, available: state.iaAvailable }" />
      <section class="card dv-history dv-history-vue">
        <Button type="button" severity="secondary" text class="dv-history-summary" :aria-expanded="activeEdition !== null" @click="activeEdition = activeEdition === null ? 0 : null"><span class="dv-history-icon" aria-hidden="true"><History :size="18" /></span><span><strong>Resumen de cambios</strong><small>{{ editionsLabel }}</small></span><ChevronDown :size="16" aria-hidden="true" /></Button>
        <div v-if="activeEdition !== null" class="dv-edit-list"><p class="dv-history-intro">Cada guardado conserva los datos anteriores. Los documentos enviados permanecen disponibles para consulta.</p><template v-if="state.editions.length"><article v-for="(edition, index) in state.editions" :key="edition.number" class="dt-historial"><Button type="button" severity="secondary" text class="dv-history-vue__edition" :aria-expanded="activeEdition === index" @click="toggleEdition(index)"><span class="dv-history-main"><strong>Edición {{ edition.number }}</strong><small>{{ edition.author }}</small></span><span class="dv-history-state" :class="edition.sent || edition.providers ? 'sent' : 'draft'">{{ edition.providers ? 'Proveedores registrados' : edition.sent ? 'Enviada a revisión' : 'Borrador guardado' }}</span><time :datetime="edition.iso">{{ edition.date }}<small>{{ edition.time }}</small></time></Button><div v-if="activeEdition === index" class="dv-history-body"><div class="dv-history-actions"><span class="dv-version-chip">Versión {{ edition.version }}</span><a v-if="edition.sent" class="dv-link" :href="`/documentos-tecnicos/${state.id}/word?edicion=${edition.number}`">Descargar Word conservado</a><a v-if="edition.providers" class="dv-link" :href="`/documentos-tecnicos/${state.id}/proveedores?edicion=${edition.number}`">Ver proveedores de esta edición</a></div><div v-for="(change, changeIndex) in edition.changes" :key="changeIndex" class="dt-cambio"><strong>{{ change.label }}</strong><div class="dt-comparar"><div><small>Antes</small><pre>{{ change.before ?? 'Sin dato' }}</pre></div><div><small>Después</small><pre>{{ change.after ?? 'Sin dato' }}</pre></div></div></div><p v-if="!edition.changes.length" class="dv-history-empty">Esta edición no modificó el contenido del documento.</p></div></article></template><p v-else class="dv-history-empty">Todavía no hay ediciones registradas.</p></div>
      </section>
      <section class="card dv-history dv-history-vue"><Button type="button" severity="secondary" text class="dv-history-summary" :aria-expanded="activeEvents" @click="activeEvents = !activeEvents"><span class="dv-history-icon review" aria-hidden="true"><FileClock :size="18" /></span><span><strong>Historial del documento</strong><small>Revisiones, plazos y archivos conservados</small></span><ChevronDown :size="16" aria-hidden="true" /></Button><div v-if="activeEvents" class="dv-event-timeline"><article v-for="event in state.events" :key="event.id" class="dv-event" :class="event.tone"><span class="dv-event-marker" aria-hidden="true" /><div class="dv-event-card"><header><span class="dv-version-chip">Versión {{ event.version }}</span><strong>{{ event.label }}</strong><time :datetime="event.iso">{{ event.date }}</time></header><p v-if="event.comment">{{ event.comment }}</p><a v-if="event.hasPdf" class="btn ghost sm" :href="`/tdr-eett/${state.id}/archivo?rev=${event.id}`" target="_blank" rel="noopener">Abrir PDF conservado</a></div></article><p v-if="!state.events.length" class="dv-history-empty">Todavía no hay eventos registrados.</p></div></section>
      <details v-if="state.isAdmin" class="card"><summary>Entrega de avisos</summary><p v-for="(notice, index) in state.notices" :key="index">{{ notice.subject }} · {{ notice.status }} · Intentos: {{ notice.attempts }}<br v-if="notice.error" />{{ notice.error }}</p><form :action="`/documentos-tecnicos/${state.id}/reintentar-avisos`" method="post"><Button type="submit" severity="secondary" outlined>Reintentar avisos pendientes</Button></form></details>
    </div>
  </section>
</template>

<style scoped>
.dv-secondary-vue__chevron{flex:none;color:var(--c-muted);transition:transform .2s}
.dv-secondary-vue__chevron.is-open{transform:rotate(180deg)}
.dv-secondary-vue__toggle:hover{background:var(--c-surface-2)}
@media(max-width:600px){.dv-secondary-disclosure__action{display:none}}
</style>

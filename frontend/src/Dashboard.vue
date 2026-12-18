<script setup>
import { computed, ref } from 'vue';

const props = defineProps({ state: { type: Object, required: true } });
const filter = ref('todas');
const counts = computed(() => props.state.counts || {});
const tasks = computed(() => props.state.tasks || []);
const alerts = computed(() => props.state.deadlines || []);
const summary = computed(() => props.state.summary || {});
const kpis = computed(() => (summary.value.items || []).filter(item => item.valor));
const filteredTasks = computed(() => tasks.value.filter(task => filter.value === 'todas' || (filter.value === 'urgentes' && task.urgente) || task.grupo === filter.value));
const filters = computed(() => [
  ['todas', 'Todas', counts.value.todas || 0],
  ['urgentes', 'Urgentes', counts.value.urgentes || 0],
  ['expediente', 'Expedientes', counts.value.expedientes || 0],
  ['documento', 'Documentos', counts.value.documentos || 0],
].filter(([key, , value]) => value || key === 'todas' || key === 'urgentes'));
function icon(task) {
  const action = (task.accion || '').toLowerCase();
  if (task.urgencia === 'danger') return 'triangle-alert';
  if (task.urgencia === 'devuelto' || action.startsWith('corregir')) return 'pen-line';
  if (task.tipo === 'asignacion') return 'user-round-plus';
  if (task.tipo === 'aprobacion' || action.startsWith('verificar') || action.startsWith('revisar')) return 'square-check-big';
  return 'upload';
}
function iconTone(task) {
  const icons = { 'triangle-alert': 'urgente', 'pen-line': 'corregir', 'user-round-plus': 'asignar', 'square-check-big': 'verificar', upload: 'cargar' };
  return `mt-ico-${icons[icon(task)]}`;
}
function days(text) {
  const parts = String(text || '').split(' ');
  return parts.length === 2 ? parts : [text || '', ''];
}
</script>

<template>
  <div v-if="state.incomplete" class="notice warning" role="status">No se pudieron cargar todas sus tareas. Se muestra lo que sí se pudo leer; vuelva a cargar la página en unos minutos.</div>
  <div v-if="!state.erpAvailable" class="notice warning" role="status">No se pudo consultar el ERP Spring; el objeto de algunos expedientes puede aparecer como no disponible.</div>
  <section v-if="tasks.length" class="mt-focus" aria-labelledby="mt-vue-focus-title"><div class="mt-focus-icono" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><use :href="'/static/vendor/lucide/icons.svg#lucide-circle-check'" /></svg></div><div class="mt-focus-copy"><span>Bandeja personal</span><h2 id="mt-vue-focus-title">Requiere su atención</h2><p>Aquí aparecen únicamente las revisiones, firmas y decisiones asignadas a usted.</p></div><div class="mt-focus-datos" aria-label="Resumen de su bandeja"><div><strong class="tabular">{{ counts.todas }}</strong><span>{{ counts.todas === 1 ? 'pendiente' : 'pendientes' }}</span></div><div v-if="counts.urgentes" class="is-alert"><strong class="tabular">{{ counts.urgentes }}</strong><span>{{ counts.urgentes === 1 ? 'urgente' : 'urgentes' }}</span></div><div v-if="alerts.length" class="is-alert"><strong class="tabular">{{ alerts.length }}</strong><span>{{ alerts.length === 1 ? 'plazo en riesgo' : 'plazos en riesgo' }}</span></div></div></section>
  <div class="mt-layout" :class="{ 'mt-layout-solo': !alerts.length && !kpis.length }"><section class="mt-main" aria-labelledby="mt-vue-title" data-tour="panel-pendientes">
    <div v-if="counts.todas" class="mt-head"><div class="mt-head-texto"><h2 id="mt-vue-title">Pendientes que requieren su acción</h2><p>{{ counts.todas > 1 ? 'Ordenadas por urgencia' : 'Para hoy' }}<template v-if="counts.urgentes"> · <b class="mt-urgentes-txt">{{ counts.urgentes }} {{ counts.urgentes === 1 ? 'urgente' : 'urgentes' }}</b></template></p></div><div v-if="counts.todas > 1" class="mt-filtros" role="group" aria-label="Filtrar tareas" data-tour="panel-filtros"><button v-for="[key, label, value] in filters" :key="key" type="button" class="mt-chip" :aria-pressed="filter === key" @click="filter = key">{{ label }} <span class="mt-chip-n">{{ value }}</span></button></div></div><h2 v-else id="mt-vue-title" class="sr-only">Tareas</h2>
    <template v-if="tasks.length"><ul class="mt-lista" data-tour="panel-tareas"><li v-for="(task, index) in filteredTasks" :key="`${task.url}-${index}`" class="mt-tarea" :class="`u-${task.urgencia}`"><span class="mt-ico" :class="iconTone(task)" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><use :href="`/static/vendor/lucide/icons.svg#lucide-${icon(task)}`" /></svg></span><div class="mt-cuerpo"><div class="mt-linea1"><strong class="mt-accion"><span v-if="task.urgencia === 'danger'" class="sr-only">Urgente: </span><span v-else-if="task.urgencia === 'warning'" class="sr-only">Atención: </span>{{ task.accion }}</strong><span v-if="task.etiqueta" class="status" :class="task.etiqueta_clase">{{ task.etiqueta }}</span></div><p class="mt-linea2"><template v-if="task.codigo"><span class="mt-codigo">{{ task.codigo }}</span><span class="mt-sep" aria-hidden="true">·</span></template><span class="mt-objeto" :title="task.objeto">{{ task.objeto }}</span></p><p v-if="task.detalle" class="mt-detalle">{{ task.detalle }}</p></div><a class="btn sm mt-ir" :class="{ ghost: !task.urgente, 'btn-signature': task.url?.endsWith('#firma-tdr') }" :href="task.url">{{ task.boton }}<span v-if="task.codigo" class="sr-only">: {{ task.codigo }}</span></a></li></ul><p v-if="!filteredTasks.length" class="mt-filtro-vacio">No hay tareas con este filtro.</p></template>
    <div v-else class="card mt-aldia" data-tour="panel-tareas"><span class="mt-aldia-icono" aria-hidden="true"><svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><use :href="'/static/vendor/lucide/icons.svg#lucide-circle-check'" /></svg></span><div><span class="mt-aldia-kicker">{{ state.orientation ? 'Bienvenida' : 'Bandeja personal' }}</span><strong>No tiene acciones pendientes</strong><template v-if="state.orientation"><p>{{ state.orientation.detalle }}</p><a :href="state.orientation.url">{{ state.orientation.boton }}</a></template><p v-else-if="state.approverOnly">Cuando un expediente llegue a su turno de aprobación, aparecerá aquí y recibirá una notificación.</p><p v-else>Las revisiones, firmas y decisiones aparecerán aquí cuando requieran su intervención.</p></div></div>
  </section><div v-if="alerts.length || kpis.length" class="mt-lateral" role="complementary" aria-label="Plazos y resumen"><section v-if="alerts.length" class="card mt-plazos" aria-labelledby="mt-vue-plazos-title" data-tour="panel-plazos"><div class="mt-card-head"><h2 id="mt-vue-plazos-title">Plazos</h2><span v-if="state.deadlineCounts.vencidos" class="status danger">{{ state.deadlineCounts.vencidos }} vencidos</span><span v-if="state.deadlineCounts.atrasados" class="status danger">{{ state.deadlineCounts.atrasados }} atrasados</span></div><ul class="mt-plazos-lista"><li v-for="(alert, index) in alerts.slice(0, 5)" :key="index" class="mt-plazo" :class="alert.gravedad"><span class="mt-plazo-dias" aria-hidden="true"><strong>{{ days(alert.dias_texto)[0] }}</strong><span>{{ days(alert.dias_texto)[1] }}</span></span><div class="mt-plazo-texto"><a :href="alert.url"><span class="sr-only">{{ alert.gravedad === 'danger' ? 'Urgente: ' : 'Atención: ' }}</span>{{ alert.titulo }}</a><small>{{ alert.detalle }}</small></div></li></ul><details v-if="alerts.length > 5" class="mt-plazos-mas"><summary>Ver todas ({{ alerts.length }})</summary><ul class="mt-plazos-lista"><li v-for="(alert, index) in alerts.slice(5)" :key="index" class="mt-plazo" :class="alert.gravedad"><span class="mt-plazo-dias" aria-hidden="true"><strong>{{ days(alert.dias_texto)[0] }}</strong><span>{{ days(alert.dias_texto)[1] }}</span></span><div class="mt-plazo-texto"><a :href="alert.url">{{ alert.titulo }}</a><small>{{ alert.detalle }}</small></div></li></ul></details></section><section v-if="kpis.length" class="card mt-resumen" aria-labelledby="mt-vue-resumen-title" data-tour="panel-resumen"><h2 id="mt-vue-resumen-title">{{ summary.titulo }}</h2><p class="mt-resumen-ayuda">{{ summary.ayuda || 'Pulse una cifra para ver la lista.' }}</p><ul class="mt-kpis"><li v-for="(kpi, index) in kpis" :key="index" class="u-span-all"><a v-if="kpi.url" class="mt-kpi" :class="{ 'is-zero': kpi.tono === 'neutral' }" :href="kpi.url"><span class="mt-kpi-valor tabular">{{ kpi.valor }}</span><span class="mt-kpi-etiqueta">{{ kpi.etiqueta }}</span><span v-if="kpi.ayuda" class="mt-kpi-ayuda">{{ kpi.ayuda }}</span></a><span v-else class="mt-kpi is-zero" title="Ninguno por ahora"><span class="mt-kpi-valor tabular">{{ kpi.valor }}</span><span class="mt-kpi-etiqueta">{{ kpi.etiqueta }}</span><span v-if="kpi.ayuda" class="mt-kpi-ayuda">{{ kpi.ayuda }}</span></span></li></ul></section></div></div>
</template>

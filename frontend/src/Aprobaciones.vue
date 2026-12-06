<script setup>
import { computed } from 'vue';

const props = defineProps({ state: { type: Object, required: true } });
const overdue = computed(() => props.state.items.filter(item => item.dias !== null && item.dias >= props.state.umbral).length);
function waitLabel(days) {
  if (days === 0) return 'Llegó hoy';
  if (days === null) return 'Pendiente';
  return `Hace ${days} día${days === 1 ? '' : 's'}`;
}
</script>

<template>
  <div class="ap-intro card ds-view-hero"><div><span class="ap-eyebrow">Bandeja de aprobación</span><p>Revise los expedientes que esperan su decisión. Los más antiguos aparecen primero.</p></div><div class="ap-intro-total" :aria-label="`${state.items.length} expedientes pendientes`"><strong>{{ state.items.length }}</strong><span>pendiente{{ state.items.length === 1 ? '' : 's' }}</span></div></div>
  <details class="lt-ayuda"><summary>¿Cómo funciona la aprobación escalonada?</summary><p>Primero aprueba el nivel 1, luego el 2, y así sucesivamente. Aquí solo aparecen los expedientes que están en su nivel y que usted aún no decidió. Cuando aprueba el último nivel, el analista ya puede cotizar con los proveedores.</p><p v-if="state.modo">{{ state.modo.total ? `El administrador definió ${state.modo.total} paso${state.modo.total === 1 ? '' : 's'} en Flujos de aprobación. Cada persona decide en el orden configurado.` : 'Aún no hay personas en el flujo de aprobación. Administración debe configurar la ruta antes de enviar expedientes.' }}</p></details>
  <div v-if="!state.erpDisponible" class="notice warning" role="status">No se pudo consultar el ERP Spring; el objeto, área y monto pueden aparecer incompletos.</div>
  <div v-if="state.propios.length" class="notice warning" role="status"><div><strong>Expedientes suyos en su nivel de aprobación.</strong><p>Usted es el analista responsable de {{ state.propios.length }} expediente{{ state.propios.length === 1 ? '' : 's' }} en su nivel. Los demás aprobadores del nivel deben decidirlos.</p><ul class="lt-lista-propios"><li v-for="own in state.propios" :key="own.id"><a :href="`/expedientes/${own.id}`">{{ own.codigo }}</a> (nivel {{ own.nivel_actual }})<span v-if="own.aviso_bloqueo">: {{ own.aviso_bloqueo }}</span></li></ul></div></div>
  <section class="ap-bandeja" aria-label="Expedientes por aprobar">
    <template v-if="state.items.length"><div class="ap-bandeja-head"><div><span class="ap-eyebrow">Decisiones pendientes</span><h2>Expedientes en su nivel</h2></div><span v-if="overdue" class="status warning">{{ overdue }} con {{ state.umbral }} día{{ state.umbral === 1 ? '' : 's' }} o más</span></div><div class="ap-lista"><article v-for="item in state.items" :key="item.id" class="card ap-item" :class="item.gravedad ? `ap-item-${item.gravedad}` : ''"><div class="ap-item-body"><div class="ap-item-top"><a class="ap-code" :href="`/expedientes/${item.id}/revision`">{{ item.codigo }}</a><span class="status" :class="item.gravedad || 'info'">{{ waitLabel(item.dias) }}</span></div><h3>{{ item.erpDisponible ? item.objeto : 'Objeto no disponible' }}</h3><p v-if="item.area" class="ap-area">{{ item.area }}</p><dl class="ap-meta"><div><dt>Requerimiento</dt><dd><span class="ap-requerimiento">{{ item.requisicion }}</span></dd></div><div><dt>Analista</dt><dd>{{ item.analista }}</dd></div><div><dt>Monto</dt><dd>{{ item.monto }}</dd></div><div><dt>En su nivel</dt><dd>Nivel {{ item.nivel }} de {{ item.niveles }}<small>{{ item.desdeEnvio ? 'Desde' : 'Actualizado' }} {{ item.desde }}</small></dd></div></dl></div><a class="btn ap-item-action" :href="`/expedientes/${item.id}/revision`">Revisar y decidir →</a></article></div></template>
    <div v-else class="empty-state card"><svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><use :href="'/static/vendor/lucide/icons.svg#lucide-circle-check'" /></svg><strong>No hay expedientes esperando su aprobación</strong><p>Cuando un expediente llegue a su nivel de aprobación, aparecerá aquí y recibirá un correo.</p></div>
  </section>
</template>

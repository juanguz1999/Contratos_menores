<script setup>
import { ArrowRight, Building2, Clock3, Layers3, UserRound } from '@lucide/vue';

defineProps({ item: { type: Object, required: true } });
function waitLabel(days) {
  if (days === 0) return 'Llegó hoy';
  if (days === null) return 'Pendiente';
  return `Hace ${days} día${days === 1 ? '' : 's'}`;
}
</script>

<template>
  <article class="apw-item" :class="item.gravedad ? `apw-item--${item.gravedad}` : ''">
    <div class="apw-item__body">
      <div class="apw-item__top"><a class="apw-code" :href="`/expedientes/${item.id}/revision`">{{ item.codigo }}</a><span v-if="item.requisicion" class="apw-requirement">Req. {{ item.requisicion }}</span><span class="status" :class="item.gravedad || 'info'">{{ waitLabel(item.dias) }}</span></div>
      <h3 class="apw-item__title"><a :href="`/expedientes/${item.id}/revision`">{{ item.erpDisponible ? item.objeto || 'Sin descripción disponible' : 'Objeto no disponible' }}</a></h3>
      <p v-if="item.area" class="apw-area"><Building2 :size="15" aria-hidden="true" />{{ item.area }}</p>
      <dl class="apw-meta">
        <div><dt><UserRound :size="15" aria-hidden="true" />Analista responsable</dt><dd>{{ item.analista }}</dd></div>
        <div><dt><Layers3 :size="15" aria-hidden="true" />Nivel de aprobación</dt><dd>Nivel {{ item.nivel }} de {{ item.niveles }}</dd></div>
        <div><dt><Clock3 :size="15" aria-hidden="true" />{{ item.desdeEnvio ? 'En su nivel desde' : 'Última actualización' }}</dt><dd>{{ item.desde }}</dd></div>
      </dl>
    </div>
    <aside class="apw-item__aside"><div class="apw-amount"><span>Monto de la contratación</span><strong>{{ item.monto }}</strong></div><a class="apw-button apw-button--primary" :href="`/expedientes/${item.id}/revision`">Revisar y decidir<ArrowRight :size="16" aria-hidden="true" /></a></aside>
  </article>
</template>

<script setup>
import { ArrowUpRight, Building2, CircleCheck, Clock3, UserRound } from '@lucide/vue';

defineProps({ item: { type: Object, required: true } });
</script>

<template>
  <li class="exp-item">
    <div class="exp-item__content">
      <div class="exp-item__head">
        <a class="exp-item-code" :href="`/expedientes/${item.id}`">{{ item.codigo }}</a>
        <span v-if="item.requisicion" class="exp-item-req">Req. {{ item.requisicion }}</span>
        <span class="status exp-item-status" :class="item.estado_color">{{ item.estado_texto }}</span>
      </div>
      <h3 class="exp-item-title"><a :href="`/expedientes/${item.id}`" :title="item.erp_disponible ? item.objeto || 'Sin descripción disponible' : 'Objeto no disponible'">{{ item.erp_disponible ? item.objeto || 'Sin descripción disponible' : 'Objeto no disponible' }}</a></h3>
      <p v-if="item.erp_disponible && item.area" class="exp-item-area"><Building2 :size="15" aria-hidden="true" />{{ item.area }}</p>
      <dl class="exp-item-meta">
        <div><dt><UserRound :size="15" aria-hidden="true" /><span>Analista responsable</span></dt><dd>{{ item.analista }}</dd></div>
        <div><dt><Clock3 :size="15" aria-hidden="true" /><span>Última actualización</span></dt><dd>{{ item.actualizado }}</dd></div>
      </dl>
    </div>
    <div class="exp-item__aside"><div class="exp-item-amount"><span>Monto de la contratación</span><strong>{{ item.monto }}</strong></div><a class="exp-button exp-item-action" :href="`/expedientes/${item.id}`">Ver expediente<ArrowUpRight :size="16" aria-hidden="true" /></a></div>
    <p v-if="item.correccion_lista" class="exp-item-correccion"><CircleCheck :size="16" aria-hidden="true" /><span>Corrección del área usuaria incorporada. Pendiente de responder y reenviar a aprobación.</span></p>
  </li>
</template>

<script setup>
import { computed } from 'vue';
import { ClipboardList, UserRoundCheck, ArrowUpRight } from '@lucide/vue';
const props = defineProps({ state: { type: Object, required: true } });
const rows = computed(() => props.state.items || []);
</script>

<template>
  <div class="exp-info-vue">
    <section class="card card-detail exp-info-vue__erp">
      <div class="exp-info-vue__heading"><span class="exp-info-vue__icon"><ClipboardList :size="21" aria-hidden="true" /></span><div><span class="eyebrow">ERP SPRING</span><h3>Ítems del requerimiento</h3><p>{{ rows.length }} {{ rows.length === 1 ? 'ítem registrado' : 'ítems registrados' }}</p></div></div>
      <details v-if="rows.length"><summary>Ver detalle de los ítems</summary><div class="table-responsive"><table class="data-table erp-table"><caption class="sr-only">Ítems del requerimiento {{ state.number }}</caption><thead><tr><th>Sec.</th><th>Descripción</th><th class="num">Cantidad</th><th>Unidad</th><th>Centro de costo</th><th class="num">Importe</th></tr></thead><tbody><tr v-for="(item, index) in rows" :key="index"><td>{{ item.sequence }}</td><td>{{ item.description }}</td><td class="num">{{ item.quantity }}</td><td>{{ item.unit }}</td><td>{{ item.costCenter }}</td><td class="num">{{ item.amount }}</td></tr></tbody></table></div></details>
      <p v-else class="hint-text">El ERP no registra ítems para este requerimiento.</p>
    </section>
    <div class="exp-info-vue__aside"><section class="card card-detail"><span class="eyebrow">REQUERIMIENTO</span><h3>Datos de origen</h3><dl><div><dt>Clasificación</dt><dd>{{ state.classification }}</dd></div><div><dt>Aprobado en el ERP</dt><dd>{{ state.approved }}</dd></div><div v-if="state.company"><dt>Compañía ERP</dt><dd>{{ state.company }}</dd></div><div><dt>Elaborado por</dt><dd>{{ state.author }}</dd></div><div v-if="state.email"><dt>Correo</dt><dd><a :href="`mailto:${state.email}`">{{ state.email }}</a></dd></div></dl></section>
      <section class="card card-detail"><span class="eyebrow">GESTIÓN INTERNA</span><h3><UserRoundCheck :size="18" aria-hidden="true" /> Analista a cargo</h3><div v-if="state.analyst" class="exp-info-vue__analyst"><span class="exp-info-vue__avatar">{{ state.analyst.initials }}</span><div><strong>{{ state.analyst.name }}</strong><small>{{ state.analyst.email }}</small><span v-for="role in state.analyst.roles" :key="role" class="analyst-role">{{ role }}</span></div></div><div v-else><p class="hint-text">Sin asignar</p><a v-if="state.isAdmin" class="btn ghost sm" href="/admin/asignaciones">Asignar analista <ArrowUpRight :size="15" aria-hidden="true" /></a></div></section></div>
  </div>
</template>

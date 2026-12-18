<script setup>
import { computed, ref } from 'vue';
import { ChevronDown, CircleCheck, CircleHelp, Search, ShieldCheck, TriangleAlert, X } from '@lucide/vue';
import AprobacionItem from './AprobacionItem.vue';
import './aprobacionesWorkspace.css';

const props = defineProps({ state: { type: Object, required: true } });
const query = ref('');
const needle = computed(() => query.value.trim().toLocaleLowerCase('es'));
const visible = computed(() => props.state.items.filter(item => !needle.value ||
  [item.codigo, item.requisicion, item.objeto, item.area, item.analista].join(' ').toLocaleLowerCase('es').includes(needle.value)));
const overdue = computed(() => props.state.items.filter(item => item.dias !== null && item.dias >= props.state.umbral).length);
</script>

<template>
  <div class="apw-workspace">
    <header class="apw-hero" aria-label="Bandeja de aprobación">
      <span class="apw-hero__icon" aria-hidden="true"><ShieldCheck :size="28" :stroke-width="1.6" /></span>
      <div class="apw-hero__copy"><span class="apw-eyebrow">BANDEJA DE APROBACIÓN</span><h2>Revise y decida sus expedientes</h2><p>Revise los documentos y registre su decisión. Los expedientes más antiguos aparecen primero.</p></div>
      <div class="apw-hero__total" :aria-label="`${state.items.length} expedientes pendientes`"><strong>{{ state.items.length }}</strong><span>{{ state.items.length === 1 ? 'expediente pendiente' : 'expedientes pendientes' }}</span></div>
    </header>
    <details class="apw-help"><summary><CircleHelp :size="18" aria-hidden="true" /><span>¿Cómo funciona la aprobación escalonada?</span><ChevronDown :size="16" class="apw-help__chevron" aria-hidden="true" /></summary><div><p>Primero aprueba el nivel 1, luego el 2, y así sucesivamente. Aquí solo aparecen los expedientes que están en su nivel y que usted aún no decidió. Cuando aprueba el último nivel, el analista ya puede cotizar con los proveedores.</p><p v-if="state.modo">{{ state.modo.total ? `El administrador definió ${state.modo.total} paso${state.modo.total === 1 ? '' : 's'} en Flujos de aprobación. Cada persona decide en el orden configurado.` : 'Aún no hay personas en el flujo de aprobación. Administración debe configurar la ruta antes de enviar expedientes.' }}</p></div></details>
    <div v-if="!state.erpDisponible" class="apw-notice" role="status"><TriangleAlert :size="19" aria-hidden="true" /><div><strong>No se pudo consultar el ERP Spring.</strong><p>El objeto, el área y el monto pueden aparecer incompletos.</p></div></div>
    <div v-if="state.propios.length" class="apw-notice" role="status"><TriangleAlert :size="19" aria-hidden="true" /><div><strong>Estos expedientes deben decidirlos otros aprobadores de su nivel</strong><p>Usted es el analista responsable de {{ state.propios.length }} {{ state.propios.length === 1 ? 'expediente' : 'expedientes' }} en su nivel de aprobación.</p><ul><li v-for="own in state.propios" :key="own.id"><a :href="`/expedientes/${own.id}`">{{ own.codigo }}</a> · Nivel {{ own.nivel_actual }}<span v-if="own.aviso_bloqueo">: {{ own.aviso_bloqueo }}</span></li></ul></div></div>
    <section class="ap-bandeja apw-queue" aria-label="Expedientes por aprobar">
      <template v-if="state.items.length">
        <div class="apw-toolbar"><div><h2>Expedientes en su nivel</h2><p role="status" aria-live="polite">{{ needle ? `${visible.length} de ${state.items.length} expedientes` : `${state.items.length} ${state.items.length === 1 ? 'expediente por revisar' : 'expedientes por revisar'}` }}</p></div><span v-if="overdue" class="status warning">{{ overdue }} con {{ state.umbral }} {{ state.umbral === 1 ? 'día' : 'días' }} o más</span></div>
        <div class="apw-search"><label for="apw-query">Buscar en su bandeja</label><div><Search :size="18" aria-hidden="true" /><input id="apw-query" v-model="query" type="search" placeholder="Código, requerimiento, objeto, área o analista" @keydown.esc="query = ''"><button v-if="query" type="button" aria-label="Limpiar búsqueda" @click="query = ''"><X :size="16" aria-hidden="true" /></button></div></div>
        <div v-if="visible.length" class="apw-list"><AprobacionItem v-for="item in visible" :key="item.id" :item="item" /></div>
        <div v-else class="apw-empty"><Search :size="28" aria-hidden="true" /><h3>No encontramos expedientes con esa búsqueda</h3><p>Pruebe con otro código, requerimiento, objeto, área o analista.</p><button class="apw-button" type="button" @click="query = ''">Limpiar búsqueda</button></div>
      </template>
      <div v-else class="apw-empty"><CircleCheck :size="32" :stroke-width="1.5" aria-hidden="true" /><h3>No hay expedientes esperando su aprobación</h3><p>Cuando un expediente llegue a su nivel de aprobación, aparecerá aquí y recibirá un correo.</p></div>
    </section>
  </div>
</template>

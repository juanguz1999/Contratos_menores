<script setup>
import Card from 'primevue/card';
import Tag from 'primevue/tag';
import Button from 'primevue/button';
import { CircleAlert, ArrowRight } from '@lucide/vue';

defineProps({ items: { type: Array, required: true }, own: { type: Boolean, default: false } });
const action = (item, own) => item.action || (own ? 'Ver seguimiento' : 'Ver detalle');
const severity = (status) => ({ success: 'success', warning: 'warn', danger: 'danger', info: 'info' })[status] || 'secondary';
</script>

<template>
  <ul class="tdr-records" aria-label="Documentos técnicos">
    <li v-for="item in items" :key="item.id">
      <Card class="tdr-record">
        <template #content>
          <div class="tdr-record__body">
            <div class="tdr-record__main">
              <div class="tdr-record__identity">
                <Tag :value="item.type" severity="info" />
                <span class="tdr-record__code">{{ item.code }}</span>
                <span class="tdr-record__version">{{ item.originLabel || `Versión ${item.version}` }}</span>
              </div>
              <a class="tdr-record__title" :href="`/tdr-eett/${item.id}`">{{ item.title }}</a>
              <p class="tdr-record__context">{{ !own && item.area ? item.area : item.author ? `Elaborado por ${item.author}` : '' }}<span v-if="item.date"> · {{ item.date }}</span></p>
              <p v-if="item.originId" class="tdr-record__context">Versión firmada anterior: <a :href="`/tdr-eett/${item.originId}`">ver historial</a></p>
              <div class="tdr-record__files"><span>Documentos</span><Tag value="TDR/EETT" severity="secondary" /><Tag v-if="item.providersAttached" value="Proveedores" severity="secondary" /><Tag v-if="item.extraAttached" value="Adicional" severity="secondary" /></div>
            </div>
            <div class="tdr-record__side" :class="{ 'tdr-record__side--optional': item.optionalPending }">
              <span class="tdr-record__label">Situación actual</span>
              <Tag :value="item.status" :severity="severity(item.statusClass)" rounded />
              <p v-if="item.caseId" class="tdr-record__next">Vinculado al expediente <a :href="`/expedientes/${item.caseId}`">{{ item.caseCode }}</a></p>
              <div v-else-if="item.optionalPending" class="tdr-record__pending"><CircleAlert :size="17" aria-hidden="true" /><div><strong>{{ item.canConfirmOptional ? 'Falta una confirmación' : 'Esperando al área usuaria' }}</strong><span>{{ item.canConfirmOptional ? 'Registre los documentos opcionales o confirme que no presentará ninguno.' : 'El área usuaria debe confirmar si presentará documentos opcionales.' }}</span></div></div>
              <p v-else-if="item.next" class="tdr-record__next">{{ item.next }}</p>
              <Button as="a" :href="item.actionUrl" :severity="item.action ? undefined : 'secondary'" :outlined="!item.action" size="small"><span>{{ action(item, own) }}</span><ArrowRight v-if="item.canConfirmOptional" :size="15" aria-hidden="true" /></Button>
            </div>
          </div>
        </template>
      </Card>
    </li>
  </ul>
</template>

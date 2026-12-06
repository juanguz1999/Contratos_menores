<script setup>
import { ref } from 'vue';
import Button from 'primevue/button';
import { Eye, ExternalLink, Download, Save, Trash2 } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const amount = ref(props.state.amountValue || '');
const currency = ref(props.state.currency || 'PEN');
const selectedFile = ref(null);
const preview = ref(false);
const busy = ref(false);
function onFile(event) { selectedFile.value = event.target.files?.[0] || null; }
function submit(event) {
  if (selectedFile.value?.size > props.state.maxMb * 1024 * 1024) { event.preventDefault(); alert(`El PDF supera el máximo de ${props.state.maxMb} MB.`); return; }
  if (props.state.pdf && selectedFile.value && !confirm(`¿Reemplazar el PDF de la cotización de ${props.state.providerName} («${props.state.pdf.name}») por el nuevo archivo? El anterior se eliminará.`)) { event.preventDefault(); return; }
  busy.value = true;
}
function remove(event) { if (!confirm(`¿Eliminar el PDF de la cotización de ${props.state.providerName}? El monto cotizado se mantiene y podrá subir otro archivo.`)) event.preventDefault(); }
</script>

<template>
  <div class="provider-cotizacion exp-provider-quote"><span class="provider-bloque-titulo">Cotización</span><p v-if="state.displayAmount" class="cotizacion-monto">Monto cotizado: <strong>{{ state.displayAmount }}</strong></p><p v-else-if="!state.canEdit" class="hint-text">Sin monto cotizado registrado.</p>
    <div v-if="state.pdf" class="exp-provider-quote__file"><span class="badge-pdf">PDF</span><div><strong :title="state.pdf.name">{{ state.pdf.name }}</strong><small>Cotización adjunta</small></div><div class="exp-provider-quote__actions"><Button v-if="state.pdf.url" text size="small" label="Ver" @click="preview = !preview"><template #icon><Eye :size="16" /></template></Button><a v-if="state.pdf.url" :href="state.pdf.url" target="_blank" rel="noopener"><ExternalLink :size="15" /> Abrir</a><a v-if="state.pdf.url" :href="`${state.pdf.url}?descargar=1`"><Download :size="15" /> Descargar</a><form v-if="state.canEdit" :action="state.pdf.deleteUrl" method="post" @submit="remove"><Button type="submit" severity="danger" text size="small" :aria-label="`Eliminar cotización de ${state.providerName}`"><template #icon><Trash2 :size="16" /></template></Button></form></div><div v-if="preview && state.pdf.url" class="exp-provider-quote__preview"><iframe :src="state.pdf.url" :title="`Vista previa de la cotización de ${state.providerName}`" loading="lazy" /></div></div><p v-else-if="!state.canEdit" class="hint-text">Sin PDF de cotización.</p>
    <form v-if="state.canEdit && state.moduleEnabled" class="provider-cotizacion-form exp-provider-quote__form" :action="state.action" method="post" enctype="multipart/form-data" @submit="submit"><div class="field-group"><label :for="`cotizacion-monto-${state.providerId}`">Monto cotizado</label><div class="cotizacion-monto-fila"><select v-model="currency" name="moneda" :aria-label="`Moneda de la cotización de ${state.providerName}`"><option value="PEN">S/ Soles</option><option value="USD">US$ Dólares</option></select><div class="monto-input"><input :id="`cotizacion-monto-${state.providerId}`" v-model="amount" name="monto_cotizado" type="text" inputmode="decimal" placeholder="0.00" pattern="^\d+(\.\d{1,2})?$" title="Monto mayor a cero, sin separador de miles y con hasta 2 decimales" :aria-invalid="!!state.amountError" /></div></div><small v-if="state.amountError" class="state-error">{{ state.amountError }}</small></div><div class="field-group"><label :for="`cotizacion-pdf-${state.providerId}`">{{ state.pdf ? 'Reemplazar PDF de la cotización' : 'Cotización (PDF)' }}</label><input :id="`cotizacion-pdf-${state.providerId}`" type="file" name="file" accept="application/pdf,.pdf" :data-max-mb="state.maxMb" :aria-invalid="!!state.fileError" @change="onFile" /><small v-if="state.fileError" class="state-error">{{ state.fileError }}</small><small class="hint-text">PDF, máx. {{ state.maxMb }} MB{{ state.pdf ? '. Opcional si solo cambia el monto.' : '' }}</small></div><div class="exp-provider-quote__footer"><Button type="submit" class="exp-provider-quote__save" :disabled="busy" :label="busy ? 'Guardando…' : 'Guardar cotización'"><template #icon><Save :size="17" aria-hidden="true" /></template></Button></div></form>
  </div>
</template>

<style scoped>
.exp-provider-quote__footer{display:flex;justify-content:flex-end;margin-top:4px;padding-top:12px;border-top:1px solid var(--c-border)}
.exp-provider-quote__save.p-button{display:inline-flex;align-items:center;justify-content:center;gap:8px;width:auto;min-width:180px;min-height:42px;padding:10px 18px;border:1px solid var(--c-brand-text);border-radius:9px;background:var(--c-brand-text);color:#fff;font-weight:700;box-shadow:0 4px 10px rgba(0,104,91,.13)}
.exp-provider-quote__save.p-button:hover:not(:disabled){filter:brightness(.92)}
.exp-provider-quote__save.p-button:disabled{opacity:.65;box-shadow:none}
@media(max-width:560px){.exp-provider-quote__save.p-button{width:100%}}
</style>

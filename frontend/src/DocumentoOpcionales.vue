<script setup>
import { computed, ref } from 'vue';
import Button from 'primevue/button';
import { Files, ChevronDown } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const expanded = ref(!props.state.confirmed);
const providerStatus = computed(() => props.state.providerSigned ? 'Documento firmado' : props.state.providerPdf ? 'Pendiente de firma' : 'Sin registrar');
const guidance = computed(() => {
  if (props.state.confirmed) return 'El analista ya fue avisado y puede continuar.';
  if (props.state.canSignProviders) return 'Firme el formato de proveedores propuestos para avisar al analista.';
  if (props.state.canRegister) return 'Puede registrar documentos o confirmar que no presentará ninguno.';
  return 'Le corresponde a quien elaboró el TDR/EETT. Después se avisará al analista.';
});
</script>

<template>
  <section id="documentos-posteriores" class="card tdrd-posteriores-vue" aria-labelledby="documentos-posteriores-titulo">
    <template v-if="state.status === 'PENDIENTE_FIRMA'"><span class="eyebrow">Próxima etapa · Después de la firma</span><h2 id="documentos-posteriores-titulo">Dos documentos opcionales</h2><p class="hint-text">La revisión técnica terminó. Esta opción se habilitará cuando firmen el elaborador y el jefe de área. Puede registrar el formato de proveedores propuestos y el informe de sustento, si corresponden.</p></template>
    <template v-else>
      <Button type="button" severity="secondary" text class="tdrd-posteriores-cab" :aria-expanded="expanded" aria-controls="tdrd-posteriores-body-vue" @click="expanded = !expanded"><span class="tdrd-posteriores-icono" aria-hidden="true"><Files :size="20" /></span><span><span class="eyebrow">Después de las firmas</span><strong id="documentos-posteriores-titulo">Documentos opcionales</strong><small>{{ state.confirmed ? 'Etapa confirmada' : 'Pendiente de confirmación' }} · Formato de propuestos e informe de sustento.</small></span><ChevronDown :size="16" class="tdrd-posteriores-chevron" :class="{ open: expanded }" aria-hidden="true" /></Button>
      <div v-if="expanded" id="tdrd-posteriores-body-vue"><div class="tdrd-posteriores-estados"><div><span>01 · Formato de proveedores propuestos</span><strong>{{ providerStatus }}</strong></div><div><span>02 · Informe de sustento</span><strong>{{ state.extraPdf ? 'Registrado' : 'Sin registrar' }}</strong></div><div><span>Estado de la etapa</span><strong :class="state.confirmed ? 'completo' : 'pendiente'">{{ state.confirmed ? 'Confirmada' : 'Pendiente de confirmación' }}</strong></div></div><div class="tdrd-posteriores-pie"><p>{{ guidance }}</p><Button v-if="state.canSignProviders || (state.canRegister && !state.confirmed)" as="a" :href="`/tdr-eett/${state.id}/documentos-posteriores`">{{ state.canSignProviders ? 'Revisar y firmar proveedores' : 'Registrar o confirmar documentos' }}</Button></div></div>
    </template>
  </section>
</template>

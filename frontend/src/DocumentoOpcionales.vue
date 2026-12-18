<script setup>
import { computed, ref } from 'vue';
import Button from 'primevue/button';
import { Files, ChevronDown, ArrowRight } from '@lucide/vue';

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
    <template v-if="state.status === 'PENDIENTE_FIRMA'">
      <div class="dv-next-step">
        <span class="tdrd-posteriores-icono" aria-hidden="true"><Files :size="20" /></span>
        <div class="dv-next-step__copy"><span class="eyebrow">DESPUÉS DE FIRMAR</span><h2 id="documentos-posteriores-titulo">Confirme los documentos adicionales</h2><p>Al completar la ruta de firmas podrá adjuntar el formato de proveedores propuestos y el informe de sustento, si corresponden, o confirmar que no presentará ninguno.</p></div>
        <span class="dv-next-step__status"><ArrowRight :size="16" aria-hidden="true" /> Se habilitará después de las firmas</span>
      </div>
    </template>
    <template v-else>
      <Button type="button" severity="secondary" text class="tdrd-posteriores-cab" :aria-expanded="expanded" aria-controls="tdrd-posteriores-body-vue" @click="expanded = !expanded"><span class="tdrd-posteriores-icono" aria-hidden="true"><Files :size="20" /></span><span><span class="eyebrow">Después de las firmas</span><strong id="documentos-posteriores-titulo">Documentos opcionales</strong><small>{{ state.confirmed ? 'Etapa confirmada' : 'Pendiente de confirmación' }} · Formato de propuestos e informe de sustento.</small></span><ChevronDown :size="16" class="tdrd-posteriores-chevron" :class="{ open: expanded }" aria-hidden="true" /></Button>
      <div v-if="expanded" id="tdrd-posteriores-body-vue"><div class="tdrd-posteriores-estados"><div><span>01 · Formato de proveedores propuestos</span><strong>{{ providerStatus }}</strong></div><div><span>02 · Informe de sustento</span><strong>{{ state.extraPdf ? 'Registrado' : 'Sin registrar' }}</strong></div><div><span>Estado de la etapa</span><strong :class="state.confirmed ? 'completo' : 'pendiente'">{{ state.confirmed ? 'Confirmada' : 'Pendiente de confirmación' }}</strong></div></div><div class="tdrd-posteriores-pie"><p>{{ guidance }}</p><Button v-if="state.canSignProviders || (state.canRegister && !state.confirmed)" as="a" :class="{ 'btn-signature': state.canSignProviders }" :href="`/tdr-eett/${state.id}/documentos-posteriores`">{{ state.canSignProviders ? 'Revisar y firmar proveedores' : 'Registrar o confirmar documentos' }}</Button></div></div>
    </template>
  </section>
</template>

<style scoped>
:global(.dv-documento .tdrd-posteriores-vue:not(:has(.tdrd-posteriores-cab))){padding:0}
.dv-next-step{display:flex;align-items:center;gap:14px;padding:17px 20px;border-left:3px solid var(--c-brand-text)}
.dv-next-step__copy{flex:1;min-width:0}.dv-next-step__copy .eyebrow{color:var(--c-brand-text);font-size:10px;font-weight:800;letter-spacing:.06em}.dv-next-step__copy h2{margin:3px 0 5px;color:var(--c-text);font-size:16px;line-height:1.3}.dv-next-step__copy p{max-width:75ch;margin:0;color:var(--c-muted);font-size:12px;line-height:1.5}
.dv-next-step__status{display:flex;align-items:center;gap:6px;flex:none;padding:7px 10px;border-radius:99px;background:var(--c-surface-2);color:var(--c-muted);font-size:11px;font-weight:650;white-space:nowrap}
@media(max-width:800px){.dv-next-step{align-items:flex-start;flex-wrap:wrap}.dv-next-step__status{margin-left:50px;white-space:normal}}
@media(max-width:500px){.dv-next-step{padding:15px}.dv-next-step__status{margin-left:0}}
</style>

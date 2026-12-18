<script setup>
import { computed, nextTick, onMounted, ref } from 'vue';
import Button from 'primevue/button';
import { Check, ChevronDown, Clock3, PenLine, UserRound } from '@lucide/vue';
import DocumentoPdf from './DocumentoPdf.vue';

const props = defineProps({ state: { type: Object, required: true } });
const signed = computed(() => props.state.steps.filter(step => step.status === 'FIRMADA').length);
const complete = computed(() => props.state.steps.length > 0 && signed.value === props.state.steps.length);
const expanded = ref(!complete.value);
onMounted(async () => {
  if (complete.value || !props.state.mobileScript) return;
  await nextTick();
  import(/* @vite-ignore */ props.state.mobileScript);
});
const progress = computed(() => props.state.steps.length ? Math.round(signed.value * 100 / props.state.steps.length) : 0);
const documentName = computed(() => props.state.type === 'EETT' ? 'Especificaciones técnicas' : 'Términos de referencia');
function isCurrent(index) {
  return props.state.steps[index].status !== 'FIRMADA' && (index === 0 || props.state.steps[index - 1].status === 'FIRMADA');
}
function statusLabel(step, index) {
  if (step.status === 'FIRMADA') return 'Firmado';
  return isCurrent(index) ? 'En turno' : 'En espera';
}
</script>

<template>
  <section id="firma-tdr" class="card ux-firma-seccion dv-firma-principal dv-signatures" :class="{ 'dv-firma-completa': complete }" aria-labelledby="dv-signatures-title">
    <Button v-if="complete" type="button" severity="secondary" outlined class="card dv-revision-compacta dv-revision-compacta-vue dv-signatures__complete-toggle" :aria-expanded="expanded" aria-controls="dv-firma-pasos-vue" @click="expanded = !expanded">
      <span class="dv-revision-compacta-icono" aria-hidden="true"><Check :size="18" /></span>
      <span><strong id="dv-signatures-title">Firmas del documento completadas</strong><small>{{ signed }} de {{ state.steps.length }} firmas registradas</small></span>
      <span class="dv-revision-compacta-accion">{{ expanded ? 'Ocultar firmantes' : 'Ver firmantes' }}</span><ChevronDown :size="16" class="dv-revision-chevron" :class="{ open: expanded }" aria-hidden="true" />
    </Button>
    <div v-else class="dv-signatures__header">
      <div class="dv-signatures__heading">
        <span class="dv-eyebrow">FIRMA DIGITAL</span>
        <h2 id="dv-signatures-title">{{ complete ? 'Firmas del documento completadas' : 'Firmas del documento principal' }}</h2>
        <p>{{ documentName }} · {{ state.code }}. Las firmas se realizan en el orden mostrado.</p>
      </div>
      <div class="dv-signatures__header-right">
        <div class="dv-avance dv-signatures__progress">
          <span class="dv-avance-anillo" :style="{ '--dv-avance': `${progress}%` }" aria-hidden="true"><strong>{{ signed }}<small>/{{ state.steps.length }}</small></strong></span>
          <div><strong>{{ signed }} de {{ state.steps.length }} firmas completadas</strong><progress :value="signed" :max="state.steps.length || 1" aria-label="Firmas completadas" /></div>
        </div>
        <Button type="button" severity="secondary" text class="dv-signatures__toggle" :aria-expanded="expanded" aria-controls="dv-firma-pasos-vue" @click="expanded = !expanded">{{ expanded ? 'Ocultar firmantes' : 'Ver firmantes' }} <ChevronDown :size="16" :class="{ rotated: expanded }" aria-hidden="true" /></Button>
      </div>
    </div>
    <div v-if="expanded || !complete" class="dv-signatures__body">
      <div v-show="expanded" id="dv-firma-pasos-vue" class="dv-signatures__route">
        <div class="dv-signatures__route-heading"><span class="dv-eyebrow">RUTA DE FIRMA</span><h3>Quién firma el documento</h3></div>
      <ol class="dv-signatures__steps" :class="{ 'dv-signatures__steps--single': state.steps.length === 1 }" :style="{ '--dv-signature-count': Math.min(state.steps.length, 4) || 1 }">
        <li v-for="(step, index) in state.steps" :key="index" class="dv-signatures__step" :class="{ 'is-complete': step.status === 'FIRMADA', 'is-current': isCurrent(index) }" :aria-current="isCurrent(index) ? 'step' : undefined">
          <span class="dv-signatures__marker" aria-hidden="true"><Check v-if="step.status === 'FIRMADA'" :size="21" /><PenLine v-else-if="isCurrent(index)" :size="20" /><Clock3 v-else :size="19" /></span>
          <div class="dv-signatures__card">
            <div class="dv-signatures__card-top"><span>FIRMA {{ index + 1 }}</span><span class="dv-signatures__status">{{ statusLabel(step, index) }}</span></div>
            <h3>{{ step.role }}</h3>
            <div class="dv-signatures__person"><UserRound :size="16" aria-hidden="true" /><span>{{ step.signer || 'Firmante por confirmar' }}</span></div>
            <p>{{ step.status === 'FIRMADA' ? 'Firma registrada en este documento.' : isCurrent(index) ? 'Puede firmar después de revisar el PDF.' : 'Se habilitará cuando termine la firma anterior.' }}</p>
          </div>
        </li>
      </ol>
      </div>
      <div v-if="!complete && state.pdf" class="dv-signatures__document">
        <DocumentoPdf :state="{ code: state.code, type: state.type, pdf: state.pdf }" />
      </div>
      <div v-if="!complete" class="dv-signatures__footer"><p>El formato de proveedores propuestos y el informe de sustento se gestionan aparte.</p><div v-if="state.canSign" class="dv-signatures__actions"><Button v-for="method in state.methods" :key="method" type="button" :data-firmar-url="`/firmas/tdr/${state.id}/iniciar`" :data-metodo="method">Firmar con {{ method === 'firmaperu' ? 'Firma Perú' : 'ReFirma' }}</Button><p v-if="!state.methods.length" class="notice warning">La firma digital requiere configurar las credenciales del firmador.</p></div></div>
    </div>
  </section>
</template>

<style scoped>
.dv-documento .dv-signatures{display:block;padding:0;overflow:hidden;border:1px solid var(--c-border);border-radius:14px;background:var(--c-surface)}
.dv-documento .dv-signatures.dv-firma-completa{overflow:visible;border:0!important;background:transparent;box-shadow:none}
.dv-signatures__complete-toggle.p-button{border-radius:14px}
.dv-signatures__complete-toggle.p-button[aria-expanded="true"]{border-radius:14px 14px 0 0}
.dv-signatures.dv-firma-completa .dv-signatures__body{border:1px solid var(--c-border);border-top:0;border-radius:0 0 14px 14px;background:var(--c-surface)}
.dv-signatures__header{display:flex;align-items:center;justify-content:space-between;gap:20px;padding:20px 22px}
.dv-signatures__heading{min-width:0}.dv-signatures__heading h2{margin:5px 0;font-size:18px;line-height:1.3;color:var(--c-text)}.dv-signatures__heading p{margin:0;color:var(--c-muted);font-size:12px;line-height:1.45}
.dv-signatures__header-right{display:flex;align-items:center;gap:16px;flex:none}.dv-signatures__progress{margin:0;min-width:185px}.dv-signatures__progress strong{font-size:11px}.dv-signatures__toggle.p-button{display:inline-flex;align-items:center;gap:5px;padding:8px;color:var(--c-brand-text);font-size:11px;white-space:nowrap}.dv-signatures__toggle svg{transition:transform .2s}.dv-signatures__toggle svg.rotated{transform:rotate(180deg)}
.dv-signatures__body{border-top:1px solid var(--c-border);padding:20px 22px 18px}
.dv-signatures__document{margin-top:22px;padding-top:20px;border-top:1px solid var(--c-border)}
.dv-signatures__document :deep(.dv-pdf-card){padding:0;border:0;background:transparent}.dv-signatures__document :deep(.dv-section-heading),.dv-signatures__document :deep(.dv-pdf-tabs){display:none}.dv-signatures__document :deep(.dv-pdf-visor){height:clamp(500px,75vh,900px);min-height:0;background:var(--c-surface)}.dv-signatures__document :deep(.dv-pdf-visor.dv-pdf-expanded){height:100dvh}
.dv-signatures__route-heading{margin:0 0 16px}.dv-signatures__route-heading h3{font-size:15px}
.dv-documento .dv-signatures .dv-signatures__steps{display:grid;grid-template-columns:repeat(var(--dv-signature-count),minmax(0,1fr));gap:16px;margin:0;padding:0;list-style:none}
.dv-documento .dv-signatures .dv-signatures__steps--single{grid-template-columns:minmax(0,480px);justify-content:center}
.dv-signatures__step{position:relative;display:flex;flex-direction:column;align-items:stretch;min-width:0;gap:10px}.dv-signatures__step:not(:last-child)::after{content:'';position:absolute;top:23px;left:50%;width:calc(100% + 16px);height:2px;background:var(--c-border-strong);z-index:0}.dv-signatures__step.is-complete:not(:last-child)::after{background:var(--c-brand-text)}
.dv-signatures__marker{z-index:1;display:grid;place-items:center;width:48px;height:48px;margin:0 auto;border:4px solid var(--c-surface);border-radius:50%;background:var(--c-surface-2);color:var(--c-muted);box-shadow:0 0 0 1px var(--c-border)}.dv-signatures__step.is-current .dv-signatures__marker{background:var(--success-bg);color:var(--c-brand-text);box-shadow:0 0 0 1px var(--c-brand-text)}.dv-signatures__step.is-complete .dv-signatures__marker{background:var(--c-brand-text);color:white;box-shadow:0 0 0 1px var(--c-brand-text)}
.dv-signatures__card{min-width:0;min-height:150px;padding:0 16px 14px;border:1px solid var(--c-border);border-top:3px solid var(--c-border-strong);border-radius:12px;background:var(--c-surface);box-shadow:0 6px 18px rgba(15,34,56,.045)}.dv-signatures__step.is-current .dv-signatures__card{border-top-color:var(--c-brand-text);box-shadow:0 7px 20px rgba(15,34,56,.07)}.dv-signatures__step.is-complete .dv-signatures__card{border-top-color:var(--success-fg)}
.dv-signatures__card-top{display:flex;align-items:center;justify-content:space-between;gap:7px;margin:0 -16px 12px;padding:10px 16px;border-bottom:1px solid var(--c-border);color:var(--c-muted);font-size:10px;font-weight:750;letter-spacing:.04em}.dv-signatures__step.is-current .dv-signatures__card-top{background:var(--success-bg);color:var(--c-brand-text)}.dv-signatures__status{padding:4px 8px;border:1px solid var(--c-border);border-radius:99px;background:var(--c-surface);color:var(--c-muted);font-size:10px;letter-spacing:0}.dv-signatures__step.is-current .dv-signatures__status,.dv-signatures__step.is-complete .dv-signatures__status{color:var(--c-brand-text)}
.dv-signatures__card h3{margin:0 0 8px;color:var(--c-text);font-size:16px;line-height:1.3}.dv-signatures__person{display:flex;align-items:center;gap:7px;min-width:0;color:var(--c-text-2);font-size:12px;font-weight:650}.dv-signatures__person span{overflow-wrap:anywhere}.dv-signatures__card p{margin:9px 0 0;color:var(--c-muted);font-size:11px;line-height:1.4}
.dv-signatures__footer{display:flex;align-items:center;justify-content:space-between;gap:16px;margin-top:18px;padding-top:16px;border-top:1px solid var(--c-border)}.dv-signatures__footer>p{margin:0;color:var(--c-muted);font-size:11px;line-height:1.45}.dv-signatures__actions{display:flex;align-items:center;gap:8px;flex:none}
@media(max-width:950px){.dv-signatures__header{align-items:flex-start;flex-direction:column}.dv-signatures__header-right{width:100%;justify-content:space-between}.dv-documento .dv-signatures .dv-signatures__steps{gap:10px}.dv-signatures__card{padding-inline:12px}.dv-signatures__card-top{margin-inline:-12px;padding-inline:12px}}
@media(max-width:700px){.dv-signatures__header,.dv-signatures__body{padding:16px}.dv-signatures__document :deep(.dv-pdf-visor){height:70vh;min-height:400px}.dv-documento .dv-signatures .dv-signatures__steps,.dv-documento .dv-signatures .dv-signatures__steps--single{grid-template-columns:1fr;gap:12px}.dv-signatures__step{display:grid;grid-template-columns:42px minmax(0,1fr);align-items:center;gap:10px}.dv-signatures__step:not(:last-child)::after{top:42px;left:20px;width:2px;height:calc(100% + 12px)}.dv-signatures__marker{width:42px;height:42px;margin:0}.dv-signatures__card{min-height:0}.dv-signatures__footer{align-items:stretch;flex-direction:column}.dv-signatures__actions{justify-content:flex-start}}
@media(max-width:420px){.dv-signatures__header-right{align-items:flex-start;flex-direction:column;gap:5px}.dv-signatures__progress{min-width:0}}
.dv-signatures__header {
  padding: clamp(14px, 2vw, 22px);
  border-radius: 12px;
  background: var(--c-surface-2);
  color: var(--c-text);
}
.dv-signatures__header :is(h2, p, .dv-eyebrow, .dv-final-files__eyebrow) { color: var(--c-text); }
</style>

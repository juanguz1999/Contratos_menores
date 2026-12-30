<script setup>
import { ref } from 'vue';
import { FileText, FolderOpen, ChevronRight, CircleCheck, Clock3 } from '@lucide/vue';
import ExpedienteProveedorCabecera from './ExpedienteProveedorCabecera.vue';
import ExpedienteProveedorCotizacion from './ExpedienteProveedorCotizacion.vue';
import ExpedienteProveedorDocumentos from './ExpedienteProveedorDocumentos.vue';

const props = defineProps({ state: { type: Object, required: true }, mode: { type: String, default: 'quotation' } });
const activeSections = ref(Object.fromEntries((props.state.providers || []).map(provider => [provider.id, provider.documents.error ? 'documents' : 'quote'])));
function show(providerId, section) { activeSections.value[providerId] = section; }
function nextAction(provider) {
  if (provider.head.receptionEnabled && !provider.head.invitedAt && !provider.head.quotedAt) return 'Pendiente de invitación';
  if (!provider.quote.displayAmount && !provider.quote.pdf) return 'Pendiente de cotización';
  if (!provider.documents.documents.length && !provider.documents.cv) return 'Pendiente de documentos';
  return 'Documentación registrada';
}
</script>

<template>
  <div class="exp-providers-participants">
    <template v-if="state.providers.length">
      <div class="exp-providers-list-heading exp-participants__heading">
        <div><h4>{{ mode === 'registration' ? 'Proveedores registrados' : 'Recepción de cotizaciones' }}</h4><p>{{ mode === 'registration' ? 'Revise y actualice los datos de contacto.' : 'Gestione invitaciones, ofertas y documentos recibidos.' }}</p></div>
        <span>{{ state.providers.length }} {{ state.providers.length === 1 ? 'proveedor' : 'proveedores' }}</span>
      </div>
      <article v-for="provider in state.providers" :id="mode === 'registration' ? undefined : `proveedor-${provider.id}`" :key="provider.id" class="provider-card exp-participants__card" :class="{ 'exp-participants__card--registration': mode === 'registration' }">
        <span class="provider-avatar" aria-hidden="true">{{ (provider.name || 'PR').slice(0, 2).toUpperCase() }}</span>
        <div class="provider-card-body">
          <ExpedienteProveedorCabecera :state="provider.head" :mode="mode" />
          <div v-if="mode === 'quotation'" class="exp-participants__workspace">
            <div class="exp-participants__status"><span class="exp-participants__status-dot" />{{ nextAction(provider) }}</div>
            <div class="exp-participants__nav" role="group" :aria-label="`Gestionar a ${provider.name}`">
              <button type="button" class="exp-participants__nav-button" :class="{ 'is-active': activeSections[provider.id] === 'quote' }" :aria-pressed="activeSections[provider.id] === 'quote'" :aria-controls="`provider-quote-panel-${provider.id}`" @click="show(provider.id, 'quote')">
                <FileText :size="18" aria-hidden="true" /><span><strong>Cotización</strong><small>{{ provider.quote.displayAmount || (provider.quote.pdf ? 'PDF adjunto' : 'Sin monto registrado') }}</small></span><CircleCheck v-if="provider.quote.displayAmount || provider.quote.pdf" :size="16" class="exp-participants__done" aria-hidden="true" /><ChevronRight v-else :size="16" class="exp-participants__chevron" aria-hidden="true" />
              </button>
              <button type="button" class="exp-participants__nav-button" :class="{ 'is-active': activeSections[provider.id] === 'documents' }" :aria-pressed="activeSections[provider.id] === 'documents'" :aria-controls="`provider-documents-panel-${provider.id}`" @click="show(provider.id, 'documents')">
                <FolderOpen :size="18" aria-hidden="true" /><span><strong>{{ provider.documents.isTdr ? 'Documentos y evaluación' : 'Documentos del proveedor' }}</strong><small>{{ provider.documents.documents.length + (provider.documents.cv ? 1 : 0) }} {{ provider.documents.documents.length + (provider.documents.cv ? 1 : 0) === 1 ? 'archivo registrado' : 'archivos registrados' }}</small></span><CircleCheck v-if="provider.documents.documents.length || provider.documents.cv" :size="16" class="exp-participants__done" aria-hidden="true" /><Clock3 v-else :size="16" class="exp-participants__chevron" aria-hidden="true" />
              </button>
            </div>
            <div class="provider-card-grid exp-participants__content">
              <div v-show="activeSections[provider.id] === 'quote'" :id="`provider-quote-panel-${provider.id}`"><ExpedienteProveedorCotizacion :state="provider.quote" /></div>
              <div v-show="activeSections[provider.id] === 'documents'" :id="`provider-documents-panel-${provider.id}`"><ExpedienteProveedorDocumentos :state="provider.documents" /></div>
            </div>
          </div>
        </div>
      </article>
    </template>
    <div v-else-if="state.showEmpty && mode === 'quotation'" class="empty-state exp-proveedores-vacio">
      <span class="exp-proveedores-vacio-icono" aria-hidden="true">＋</span>
      <strong>Aún no hay proveedores para cotizar.</strong>
      <p>{{ state.canManage ? 'Registre proveedores antes de iniciar la recepción de cotizaciones.' : 'El analista a cargo debe registrar proveedores antes de iniciar la recepción.' }}</p>
      <a v-if="state.canManage" class="btn ghost" href="#tab-proveedores" data-ir-tab="proveedores">Ir a registrar proveedores</a>
    </div>
  </div>
</template>

<style scoped>
.exp-participants__heading{align-items:end}
.exp-participants__heading p{margin:4px 0 0;color:var(--c-muted);font-size:13px}
:global(#tab-cotizacion .exp-participants__card){padding:0;overflow:hidden;border-left:1px solid var(--c-border-strong)}
.exp-participants__card :deep(.exp-provider-head){padding:20px 22px 16px}
.exp-participants__card--registration{padding:0 18px;overflow:hidden}
.exp-participants__card--registration :deep(.exp-provider-head){padding:16px 0}
.exp-participants__card :deep(.provider-card-top strong){font-size:17px!important}
.exp-participants__workspace{border-top:1px solid var(--c-border);background:var(--c-surface)}
.exp-participants__status{display:inline-flex;align-items:center;gap:7px;margin:17px 22px 0;padding:6px 10px;border-radius:999px;background:color-mix(in srgb,var(--c-brand-text) 8%,white);color:var(--c-brand-text);font-size:12px;font-weight:700}
.exp-participants__status-dot{width:7px;height:7px;flex:none;border-radius:50%;background:currentColor}
.exp-participants__nav{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:14px 22px 0}
.exp-participants__nav-button{display:flex;align-items:center;gap:12px;min-width:0;padding:13px 15px;text-align:left;border:1px solid var(--c-border);border-radius:10px;background:var(--c-surface-2);color:var(--c-text);cursor:pointer;transition:border-color .15s,background .15s,box-shadow .15s}
.exp-participants__nav-button:hover{border-color:var(--c-brand-text);background:var(--c-surface)}
.exp-participants__nav-button:focus-visible{outline:3px solid color-mix(in srgb,var(--c-brand-text) 35%,transparent);outline-offset:2px}
.exp-participants__nav-button.is-active{border-color:var(--c-brand-text);background:color-mix(in srgb,var(--c-brand-text) 7%,white);box-shadow:inset 0 0 0 1px var(--c-brand-text)}
.exp-participants__nav-button>svg:first-child{flex:none;color:var(--c-brand-text)}
.exp-participants__nav-button span{display:grid;gap:3px;min-width:0;flex:1}
.exp-participants__nav-button strong{font-size:13px}
.exp-participants__nav-button small{font-size:12px;color:var(--c-muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.exp-participants__done{flex:none;color:var(--c-brand-text)}
.exp-participants__chevron{flex:none;color:var(--c-muted)}
.exp-participants__content{padding:4px 22px 20px}
.exp-participants__content>div{min-width:0}
.exp-participants__content :deep(.provider-cotizacion),.exp-participants__content :deep(.provider-cv){border-top:0!important}
@media(max-width:700px){.exp-participants__heading{align-items:start}.exp-participants__nav{grid-template-columns:1fr;gap:8px}.exp-participants__card :deep(.exp-provider-head){padding:16px}.exp-participants__status{margin:15px 16px 0}.exp-participants__nav{margin:12px 16px 0}.exp-participants__content{padding:4px 16px 16px}}
</style>

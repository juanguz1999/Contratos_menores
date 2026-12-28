<script setup>
import { computed, ref } from 'vue';
import Button from 'primevue/button';
import DocumentoCorreccionAnterior from './DocumentoCorreccionAnterior.vue';
import { BriefcaseBusiness, CalendarDays, Calculator, Check, ChevronDown, CircleAlert, ShieldCheck, Wallet } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const expanded = ref(props.state.phase < 3);
const completed = computed(() => props.state.steps.filter(step => step.status === 'CONFORME').length);
const progress = computed(() => props.state.steps.length ? Math.round(completed.value * 100 / props.state.steps.length) : 0);
function iconFor(step) {
  if (step.status === 'CONFORME') return Check;
  if (step.status === 'OBSERVADO') return CircleAlert;
  if (step.role.includes('SSOMA')) return ShieldCheck;
  if (step.role.includes('CONTABILIDAD')) return Calculator;
  if (step.role.includes('PRESUPUESTO')) return Wallet;
  return BriefcaseBusiness;
}
function statusLabel(step) { return step.current ? 'Por revisar' : step.status === 'CONFORME' ? 'Conforme' : step.status === 'OBSERVADO' ? 'Observado' : step.statusLabel; }
</script>

<template>
  <div class="dv-revision-vue" :class="{ 'dv-revision-vue--single': state.steps.length === 1 }">
    <Button v-if="state.steps.length && state.phase >= 3" type="button" severity="secondary" outlined class="card dv-revision-compacta dv-revision-compacta-vue" :aria-expanded="expanded" aria-controls="dv-revision-content" @click="expanded = !expanded">
      <span class="dv-revision-compacta-icono" aria-hidden="true"><Check :size="18" /></span>
      <span><strong>Revisión técnica completada</strong><small>{{ completed }} de {{ state.steps.length }} especialidades dieron conformidad</small></span>
      <span class="dv-revision-compacta-accion">{{ expanded ? 'Ocultar recorrido' : 'Ver recorrido' }}</span><ChevronDown :size="16" class="dv-revision-chevron" :class="{ open: expanded }" aria-hidden="true" />
    </Button>
    <section v-if="state.steps.length && expanded" id="dv-revision-content" class="dv-seguimiento" aria-labelledby="dv-seguimiento-titulo">
      <div class="dv-tracking-header">
        <div class="dv-section-heading"><span class="dv-eyebrow">REVISIÓN TÉCNICA</span><h2 id="dv-seguimiento-titulo">{{ state.phase < 3 ? `Revisiones de la versión ${state.version}` : 'Recorrido de revisión' }}</h2><p>Las especialidades revisan en paralelo. Las observaciones se reúnen al finalizar todas las revisiones; si todas dan conformidad, el documento pasa a firma.</p></div>
        <div class="dv-avance"><span class="dv-avance-anillo" :style="{ '--dv-avance': `${progress}%` }" aria-hidden="true"><strong>{{ completed }}<small>/{{ state.steps.length }}</small></strong></span><div><strong>{{ completed }} de {{ state.steps.length }} revisiones conformes</strong><progress :value="completed" :max="state.steps.length" aria-label="Revisiones conformes" /></div></div>
      </div>
      <ol class="dv-revisiones" :class="{ 'dv-revisiones-unica': state.steps.length === 1 }" :style="{ '--dv-etapas': state.steps.length }">
        <li v-for="(step, index) in state.steps" :key="step.id" class="dv-revision" :class="{ 'dv-turno': step.current, 'dv-conforme': step.status === 'CONFORME', 'dv-observado': step.status === 'OBSERVADO' }">
          <div class="dv-revision-marker" aria-hidden="true"><component :is="iconFor(step)" :size="20" /><span>{{ index + 1 }}</span></div>
          <div class="card dv-revision-card">
            <div class="dv-revision-heading"><span class="dv-etapa">Especialidad {{ index + 1 }}</span><span class="dv-estado" :class="{ 'dv-estado-turno': step.current, 'dv-estado-ok': step.status === 'CONFORME', 'dv-estado-error': step.status === 'OBSERVADO' }">{{ statusLabel(step) }}</span></div>
            <h3>{{ step.roleLabel }}</h3><p class="dv-revisor">{{ step.reviewer || (step.current ? 'Atención por la especialidad' : 'Pendiente de su especialidad') }}</p>
            <div class="dv-calendario"><CalendarDays :size="17" aria-hidden="true" /><span><strong>{{ step.dayLabel || `${step.days} ${step.days === 1 ? 'día calendario' : 'días calendario'}` }}</strong><small>{{ step.dueLabel }}</small></span></div>
            <span v-if="step.overdue" class="dv-vencido">Plazo vencido</span>
            <details v-if="step.observation" class="dv-observacion" open><summary><span class="dv-observacion-icono" aria-hidden="true"><CircleAlert :size="17" /></span><span><strong>Corrección solicitada</strong><small>Ver detalle de la observación</small></span><span class="dv-observacion-chevron" aria-hidden="true" /></summary><div class="dv-observacion-contenido"><div class="dv-observacion-apartado"><small>Apartado observado</small><span class="dv-observacion-campo">{{ step.fieldLabel }}</span></div><div class="dv-observacion-mensaje"><small>Cambio solicitado</small><p>{{ step.observation }}</p></div><a v-if="state.canEdit" class="btn sm dv-observacion-accion" :href="`/documentos-tecnicos/${state.id}/editar#${step.field && step.field !== 'general' ? step.field : 'dt-respuesta'}`">{{ step.field && step.field !== 'general' ? 'Corregir este campo' : 'Atender observación' }}</a></div></details>
            <DocumentoCorreccionAnterior v-if="step.attention" :attention="step.attention" :pending="step.current" />
          </div>
        </li>
      </ol>
      <p class="dv-tracking-nota">El vencimiento del plazo no aprueba el documento automáticamente.</p>
    </section>
  </div>
</template>

<style scoped>
.dv-revision-vue .dv-observacion { border:1px solid color-mix(in srgb,var(--warning-fg) 18%,var(--c-border)); border-radius:11px; background:color-mix(in srgb,var(--warning-bg) 65%,var(--c-surface)); box-shadow:none; }
.dv-revision-vue .dv-observacion summary { padding:13px 14px; gap:10px; background:transparent; }
.dv-revision-vue .dv-observacion summary strong { color:var(--c-text); font-size:12px; font-weight:650; }
.dv-revision-vue .dv-observacion-icono { width:30px; height:30px; flex-basis:30px; border-radius:10px; background:var(--warning-bg); color:var(--warning-fg); }
.dv-revision-vue .dv-observacion-contenido { padding:14px; gap:14px; border-top:1px solid var(--c-border); }
.dv-observacion-apartado { display:grid; gap:6px; }
.dv-observacion-apartado>small,.dv-observacion-mensaje>small { color:var(--c-muted); font-size:10px; font-weight:600; letter-spacing:.025em; }
.dv-revision-vue .dv-observacion-campo { padding:0; border-radius:0; background:transparent; color:var(--c-text); font-size:12px; font-weight:600; line-height:1.6; letter-spacing:0; overflow-wrap:anywhere; }
.dv-observacion-mensaje { display:grid; gap:8px; padding:12px 14px; border:1px solid var(--c-border); border-radius:9px; background:var(--c-surface); }
.dv-revision-vue .dv-observacion-mensaje p { font-size:13px; line-height:1.7; overflow-wrap:anywhere; }
.dv-revision-vue .dv-observacion-accion { font-size:11px; }
.dv-revision-vue .dv-seguimiento{border:1px solid var(--c-border);border-radius:14px;background:var(--c-surface)}
.dv-revision-vue .dv-revisiones{display:grid;grid-template-columns:repeat(var(--dv-etapas),minmax(220px,1fr));gap:14px;max-width:100%;overflow-x:auto;padding:3px 2px 8px;scrollbar-width:thin}
.dv-revision-vue .dv-revisiones .dv-revision,
.dv-documento .dv-revision-vue .dv-revisiones-unica .dv-revision{display:flex;flex-direction:column;align-items:stretch;gap:0;min-width:0;padding:0}
.dv-revision-vue .dv-revision:not(:last-child)::after{display:none}
.dv-documento .dv-revision-vue .dv-revision-marker,
.dv-documento .dv-fase-2 .dv-revision-vue .dv-revisiones-unica .dv-revision-marker{width:48px;height:48px;margin:0 auto 12px;border:3px solid var(--c-surface);border-radius:50%;box-shadow:0 0 0 1px var(--c-border)}
.dv-revision-vue .dv-revision-marker svg{width:21px;height:21px}
.dv-documento .dv-revision-vue .dv-revision-card{display:block;min-height:148px;padding:15px;border-radius:11px;box-shadow:none}
.dv-revision-vue .dv-revision-card h3{margin:5px 0;font-size:14px;line-height:1.35}
.dv-revision-vue .dv-revisor{margin:3px 0 10px;min-height:0}
.dv-revision-vue .dv-calendario{margin-top:auto}
.dv-revision-vue .dv-tracking-nota{margin:10px 0 0}
.dv-revision-vue--single{width:100%}
.dv-revision-vue--single .dv-revisiones-unica{grid-template-columns:minmax(0,1fr);width:100%;max-width:650px;margin-inline:auto;overflow:visible}
.dv-documento .dv-revision-vue--single .dv-revisiones-unica .dv-revision{display:grid;grid-template-columns:54px minmax(0,1fr);align-items:center;gap:14px}
.dv-documento .dv-revision-vue--single .dv-revisiones-unica .dv-revision-marker{margin:0;width:54px;height:54px;background:var(--success-bg);color:var(--c-brand-text);border:4px solid var(--c-surface);box-shadow:0 0 0 1px var(--c-brand-text)}
.dv-documento .dv-revision-vue--single .dv-revisiones-unica .dv-revision-card{min-height:0;padding:0 18px 16px;border:1px solid var(--c-border);border-top:3px solid var(--c-brand-text);border-radius:13px;box-shadow:0 7px 20px rgba(15,34,56,.06)}
.dv-documento .dv-revision-vue--single .dv-revision-heading{display:flex;justify-content:space-between;align-items:center;gap:8px;margin:0 -18px 14px;padding:11px 18px;border-bottom:1px solid var(--c-border);background:var(--success-bg)}
.dv-revision-vue--single .dv-etapa{color:var(--c-brand-text);font-size:11px;font-weight:750;letter-spacing:.04em}
.dv-revision-vue--single .dv-estado{padding:5px 9px;border:1px solid var(--c-border);border-radius:999px;background:var(--c-surface);font-size:11px;font-weight:700}
.dv-documento .dv-revision-vue--single .dv-revision-card h3{margin:0 0 4px;font-size:17px;line-height:1.3}
.dv-documento .dv-revision-vue--single .dv-revisor{margin:0;color:var(--c-muted);font-size:12px;line-height:1.5}
.dv-documento .dv-revision-vue--single .dv-calendario{display:flex;align-items:center;gap:10px;margin-top:14px;padding:11px 12px;border:0;border-radius:8px;background:var(--c-surface-2)}
.dv-documento .dv-revision-vue--single .dv-calendario strong{color:var(--c-text);font-size:12px;font-weight:650}
.dv-documento .dv-revision-vue--single .dv-calendario small{margin-top:2px;font-size:11px}
.dv-documento .dv-revision-vue--single .dv-observado .dv-revision-card{border-top-color:var(--danger-fg)}
.dv-revision-vue--single .dv-observado .dv-revision-heading{background:var(--danger-bg)}
.dv-revision-vue--single .dv-tracking-nota{text-align:center}
@media(max-width:700px){.dv-revision-vue .dv-revisiones{grid-auto-columns:minmax(220px,80%);grid-auto-flow:column;grid-template-columns:none;scroll-snap-type:x proximity}.dv-revision-vue .dv-revision{scroll-snap-align:start}}
@media(max-width:700px){.dv-revision-vue--single .dv-revisiones-unica{display:grid;grid-auto-flow:row;grid-template-columns:minmax(0,1fr)}.dv-documento .dv-revision-vue--single .dv-revisiones-unica .dv-revision{grid-template-columns:40px minmax(0,1fr);gap:10px}.dv-documento .dv-revision-vue--single .dv-revisiones-unica .dv-revision-marker{width:40px;height:40px}}
.dv-tracking-header {
  padding: clamp(14px, 2vw, 22px);
  border-radius: 12px;
  background: var(--c-surface-2);
  color: var(--c-text);
}
.dv-tracking-header :is(h2, p, .dv-eyebrow, .dv-final-files__eyebrow) { color: var(--c-text); }
</style>

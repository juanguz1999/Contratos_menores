<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue';
import Button from 'primevue/button';
import Textarea from 'primevue/textarea';
import SSOMAOrdenChoice from './SSOMAOrdenChoice.vue';
import DocumentoApartadoSelect from './DocumentoApartadoSelect.vue';
import { CircleCheck, MessageSquareWarning, ClipboardCheck, CircleAlert, UserRound, ChevronDown } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const unlinkOpen = ref(false);
const field = ref(props.state.fields?.[0]?.value || 'general');
const observation = ref('');
const decision = ref(null);
const notifySsoma = ref(false);
function selectObservation(event) {
  const requested = event.detail?.field;
  if (requested && !props.state.fields?.some(option => option.value === requested)) return;
  decision.value = 'OBSERVADO';
  field.value = props.state.fields?.some(option => option.value === requested)
    ? requested : props.state.fields?.[0]?.value || 'general';
}
onMounted(() => window.addEventListener('documento:observar', selectObservation));
onBeforeUnmount(() => window.removeEventListener('documento:observar', selectObservation));
</script>

<template>
  <div class="dv-actions-vue">
    <section v-if="state.canUnlink" class="card dv-admin-correction" aria-labelledby="dv-admin-correction-title">
      <div class="dv-admin-correction__intro">
        <span class="dv-admin-correction__icon" aria-hidden="true"><CircleAlert :size="21" /></span>
        <div><span class="dv-admin-correction__eyebrow">HERRAMIENTA DEL ADMINISTRADOR</span><h2 id="dv-admin-correction-title">Corregir vínculo con requerimiento</h2><p>Úsela solo si se seleccionó el requerimiento equivocado.</p></div>
        <Button type="button" severity="secondary" outlined class="dv-admin-correction__toggle" :aria-expanded="unlinkOpen" aria-controls="dv-admin-correction-content" @click="unlinkOpen = !unlinkOpen">{{ unlinkOpen ? 'Ocultar opción' : 'Revisar corrección' }} <ChevronDown :size="16" :class="{ 'is-open': unlinkOpen }" aria-hidden="true" /></Button>
      </div>
      <div v-if="unlinkOpen" id="dv-admin-correction-content" class="dv-admin-correction__content">
        <div class="dv-admin-correction__impact"><strong>Qué ocurrirá</strong><p>El expediente vinculado se cancelará y el TDR/EETT quedará libre para asociarlo al requerimiento correcto.</p><small>El expediente cancelado se conserva como constancia. El cambio y su motivo quedan registrados en auditoría.</small></div>
        <form class="dv-admin-correction__form" method="post" :action="`/admin/tdr-eett/${state.id}/desvincular-expediente`" data-confirm="¿Cancelar el expediente vinculado y liberar este TDR/EETT? La corrección quedará registrada en auditoría." data-confirm-peligro>
          <label for="motivo-desvincular">Motivo de la corrección</label>
          <Textarea id="motivo-desvincular" name="motivo" required minlength="10" maxlength="2000" rows="4" placeholder="Explique qué requerimiento se seleccionó por error y cuál corresponde" />
          <div class="dv-admin-correction__actions"><Button type="submit" severity="danger">Cancelar vínculo y liberar TDR/EETT</Button></div>
        </form>
      </div>
    </section>
    <section v-if="state.correction" class="card dv-correccion-principal" aria-labelledby="dv-correccion-titulo">
      <span class="dv-correction-icon" aria-hidden="true"><CircleAlert :size="22" /></span>
      <div class="dv-correction-body">
        <span class="dv-eyebrow">CORRECCIÓN PENDIENTE</span>
        <h2 id="dv-correccion-titulo"><span>Campo observado</span>{{ state.correction.fieldLabel }}</h2>
        <div class="dv-correction-note"><strong>Corrección solicitada</strong><p>{{ state.correction.text }}</p></div>
        <div class="dv-correction-reviewer"><span class="dv-correction-reviewer__icon" aria-hidden="true"><UserRound :size="17" /></span><div><span>Observado por</span><strong>{{ state.correction.user || state.correction.role }}</strong><small v-if="state.correction.user">{{ state.correction.role }}</small></div></div>
      </div>
      <Button v-if="state.canEdit" as="a" :href="`/documentos-tecnicos/${state.id}/editar#${state.correction.field && state.correction.field !== 'general' && !state.correction.field.startsWith('apartado_') ? state.correction.field : 'dt-respuesta'}`">{{ state.correction.field && state.correction.field !== 'general' && !state.correction.field.startsWith('apartado_') ? 'Corregir este campo' : 'Atender observación' }}</Button>
      <p v-else class="dv-correccion-responsable">La corrección corresponde a <strong>{{ state.author }}</strong>.</p>
    </section>
    <section v-if="state.canReview" id="revision-documento" class="card ux-revisar"><span class="ux-kicker">Su intervención</span><h2>Revisar como {{ state.reviewRole }}</h2><p class="dv-review-intro">Elija el resultado de su revisión después de comprobar el documento.</p><form :action="state.reviewUrl || `/documentos-tecnicos/${state.id}/revisar`" method="post" data-revision-documento data-busy-text="Registrando revisión…"><input type="hidden" name="edicion" :value="state.edition" /><input type="hidden" name="version" :value="state.version" /><div class="dv-review-choice" role="group" aria-label="Resultado de la revisión"><button type="button" :class="{ selected: decision === 'CONFORME' }" :aria-pressed="decision === 'CONFORME'" @click="decision = 'CONFORME'"><span class="dv-review-choice__icon"><CircleCheck :size="21" /></span><strong>El documento está conforme</strong><small>No requiere correcciones.</small></button><button type="button" :class="{ selected: decision === 'OBSERVADO' }" :aria-pressed="decision === 'OBSERVADO'" @click="decision = 'OBSERVADO'"><span class="dv-review-choice__icon"><MessageSquareWarning :size="21" /></span><strong>Hay algo que corregir</strong><small>{{ state.manualWord ? 'Indique la página o el apartado del PDF.' : 'Indique el campo y explique el cambio.' }}</small></button></div><div v-if="decision === 'OBSERVADO'" class="dv-review-observation"><div class="dv-review-observation__heading"><span class="dv-review-observation__icon"><ClipboardCheck :size="19" /></span><div><strong>Describa el cambio necesario</strong><p>{{ state.manualWord ? 'Indique la página o el título del apartado del PDF y explique la corrección.' : 'Seleccione el apartado y explique lo que debe corregir el elaborador.' }}</p></div></div><label for="campo">Campo de la observación</label><DocumentoApartadoSelect v-model="field" :options="state.fields" /><label for="observacion">Detalle o corrección solicitada</label><Textarea id="observacion" v-model="observation" name="observacion" :required="decision === 'OBSERVADO'" rows="5" maxlength="4000" placeholder="Explique con claridad qué dato debe corregirse y cómo debe quedar." /></div><SSOMAOrdenChoice v-if="state.ssomaNotificationOption && decision === 'CONFORME'" v-model="notifySsoma" /><div v-if="decision" class="dt-acciones"><Button v-if="decision === 'OBSERVADO'" class="dv-observe-submit" type="submit" name="decision" value="OBSERVADO" @click="decision = 'OBSERVADO'" data-confirm="Se registrará su observación. Las demás especialidades podrán seguir revisando; el documento se devolverá al elaborador cuando todas terminen." data-confirm-titulo="¿Registrar observación?" data-confirm-boton="Sí, registrar observación">Registrar observación</Button><Button v-if="decision === 'CONFORME'" type="submit" name="decision" value="CONFORME" @click="decision = 'CONFORME'" data-confirm="Se registrará su conformidad. La ronda seguirá abierta hasta que todas las especialidades terminen y solo pasará a firma si no hay observaciones." data-confirm-titulo="¿Dar conformidad a esta versión?" data-confirm-boton="Sí, dar conformidad">Dar conformidad a esta versión</Button></div></form></section>
  </div>
</template>

<style scoped>
.dv-documento .dv-admin-correction{padding:0;overflow:hidden;border-color:var(--c-border);background:var(--c-surface)}
.dv-admin-correction__intro{display:flex;align-items:center;gap:15px;padding:20px 22px}
.dv-admin-correction__icon{display:grid;place-items:center;flex:none;width:42px;height:42px;border-radius:12px;background:var(--warning-bg);color:var(--warning-fg)}
.dv-admin-correction__intro>div{min-width:0;flex:1}
.dv-admin-correction__eyebrow{color:var(--warning-fg);font-size:10px;font-weight:800;letter-spacing:.06em}
.dv-documento .dv-admin-correction h2{margin:4px 0 3px;font-size:16px;line-height:1.3}
.dv-admin-correction__intro p{margin:0;color:var(--c-muted);font-size:12px}
.dv-admin-correction__toggle.p-button{flex:none;display:inline-flex;align-items:center;gap:7px;white-space:nowrap;font-size:12px}
.dv-admin-correction__toggle svg{transition:transform .2s}.dv-admin-correction__toggle svg.is-open{transform:rotate(180deg)}
.dv-admin-correction__content{display:grid;grid-template-columns:minmax(220px,.9fr) minmax(0,1.1fr);gap:22px;align-items:start;padding:22px;border-top:1px solid var(--c-border);background:var(--c-surface-2)}
.dv-admin-correction__impact{padding:18px;border:1px solid var(--c-border);border-left:3px solid var(--warning-fg);border-radius:10px;background:var(--c-surface)}
.dv-admin-correction__impact strong{display:block;margin-bottom:8px;color:var(--c-text);font-size:13px}
.dv-admin-correction__impact p{margin:0 0 12px;color:var(--c-text-2);font-size:13px;line-height:1.5}
.dv-admin-correction__impact small{display:block;padding-top:12px;border-top:1px solid var(--c-border);color:var(--c-muted);font-size:11px;line-height:1.5}
.dv-documento .dv-admin-correction__form{display:grid;grid-template-columns:minmax(0,1fr);gap:9px;min-width:0;margin:0}
.dv-admin-correction__content label{color:var(--c-text);font-size:12px;font-weight:700}
.dv-admin-correction__content :deep(textarea){box-sizing:border-box;width:100%;min-height:122px;padding:12px;border:1px solid var(--c-border-strong);border-radius:10px;background:var(--c-surface);color:var(--c-text);resize:vertical}
.dv-admin-correction__actions{display:flex;justify-content:flex-start;margin-top:4px}
.dv-admin-correction__actions :deep(.p-button){min-height:42px;font-weight:700}
@media(max-width:700px){.dv-admin-correction__intro{align-items:flex-start;flex-wrap:wrap;padding:16px}.dv-admin-correction__intro>div{flex-basis:calc(100% - 57px)}.dv-admin-correction__toggle.p-button{margin-left:57px}.dv-admin-correction__content{grid-template-columns:1fr;gap:16px;padding:16px}.dv-admin-correction__actions .p-button{width:100%}}
.dv-documento .dv-actions-vue .dv-correccion-principal{display:grid;grid-template-columns:44px minmax(0,760px);justify-content:center;align-items:start;column-gap:15px;row-gap:13px;padding:24px;border:1px solid var(--c-border);border-color:var(--warning-bd);border-radius:14px;background:var(--warning-bg);box-shadow:0 3px 12px rgba(15,34,56,.05)}
.dv-correction-icon{display:grid;place-items:center;width:44px;height:44px;border-radius:12px;background:var(--warning-bg);color:var(--warning-fg)}
.dv-correction-body{min-width:0}
.dv-correction-body .dv-eyebrow{display:block;margin:1px 0 5px;color:var(--warning-fg);font-size:11px;font-weight:800;letter-spacing:.06em}
.dv-documento .dv-correction-body h2{margin:0 0 15px;color:var(--c-text);font-size:19px;line-height:1.3}
.dv-correction-body h2 span{display:block;margin-bottom:3px;color:var(--c-muted);font-size:11px;font-weight:600}
.dv-correction-note{margin-bottom:14px;padding:12px 15px;border:1px solid var(--c-border);border-left:3px solid var(--warning-fg);border-radius:9px;background:var(--c-surface)}
.dv-correction-note strong{display:block;margin-bottom:5px;color:var(--warning-fg);font-size:11px;font-weight:750}
.dv-documento .dv-correction-note p{margin:0;color:var(--c-text);font-size:14px;line-height:1.55;white-space:pre-wrap;overflow-wrap:anywhere}
.dv-correction-reviewer{display:flex;align-items:center;gap:10px;padding:10px 12px;border:1px solid var(--c-border);border-radius:9px;background:var(--c-surface-2)}
.dv-correction-reviewer__icon{display:grid;place-items:center;flex:none;width:34px;height:34px;border-radius:50%;background:var(--c-surface);color:var(--c-brand-text)}
.dv-correction-reviewer>div{display:grid;gap:2px;min-width:0}
.dv-correction-reviewer>div>span{color:var(--c-muted);font-size:11px}
.dv-correction-reviewer strong{color:var(--c-text);font-size:13px;line-height:1.3;overflow-wrap:anywhere}
.dv-correction-reviewer small{color:var(--c-muted);font-size:11px;line-height:1.3}
.dv-documento .dv-correccion-principal .dv-correccion-responsable{grid-column:2;justify-self:start;max-width:none;margin:0;padding:9px 12px;border:1px solid var(--c-border);border-radius:9px;background:var(--c-surface);color:var(--c-muted);font-size:12px;line-height:1.45}
.dv-documento .dv-correccion-principal .dv-correccion-responsable strong{color:var(--c-text)}
.dv-documento .dv-correccion-principal :deep(.p-button){grid-column:2;justify-self:start;min-height:39px;font-weight:700}
.dv-review-intro{margin:4px 0 18px;color:var(--c-muted);font-size:13px;line-height:1.5}
.dv-documento .ux-revisar>.ux-kicker,.dv-documento .ux-revisar>h2,.dv-documento .ux-revisar>.dv-review-intro{display:block;max-width:1000px;margin-left:auto;margin-right:auto}
.dv-documento .ux-revisar form{max-width:1000px;margin-inline:auto}
.dv-review-choice{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin:0 0 18px}
.dv-review-choice button{display:grid;grid-template-columns:42px minmax(0,1fr);grid-template-rows:auto auto;align-items:center;column-gap:12px;row-gap:3px;min-height:92px;padding:15px 17px;border:1px solid var(--c-border);border-radius:13px;background:var(--c-surface);color:var(--c-text);text-align:left;font:inherit;cursor:pointer;transition:border-color .18s,background .18s,box-shadow .18s,transform .18s}
.dv-review-choice button:hover{border-color:var(--c-brand-text);transform:translateY(-1px);box-shadow:0 5px 18px rgba(15,34,56,.07)}
.dv-review-choice button.selected{border-color:var(--c-brand-text);background:var(--success-bg);box-shadow:0 0 0 1px var(--c-brand-text)}
.dv-review-choice__icon{display:grid;grid-column:1;grid-row:1/3;place-items:center;width:42px;height:42px;border-radius:11px;background:var(--success-bg);color:var(--c-brand-text)}
.dv-review-choice button:nth-child(2) .dv-review-choice__icon{background:var(--warning-bg);color:var(--warning-fg)}
.dv-review-choice button strong{grid-column:2;font-size:14px;line-height:1.35}.dv-review-choice button small{grid-column:2;color:var(--c-muted);font-size:12px;line-height:1.4}
.dv-review-observation{display:grid;gap:10px;padding:20px;border:1px solid var(--c-border);border-radius:13px;background:var(--c-surface-2)}
.dv-review-observation__heading{display:flex;align-items:flex-start;gap:11px;margin-bottom:7px}.dv-review-observation__icon{display:grid;place-items:center;flex:none;width:35px;height:35px;border-radius:9px;background:var(--success-bg);color:var(--c-brand-text)}.dv-review-observation__heading strong{display:block;margin:1px 0 3px;color:var(--c-text);font-size:14px}.dv-review-observation__heading p{margin:0;color:var(--c-muted);font-size:12px;line-height:1.5}
.dv-documento .dv-review-observation label{margin-top:4px;color:var(--c-text);font-size:12px;font-weight:700}
.dv-documento .dv-review-observation select,.dv-documento .dv-review-observation textarea{border-color:var(--c-border-strong);background:var(--c-surface);font-size:13px;line-height:1.5}
.dv-documento .dv-review-observation select:focus,.dv-documento .dv-review-observation textarea:focus{outline:2px solid var(--c-brand-text);outline-offset:1px}
.dv-documento .dv-review-observation textarea{min-height:132px;resize:vertical}
.dv-documento .ux-revisar .dt-acciones{margin-top:3px;padding-top:18px;border-top:1px solid var(--c-border)}
.dv-documento .ux-revisar .dt-acciones :deep(.p-button){min-height:44px;font-weight:700}
.dv-documento .ux-revisar .dt-acciones :deep(.dv-observe-submit){border-color:#9a4d00;background:#9a4d00;color:#fff;box-shadow:0 3px 9px rgba(109,55,0,.16)}
.dv-documento .ux-revisar .dt-acciones :deep(.dv-observe-submit:hover){border-color:#763b00;background:#763b00;color:#fff}
.dv-documento .ux-revisar .dt-acciones :deep(.dv-observe-submit:focus-visible){outline:3px solid #e6a550;outline-offset:3px}
@media(max-width:600px){.dv-documento .dv-actions-vue .dv-correccion-principal{grid-template-columns:36px minmax(0,1fr);column-gap:11px;padding:16px}.dv-correction-icon{width:36px;height:36px}.dv-documento .dv-correction-body h2{font-size:17px}.dv-documento .dv-correction-note p{font-size:13px}.dv-documento .dv-correccion-principal :deep(.p-button){width:100%}.dv-review-choice{grid-template-columns:1fr}.dv-review-choice button{min-height:78px}.dv-review-observation{padding:15px}.dv-documento .ux-revisar .dt-acciones .p-button{width:100%}}
@media(prefers-reduced-motion:reduce){.dv-review-choice button{transition:none}}
</style>


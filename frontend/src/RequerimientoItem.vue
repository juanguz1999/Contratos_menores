<script setup>
import { computed, ref } from 'vue';
import { Building2, CalendarDays, Check, ChevronDown, ExternalLink, FilePlus2, FileText, Info, UserRound, Wallet } from '@lucide/vue';

const props = defineProps({ item: { type: Object, required: true }, canCreate: Boolean, returnUrl: String });
const expanded = ref(false);
const options = computed(() => [...props.item.tdrsArea, ...props.item.tdrsOtras]);
const selected = ref(options.value.find((item) => item.sugerido)?.id || '');
const chosen = computed(() => options.value.find((item) => String(item.id) === String(selected.value)));
const expected = computed(() => ['TDR', 'EETT'].includes(props.item.tipo) ? props.item.tipo : '');
const mismatch = computed(() => chosen.value && expected.value && chosen.value.tipo !== expected.value);
const confirmation = computed(() => chosen.value
  ? `¿Generar el expediente del requerimiento ${props.item.numero} con ${chosen.value.codigo}? El documento quedará vinculado y no podrá usarse en otro expediente.`
  : '');
</script>

<template>
  <article :id="`req-${item.numero}`" class="rq-item" :aria-labelledby="`req-title-${item.numero}`">
    <div class="rq-item__main">
      <div class="rq-item__header">
        <div class="rq-item__identity">
          <span class="rq-item__icon"><FileText :size="19" aria-hidden="true" /></span>
          <div><span class="rq-item__label">Requerimiento</span><strong>{{ item.numero }}</strong></div>
          <span class="rq-item__type">{{ item.tipo === 'DOCUMENTO_TECNICO' ? 'Documento técnico' : item.tipo }}</span>
        </div>
        <span class="rq-item__status" :class="item.estado === 'AP' ? 'approved' : 'completed'"><Check :size="13" aria-hidden="true" /> {{ item.estado === 'AP' ? 'Aprobado' : 'Completado' }}</span>
      </div>
      <h3 :id="`req-title-${item.numero}`">{{ item.objeto }}</h3>
      <dl class="rq-item__details">
        <div><dt><Building2 :size="14" aria-hidden="true" />Área solicitante</dt><dd>{{ item.area || 'No disponible' }}</dd></div>
        <div><dt><UserRound :size="14" aria-hidden="true" />Solicitado por</dt><dd>{{ item.solicitante || 'No disponible' }}</dd></div>
        <div><dt><CalendarDays :size="14" aria-hidden="true" />Aprobado el</dt><dd>{{ item.fecha }}</dd></div>
        <div><dt><Wallet :size="14" aria-hidden="true" />Monto del pedido</dt><dd class="rq-item__amount">{{ item.monto }}</dd></div>
      </dl>
    </div>
    <footer class="rq-item__footer">
      <div class="rq-item__action">
        <a v-if="item.expedienteId && item.expedienteAccesible" class="rq-item__link" :href="`/expedientes/${item.expedienteId}`">Ver expediente {{ item.expedienteCodigo }} <ExternalLink :size="15" aria-hidden="true" /></a>
        <p v-else-if="item.expedienteId" class="rq-item__note"><Info :size="16" aria-hidden="true" /><span>Expediente {{ item.expedienteCodigo }} a cargo de otro analista.</span></p>
        <p v-else-if="item.estado === 'CO'" class="rq-item__note"><Check :size="16" aria-hidden="true" /><span>Ya tiene una orden registrada en el ERP.</span></p>
        <button v-else-if="canCreate && options.length" type="button" class="rq-item__link rq-item__link--primary" :aria-expanded="expanded" :aria-controls="`req-link-${item.numero}`" @click="expanded = !expanded"><FilePlus2 :size="17" aria-hidden="true" /> {{ expanded ? 'Cerrar selección' : 'Crear expediente' }} <ChevronDown :size="15" :class="{ 'is-open': expanded }" aria-hidden="true" /></button>
        <p v-else-if="canCreate && !item.manualAllowed" class="rq-item__note"><Info :size="16" aria-hidden="true" /><span>No hay un TDR/EETT que coincida automáticamente. Solicite apoyo a un analista.</span></p>
        <p v-else-if="canCreate" class="rq-item__note"><Info :size="16" aria-hidden="true" /><span>Pendiente de un TDR/EETT conforme.</span></p>
        <p v-else class="rq-item__note">Sin expediente generado.</p>
      </div>
    </footer>
    <form v-if="expanded && !item.expedienteId" :id="`req-link-${item.numero}`" class="rq-item__form" :action="`/requerimientos/${encodeURIComponent(item.numero)}/crear-expediente`" method="post" :data-confirm="confirmation" data-busy-text="Generando expediente…">
      <input type="hidden" name="compania" :value="item.compania" />
      <input type="hidden" name="volver" :value="returnUrl" />
      <div class="rq-item__form-intro"><strong>Seleccione el documento que respalda este pedido</strong><p>Compruebe el tipo, el área y el contenido antes de vincularlo.</p></div>
      <template v-if="item.manualAllowed">
      <label :for="`tdr-${item.numero}`">TDR/EETT conforme</label>
      <select :id="`tdr-${item.numero}`" v-model="selected" name="tdr_firmado_id" required>
        <option value="">Seleccione un documento</option>
        <optgroup v-if="item.tdrsArea.length" label="De esta área">
          <option v-for="tdr in item.tdrsArea" :key="tdr.id" :value="tdr.id">{{ tdr.sugerido ? '★ Sugerido · ' : '' }}{{ tdr.codigo }} · {{ tdr.nombre }} · {{ tdr.fecha }}</option>
        </optgroup>
        <optgroup v-if="item.tdrsOtras.length" label="Otras áreas">
          <option v-for="tdr in item.tdrsOtras" :key="tdr.id" :value="tdr.id">{{ tdr.codigo }} · {{ tdr.area }} · {{ tdr.nombre }}</option>
        </optgroup>
      </select>
      </template>
      <template v-else-if="chosen">
        <span class="rq-item__form-label">Documento sugerido automáticamente</span>
        <div class="rq-item__suggestion"><FileText :size="18" aria-hidden="true" /><span><strong>{{ chosen.codigo }}</strong><small>{{ chosen.nombre }} · {{ chosen.fecha }}</small></span></div>
        <input type="hidden" name="tdr_firmado_id" :value="selected" />
      </template>
      <p v-if="chosen?.sugerido" class="rq-item__help">Sugerido por coincidencia de nombre. Revise el documento antes de continuar.</p>
      <p v-if="mismatch" class="rq-item__warning">Este pedido corresponde a {{ expected }}, pero eligió {{ chosen.tipo }}.</p>
      <p v-if="chosen?.otraArea" class="rq-item__warning">El documento seleccionado pertenece a otra área: {{ chosen.area }}.</p>
      <template v-if="item.manualAllowed">
        <label :for="`motivo-${item.numero}`">Motivo de vinculación manual <small>Obligatorio si elige un documento distinto al sugerido</small></label>
        <input :id="`motivo-${item.numero}`" name="motivo_vinculacion" maxlength="2000" placeholder="Explique por qué corresponde este documento" />
      </template>
      <button class="rq-item__submit" type="submit" :disabled="!selected">Generar expediente</button>
    </form>
  </article>
</template>

<style scoped>
.rq-item { min-width:0; border:1px solid var(--c-border); border-radius:13px; background:var(--c-surface); box-shadow:none; }
.rq-item__main { min-width:0; padding:18px 22px 20px; }
.rq-item__header,.rq-item__identity { display:flex; align-items:center; flex-wrap:wrap; gap:9px; }
.rq-item__header { justify-content:space-between; gap:10px 16px; }
.rq-item__identity { min-width:0; }
.rq-item__identity>div { display:flex; align-items:baseline; flex-wrap:wrap; gap:7px; min-width:0; }
.rq-item__identity strong { color:var(--c-link); font-size:14px; font-weight:700; font-variant-numeric:tabular-nums; overflow-wrap:anywhere; }
.rq-item__label { color:var(--c-muted); font-size:11px; font-weight:500; }
.rq-item__icon { display:grid; place-items:center; flex:none; width:30px; height:33px; border:1px solid var(--c-border); border-radius:8px; background:var(--c-surface-2); color:var(--c-link); }
.rq-item__icon svg { width:16px; height:16px; }
.rq-item__type { padding:3px 7px; border:1px solid var(--c-border); border-radius:6px; background:var(--c-surface-2); color:var(--c-text-2); font-size:10px; font-weight:650; }
.rq-item__status { display:inline-flex; align-items:center; gap:5px; flex:none; padding:5px 9px; border-radius:20px; font-size:11px; font-weight:650; }
.rq-item__status.approved { background:var(--success-bg); color:var(--success-fg); }
.rq-item__status.completed { background:var(--info-bg); color:var(--info-fg); }
.rq-item h3 { display:block; width:100%; max-width:none; max-height:none; margin:13px 0 19px; color:var(--c-text); font-size:16px; font-weight:650; line-height:1.55; letter-spacing:-.015em; white-space:normal; overflow:visible; overflow-wrap:anywhere; word-break:normal; -webkit-line-clamp:unset; line-clamp:unset; }
.rq-item__details { display:grid; grid-template-columns:minmax(0,1.3fr) minmax(0,1.5fr) minmax(0,.65fr) minmax(0,.75fr); align-items:start; gap:18px; margin:0; }
.rq-item__details>div { display:grid; align-content:start; gap:7px; min-width:0; }
.rq-item__details>div+div { padding-left:18px; border-left:1px solid var(--c-border); }
.rq-item__details dt { display:flex; align-items:center; gap:6px; color:var(--c-muted); font-size:11px; font-weight:500; line-height:1.4; }
.rq-item__details dt svg { flex:none; }
.rq-item__details dd { margin:0 0 0 20px; color:var(--c-text); font-size:13px; font-weight:550; line-height:1.5; overflow-wrap:anywhere; }
.rq-item__details>div:last-child { text-align:right; }
.rq-item__details>div:last-child dt { justify-content:flex-end; }
.rq-item__details .rq-item__amount { font-size:18px; font-weight:700; font-variant-numeric:tabular-nums; }
.rq-item__footer { display:flex; align-items:center; padding:11px 22px; border-top:1px solid var(--c-border); border-radius:0 0 13px 13px; background:var(--c-surface); }
.rq-item__action { display:flex; align-items:center; width:100%; min-width:0; }
.rq-item__link { display:inline-flex; align-items:center; justify-content:center; gap:8px; min-height:38px; max-width:100%; margin-left:auto; padding:9px 13px; border:1px solid var(--c-border); border-radius:8px; background:var(--c-surface); color:var(--c-link); font:inherit; font-size:12px; font-weight:650; text-decoration:none; overflow-wrap:anywhere; cursor:pointer; }
.rq-item__link:hover { border-color:var(--c-link); background:var(--c-surface-2); }
.rq-item__link--primary { border-color:#087f72; background:#087f72; color:#fff; }
.rq-item__link--primary:hover { border-color:#075e56; background:#075e56; color:#fff; }
.rq-item__link svg { flex:none; }
.rq-item__link .is-open { transform:rotate(180deg); }
.rq-item__note { display:flex; align-items:center; gap:7px; margin:0; color:var(--c-text-2); font-size:12px; line-height:1.5; overflow-wrap:anywhere; }
.rq-item__note svg { flex:none; color:var(--c-link); }
.rq-item__link:focus-visible,.rq-item__submit:focus-visible { outline:2px solid var(--c-link); outline-offset:3px; }
.rq-item__form { display:grid; gap:9px; padding:20px 22px; border:0; border-top:1px solid var(--c-border); border-radius:0 0 13px 13px; background:var(--c-surface-2); }
.rq-item__form-intro strong { color:var(--c-text); font-size:13px; }
.rq-item__form-intro p { margin:4px 0 6px; color:var(--c-muted); font-size:12px; line-height:1.5; }
.rq-item__form label { color:var(--c-text); font-size:12px; font-weight:650; }
.rq-item__form-label { color:var(--c-text); font-size:12px; font-weight:650; }
.rq-item__suggestion { display:flex; align-items:flex-start; gap:10px; padding:12px; border:1px solid var(--c-border); border-radius:8px; background:var(--c-surface); color:var(--c-link); }
.rq-item__suggestion>span { display:grid; gap:3px; min-width:0; }
.rq-item__suggestion strong { font-size:13px; }
.rq-item__suggestion small { color:var(--c-muted); font-size:12px; line-height:1.45; overflow-wrap:anywhere; }
.rq-item__form label small { margin-left:5px; color:var(--c-muted); font-weight:400; }
.rq-item__form select,.rq-item__form input { width:100%; min-width:0; min-height:42px; padding:9px 11px; border:1px solid var(--c-border); border-radius:8px; background:var(--c-surface); color:var(--c-text); font:inherit; font-size:12px; }
.rq-item__help,.rq-item__warning { margin:0; font-size:12px; line-height:1.5; }
.rq-item__help { color:var(--c-link); }
.rq-item__warning { color:var(--warning-fg); }
.rq-item__submit { justify-self:start; min-height:42px; margin-top:6px; padding:10px 16px; border:0; border-radius:8px; background:#087f72; color:#fff; font:inherit; font-size:12px; font-weight:650; cursor:pointer; }
.rq-item__submit:disabled { opacity:.55; cursor:not-allowed; }
@media(max-width:1000px) {
  .rq-item__details { grid-template-columns:repeat(2,minmax(0,1fr)); gap:18px; }
  .rq-item__details>div:nth-child(odd) { padding-left:0; border-left:0; }
  .rq-item__details>div:last-child { text-align:left; }
  .rq-item__details>div:last-child dt { justify-content:flex-start; }
}
@media(max-width:600px) {
  .rq-item__main { padding:16px; }
  .rq-item__header { align-items:flex-start; gap:9px; }
  .rq-item__identity { gap:7px; }
  .rq-item__icon { display:none; }
  .rq-item__identity>div { display:grid; gap:3px; }
  .rq-item__label { font-size:10px; }
  .rq-item__status { padding:5px 7px; font-size:10px; }
  .rq-item h3 { margin:13px 0 18px; font-size:15px; }
  .rq-item__details { gap:16px 12px; }
  .rq-item__details>div:nth-child(-n+2) { grid-column:1/-1; padding-left:0; border-left:0; }
  .rq-item__details .rq-item__amount { font-size:16px; }
  .rq-item__footer { padding:12px 16px; }
  .rq-item__link { width:100%; margin:0; }
  .rq-item__form { padding:16px; }
}
@media(max-width:380px) {
  .rq-item__details { grid-template-columns:minmax(0,1fr); }
  .rq-item__details>div+div { padding-left:0; border-left:0; }
}
</style>

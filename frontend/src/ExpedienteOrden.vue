<script setup>
import { computed, ref } from 'vue';
import Button from 'primevue/button';
import Dialog from 'primevue/dialog';
import { FileCheck2, ArrowUpRight, CheckCircle2, ArrowLeft, Clock3, FileText, Maximize2, Mail, Send, ShieldCheck } from '@lucide/vue';
const props = defineProps({ state: { type: Object, required: true } });
const s = props.state;
const springViewer = ref(null);
const savedOrderViewer = ref(null);
const providerEmail = ref(s.providerEmail || "");
const copyAnalyst = ref(s.analystEmail ? 'si' : 'no');
const extraCopies = ref('');
const returnDeadline = ref(s.returnDeadline || "");
const today = new Date().toLocaleDateString('en-CA');
const orderForm = ref(null);
const orderConfirmVisible = ref(false);
const orderConfirmed = ref(false);
const closeConfirmVisible = ref(false);
const closeConfirmed = ref(false);
const resending = ref(false);
const closeForm = ref(null);
const completionConfirmVisible = ref(false);
const completionConfirmed = ref(false);
const completionForm = ref(null);
const fields = ref({ ...s.form });
const selectedFile = ref(null);
const autoNumber = ref(!s.form?.manualNumber);
const typeNames = { ORDEN_DE_SERVICIO: 'orden de servicio', ORDEN_DE_COMPRA: 'orden de compra', CONTRATO: 'contrato' };
const isContract = computed(() => fields.value.type === 'CONTRATO');
const isSpringService = computed(() => s.serviceOrder && s.springApproved && fields.value.type === 'ORDEN_DE_SERVICIO');
const orderDocument = computed(() => (s.documents || []).find(document => document.key === 'orden'));
const amountText = computed(() => Number(fields.value.amount || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
function changeType() { if (autoNumber.value) fields.value.number = s.suggestedNumbers?.[fields.value.type] || ''; }
function confirmSubmit(event) {
  if (orderConfirmed.value) return;
  event.preventDefault();
  orderForm.value = event.currentTarget;
  orderConfirmVisible.value = true;
}
function submitOrder() {
  orderConfirmed.value = true;
  orderConfirmVisible.value = false;
  orderForm.value?.requestSubmit();
}
function preview() {
  const params = new URLSearchParams({ tipo_orden: fields.value.type, numero_orden: fields.value.number || '', fecha_emision: fields.value.date || '', monto: fields.value.amount || '', moneda: fields.value.currency, plazo: fields.value.term || '' });
  window.open(`${s.urls.preview}?${params}`, '_blank', 'noopener');
}
function confirmClose(event) {
  if (closeConfirmed.value) return;
  event.preventDefault();
  closeForm.value = event.currentTarget;
  resending.value = !!s.canResendOrder;
  closeConfirmVisible.value = true;
}
function submitClose() {
  closeConfirmed.value = true;
  closeConfirmVisible.value = false;
  closeForm.value?.requestSubmit();
}
function confirmCompletion(event) {
  if (completionConfirmed.value) return;
  event.preventDefault();
  completionForm.value = event.currentTarget;
  completionConfirmVisible.value = true;
}
function submitCompletion() {
  completionConfirmed.value = true;
  completionConfirmVisible.value = false;
  completionForm.value?.requestSubmit();
}
async function expandSpringPdf() {
  if (springViewer.value?.requestFullscreen) await springViewer.value.requestFullscreen();
  else window.open(s.urls.preview, '_blank', 'noopener');
}
async function expandSavedOrderPdf() {
  if (savedOrderViewer.value?.requestFullscreen) await savedOrderViewer.value.requestFullscreen();
  else if (orderDocument.value?.url) window.open(orderDocument.value.url, '_blank', 'noopener');
}
</script>

<template>
  <section id="seccion-orden" class="card card-detail exp-budget exp-order" data-tour="exp-orden">
    <header class="exp-budget__head"><div class="exp-budget__icon"><FileCheck2 :size="23" aria-hidden="true" /></div><div><h2>{{ s.canCreate && s.serviceOrder && !s.springApproved ? 'Orden de servicio pendiente en SPRING' : s.canCreate ? 'Continuar con la orden' : s.order ? s.order.type : 'Orden pendiente' }}</h2><p>{{ s.waitingSpring ? 'La orden se habilitará después de que SPRING apruebe la ficha presupuestal.' : !s.visible || s.waitingBudget ? 'Complete la ficha presupuestal para continuar con la orden.' : 'Revise el documento y complete las firmas antes de notificar al proveedor.' }}</p></div></header>
    <div v-if="!s.visible || s.waitingBudget" class="exp-order__waiting"><span class="exp-order__waiting-icon"><Clock3 :size="23" aria-hidden="true" /></span><div><span class="eyebrow">ORDEN AÚN NO DISPONIBLE</span><h3>{{ s.waitingSpring ? 'Esperando aprobación en SPRING' : 'Espere la aprobación de la ficha' }}</h3><p>{{ s.waitingSpring ? 'La ficha presupuestal aún no está disponible. Cuando SPRING confirme la cotización y el cronograma, podrá continuar con el proceso.' : 'Cuando se completen las firmas de la ficha, podrá registrar la orden.' }}</p><a href="#tab-ficha" data-ir-tab="ficha"><ArrowLeft :size="16" aria-hidden="true" /> {{ s.waitingSpring ? 'Ver estado de la ficha' : 'Revisar ficha presupuestal' }}</a></div></div>
    <template v-else>
      <div v-if="s.canCreate && s.serviceOrder && !s.springApproved" class="exp-order__waiting"><span class="exp-order__waiting-icon"><Clock3 :size="23" aria-hidden="true" /></span><div><span class="eyebrow">ORDEN DE SERVICIO EN SPRING</span><h3>Elabore y apruebe la orden de servicio en SPRING</h3><p>{{ s.springOrderStatus ? `La orden figura con estado ${s.springOrderStatus}. Debe estar aprobada y corresponder al proveedor seleccionado.` : 'Aún no se encontró una orden de servicio aprobada para el proveedor seleccionado.' }} Actualice esta página cuando termine el trámite en SPRING.</p></div></div>
      <div v-else-if="s.canCreate" class="exp-budget__form"><h3>{{ isSpringService ? 'Revise la orden de servicio' : 'Datos de la orden' }}</h3><p class="hint-text">{{ isSpringService ? 'La orden aprobada se obtiene de SPRING. Revise su PDF antes de enviarla a firmas.' : s.spring ? 'La orden ya existe en Spring. Revise los datos antes de generar el PDF.' : 'El sistema genera el PDF con los datos del proveedor seleccionado. Puede revisarlo antes de registrar.' }}</p><p v-if="s.spring?.warning" class="alert-box warning">{{ s.spring.warning }}</p>
        <div v-if="isSpringService" class="exp-order__spring-pdf">
  <div ref="springViewer" class="exp-budget__signed-pdf exp-budget__pdf-viewer">
    <div class="exp-budget__pdf-bar"><strong><FileText :size="18" aria-hidden="true" /> Orden de servicio N.° {{ fields.number }}</strong><div><Button type="button" severity="secondary" outlined size="small" @click="expandSpringPdf"><Maximize2 :size="15" aria-hidden="true" /> Ampliar</Button><Button as="a" :href="s.urls.preview" target="_blank" rel="noopener" severity="secondary" outlined size="small"><ArrowUpRight :size="15" aria-hidden="true" /> Abrir PDF</Button></div></div>
    <iframe :src="`${s.urls.preview}#toolbar=1&navpanes=0`" title="Orden de servicio aprobada en SPRING" loading="lazy" />
  </div>
  <form :action="s.urls.submit" method="post" class="exp-budget__pdf-action" @submit="confirmSubmit">
    <input type="hidden" name="tipo_orden" value="ORDEN_DE_SERVICIO" /><input type="hidden" name="numero_orden" :value="fields.number" /><input type="hidden" name="fecha_emision" :value="fields.date" /><input type="hidden" name="moneda" :value="fields.currency" /><input type="hidden" name="monto" :value="fields.amount" /><input type="hidden" name="plazo" :value="fields.term" />
    <p>Revise el PDF de la orden antes de enviarla a la ruta de firmas.</p><Button type="submit" label="Enviar orden a firmas" />
  </form>
</div>
<form v-else :action="s.urls.submit" method="post" enctype="multipart/form-data" @submit="confirmSubmit"><input v-if="isSpringService" type="hidden" name="tipo_orden" value="ORDEN_DE_SERVICIO" /><input v-if="isSpringService" type="hidden" name="moneda" :value="fields.currency" /><label>Proveedor<input :value="s.provider" type="text" readonly /></label><div class="exp-budget__fields"><label>Tipo<select v-model="fields.type" name="tipo_orden" required :disabled="isSpringService" @change="changeType"><option value="ORDEN_DE_SERVICIO">Orden de servicio</option><option value="ORDEN_DE_COMPRA">Orden de compra</option><option value="CONTRATO">Contrato</option></select></label><label>Número de orden<input v-model="fields.number" name="numero_orden" type="text" :readonly="isSpringService" maxlength="50" placeholder="Correlativo automático si queda vacío" @input="autoNumber = false" /></label><label>Fecha de emisión<input v-model="fields.date" name="fecha_emision" type="date" required :readonly="isSpringService" /></label><label>Moneda<select v-model="fields.currency" name="moneda" :disabled="isSpringService"><option value="PEN">Soles (S/)</option><option value="USD">Dólares (US$)</option></select></label><label>Monto<div class="exp-order__amount"><span>{{ fields.currency === 'USD' ? 'US$' : 'S/' }}</span><input v-model="fields.amount" name="monto" type="text" :readonly="isSpringService" inputmode="decimal" pattern="^\d+(\.\d{1,2})?$" title="Ingrese el monto sin separador de miles y con hasta dos decimales" required /></div></label><label>Plazo<input v-model="fields.term" name="plazo" type="text" :readonly="isSpringService" maxlength="150" placeholder="Ej. 30 días calendario" /></label></div><small v-if="s.selectedAmount" class="hint-text">Monto seleccionado: {{ s.selectedAmount }}</small><div v-if="!isSpringService" class="exp-order__attachment"><strong>{{ isContract ? 'Adjunte el contrato firmado' : 'Documento de la orden' }}</strong><p v-if="!isContract" class="hint-text">El PDF se genera automáticamente. Si ya tiene una orden firmada, puede adjuntarla en su lugar.</p><input name="file" type="file" accept="application/pdf,.pdf" :required="isContract" :data-max-mb="s.maxPdfMb" @change="selectedFile = $event.target.files?.[0] || null" /><small>PDF, máximo {{ s.maxPdfMb }} MB{{ selectedFile ? ` · ${selectedFile.name}` : '' }}</small></div><div class="exp-budget__buttons"><Button v-if="!isContract" type="button" severity="secondary" outlined label="Vista previa" @click="preview" /><Button type="submit" :label="isSpringService ? 'Enviar orden a firmas' : 'Registrar orden'" /></div></form>
      </div>
      <template v-if="s.order"><div class="exp-budget__status exp-order__summary"><div><span class="eyebrow">{{ s.order.type }}</span><h3>N.° {{ s.order.number }}</h3><p>{{ s.order.provider }} · {{ s.order.amount }}</p><span class="status" :class="s.order.signed ? 'ok' : 'warning'">{{ s.order.status }}</span></div><dl><div><dt>Fecha de emisión</dt><dd>{{ s.order.date }}</dd></div><div><dt>Plazo</dt><dd>{{ s.order.term }}</dd></div><div><dt>Registrada por</dt><dd>{{ s.order.author }}</dd></div><div><dt>Fecha de registro</dt><dd>{{ s.order.registered }}</dd></div></dl></div>
        <div v-if="orderDocument" class="exp-order__spring-pdf exp-order__saved-pdf">
          <div ref="savedOrderViewer" class="exp-budget__signed-pdf exp-budget__pdf-viewer">
            <div class="exp-budget__pdf-bar"><strong><FileText :size="18" aria-hidden="true" /> {{ s.order.type }} N.° {{ s.order.number }}</strong><div><Button type="button" severity="secondary" outlined size="small" @click="expandSavedOrderPdf"><Maximize2 :size="15" aria-hidden="true" /> Ampliar</Button><Button as="a" :href="orderDocument.url" target="_blank" rel="noopener" severity="secondary" outlined size="small"><ArrowUpRight :size="15" aria-hidden="true" /> Abrir PDF</Button></div></div>
            <iframe :src="`${orderDocument.url}#toolbar=1&navpanes=0`" :title="`${s.order.type} para firma`" loading="lazy" />
          </div>
        </div>
        <div class="exp-budget__workspace exp-budget__workspace--review exp-budget__workspace--sign-only exp-order__workspace">
          <aside v-if="s.signatures.length" id="seccion-firma-orden" class="exp-budget__signatures">
            <div class="exp-budget__section-head"><div><h3>Quién firma la orden</h3></div><span class="exp-budget__progress" :class="{ 'is-complete': s.signatures.every(step => step.signed) }">{{ s.signatures.filter(step => step.signed).length }} de {{ s.signatures.length }} firmas</span></div>
            <p>{{ s.signatures.every(step => step.signed) ? 'La firma de AMSAC está completa. La orden ya puede enviarse al proveedor.' : 'Las firmas se completan en el orden indicado antes de enviar la orden al proveedor.' }}</p>
            <ol><li v-for="step in s.signatures" :key="step.number" :class="{ 'is-current': step.current, 'is-signed': step.signed }"><span><CheckCircle2 v-if="step.signed" :size="17" aria-label="Firmado" /><template v-else>{{ step.number }}</template></span><div><strong>{{ step.role }}</strong><small>{{ step.description }}</small><em>{{ step.signed ? 'Firmado' : step.current ? 'Le toca firmar' : 'Pendiente' }}</em></div></li></ol>
            <div v-if="s.canSign" class="exp-budget__sign-action"><strong>Le corresponde firmar como {{ s.currentSigner }}</strong><p>Abra y revise la orden antes de firmar.</p><div class="exp-budget__buttons"><Button v-for="method in s.methods" :key="method.id" type="button" class="btn-firma" :data-firmar-orden="s.order.id" :data-metodo="method.id" :label="`Firmar con ${method.name}`" /></div><p v-if="!s.methods.length" class="hint-text state-error">Firma no disponible. Comuníquese con el administrador.</p><p id="fo-estado" class="fo-estado" role="status" aria-live="polite"></p></div>
            <p v-else-if="s.waitingSigner" class="exp-budget__waiting">Ahora le corresponde firmar a <strong>{{ s.waitingSigner }}</strong>.</p>
          </aside>
        </div>
      </template>
      <div v-if="s.canClose || s.closed" id="seccion-cierre" class="exp-order__close">
        <div class="exp-order__delivery-head"><span class="exp-order__delivery-icon"><Mail :size="23" aria-hidden="true" /></span><div><span class="eyebrow">{{ s.canConfirmCompletion ? 'ORDEN DEVUELTA' : s.awaitingSupplier ? 'PENDIENTE DEL PROVEEDOR' : s.closed ? 'CULMINADO' : 'SIGUIENTE PASO' }}</span><h3>{{ s.canConfirmCompletion ? 'Revisar y confirmar la culminación' : s.awaitingSupplier ? 'Esperando la orden firmada por el proveedor' : s.closed ? 'Expediente culminado' : 'Enviar la orden al proveedor ganador' }}</h3><p>{{ s.closed ? s.closedText : 'El proveedor recibirá un enlace para descargar la orden y devolverla firmada en su portal.' }}</p></div><span v-if="s.canClose" class="exp-order__ready"><ShieldCheck :size="15" aria-hidden="true" /> Orden lista para enviar</span></div>
        <form v-if="s.canClose" :action="s.urls.close" method="post" class="exp-order__delivery-form" @submit="confirmClose">
          <div class="exp-order__delivery-body">
            <label class="exp-order__recipient" for="orden-correo-proveedor"><span>Enviar a este correo</span><span class="exp-order__email-field"><Mail :size="18" aria-hidden="true" /><input id="orden-correo-proveedor" v-model.trim="providerEmail" type="email" name="correo_proveedor" maxlength="254" autocomplete="email" placeholder="correo@proveedor.com" required /></span><small>Puede corregir la dirección antes de enviar la orden.</small></label>
            <label class="exp-order__deadline">Fecha límite para devolverla firmada<input v-model="returnDeadline" type="date" name="fecha_limite_devolucion" :min="today" required /></label>
            <div class="exp-order__copies"><label for="orden-copiar-analista">Copia al analista responsable<select id="orden-copiar-analista" v-model="copyAnalyst" name="copiar_analista"><option value="si">Sí{{ s.analystEmail ? ` · ${s.analystEmail}` : '' }}</option><option value="no">No enviar copia</option></select></label><label for="orden-correos-copia">Otras personas en copia <small>(opcional, máximo 5)</small><textarea id="orden-correos-copia" v-model.trim="extraCopies" name="correos_copia" rows="2" maxlength="1300" placeholder="persona1@empresa.com; persona2@empresa.com" /></label><small>Separe las direcciones con coma o punto y coma.</small></div>
            <div class="exp-order__delivery-info"><strong>¿Qué recibirá el proveedor?</strong><p>Un enlace seguro para abrir la orden firmada por AMSAC y devolver su PDF firmado. El expediente quedará pendiente hasta recibirlo.</p></div>
          </div>
          <div class="exp-order__delivery-footer"><div><small v-if="s.order?.service">El aviso a SSOMA depende de lo solicitado por su revisor al aprobar el TDR y de la configuraci?n del administrador.</small></div><Button type="submit"><Send :size="17" aria-hidden="true" /> Enviar orden al proveedor</Button></div>
        </form>
        <form v-if="s.canResendOrder" :action="s.urls.resend" method="post" class="exp-order__resend-form" @submit="confirmClose">
          <p>Puede reenviar la orden o cambiar el plazo mientras espera la devolución firmada.</p>
          <div class="exp-order__resend-fields"><label>Correo del proveedor ganador<input v-model.trim="providerEmail" type="email" name="correo_proveedor" maxlength="254" required /></label><label>Fecha límite de devolución<input v-model="returnDeadline" type="date" name="fecha_limite_devolucion" :min="today" required /></label><label>Copia al analista<select v-model="copyAnalyst" name="copiar_analista"><option value="si">Sí{{ s.analystEmail ? ` · ${s.analystEmail}` : '' }}</option><option value="no">No enviar copia</option></select></label><label>Otras personas en copia (opcional)<textarea v-model.trim="extraCopies" name="correos_copia" rows="2" maxlength="1300" placeholder="persona1@empresa.com; persona2@empresa.com" /></label></div>
          <Button type="submit" severity="secondary" outlined><Send :size="16" aria-hidden="true" /> Reenviar orden y plazo</Button>
        </form>
        <a v-if="s.supplierSignedUrl" :href="s.supplierSignedUrl" target="_blank" rel="noopener" class="exp-order__returned-link"><FileText :size="18" aria-hidden="true" /> Ver orden devuelta firmada por el proveedor <ArrowUpRight :size="16" aria-hidden="true" /></a>
        <form v-if="s.canConfirmCompletion" :action="s.urls.confirmCompletion" method="post" class="exp-order__completion-form" @submit="confirmCompletion"><p>Revise la orden devuelta antes de confirmar que el expediente ha culminado.</p><Button type="submit" label="Confirmar culminación" /></form>
      </div>
    </template>
  </section>
  <Dialog v-model:visible="orderConfirmVisible" modal :header="isSpringService ? 'Enviar orden a firmas' : 'Confirmar registro de la orden'" :style="{ width: 'min(500px, 94vw)' }">
    <p>{{ isSpringService ? 'La orden de servicio aprobada en SPRING se registrará en el expediente y comenzará su ruta de firmas.' : 'Confirme los datos antes de registrar la orden en el expediente.' }}</p>
    <dl class="exp-budget__facts"><div><dt>Orden</dt><dd>{{ fields.number || typeNames[fields.type] }}</dd></div><div><dt>Proveedor</dt><dd>{{ s.provider }}</dd></div><div><dt>Monto</dt><dd>{{ fields.currency === 'USD' ? 'US$' : 'S/' }} {{ amountText }}</dd></div></dl>
    <template #footer><Button type="button" label="Volver a revisar" severity="secondary" text @click="orderConfirmVisible = false" /><Button type="button" :label="isSpringService ? 'Enviar a firmas' : 'Registrar orden'" @click="submitOrder" /></template>
  </Dialog>
  <Dialog v-model:visible="closeConfirmVisible" modal :header="resending ? 'Confirmar reenvío de la orden' : 'Confirmar envío de la orden'" :style="{ width: 'min(500px, 94vw)' }">
    <p>La orden se enviará a <strong>{{ providerEmail }}</strong>. El proveedor podrá descargarla y devolverla firmada hasta el <strong>{{ returnDeadline }}</strong>.</p>
    <p>En copia: <strong>{{ [copyAnalyst === 'si' ? s.analystEmail : '', ...extraCopies.split(/[,;\n]+/).map(email => email.trim())].filter(Boolean).join(', ') || 'Nadie' }}</strong>.</p>
    <p>El expediente quedará pendiente hasta recibir la orden firmada.</p>
    <template #footer><Button type="button" label="Revisar correo" severity="secondary" text @click="closeConfirmVisible = false" /><Button type="button" :label="resending ? 'Confirmar reenvío' : 'Confirmar envío'" @click="submitClose" /></template>
  </Dialog>
  <Dialog v-model:visible="completionConfirmVisible" modal header="Confirmar culminación del expediente" :style="{ width: 'min(500px, 94vw)' }">
    <p>¿Revisó la orden firmada que devolvió el proveedor? Al confirmar, el expediente pasará a <strong>Culminado</strong>.</p>
    <template #footer><Button type="button" label="Seguir revisando" severity="secondary" text @click="completionConfirmVisible = false" /><Button type="button" label="Sí, confirmar culminación" @click="submitCompletion" /></template>
  </Dialog>
</template>

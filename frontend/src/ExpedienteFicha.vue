<script setup>
import { ref } from 'vue';
import Button from 'primevue/button';
import Dialog from 'primevue/dialog';
import { FileText, ArrowUpRight, CalendarDays, CheckCircle2, Maximize2, CircleAlert } from '@lucide/vue';
const props = defineProps({ state: { type: Object, required: true } });
const s = props.state;
const pdfViewer = ref(null);
const draftPdfViewer = ref(null);
const confirmVisible = ref(false);
const confirmed = ref(false);
const formRef = ref(null);
const months = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Set', 'Oct', 'Nov', 'Dic'];
const format = n => Number(n || 0).toLocaleString('es-PE', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
function confirmSend(event) {
  if (confirmed.value) return;
  event.preventDefault();
  if (s.spring && !s.spring.warning) confirmVisible.value = true;
}
function submitSheet() {
  confirmed.value = true;
  confirmVisible.value = false;
  formRef.value?.requestSubmit();
}
async function expandPdf(viewer, url) {
  const element = viewer?.value ?? viewer;
  if (element?.requestFullscreen) await element.requestFullscreen();
  else if (url) window.open(url, '_blank', 'noopener');
}
</script>

<template>
  <section v-if="s.waitingSpring" id="seccion-ficha" class="card card-detail exp-budget"><header class="exp-budget__head"><div class="exp-budget__icon"><CalendarDays :size="23" aria-hidden="true" /></div><div><span class="eyebrow">FICHA PRESUPUESTAL</span><h2>Ficha aún no disponible</h2><p>Esperando la cotización aprobada y el cronograma de SPRING. La ficha aparecerá aquí cuando estén listos.</p></div></header></section>
  <section v-else-if="!s.visible" id="seccion-ficha" class="card card-detail exp-budget"><div class="exp-budget__empty"><CalendarDays :size="25" aria-hidden="true" /><div><h2>Ficha presupuestal</h2><p>Esta etapa estará disponible después de seleccionar al proveedor.</p></div></div></section>
  <section v-else id="seccion-ficha" class="card card-detail exp-budget">
    <header class="exp-budget__head"><div class="exp-budget__icon"><FileText :size="23" aria-hidden="true" /></div><div><span class="eyebrow">FICHA PRESUPUESTAL</span><h2>Autorización de la contratación</h2><p>Consulte los datos de SPRING y el estado de aprobación de la ficha.</p></div></header>
    <template v-if="s.sheet">
      <div class="exp-budget__status" :class="{ 'exp-budget__status--observed': s.sheet.state === 'OBSERVADA' }">
        <div v-if="s.sheet.state === 'OBSERVADA'" class="exp-budget__status-icon"><CircleAlert :size="21" aria-hidden="true" /></div>
        <div class="exp-budget__status-copy">
          <span v-if="s.sheet.state === 'OBSERVADA'" class="exp-budget__status-label">FICHA CON OBSERVACIONES</span>
          <span class="status" :class="s.sheet.statusClass">{{ s.sheet.statusTitle }}</span>
          <p v-if="s.sheet.state === 'OBSERVADA'" class="exp-budget__observation-label">Corrección solicitada</p>
          <p>{{ s.sheet.statusDescription }}</p>
        </div>
        <a class="btn ghost sm" :href="s.sheet.pdf" target="_blank" rel="noopener">Abrir ficha <ArrowUpRight :size="15" aria-hidden="true" /></a>
      </div>
      <div v-if="!s.canSend" ref="pdfViewer" class="exp-budget__signed-pdf exp-budget__pdf-viewer">
        <div class="exp-budget__pdf-bar"><strong><FileText :size="18" aria-hidden="true" /> Ficha presupuestal</strong><div><Button type="button" severity="secondary" outlined size="small" @click="expandPdf(pdfViewer, s.sheet.pdf)"><Maximize2 :size="15" aria-hidden="true" /> Ampliar</Button><Button as="a" :href="s.sheet.pdf" target="_blank" rel="noopener" severity="secondary" outlined size="small"><ArrowUpRight :size="15" aria-hidden="true" /> Abrir PDF</Button></div></div>
        <iframe :src="`${s.sheet.pdf}#toolbar=1&navpanes=0`" title="Ficha presupuestal para firma" loading="lazy" />
      </div>
      <div class="exp-budget__workspace exp-budget__workspace--review exp-budget__workspace--sign-only">
        <aside v-if="s.signatures.length" id="seccion-firma-ficha" class="exp-budget__signatures">
          <div class="exp-budget__section-head"><div><span class="eyebrow">RUTA DE FIRMA</span><h3>Quién firma la ficha</h3></div><span class="exp-budget__progress">{{ s.signatures.filter(step => step.signed).length }} de {{ s.signatures.length }} firmas</span></div>
          <p v-if="s.springBlock" class="alert-box warning">{{ s.springBlock }}</p>
          <p v-else-if="s.signatures.every(step => step.signed)">La revisión y las firmas terminaron. La ficha está lista para continuar con la orden.</p>
          <p v-else>El revisor ya dio su conformidad. Las firmas se realizan en el orden indicado.</p>
          <ol><li v-for="step in s.signatures" :key="step.number" :class="{ 'is-current': step.current, 'is-signed': step.signed }"><span><CheckCircle2 v-if="step.signed" :size="17" aria-label="Firmado" /><template v-else>{{ step.number }}</template></span><div><strong>{{ step.role }}</strong><small>{{ step.description }}</small><em>{{ step.signed ? 'Firmado' : step.current ? 'Le toca firmar' : 'Pendiente' }}</em></div></li></ol>
          <div v-if="s.canSign" class="exp-budget__sign-action"><strong>Le corresponde firmar como {{ s.currentSigner }}</strong><p>Abra y revise la ficha antes de firmar.</p><div v-if="s.methods.length" class="exp-budget__buttons"><Button v-for="method in s.methods" :key="method.id" type="button" class="btn-firma" :data-firmar-url="s.urls.sign" :data-metodo="method.id" :label="`Firmar con ${method.name}`" /></div><p v-else class="hint-text state-error">Firma no disponible. Comuníquese con el administrador.</p><p id="fo-estado" class="fo-estado" role="status" aria-live="polite"></p></div>
          <p v-else-if="s.waitingSigner" class="exp-budget__waiting">Ahora le toca firmar a <strong>{{ s.waitingSigner }}</strong>.</p>
        </aside>
      </div>
      <div v-if="s.sheet.state === 'APROBADA' && s.signatures.length && s.signatures.every(step => step.signed)" class="exp-budget__continue"><div><strong>Ficha firmada. Continúe con la orden de servicio.</strong><p>Compruebe que la orden del proveedor seleccionado esté aprobada en SPRING para pasar a su ruta de firmas.</p></div><a class="btn" href="#tab-orden" data-ir-tab="orden">Ir a la orden <ArrowUpRight :size="16" aria-hidden="true" /></a></div>
    </template>
    <div v-if="s.spring && (s.canSend || !s.sheet)" class="exp-budget__form exp-budget__pdf-form">
      <div class="exp-budget__pdf-heading">
        <div><span class="eyebrow">FICHA GENERADA CON DATOS DE SPRING</span><h3>Revise la ficha presupuestal</h3><p>Este PDF se genera con la cotización aprobada del requerimiento. Revíselo antes de enviarlo a revisión.</p></div>
      </div>
      <div ref="draftPdfViewer" class="exp-budget__signed-pdf exp-budget__pdf-viewer exp-budget__pdf-viewer--draft">
        <div class="exp-budget__pdf-bar"><strong><FileText :size="18" aria-hidden="true" /> Ficha presupuestal · vista previa</strong><div><Button type="button" severity="secondary" outlined size="small" @click="expandPdf(draftPdfViewer, s.urls.preview)"><Maximize2 :size="15" aria-hidden="true" /> Ampliar</Button><Button as="a" :href="s.urls.preview" target="_blank" rel="noopener" severity="secondary" outlined size="small"><ArrowUpRight :size="15" aria-hidden="true" /> Abrir PDF</Button></div></div>
        <iframe :src="`${s.urls.preview}#toolbar=1&navpanes=0`" title="Vista previa de la ficha presupuestal" loading="lazy" />
      </div>
      <details class="exp-budget__source-details"><summary>Ver datos de SPRING usados en la ficha</summary><dl class="exp-budget__facts"><div><dt>Cotización</dt><dd>{{ s.spring.quote }}</dd></div><div><dt>Proceso</dt><dd>{{ s.spring.process }}</dd></div><div><dt>Fecha</dt><dd>{{ s.spring.date }}</dd></div><div><dt>Periodo</dt><dd>{{ s.spring.days }}</dd></div><div><dt>Importe</dt><dd>{{ s.spring.amount }}</dd></div><div><dt>Proveedor</dt><dd>{{ s.spring.provider }}</dd></div></dl></details>
      <form v-if="s.canSend" ref="formRef" :action="s.urls.submit" method="post" @submit="confirmSend" class="exp-budget__pdf-action"><p>Si el PDF está correcto, envíelo al revisor de la ficha.</p><Button type="submit" :label="s.sheet ? 'Reenviar a revisión' : 'Enviar a revisión'" /></form>
      <p v-else class="hint-text">El analista a cargo envía la ficha a aprobación.</p>
    </div>
    <div v-else-if="s.canSend" class="exp-budget__empty"><CalendarDays :size="25" aria-hidden="true" /><div><h3>{{ s.springError ? 'No se pudo consultar SPRING' : 'La cotización aún no está asignada en SPRING' }}</h3><p>Actualice la página para consultar nuevamente el estado del requerimiento.</p></div></div>
  </section>
  <Dialog v-model:visible="confirmVisible" modal header="Enviar ficha a revisión" :style="{ width: 'min(480px, 94vw)' }"><p>El rol revisor configurado revisará la ficha antes de que comience la ruta de firmas. Si encuentra observaciones, podrá devolverla para corregirla.</p><template #footer><Button type="button" label="Volver a revisar" severity="secondary" text @click="confirmVisible = false" /><Button type="button" label="Enviar a revisión" @click="submitSheet" /></template></Dialog>
</template>


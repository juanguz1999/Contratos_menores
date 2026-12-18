<script setup>
import { onBeforeUnmount, onMounted, ref, shallowRef } from 'vue';
import Button from 'primevue/button';
import InputText from 'primevue/inputtext';
import { CheckCircle2, FileText, LoaderCircle, TriangleAlert } from '@lucide/vue';
import DocumentoEditorIntro from './DocumentoEditorIntro.vue';
import TdrRevisionPrevia from './TdrRevisionPrevia.vue';
import { pdfError, usePdfValidation } from './documentUpload';

const props = defineProps({ state: { type: Object, required: true } });
const s = props.state, previous = s.previous || {};
const denomination = ref(previous.denominacion || ''), type = ref(previous.tipo_documento || '');
const area = ref(previous.area_usuaria || s.suggestedArea || '');
const chief = ref(String(previous.jefe_area_id || s.suggestedSupervisorId || ''));
const file = shallowRef(null), form = ref(null), busy = ref(false);
const errorField = ref(previous.campo_error || '');
const maxMb = s.maxPdfMb || 25;
const { status, message, blocked, validate } = usePdfValidation(file, maxMb);
function chooseFile(event) { errorField.value = ''; file.value = event.target.files?.[0] || null; }
function submit(event) {
  if (busy.value || blocked.value || pdfError(file.value, maxMb) || !form.value.checkValidity()) {
    event.preventDefault(); form.value.reportValidity(); return;
  }
  busy.value = true;
}
function resume() { busy.value = false; }
onMounted(() => {
  window.addEventListener('pageshow', resume);
  if (errorField.value) form.value?.elements.namedItem(errorField.value)?.focus?.();
});
onBeforeUnmount(() => window.removeEventListener('pageshow', resume));
</script>

<template>
  <div id="documentos-tdr" class="tu-upload">
    <DocumentoEditorIntro mode="upload" back-url="/tdr-eett" />
    <section v-if="s.canUpload" id="subir" class="dt-panel" aria-labelledby="subir-title">
      <div v-if="Object.keys(previous).length" class="dt-notice" role="alert">Conservamos los datos que ingresó. Revise el campo señalado y vuelva a adjuntar el PDF.</div>
      <div class="dt-form-layout">
        <form ref="form" id="tdrf-form" class="dt-form dt-card" action="/tdr-eett/subir" method="post" enctype="multipart/form-data" accept-charset="UTF-8" :aria-busy="busy" @submit="submit">
          <header class="dt-panel-heading"><h3 id="subir-title">Registrar documentación</h3><p>Complete los datos y adjunte el TDR/EETT sin firmar para enviarlo a validación.</p></header>
          <div class="dt-form-section">
            <div class="dt-section-heading"><span class="dt-section-number">01</span><div><h4>Datos del requerimiento</h4><p>Identifique la contratación y los responsables de su firma.</p></div></div>
            <div class="dt-fields">
              <div class="dt-field dt-field--full"><label for="tdrf-denominacion">Denominación de la contratación <span class="dt-required">Obligatorio</span></label><InputText id="tdrf-denominacion" v-model="denomination" type="text" name="denominacion" maxlength="500" required placeholder="Ej. Servicio de mantenimiento de equipos de bombeo" :aria-invalid="errorField === 'denominacion' || undefined" @input="errorField = ''" /></div>
              <div class="dt-field"><label for="tdrf-tipo">Tipo de documento <span class="dt-required">Obligatorio</span></label><select id="tdrf-tipo" v-model="type" name="tipo_documento" required :aria-invalid="errorField === 'tipo_documento' || undefined" @change="errorField = ''"><option value="">Seleccione el tipo</option><option v-for="item in s.uploadTypes" :key="item.code" :value="item.code">{{ item.code }}: {{ item.name }}{{ item.appliesTo ? ` (${item.appliesTo})` : '' }}</option></select></div>
              <div class="dt-field"><label for="tdrf-area">Área usuaria <span class="dt-required">Obligatorio</span></label><select id="tdrf-area" v-model="area" name="area_usuaria" required :aria-invalid="errorField === 'area_usuaria' || undefined" @change="errorField = ''"><option value="">Seleccione el área</option><option v-for="item in s.areas" :key="item.valor" :value="item.valor">{{ item.etiqueta }}</option></select></div>
              <div class="dt-field"><label for="tdrf-especialista">Responsable de elaboración</label><input id="tdrf-especialista" type="text" readonly :value="s.author" /><small class="dt-hint">Usuario que registra y firma primero, una vez validado.</small></div>
              <div class="dt-field"><label for="tdrf-jefe">Jefe del área que firma <span class="dt-required">Obligatorio</span></label><select id="tdrf-jefe" v-model="chief" name="jefe_area_id" required :aria-invalid="errorField === 'jefe_area_id' || undefined" @change="errorField = ''"><option value="">Seleccione al jefe del área</option><option v-for="person in s.supervisors" :key="person.id" :value="String(person.id)">{{ person.name }} ({{ person.email }})</option></select><small class="dt-hint">{{ s.suggestedSupervisorId ? 'Se propone su responsable de Microsoft 365. Puede cambiarlo antes de enviar.' : 'Seleccione quién firmará después de usted.' }} Después firmará quien tenga el rol Gerente.</small></div>
            </div>
          </div>
          <div class="dt-form-section">
            <div class="dt-section-heading"><span class="dt-section-number">02</span><div><h4>Documento de sustento</h4><p>Adjunte un PDF de hasta {{ maxMb }} MB. El TDR/EETT debe estar sin firmar.</p></div></div>
            <div class="dt-upload" :class="{ 'is-invalid': status === 'bad' }">
              <label for="tdrf-archivo">TDR o EETT <span class="dt-required">Obligatorio</span></label><p id="tdrf-archivo-ayuda">Documento técnico de la contratación. Se firmará en el aplicativo después de su validación.</p>
              <input id="tdrf-archivo" type="file" name="file" accept="application/pdf,.pdf" required :aria-invalid="status === 'bad' || errorField === 'file' || undefined" aria-describedby="tdrf-archivo-ayuda tdrf-archivo-estado" @change="chooseFile" />
              <p v-if="file" class="tu-selected"><FileText :size="15" aria-hidden="true" />{{ file.name }}</p>
              <p id="tdrf-archivo-estado" class="dt-validation tu-file-state" :data-state="status" :role="status === 'bad' ? 'alert' : 'status'" aria-live="polite"><LoaderCircle v-if="status === 'wait'" :size="16" class="tu-spinner" aria-hidden="true" /><CheckCircle2 v-else-if="status === 'ok'" :size="16" aria-hidden="true" /><TriangleAlert v-else-if="status === 'bad'" :size="16" aria-hidden="true" />{{ message }}</p>
              <Button v-if="file && status === 'bad' && !pdfError(file, maxMb)" type="button" text severity="secondary" label="Volver a verificar PDF" @click="validate" />
            </div>
          </div>
          <TdrRevisionPrevia :file="file" :type="type" :max-mb="maxMb" :blocked="busy || blocked" />
          <footer class="dt-submit"><p id="tdrf-enviar-ayuda">El requerimiento quedará pendiente de validación y se notificará al responsable.<span v-if="status === 'bad'" id="tdrf-bloqueo">Revise el archivo señalado antes de continuar.</span></p><Button type="submit" id="tdrf-enviar" :disabled="busy || blocked" :loading="busy || status === 'wait'" :label="busy ? 'Enviando documentación…' : status === 'wait' ? 'Validando archivo…' : 'Enviar a validación'" aria-describedby="tdrf-enviar-ayuda" /></footer>
        </form>
        <aside class="dt-aside" aria-labelledby="dt-aside-title"><h4 id="dt-aside-title">Antes de enviar</h4><p><strong>Primero el documento técnico</strong> Adjunte el TDR/EETT. Los proveedores y documentos adicionales se registran después de su aprobación.</p><p><strong>Primero se revisa</strong> Adjunte el documento sin firmar. Las firmas se completan después de la validación.</p><p><strong>Seguimiento disponible</strong> Consulte el avance y atienda observaciones desde Mis documentos.</p></aside>
      </div>
    </section>
  </div>
</template>

<style src="./tdrUpload.css"></style>

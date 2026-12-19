<script setup>
import { computed } from 'vue';
import ProgressBar from 'primevue/progressbar';
import ProcessIntro from './ProcessIntro.vue';

const props = defineProps({
  manualWord: Boolean,
  editing: { type: Boolean, default: false },
  backUrl: { type: String, required: true },
  mode: { type: String, default: 'create' },
  filled: { type: Number, default: 0 },
  total: { type: Number, default: 0 },
  completion: { type: Number, default: 0 },
});
const title = computed(() => props.mode === 'upload' ? 'Suba un documento preparado' : props.editing ? 'Continúe su documento' : 'Elabore su documento');
const description = computed(() => props.mode === 'upload'
  ? 'Si ya tiene el TDR o EETT en PDF, registre sus datos y adjúntelo sin firmar. Podrá revisar el archivo antes de enviarlo a validación.'
  : 'Elija TDR para servicios o EETT para bienes. Complete la plantilla a su ritmo, guarde un borrador y revise el PDF antes de enviarlo.');
</script>

<template>
  <ProcessIntro class="documento-editor-intro" kicker="DOCUMENTOS TÉCNICOS · TDR/EETT" :title="title" :description="description" :back-url="backUrl" :back-label="editing ? 'Volver al documento' : 'Volver a documentos'" :action-url="editing ? '' : mode === 'upload' ? '/tdr-eett/nuevo' : '/tdr-eett/subir'" :action-label="mode === 'upload' ? 'Elaborar desde cero' : 'Subir PDF existente'">
    <template #aside>
      <div v-if="manualWord" class="editor-entry__progress"><strong>Versión Word</strong><span>Revisión sobre el PDF</span></div>
      <div v-else-if="mode === 'editor'" class="editor-entry__progress" role="status" :aria-label="`${filled} de ${total} apartados con información`"><strong>{{ filled }} de {{ total }}</strong><span>apartados con información</span><ProgressBar :value="completion" :showValue="false" /></div>
      <ol v-else class="editor-entry__steps" aria-label="Etapas de elaboración">
        <template v-if="mode === 'upload'">
          <li><span>1</span><div><strong>Identifique</strong><small>Indique la contratación y los responsables.</small></div></li>
          <li><span>2</span><div><strong>Adjunte</strong><small>Seleccione el PDF sin firmar.</small></div></li>
          <li><span>3</span><div><strong>Envíe</strong><small>Inicie la validación y el flujo de firmas.</small></div></li>
        </template>
        <template v-else>
          <li><span>1</span><div><strong>Elabore</strong><small>Complete los apartados que correspondan.</small></div></li>
          <li><span>2</span><div><strong>Revise</strong><small>Compruebe el documento y su PDF.</small></div></li>
          <li><span>3</span><div><strong>Envíe</strong><small>Inicie la revisión y el flujo de firmas.</small></div></li>
        </template>
      </ol>
    </template>
  </ProcessIntro>
</template>

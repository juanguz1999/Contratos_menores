<script setup>
import { ref } from 'vue';
import Button from 'primevue/button';
import { FileText, Upload, Eye, ExternalLink, Download, Trash2, LockKeyhole } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const preview = ref(null);
const selected = ref({});
const busy = ref(false);
function fileChange(event, key) { selected.value[key] = event.target.files?.[0]?.name || ''; }
function submitUpload(event) {
  const file = event.target.querySelector('input[type=file]')?.files?.[0];
  if (!file) { event.preventDefault(); return; }
  if (file.size > props.state.maxMb * 1024 * 1024) { event.preventDefault(); alert(`El PDF supera el máximo de ${props.state.maxMb} MB.`); return; }
  busy.value = true;
}
function remove(event, label, replaceable) {
  if (!confirm(`¿Eliminar «${label}»? ${replaceable ? 'Podrá volver a subir otro archivo.' : 'Esta acción no se puede deshacer.'}`)) event.preventDefault();
}
function togglePreview(id) { preview.value = preview.value === id ? null : id; }
</script>

<template>
  <section class="card card-detail exp-gestion" id="seccion-documentos">
    <div class="cardhead"><div><span class="eyebrow">DOCUMENTOS DEL EXPEDIENTE</span><h3>{{ state.title }}</h3><p class="hint-text">Consulte los archivos registrados y complete los documentos que corresponden a esta etapa.</p></div></div>
    <div v-if="state.canManage && state.moduleEnabled" class="exp-gestion__uploads">
      <div v-if="state.mainNotice" class="exp-gestion__notice"><LockKeyhole :size="19" aria-hidden="true" /><div><strong>{{ state.mainNotice.title }}</strong><p>{{ state.mainNotice.text }}</p><a v-if="state.mainNotice.url" :href="state.mainNotice.url">Ver documento de origen</a></div></div>
      <form v-for="upload in state.uploads" :key="upload.type" class="exp-gestion__upload" :action="upload.action" method="post" enctype="multipart/form-data" @submit="submitUpload">
        <span class="exp-gestion__upload-icon"><Upload :size="21" aria-hidden="true" /></span>
        <div><strong>{{ upload.title }}</strong><p>{{ upload.description }}</p><small>PDF · Máximo {{ state.maxMb }} MB</small></div>
        <label class="exp-gestion__pick"><span>{{ selected[upload.type] || 'Elegir PDF' }}</span><input type="file" name="file" accept="application/pdf,.pdf" :data-max-mb="state.maxMb" :aria-label="`Archivo PDF de ${upload.title}`" required @change="fileChange($event, upload.type)" /></label>
        <Button type="submit" :label="busy ? 'Subiendo…' : 'Adjuntar'" icon="pi pi-upload" :disabled="busy" />
      </form>
      <p v-if="state.supplierHint" class="hint-text">{{ state.supplierHint }}</p>
    </div>
    <div v-else-if="state.canManage && !state.moduleEnabled" class="exp-gestion__notice"><LockKeyhole :size="19" aria-hidden="true" /><div><strong>Carga de documentos no disponible</strong><p>La carga de documentos está deshabilitada temporalmente en el sistema.</p></div></div>

    <div class="exp-gestion__group"><h4>Archivos registrados <span>{{ state.documents.length }}</span></h4>
      <div v-if="state.documents.length" class="exp-gestion__list"><div v-for="doc in state.documents" :key="doc.id" class="exp-gestion__document"><div class="exp-gestion__doc-main"><span class="exp-gestion__pdf"><FileText :size="20" aria-hidden="true" /></span><div><strong :title="doc.tooltip">{{ doc.name }}</strong><small>{{ doc.label }}</small></div></div><div class="exp-gestion__actions"><Button v-if="doc.url" text size="small" label="Ver" @click="togglePreview(doc.id)"><template #icon><Eye :size="16" /></template></Button><a v-if="doc.url" :href="doc.url" target="_blank" rel="noopener" class="exp-gestion__link"><ExternalLink :size="16" /> Abrir</a><a v-if="doc.url" :href="`${doc.url}?descargar=1`" class="exp-gestion__link"><Download :size="16" /> Descargar</a><form v-if="doc.deletable" :action="doc.deleteUrl" method="post" @submit="remove($event, doc.name, doc.replaceable)"><Button type="submit" severity="danger" text size="small" :aria-label="`Eliminar ${doc.name}`"><template #icon><Trash2 :size="16" /></template></Button></form></div><div v-if="preview === doc.id && doc.url" class="exp-gestion__preview"><iframe :src="doc.url" :title="`Vista previa de ${doc.name}`" loading="lazy" /></div></div></div>
      <p v-else class="hint-text">Todavía no hay archivos registrados en este expediente.</p>
    </div>
    <div v-if="state.showAnnexes" class="exp-gestion__group" id="anexos-aprobacion"><h4>Documentos para la aprobación</h4><p class="hint-text">Estos anexos quedan disponibles para quienes revisan el expediente.</p><div class="exp-gestion__list"><div v-for="annex in state.annexes" :key="annex.type" class="exp-gestion__document"><div class="exp-gestion__doc-main"><span class="exp-gestion__pdf"><FileText :size="20" aria-hidden="true" /></span><div><strong>{{ annex.title }}</strong><small>{{ annex.name || 'No adjuntado · Opcional' }}</small></div></div><div v-if="annex.url" class="exp-gestion__actions"><Button text size="small" label="Ver" @click="togglePreview(annex.type)"><template #icon><Eye :size="16" /></template></Button><a :href="annex.url" target="_blank" rel="noopener" class="exp-gestion__link"><ExternalLink :size="16" /> Abrir</a><a :href="`${annex.url}?descargar=1`" class="exp-gestion__link"><Download :size="16" /> Descargar</a><form v-if="annex.deletable" :action="annex.deleteUrl" method="post" @submit="remove($event, annex.title, true)"><Button type="submit" severity="danger" text size="small" :aria-label="`Eliminar ${annex.title}`"><template #icon><Trash2 :size="16" /></template></Button></form></div><form v-else-if="annex.uploadable" class="exp-gestion__annex-upload" :action="annex.action" method="post" enctype="multipart/form-data" @submit="submitUpload"><label><span>{{ selected[annex.type] || 'Elegir PDF' }}</span><input type="file" name="file" accept="application/pdf,.pdf" :data-max-mb="state.maxMb" :aria-label="`Archivo PDF de ${annex.title}`" required @change="fileChange($event, annex.type)" /></label><Button type="submit" label="Adjuntar" size="small" :disabled="busy" /></form><div v-if="preview === annex.type && annex.url" class="exp-gestion__preview"><iframe :src="annex.url" :title="`Vista previa de ${annex.title}`" loading="lazy" /></div></div></div></div>
  </section>
</template>

<script setup>
import { ref } from 'vue';
import Button from 'primevue/button';
import { Eye, ExternalLink, Download, Trash2, Plus, X } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const preview = ref(null);
const rows = ref([{ id: 1, description: props.state.previousDescription || '' }]);
let nextId = 2;
const busy = ref(false);
function addRow() { if (rows.value.length < 10) rows.value.push({ id: nextId++, description: '' }); }
function removeRow(id) { rows.value = rows.value.filter(row => row.id !== id); }
function toggle(id) { preview.value = preview.value === id ? null : id; }
function confirmDelete(event, name) { if (!confirm(`¿Eliminar «${name}» de ${props.state.providerName}? Esta acción no se puede deshacer.`)) event.preventDefault(); }
function submit(event) {
  const files = [...event.target.querySelectorAll('input[type=file]')].map(input => input.files?.[0]);
  if (files.some(file => !file)) { event.preventDefault(); return; }
  if (files.some(file => file.size > props.state.maxMb * 1024 * 1024)) { event.preventDefault(); alert(`Cada archivo debe pesar como máximo ${props.state.maxMb} MB.`); return; }
  busy.value = true;
}
</script>

<template>
  <div class="provider-cv exp-provider-docs"><span class="provider-bloque-titulo">{{ state.isTdr ? 'Documentos del proveedor y evaluación' : 'Documentos del proveedor' }}</span>
    <div v-if="state.cv" class="exp-provider-docs__file"><span class="badge-pdf">PDF</span><div><strong>{{ state.cv.name }}</strong><small>Documento del personal propuesto</small></div><div class="exp-provider-docs__actions"><Button v-if="state.cv.url" text size="small" label="Ver" @click="toggle(`cv-${state.cv.id}`)"><template #icon><Eye :size="16" /></template></Button><a v-if="state.cv.url" :href="state.cv.url" target="_blank" rel="noopener"><ExternalLink :size="15" /> Abrir</a><a v-if="state.cv.url" :href="`${state.cv.url}?descargar=1`"><Download :size="15" /> Descargar</a><form v-if="state.canEdit" :action="state.cv.deleteUrl" method="post" @submit="confirmDelete($event, state.cv.name)"><Button type="submit" severity="danger" text size="small" :aria-label="`Eliminar ${state.cv.name}`"><template #icon><Trash2 :size="16" /></template></Button></form></div><div v-if="preview === `cv-${state.cv.id}`" class="exp-provider-docs__preview"><iframe :src="state.cv.url" :title="`Vista previa de ${state.cv.name}`" loading="lazy" /></div></div>
    <div class="provider-docs" :id="`docs-postor-${state.providerId}`"><div v-if="state.documents.length" class="exp-provider-docs__list"><div v-for="doc in state.documents" :key="doc.id" class="exp-provider-docs__file"><span class="badge-doc" :class="`badge-doc-${doc.format.toLowerCase()}`">{{ doc.format }}</span><div><strong :title="doc.name">{{ doc.name }}</strong><small>{{ doc.description || 'Documento del proveedor' }}<template v-if="doc.sizeKb"> · {{ doc.sizeKb }} KB</template><template v-if="doc.date"> · {{ doc.date }}</template></small></div><div class="exp-provider-docs__actions"><Button v-if="doc.format === 'PDF' && doc.url" text size="small" label="Ver" @click="toggle(doc.id)"><template #icon><Eye :size="16" /></template></Button><a v-if="doc.url" :href="doc.url" target="_blank" rel="noopener"><ExternalLink :size="15" /> Abrir</a><a v-if="doc.url" :href="`${doc.url}?descargar=1`"><Download :size="15" /> Descargar</a><form v-if="state.canEdit" :action="doc.deleteUrl" method="post" @submit="confirmDelete($event, doc.name)"><Button type="submit" severity="danger" text size="small" :aria-label="`Eliminar ${doc.name}`"><template #icon><Trash2 :size="16" /></template></Button></form></div><div v-if="preview === doc.id && doc.format === 'PDF'" class="exp-provider-docs__preview"><iframe :src="doc.url" :title="`Vista previa de ${doc.name}`" loading="lazy" /></div></div></div><p v-else-if="!state.canEdit" class="hint-text">El proveedor no adjuntó otros documentos.</p>
      <form v-if="state.canEdit && state.moduleEnabled" class="provider-docs-form exp-provider-docs__form" :action="state.uploadUrl" method="post" enctype="multipart/form-data" @submit="submit"><strong>Adjuntar documentos de {{ state.providerName }}</strong><div v-for="(row, index) in rows" :key="row.id" class="exp-provider-docs__row"><div class="exp-provider-docs__row-head"><strong>Documento {{ index + 1 }}</strong><Button v-if="rows.length > 1" type="button" text severity="secondary" size="small" label="Quitar" @click="removeRow(row.id)"><template #icon><X :size="15" /></template></Button></div><label :for="`docs-postor-file-${state.providerId}-${row.id}`">Archivo</label><input :id="`docs-postor-file-${state.providerId}-${row.id}`" type="file" name="archivos" required :accept="state.accept" :data-max-mb="state.maxMb" /><label :for="`docs-postor-description-${state.providerId}-${row.id}`">Descripción (opcional)</label><input :id="`docs-postor-description-${state.providerId}-${row.id}`" v-model="row.description" type="text" name="descripciones" maxlength="300" placeholder="Ej.: experiencia, certificado o ficha técnica" /></div><small v-if="state.error" class="state-error">{{ state.error }}</small><div class="exp-provider-docs__form-actions"><button v-if="rows.length < 10" type="button" class="exp-provider-docs__add" @click="addRow"><Plus :size="17" aria-hidden="true" />Añadir otro documento</button><small class="hint-text">Hasta 10 archivos por envío; {{ state.extensions }} · máx. {{ state.maxMb }} MB por archivo.</small><Button type="submit" :disabled="busy" :label="busy ? 'Subiendo…' : 'Adjuntar documentos'" icon="pi pi-upload" /></div></form></div>
  </div>
</template>

<style scoped>
.exp-provider-docs__add{display:inline-flex;align-items:center;justify-content:center;gap:8px;flex:none;min-height:38px;padding:8px 13px;border:1px solid var(--c-brand-text);border-radius:8px;background:color-mix(in srgb,var(--c-brand-text) 7%,white);color:var(--c-brand-text);font:inherit;font-size:13px;font-weight:700;line-height:1.2;cursor:pointer;transition:background .15s,box-shadow .15s}
.exp-provider-docs__add:hover{background:color-mix(in srgb,var(--c-brand-text) 15%,white);box-shadow:0 2px 7px rgba(0,104,91,.1)}
.exp-provider-docs__add:focus-visible{outline:3px solid color-mix(in srgb,var(--c-brand-text) 35%,transparent);outline-offset:2px}
@media(max-width:650px){.exp-provider-docs__add{width:100%}}
</style>

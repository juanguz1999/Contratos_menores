<script setup>
import { computed, defineAsyncComponent, nextTick, onMounted, onBeforeUnmount, reactive, ref, watch } from 'vue';
import Button from 'primevue/button';
import Dialog from 'primevue/dialog';
import InputText from 'primevue/inputtext';
import Textarea from 'primevue/textarea';
import ProgressBar from 'primevue/progressbar';
import { AlertCircle, ArrowLeft, ArrowRight, FileDown, FileText, MessageSquareWarning, Save, Send, Sparkles } from '@lucide/vue';
import DocumentoRichField from './DocumentoRichField.vue';
import DocumentoFormattedText from './DocumentoFormattedText.vue';
import DocumentoPreviewTable from './DocumentoPreviewTable.vue';
import DocumentoEditableTable from './DocumentoEditableTable.vue';
import DocumentoReviewSections from './DocumentoReviewSections.vue';
import DocumentoEditorIntro from './DocumentoEditorIntro.vue';
import DocumentoWordActions from './DocumentoWordActions.vue';
import DocumentoLoadingDialog from './DocumentoLoadingDialog.vue';
import DocumentoRecursosFinancieros from './DocumentoRecursosFinancieros.vue';
const DocumentoWordEditor = defineAsyncComponent({
  loader: () => import('./DocumentoWordEditor.vue'),
  onError(error, retry, fail) {
    wordOpen.value = false;
    message.value = 'No se pudo cargar el editor Word. Lo escrito permanece en el formulario. Vuelva a intentar.';
    wordErrorVisible.value = true;
    fail();
  },
});
import { richFields } from './documentRichFields.js';
import { inlineRichText } from './documentRichCodec.js';
import { distinctTemplateHeadings, templateHeading, templateLineText } from './documentTemplateHeadings.js';
import { requestCurrentProposal } from './documentAiProposal.js';
import { EditorDraftStore, verifyEditorSession } from './documentDraft.js';
import { saveWordDraft } from './documentWordNavigation.js';

const props = defineProps({ config: { type: Object, required: true } });
const c = props.config;
let recoveryStorage = null;
try { recoveryStorage = window.sessionStorage; } catch { /* Se muestra un aviso si no se puede guardar. */ }
const draftStore = new EditorDraftStore({ storage: recoveryStorage, userId: c.autor_id, documentId: c.tid, edition: c.edicion });
const recovery = ref(null), recoveryStatus = ref('');
const creationKey = ref(c.clave);
let draftTimer = null, draftReady = false;
const completionEnabled = c.completado_ia_habilitado === true;
const values = reactive({ ...c.datos });
const tipo = ref(c.datos.tipo || 'TDR');
const stepIds = ['inicio', 'objeto', 'entrega', 'condiciones', 'envio'];
const initialStep = stepIds.indexOf(location.hash.replace(/^#paso-/, ''));
const step = ref(Math.max(0, initialStep)), allSections = ref(false), preview = ref(false), reviewed = ref(false);
const visitedSteps = ref(new Set([step.value]));
watch(step, index => visitedSteps.value.add(index));
watch(allSections, expanded => { if (expanded) [0, 1, 2, 3].forEach(index => visitedSteps.value.add(index)); });
const responsePrompt = 'Explique cómo atendió la observación';
const responseDialog = ref(!!c.observado && c.error === responsePrompt);
const responseError = ref(false);
const busy = ref(false), aiBusy = ref(false), message = ref(c.error === responsePrompt ? '' : c.error || ''), aiMessage = ref('');
const busyTitle = ref('Guardando borrador');
const navigationBusy = ref(false);
const operationBusy = computed(() => busy.value || aiBusy.value || !!exportBusy.value || navigationBusy.value);
const operationTitle = computed(() => navigationBusy.value ? 'Abriendo apartados del documento' : busy.value ? busyTitle.value : exportBusy.value
  ? `Preparando descarga ${exportBusy.value === 'word' ? 'Word' : 'PDF'}` : 'Preparando asistencia con IA');
const response = ref(c.datos.respuesta || '');
const chief = ref(String(c.datos.jefe_area_id || ''));
const needsChief = (c.firma_roles || []).includes('JEFE_AREA');
const reviewAi = ref(null), reviewAiError = ref('');
const reviewProgress = computed(() => {
  const total = Number(reviewAi.value?.total_bloques || 0);
  const done = Number(reviewAi.value?.bloques_revisados || 0);
  return total > 0 ? Math.min(100, Math.max(0, Math.round(done * 100 / total))) : null;
});
const reviewToken = ref(''), exportBusy = ref(''), exportError = ref('');
const exportErrorVisible = ref(false), exportErrorField = ref(''), exportErrorFormat = ref('pdf');
let reviewPoll = null;
const highlightedField = ref('');
let highlightTimer = null;
const form = ref(null);
const wordOpen = ref(false), discardWord = ref(false), confirmWordReset = ref(false);
const wordErrorVisible = ref(false), wordErrorField = ref('');
const pendingField = ref('');
const wordDocument = ref({ tid: c.tid, edition: Number(c.edicion) });
const protectWord = computed(() => c.word_editado && !discardWord.value);
function openWord() {
  if (!c.word_editor_disponible || operationBusy.value) return;
  if (dirty.value || discardWord.value || !c.tid) {
    submit('guardar', true);
  } else showWord();
}
function showWord() {
  const url = new URL(`/documentos-tecnicos/${wordDocument.value.tid}/editar`, location.origin);
  url.searchParams.set('word', '1');
  url.hash = 'paso-envio';
  history.replaceState(history.state, '', url);
  wordOpen.value = true;
}
function closeWord() {
  wordOpen.value = false;
  window.location.replace(`/documentos-tecnicos/${wordDocument.value.tid}/editar?word_guardado=${Date.now()}#paso-envio`);
}
const steps = [
  { name: 'Datos generales', detail: 'Necesidad y propósito', keys: ['generales', 'finalidad', 'objetivo'] },
  { name: 'Descripción y alcance', detail: 'Objeto y condiciones técnicas', keys: ['alcance', 'bienes', 'proveedor', 'normas', 'seguros', 'accesorias', 'instalacion', 'garantia', 'muestras'] },
  { name: 'Entrega y pago', detail: 'Plazos, conformidad y pago', keys: ['lugar', 'entregables', 'conformidad', 'pago'] },
  { name: 'Requisitos y condiciones', detail: 'Recursos y ejecución', keys: ['recursos', 'consideraciones'] },
  { name: 'Revisar y enviar', detail: 'Última comprobación', keys: [] },
];
const tableFields = new Set(c.tablas);
const shortFields = new Set(c.cortos);
const numericFields = new Set(c.numericos);
function fieldError(key) {
  const value = String(values[key] ?? '').trim();
  if (!value) return '';
  if (numericFields.has(key) && (!/^\d+$/.test(value) || Number(value) < 1 || Number(value) > 3650)) return 'Ingrese un número entero entre 1 y 3650, sin letras ni decimales.';
  if (key === 'monto' && (!/^\d+(?:\.\d{1,2})?$/.test(value) || Number(value) <= 0 || Number(value) > 9999999999.99)) return 'Ingrese un monto positivo, sin separadores de miles y con hasta dos decimales.';
  return '';
}
function cellError(key, rowIndex, columnIndex) {
  const row = values[key]?.[rowIndex];
  if (!row || !row.some(cell => String(cell ?? '').trim())) return '';
  const value = String(row[columnIndex] ?? '').trim();
  if (!value) return 'Complete esta celda.';
  const columns = c.columnas[tipo.value]?.[key] || [];
  if (columnIndex === 0 && c.tablas_numeradas?.[tipo.value]?.includes(key)) {
    if (!/^\d+$/.test(value) || Number(value) < 1) return 'Ingrese un número de ítem entero y positivo.';
    if (values[key].some((other, index) => index !== rowIndex && String(other[0] ?? '').trim() === value)) return 'Este número de ítem ya se usó.';
  }
  if (['descripcion_servicio_items', 'descripcion_bienes_items', 'entregables_descripcion'].includes(key) && /cantidad/i.test(columns[columnIndex] || '') && (!/^\d+(?:\.\d{1,3})?$/.test(value) || Number(value) <= 0 || Number(value) > 999999999)) return 'Ingrese una cantidad positiva con hasta tres decimales.';
  if (key === 'entregables_descripcion' && /plazo/i.test(columns[columnIndex] || '') && /^[+-]?[0-9]+(?:[.,][0-9]+)?$/.test(value) && !/^[1-9][0-9]*$/.test(value)) return 'Indique días enteros positivos o describa la condición del plazo.';
  return '';
}
const firstInputError = computed(() => {
  for (const key of allKeys.value) {
    const error = fieldError(key);
    if (error) return { key, message: `${c.etiquetas[key]}: ${error}` };
    if (tableFields.has(key)) for (let rowIndex = 0; rowIndex < (values[key]?.length || 0); rowIndex++) for (let columnIndex = 0; columnIndex < (c.columnas[tipo.value]?.[key]?.length || 0); columnIndex++) {
      const cell = cellError(key, rowIndex, columnIndex);
      if (cell) return { key, message: `${c.etiquetas[key]}, fila ${rowIndex + 1}: ${cell}` };
    }
  }
  return null;
});
const sections = computed(() => c.secciones[tipo.value] || []);
const groups = computed(() => steps.slice(0, 4).map((item, i) => ({ ...item, index: i, sections: sections.value.filter(section => item.keys.includes(section[0])) })));
const allKeys = computed(() => [...new Set(sections.value.flatMap(section => section[2]))]);
const filled = computed(() => allKeys.value.filter(key => tableFields.has(key) ? rows(key).some(row => row.some(cell => String(cell).trim())) : String(values[key] || '').trim()).length);
const reviewGroups = computed(() => groups.value.map((group, index) => ({
  id: `step-${index}`, name: group.name,
  fields: [...new Set(group.sections.flatMap(section => section[2]))].filter(key =>
    tableFields.has(key) ? rows(key).some(row => row.some(cell => String(cell).trim())) : String(values[key] || '').trim()),
})).filter(group => group.fields.length));
const completion = computed(() => Math.round(filled.value * 100 / Math.max(1, allKeys.value.length)));
const dirty = ref(false);
const saved = computed(() => !!c.tid);
const canAi = computed(() => ['actividad_poi','denominacion','numero_cmn','finalidad_publica','objetivo',tipo.value === 'TDR' ? 'plazo_ejecucion_detalle' : 'plazo'].every(key => String(values[key] || '').trim()));
watch(values, changed, { deep: true });
watch([chief, response, tipo], changed);
watch(step, index => {
  const url = new URL(location.href);
  url.hash = `paso-${stepIds[index]}`;
  history.replaceState(history.state, '', url);
  if (dirty.value) changed();
});
function changed() {
  dirty.value = true;
  if (!draftReady) return;
  clearTimeout(draftTimer);
  draftTimer = setTimeout(saveRecovery, 300);
}
function saveRecovery() {
  if (!draftReady || !dirty.value) return;
  const saved = draftStore.save({ values, chief: chief.value, response: response.value,
    tipo: tipo.value, step: step.value, creationKey: creationKey.value });
  recoveryStatus.value = saved ? 'Copia de recuperación actualizada en esta pestaña.'
    : 'No se pudo conservar una copia en este navegador. Guarde el borrador para proteger sus cambios.';
}
function restoreRecovery() {
  const saved = recovery.value;
  if (!saved || (c.tid && saved.tipo !== c.datos.tipo)) return;
  tipo.value = saved.tipo;
  for (const key of Object.keys(c.datos)) if (Object.hasOwn(saved.values, key)) values[key] = saved.values[key];
  chief.value = saved.chief || ''; response.value = saved.response || '';
  creationKey.value = saved.creationKey || c.clave;
  nextTick(() => { step.value = saved.step; });
  recovery.value = null; dirty.value = true; saveRecovery();
}
function discardRecovery() { draftStore.discard(); recovery.value = null; recoveryStatus.value = ''; }
watch(tipo, next => { values.tipo = next; step.value = 0; allSections.value = false; visitedSteps.value = new Set([0]); });
function rows(key) {
  if (!Array.isArray(values[key]) || !values[key].length) values[key] = [Array(c.columnas[tipo.value][key].length).fill('')];
  return values[key];
}
function addRow(key) {
  if (rows(key).length >= 150) return;
  const numbers = rows(key).map(row => Number(row[0]) || 0);
  const first = c.tablas_numeradas?.[tipo.value]?.includes(key) ? String(Math.max(0, ...numbers) + 1) : '';
  values[key].push([first, ...Array(c.columnas[tipo.value][key].length - 1).fill('')]);
}
function removeRow(key, index) {
  if (rows(key).length === 1) values[key] = [Array(c.columnas[tipo.value][key].length).fill('')];
  else values[key].splice(index, 1);
}
function cleanTitle(title) { return title.replace(/^[IVXLCDM]+\.\s*/i, ''); }
function duplicateTitle(section) { return section[2].length === 1 && cleanTitle(section[1]).toLocaleLowerCase('es') === c.etiquetas[section[2][0]].toLocaleLowerCase('es'); }
const markerFields = computed(() => c.marcadores?.[tipo.value] || {});
const fixedTables = computed(() => c.tablas_fijas?.[tipo.value] || {});
function fixedKeys(section) { return new Set((fixedTables.value[section] || []).flatMap(table => table.campos)); }
function fixedValues(table) { return table.campos.map(key => String(values[key] || '')); }
function fixedTableStyle(table) { return { gridTemplateColumns: `repeat(${table.campos.length}, minmax(125px, 1fr))`, minWidth: `${table.campos.length * 125}px` }; }
function formatHint(key) {
  if (numericFields.has(key)) return 'Solo números enteros del 1 al 3650.';
  if (key === 'entregables_descripcion') return 'Complete cada celda y use números de entregable enteros positivos. El plazo admite texto: días, periodicidad o condición de entrega.';
  if (tableFields.has(key)) return ['descripcion_servicio_items', 'descripcion_bienes_items'].includes(key)
    ? 'Complete cada columna: ítem entero, cantidad positiva con hasta tres decimales y descripción en texto.'
    : c.tablas_numeradas?.[tipo.value]?.includes(key)
      ? 'Complete cada columna. El número de ítem o entregable debe ser un entero positivo.'
      : 'Complete cada columna con el dato solicitado.';
  if (richFields.has(key)) return 'Texto enriquecido: puede usar párrafos, títulos, listas y negrita.';
  return shortFields.has(key) ? 'Solo texto, hasta 500 caracteres.' : 'Solo texto, hasta 12 000 caracteres.';
}
function fixedTableById(id) { return Object.values(fixedTables.value).flat().find(table => table.id === id); }
function previewParts(line) {
  const fixedMarker = line.match(/^\{\{CUADRO:([^}]+)\}\}$/);
  if (fixedMarker) return [{ fixedTable: fixedTableById(fixedMarker[1]) }];
  return line.split(/(\{\{[^}]+\}\})/g).filter(Boolean).map(part => {
    const marker = part.match(/^\{\{\s*(?:r\s+)?([^}]+?)\s*\}\}$/);
    if (!marker) return { text: part };
    const key = markerFields.value[marker[1].trim()] || marker[1].trim();
    const value = tableFields.has(key)
      ? (Array.isArray(values[key]) ? values[key].filter(row => row.some(cell => String(cell || '').trim())).map(row => row.filter(Boolean).join(' · ')).join('; ') : '')
      : String(values[key] || '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
    const raw = String(values[key] || '');
    const fragment = inlineRichText(raw);
    return { field: key, text: value || c.etiquetas[key] || 'Dato por completar', empty: !value,
      rich: richFields.has(key), table: tableFields.has(key),
      inline: !!line.replace(/\{\{[^}]+\}\}/g, '').trim() && !!fragment, alignment: fragment?.alignment };
  });
}
function previewLineStyle(line) {
  const part = previewParts(line).find(part => part.rich && !part.empty && part.inline && part.alignment);
  return part ? { textAlign: part.alignment } : undefined;
}
function previewRows(section) {
  let lines = [...(c.vista_editor?.[tipo.value]?.[section] || [])];
  // La plantilla puede repetir el rótulo de una tabla como párrafo interno.
  // En la vista previa basta el título de la sección, una sola vez.
  lines = distinctTemplateHeadings(lines);
  for (const table of fixedTables.value[section] || []) {
    const start = lines.findIndex(line => templateLineText(line).trim() === table.titulo);
    if (start < 0) continue;
    const markerStart = start + 1 + table.columnas.length;
    const headersMatch = table.columnas.every((column, index) => templateLineText(lines[start + 1 + index] || '').trim() === column);
    const markersMatch = table.campos.every((field, index) => lines[markerStart + index]?.trim().match(/^\{\{\s*(?:r\s+)?([^}]+)\}\}$/)?.[1].trim() === field);
    if (headersMatch && markersMatch) lines.splice(start, 1 + table.columnas.length + table.campos.length, `{{CUADRO:${table.id}}}`);
  }
  return lines;
}
function previewTableTitle(section, index) {
  const previous = previewRows(section)[index - 1];
  return !templateHeading(previous);
}
async function go(index, expand = false) {
  if (operationBusy.value) return;
  navigationBusy.value = true;
  try {
    await nextTick();
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    step.value = index;
    allSections.value = expand;
    await nextTick();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  } finally { navigationBusy.value = false; }
}
function focusField(key) {
  if (!key || key === 'general' || key === 'dt-respuesta') {
    step.value = 4;
    allSections.value = false;
    if (c.observado) responseDialog.value = true;
    return;
  }
  const found = sections.value.find(section => section[2].includes(key));
  if (!found) return;
  if (protectWord.value) {
    pendingField.value = key;
    confirmWordReset.value = true;
    return;
  }
  const index = steps.findIndex(item => item.keys.includes(found[0]));
  if (index < 0) return;
  step.value = index;
  allSections.value = false;
  highlightedField.value = '';
  clearTimeout(highlightTimer);
  nextTick(async () => {
    await nextTick();
    const element = [...document.querySelectorAll('[data-field-key]')].find(node => node.dataset.fieldKey === key);
    const input = element?.querySelector('.de-rich__content, input:not([type="hidden"]), textarea, select');
    highlightedField.value = key;
    input?.focus({ preventScroll: true });
    element?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    highlightTimer = setTimeout(() => { highlightedField.value = ''; }, 3200);
  });
}
function editForm() {
  discardWord.value = true;
  step.value = 0;
  confirmWordReset.value = false;
  changed();
}
function focusPendingField() {
  const key = pendingField.value;
  pendingField.value = '';
  if (key) focusField(key);
}
function validate() {
  const errors = [];
  if (firstInputError.value) errors.push(firstInputError.value.message);
  allKeys.value.forEach(key => {
    const value = values[key];
    if (typeof value === 'string' && value.length > 12000) errors.push(`${c.etiquetas[key]} supera 12 000 caracteres`);
    if (tableFields.has(key)) {
      const seen = new Set();
      rows(key).forEach((row, index) => {
        if (!row.some(cell => String(cell).trim())) return;
        if (row.some(cell => !String(cell).trim())) errors.push(`${c.etiquetas[key]}: complete la fila ${index + 1}`);
        if (c.tablas_numeradas?.[tipo.value]?.includes(key) && (!/^\d+$/.test(String(row[0])) || Number(row[0]) < 1 || seen.has(String(row[0])))) errors.push(`${c.etiquetas[key]}: revise el número de la fila ${index + 1}`);
        seen.add(String(row[0]));
      });
    }
  });
  if (needsChief && !chief.value) errors.push('Seleccione el jefe que firmará el documento');
  if (c.observado && !response.value.trim()) errors.push('Explique cómo atendió la observación');
  return errors;
}
function submit(action, openAfterSave = false) {
  if (operationBusy.value) return;
  message.value = '';
  if (firstInputError.value) { message.value = firstInputError.value.message; focusField(firstInputError.value.key); return; }
  if (action === 'enviar') {
    if (c.observado && !response.value.trim()) { responseDialog.value = true; return; }
    const errors = validate();
    if (errors.length) { message.value = errors[0]; step.value = 4; window.scrollTo({ top: 0, behavior: 'smooth' }); return; }
    reviewed.value = false; preview.value = true; return;
  }
  post('guardar', openAfterSave);
}
function continueWithResponse() {
  if (!response.value.trim()) { responseError.value = true; return; }
  responseError.value = false;
  responseDialog.value = false;
  submit('enviar');
}
async function post(action, openAfterSave = false) {
  if (operationBusy.value) return;
  saveRecovery();
  busy.value = true;
  busyTitle.value = openAfterSave ? 'Guardando borrador para abrir Word'
    : action === 'enviar' ? 'Enviando documento a revisión' : 'Guardando borrador';
  try {
    await nextTick();
    await verifyEditorSession(c.autor_id);
    form.value.querySelector('[name="accion"]').value = action;
    form.value.querySelector('[name="revision_confirmada"]').value = action === 'enviar' ? '1' : '';
    if (openAfterSave) {
      wordDocument.value = await saveWordDraft(new FormData(form.value), { userId: c.autor_id, documentId: c.tid });
      dirty.value = false; busy.value = false; showWord();
      return;
    }
    dirty.value = false;
    HTMLFormElement.prototype.submit.call(form.value);
  } catch (error) {
    busy.value = false; message.value = error.message;
    if (openAfterSave) {
      wordErrorField.value = error.field || '';
      wordErrorVisible.value = true;
      await nextTick();
      form.value?.closest('.de-app')?.querySelector('.de-alert')?.scrollIntoView({ block: 'center', behavior: 'smooth' });
    }
  }
}
async function suggest() {
  if (!completionEnabled || !c.ia_disponible || !canAi.value || operationBusy.value) return;
  aiBusy.value = true; aiMessage.value = 'Preparando la propuesta…';
  let applied = 0;
  try {
    const requestedStep = step.value;
    const requestedType = tipo.value;
    let pending = [];
    for (let attempt = 0; attempt < 3; attempt++) {
      if (attempt) aiMessage.value = `Se completaron ${applied} campos. Revisando los pendientes…`;
      const result = await requestCurrentProposal({ tipo: requestedType, paso: stepIds[requestedStep], tid: c.tid || '', datos: { ...values, tipo: requestedType } }, () => ({ ...values, tipo: tipo.value }));
      let added = 0;
      Object.entries(result.campos || {}).forEach(([key, value]) => {
        const belongs = groups.value[requestedStep].sections.some(section => section[2].includes(key));
        const empty = tableFields.has(key) ? !rows(key).some(row => row.some(cell => String(cell).trim())) : !String(values[key] || '').trim();
        if (!belongs || !empty) return;
        if (tableFields.has(key) && Array.isArray(value) && value.every(row => Array.isArray(row) && row.length === c.columnas[requestedType][key].length)) { values[key] = value.map(row => row.map(String)); added++; }
        else if (!tableFields.has(key) && typeof value === 'string') { values[key] = value; added++; }
      });
      applied += added;
      pending = result.pendientes || [];
      if (!pending.length || !added) break;
    }
    aiMessage.value = applied ? `${applied} campos completados${pending.length ? `; ${pending.length} quedaron sin propuesta` : ''}. Revise el contenido antes de guardar.` : 'No hubo campos nuevos para completar.';
  } catch (error) { aiMessage.value = applied ? `${applied} campos completados. No se pudo continuar con los restantes: ${error.message || 'error de conexión'}` : error.message || 'No se pudo consultar la asistencia.'; }
  finally { aiBusy.value = false; }
}
function unload(event) { saveRecovery(); if (dirty.value && !busy.value) { event.preventDefault(); event.returnValue = ''; } }
async function loadReviewAi() {
  if (!reviewToken.value && !c.tid) return;
  try {
    const url = reviewToken.value ? `/tdr-eett/revision-ia-previa/${encodeURIComponent(reviewToken.value)}` : `/tdr-eett/${c.tid}/revision-ia`;
    const response = await fetch(url, { credentials: 'same-origin', cache: 'no-store' });
    if (!response.ok) throw new Error('No se pudo consultar la revisión.');
    reviewAi.value = await response.json();
    if (reviewAi.value.estado === 'EN_CURSO') reviewPoll = setTimeout(loadReviewAi, 4000);
  } catch (error) { reviewAiError.value = error.message; }
}
async function currentDocument(format) {
  const response = await fetch(`/tdr-eett/editor/descargar/${format}`, {
    method: 'POST', credentials: 'same-origin', body: new FormData(form.value),
    signal: AbortSignal.timeout(60000),
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    const detail = error.detail;
    const failure = new Error(typeof detail === 'string' ? detail : detail?.message || 'No se pudo generar el documento. Inténtelo de nuevo.');
    failure.field = typeof detail?.field === 'string' ? detail.field : '';
    throw failure;
  }
  const blob = await response.blob();
  const signature = await blob.slice(0, 4).text();
  if (format === 'word' ? !signature.startsWith('PK') : signature !== '%PDF') {
    throw new Error('La descarga no contiene un documento válido. Actualice la página e inténtelo de nuevo.');
  }
  return blob;
}
async function downloadDocument(format) {
  if (operationBusy.value) return;
  exportBusy.value = format; exportError.value = ''; exportErrorVisible.value = false;
  try {
    const blob = await currentDocument(format);
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url; link.download = `${tipo.value}_borrador_actual.${format === 'word' ? 'docx' : 'pdf'}`;
    document.body.append(link); link.click(); link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  } catch (error) {
    exportError.value = ['AbortError', 'TimeoutError'].includes(error.name)
      ? 'La descarga está tardando demasiado. Sus datos siguen en el formulario; vuelva a intentar.' : error.message;
    exportErrorField.value = error.field || '';
    exportErrorFormat.value = format;
    exportErrorVisible.value = true;
  }
  finally { exportBusy.value = ''; }
}
async function startReviewAi() {
  if (!c.ia_disponible || operationBusy.value) return;
  reviewAiError.value = '';
  clearTimeout(reviewPoll);
  reviewAi.value = null;
  aiBusy.value = true;
  try {
    const pdf = await currentDocument('pdf');
    const data = new FormData();
    data.set('tipo_documento', tipo.value);
    data.set('file', new File([pdf], `${tipo.value}_borrador_actual.pdf`, { type: 'application/pdf' }));
    const response = await fetch('/tdr-eett/revision-ia-previa', { method: 'POST', credentials: 'same-origin', body: data, signal: AbortSignal.timeout(60000) });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || 'No se pudo iniciar la revisión.');
    reviewAi.value = result;
    reviewToken.value = result.token;
    clearTimeout(reviewPoll); reviewPoll = setTimeout(loadReviewAi, 4000);
  } catch (error) { reviewAiError.value = ['AbortError', 'TimeoutError'].includes(error.name)
    ? 'La preparación está tardando demasiado. Sus datos siguen aquí; vuelva a intentar.' : error.message; }
  finally { aiBusy.value = false; }
}
onMounted(async () => {
  await nextTick();
  dirty.value = false;
  recovery.value = protectWord.value ? null : draftStore.read();
  draftReady = true;
  window.addEventListener('beforeunload', unload);
  window.addEventListener('pagehide', saveRecovery);
  loadReviewAi();
  const hash = decodeURIComponent(location.hash.slice(1));
  const index = stepIds.indexOf(hash.replace(/^paso-/, ''));
  if (protectWord.value) step.value = 4;
  else if (index >= 0) step.value = index;
  else if (hash && (allKeys.value.includes(hash) || hash === 'dt-respuesta')) focusField(hash);
  else if (c.observado && c.campo_observado) {
    if (protectWord.value) step.value = 4;
    else focusField(c.campo_observado);
  }
  if (c.word_editor_disponible && c.tid && new URLSearchParams(location.search).get('word') === '1') {
    step.value = 4;
    wordOpen.value = true;
  }
});
onBeforeUnmount(() => { saveRecovery(); window.removeEventListener('beforeunload', unload); window.removeEventListener('pagehide', saveRecovery); clearTimeout(draftTimer); clearTimeout(reviewPoll); clearTimeout(highlightTimer); });
</script>

<template>
  <div class="de-app" :data-document-type="tipo">
    <section v-if="recovery" class="de-recovery" role="status">
      <div><strong>Hay una copia de recuperación de este documento</strong><p>Puede recuperar lo escrito en esta pestaña. Reemplazará los datos visibles del formulario; no se enviará a revisión.</p></div>
      <Button type="button" label="Recuperar lo escrito" @click="restoreRecovery" />
      <Button type="button" label="Descartar copia" severity="secondary" outlined @click="discardRecovery" />
    </section>
    <p v-if="recoveryStatus" class="de-recovery-status" role="status">{{ recoveryStatus }}</p>
    <DocumentoEditorIntro mode="editor" :manual-word="protectWord" :editing="!!c.tid" :back-url="c.tid ? `/documentos-tecnicos/${c.tid}` : '/tdr-eett'" :filled="filled" :total="allKeys.length" :completion="completion" />
    <div v-if="message" class="de-alert" role="alert">{{ message }}<Button text severity="secondary" label="Cerrar" size="small" @click="message = ''" /></div>
    <section v-if="c.observado" class="de-correction-banner" aria-labelledby="de-correction-title">
      <span class="de-correction-banner__icon" aria-hidden="true"><AlertCircle :size="21" /></span>
      <div class="de-correction-banner__content">
        <span class="de-correction-banner__eyebrow">DOCUMENTO OBSERVADO</span>
        <h2 id="de-correction-title">Corrección solicitada</h2>
        <p v-if="c.campo_observado && c.campo_observado !== 'general'" class="de-correction-banner__field">Campo: <strong>{{ c.etiquetas[c.campo_observado] || c.campo_observado }}</strong></p>
        <p class="de-correction-banner__note">{{ c.observacion }}</p>
      </div>
      <Button v-if="c.campo_observado && c.campo_observado !== 'general'" type="button" class="de-correction-banner__action" severity="secondary" outlined @click="focusField(c.campo_observado)"><span>Ir al campo observado</span><ArrowRight :size="16" aria-hidden="true" /></Button>
    </section>
    <form ref="form" action="/documentos-tecnicos/guardar" method="post" :inert="operationBusy" :aria-busy="operationBusy" novalidate @submit.prevent="submit('guardar')">
      <input type="hidden" name="abrir_word" value=""><input type="hidden" name="descartar_word" :value="discardWord ? '1' : ''">
      <input type="hidden" name="accion" value="guardar"><input type="hidden" name="revision_previa" value="1"><input type="hidden" name="revision_confirmada" value=""><input type="hidden" name="paso_ui" :value="stepIds[step]"><input type="hidden" name="tid" :value="c.tid || ''"><input type="hidden" name="edicion" :value="c.edicion"><input type="hidden" name="clave" :value="creationKey"><input type="hidden" name="dias" :value="c.revision[tipo].dias"><input type="hidden" name="revisar_ssoma" :value="c.revision[tipo].revisar_ssoma ? '1' : '0'"><input type="hidden" name="jefe_area_id" :value="chief"><input type="hidden" name="respuesta" :value="response">
      <div class="de-type"><div><strong>Tipo de documento</strong><span>Elija según el objeto de contratación.</span></div><div class="de-type__choices"><button type="button" :class="{active: tipo === 'TDR'}" :disabled="!!c.tid" @click="tipo = 'TDR'"><b>TDR</b><small>Servicios</small></button><button type="button" :class="{active: tipo === 'EETT'}" :disabled="!!c.tid" @click="tipo = 'EETT'"><b>EETT</b><small>Bienes</small></button></div><input type="hidden" name="tipo" :value="tipo"></div>
      <div v-if="step < 4 && !protectWord" class="de-template-guide"><div><strong>Vea dónde queda cada dato</strong><p>Al escribir, la vista del apartado muestra el dato resaltado en su lugar dentro de la plantilla.</p></div></div>
      <div v-if="!protectWord" class="de-progress" aria-label="Avance del documento"><div class="de-progress__copy"><span class="de-progress__icon" aria-hidden="true">✓</span><div><span class="de-eyebrow">AVANCE DEL DOCUMENTO</span><strong>{{ filled }} de {{ allKeys.length }} apartados con información</strong></div></div><div class="de-progress__status"><span>{{ completion }} %</span><ProgressBar :value="completion" :showValue="false" aria-label="Porcentaje de apartados con información" /></div><a v-if="saved && !dirty" :href="`/documentos-tecnicos/${c.tid}/vista-previa`" target="_blank" rel="noopener">Ver PDF guardado ↗</a></div>
      <nav v-if="!protectWord" class="de-steps" aria-label="Pasos de elaboración"><button v-for="(item, index) in steps" :key="item.name" type="button" :class="{active: step === index}" :aria-current="step === index ? 'step' : undefined" @click="go(index)"><span>{{ index + 1 }}</span><strong>{{ item.name }}</strong><small>{{ item.detail }}</small></button></nav>
      <div class="de-layout">
        <main class="de-panel">
          <div class="de-panel__head"><div><span class="de-eyebrow">{{ step < 4 ? `PASO ${step + 1} DE 4` : 'COMPROBACIÓN FINAL' }}</span><h2>{{ steps[step].name }}</h2><p>{{ steps[step].detail }}</p></div><Button v-if="step < 4" :label="allSections ? 'Ver por pasos' : 'Ver todo'" severity="secondary" outlined size="small" @click="go(step, !allSections)" /></div>
          <DocumentoWordActions v-if="protectWord || (step === 4 && c.word_editor_disponible)"
            :manual="protectWord" :available="!!c.word_editor_disponible" :busy="operationBusy"
            @edit="openWord" @reset="confirmWordReset = true" />
          <div v-show="!protectWord && step < 4" :inert="protectWord" :aria-disabled="protectWord || undefined"><div v-if="completionEnabled && step > 0 && !allSections" class="de-assist"><div><strong>Asistencia para este paso</strong><p>La IA propone contenido para campos vacíos. Revíselo antes de guardar.</p></div><Button type="button" label="Completar con IA" :disabled="!canAi || !c.ia_disponible || aiBusy" :loading="aiBusy" @click="suggest" /></div><p v-if="completionEnabled && aiMessage" class="de-ai-message" role="status">{{ aiMessage }}</p>
            <div v-for="group in groups" v-show="allSections || group.index === step" :key="group.name" v-memo="[tipo, step, allSections, protectWord, highlightedField, JSON.stringify(group.sections.map(section => section[2].map(key => values[key])))]"><section v-for="section in group.sections" :key="section[0]" class="de-section" :id="`sec-${section[0]}`"><h3 v-if="!duplicateTitle(section) && section[0] !== 'generales'">{{ cleanTitle(section[1]) }}</h3><div class="de-section__workspace" :class="{ 'de-section__workspace--guided': c.vista_editor?.[tipo]?.[section[0]]?.length, 'de-section__workspace--table': !!fixedTables[section[0]]?.length || section[2].some(key => tableFields.has(key)) }"><div class="de-section__inputs"><p v-if="c.vista_editor?.[tipo]?.[section[0]]?.length" class="de-section__column-label">Escriba los datos de este apartado</p><p v-if="section[0] === 'consideraciones'" class="de-section__note">Complete solo los datos que correspondan a su contratación.</p>
              <div v-for="table in fixedTables[section[0]] || []" :key="table.id" class="de-field de-field--financial"><label>{{ table.titulo }}</label><DocumentoRecursosFinancieros v-if="table.campos.includes('centro_costo') && visitedSteps.has(group.index)" :values="values" :readonly="!!protectWord" @update-field="(key, value) => values[key] = value" /><template v-else-if="table.campos.includes('centro_costo')"><input v-for="key in table.campos" :key="key" type="hidden" :name="key" :value="values[key] || ''"></template><div v-else class="de-fin-table__scroll"><div class="de-fin-table de-fin-table--edit" role="table" :aria-label="table.titulo" :style="fixedTableStyle(table)"><div v-for="(column, index) in table.columnas" :key="`head-${index}`" class="de-fin-table__head" role="columnheader">{{ column }}</div><div v-for="(key, index) in table.campos" :key="key" :data-field-key="key" class="de-fin-table__cell" :class="{ 'de-field--flash': highlightedField === key }" role="cell"><Textarea :id="key" v-model="values[key]" :name="key" :aria-label="table.columnas[index]" rows="2" maxlength="500" autoResize /></div></div></div></div>
              <div class="de-fields" :class="{'de-fields--general': section[0] === 'generales'}"><div v-for="key in section[2].filter(key => !fixedKeys(section[0]).has(key))" :key="key" :data-field-key="key" class="de-field" :class="{'de-field--wide': !shortFields.has(key) || tableFields.has(key), 'de-field--rich': richFields.has(key), 'de-field--flash': highlightedField === key, 'de-field--invalid': fieldError(key) || (tableFields.has(key) && rows(key).some((row, ri) => row.some((_, ci) => cellError(key, ri, ci))))}"><label :for="key">{{ c.etiquetas[key] }}</label>
                <DocumentoEditableTable v-if="tableFields.has(key)" :field="key" :label="c.etiquetas[key]" :columns="c.columnas[tipo][key]" :rows="rows(key)" :numbered="!!c.tablas_numeradas?.[tipo]?.includes(key)" :can-add="rows(key).length < 150" :cell-error="(ri, ci) => cellError(key, ri, ci)" @update-cell="(ri, ci, value) => values[key][ri][ci] = value" @add="addRow(key)" @remove="removeRow(key, $event)" />
                <template v-else-if="key === 'area_usuaria'"><select :id="key" v-model="values[key]" :name="key"><option value="">Seleccione un área</option><option v-for="area in c.areas" :key="area.valor" :value="area.valor">{{ area.etiqueta }}</option></select></template>
                <template v-else-if="richFields.has(key)"><DocumentoRichField v-if="visitedSteps.has(group.index)" :id="key" v-model="values[key]" :label="c.etiquetas[key]" /><input type="hidden" :name="key" :value="values[key] || ''"></template>
                <InputText v-else-if="shortFields.has(key) || numericFields.has(key)" :id="key" v-model="values[key]" :name="key" :type="'text'" :maxlength="numericFields.has(key) ? undefined : 500" :min="numericFields.has(key) ? 1 : undefined" :max="numericFields.has(key) ? 3650 : undefined" :step="numericFields.has(key) ? 1 : undefined" :inputmode="numericFields.has(key) ? 'numeric' : key === 'monto' ? 'decimal' : undefined" :aria-invalid="!!fieldError(key)" :aria-describedby="fieldError(key) ? `${key}-error` : undefined" :class="{ 'de-input-invalid': fieldError(key) }" />
                <Textarea v-else :id="key" v-model="values[key]" :name="key" rows="4" maxlength="12000" autoResize />
                <small v-if="fieldError(key)" :id="`${key}-error`" class="de-field__error" role="alert">{{ fieldError(key) }}</small><small v-else-if="key !== 'area_usuaria'" class="de-field__format">{{ formatHint(key) }}</small>
              </div></div></div><aside v-if="(allSections || group.index === step) && c.vista_editor?.[tipo]?.[section[0]]?.length" class="de-fixed de-live-preview" :aria-label="`Ubicación de datos en ${section[1]}`"><div class="de-fixed__heading"><span>Así queda en el documento</span><small>Vea cada dato en su lugar. Los títulos, las negritas y las listas conservan su formato.</small></div><div class="de-live-preview__paper"><h4 v-if="section[0] !== 'generales'" class="de-live-preview__title">{{ section[2].length === 1 ? c.etiquetas[section[2][0]] || cleanTitle(section[1]) : cleanTitle(section[1]) }}</h4><div v-for="(line, index) in previewRows(section[0])" :key="index" class="de-live-preview__line" :role="templateHeading(line) ? 'heading' : undefined" :aria-level="templateHeading(line) ? templateHeading(line).level + 3 : undefined" :data-template-level="templateHeading(line)?.level" :style="previewLineStyle(line)" :class="{ 'de-live-preview__line--bullet': line.startsWith('- '), 'de-live-preview__line--disc': line.startsWith('* '), 'de-live-preview__line--heading': !!templateHeading(line) }"><template v-for="(part, partIndex) in previewParts(templateLineText(line))" :key="partIndex"><div v-if="part.fixedTable" class="de-fin-preview"><strong>{{ part.fixedTable.titulo }}</strong><div class="de-fin-table__scroll"><div class="de-fin-table" role="table" :aria-label="part.fixedTable.titulo" :style="fixedTableStyle(part.fixedTable)"><div v-for="(column, index) in part.fixedTable.columnas" :key="`head-${index}`" class="de-fin-table__head" role="columnheader">{{ column }}</div><div v-if="!fixedValues(part.fixedTable).some(value => value.trim())" class="de-fin-table__empty" role="row">Complete los campos para ver el cuadro.</div><div v-for="(value, index) in fixedValues(part.fixedTable).some(value => value.trim()) ? fixedValues(part.fixedTable) : []" :key="index" class="de-fin-table__cell" role="cell">{{ value || '\u2014' }}</div></div></div></div><DocumentoPreviewTable v-else-if="part.table" :label="c.etiquetas[part.field] || part.field" :show-title="previewTableTitle(section[0], index)" :columns="c.columnas[tipo][part.field]" :rows="values[part.field] || []" /><span v-else-if="part.rich && !part.empty && part.inline" class="de-live-preview__inline"><DocumentoFormattedText :text="String(values[part.field] || '')" inline-mode /></span><div v-else-if="part.rich && !part.empty" class="de-live-preview__entry" :class="{ 'de-live-preview__entry--list': part.field === 'documentacion_pago' }"><DocumentoFormattedText :text="String(values[part.field] || '')" /></div><span v-else-if="part.rich" class="de-live-preview__placeholder">{{ part.text }}</span><mark v-else-if="part.field" :class="{ 'is-empty': part.empty }" :title="c.etiquetas[part.field] || part.field">{{ part.text }}</mark><span v-else>{{ part.text }}</span></template></div></div></aside></div>
            </section></div>
          </div>
          <div v-if="step === 4" class="de-review-layout"><div class="de-review"><div class="de-review__intro"><strong>Antes de enviar</strong><p>{{ protectWord ? 'Revise el PDF del Word guardado y confirme la ruta de firma.' : 'Revise las secciones con datos, las cláusulas institucionales y la ruta de firma configurada.' }}</p></div><div v-if="!protectWord" class="de-summary"><span>{{ filled }} apartados con información</span><span>{{ allKeys.length - filled }} apartados opcionales vacíos</span></div><DocumentoReviewSections v-if="!protectWord" :groups="reviewGroups" :values="values" :labels="c.etiquetas" :columns="c.columnas[tipo]" :rich-fields="richFields" :table-fields="tableFields" @edit="focusField" /><details v-if="!protectWord"><summary>Cláusulas institucionales incluidas</summary><p v-for="(clause, index) in c.clausulas[tipo]" :key="index">{{ clause }}</p></details><div v-if="needsChief" class="de-chief"><label for="jefe_area_id">Jefe que firmará el documento</label><select id="jefe_area_id" v-model="chief"><option value="">Seleccione un integrante de su departamento</option><option v-for="person in c.jefes" :key="person.id" :value="String(person.id)">{{ person.nombre }}</option></select><p>El plazo de revisión es de {{ c.revision[tipo].dias }} días calendario por especialidad.</p></div><div v-if="c.observado" class="de-response-summary"><div><strong>Respuesta a la observación</strong><p>{{ response.trim() || 'Indique cómo atendió la corrección antes de enviar el documento.' }}</p></div><Button type="button" :label="response.trim() ? 'Editar respuesta' : 'Escribir respuesta'" severity="secondary" outlined size="small" @click="responseDialog = true" /></div></div>
          <aside class="de-review-side" aria-label="Herramientas para revisar el documento"><section class="de-review-exports" aria-labelledby="de-review-exports-title">
            <div class="de-review-exports__intro"><span class="de-eyebrow">DOCUMENTO ACTUAL</span><h3 id="de-review-exports-title">Descargar una copia</h3><p>Incluye lo que ha escrito hasta ahora, incluso si todavía no lo guarda.</p></div>
            <div class="de-review-exports__actions" role="group" aria-label="Formatos de descarga">
              <Button type="button" class="de-btn de-btn--download" severity="secondary" outlined :loading="exportBusy === 'word'" :disabled="!!exportBusy || aiBusy" aria-label="Descargar documento Word editable" @click="downloadDocument('word')"><FileText :size="18" aria-hidden="true" /><span>Word editable</span></Button>
              <Button type="button" class="de-btn de-btn--download" severity="secondary" outlined :loading="exportBusy === 'pdf'" :disabled="!!exportBusy || aiBusy" aria-label="Descargar documento PDF para revisar" @click="downloadDocument('pdf')"><FileDown :size="18" aria-hidden="true" /><span>PDF para revisar</span></Button>
            </div>
          </section>
<section class="de-review-ai"><div><span class="de-eyebrow">REVISIÓN OPCIONAL</span><h3>Revisar el documento con IA</h3><p>Analiza el documento actual sin guardar un borrador. Compruebe cada hallazgo antes de corregir.</p></div><Button v-if="c.ia_disponible" type="button" class="de-btn de-btn--ai" :loading="aiBusy" :disabled="aiBusy || reviewAi?.estado === 'EN_CURSO'" @click="startReviewAi"><Sparkles :size="17" aria-hidden="true" /><span>{{ aiBusy || reviewAi?.estado === 'EN_CURSO' ? 'Revisión en curso' : 'Evaluar documento con IA' }}</span></Button><div v-if="aiBusy || reviewAi?.estado === 'EN_CURSO'" class="de-review-ai__progress" role="status" aria-live="polite"><div class="de-review-ai__progress-head"><span class="de-review-ai__progress-icon" aria-hidden="true"><Sparkles :size="19" /></span><div><strong>{{ aiBusy ? 'Preparando el documento' : 'Analizando el documento' }}</strong><small>{{ aiBusy ? 'Generando una copia para la revisión…' : reviewAi?.total_bloques ? `${reviewAi.bloques_revisados || 0} de ${reviewAi.total_bloques} partes revisadas` : 'Iniciando la revisión…' }}</small></div><b v-if="!aiBusy && reviewProgress !== null">{{ reviewProgress }} %</b></div><ProgressBar :value="reviewProgress ?? 0" :mode="reviewProgress === null || aiBusy ? 'indeterminate' : 'determinate'" :showValue="false" aria-label="Progreso de la revisión con IA" /><p>Puede dejar esta página abierta mientras se revisa el documento.</p></div><p v-if="reviewAiError" role="alert">{{ reviewAiError }}</p><template v-if="reviewAi?.estado === 'EXITOSO'"><p>{{ reviewAi.resumen }}</p><details v-for="(item, index) in reviewAi.hallazgos || []" :key="index"><summary>{{ item.tipo || 'Posible inconsistencia' }} · {{ item.severidad || 'Revisar' }}</summary><p v-if="item.evidencia"><strong>Evidencia:</strong> {{ item.evidencia }}</p><p v-if="item.explicacion"><strong>Motivo:</strong> {{ item.explicacion }}</p><p v-if="item.sugerencia"><strong>Sugerencia:</strong> {{ item.sugerencia }}</p></details></template><p v-if="reviewAi?.estado === 'ERROR'" role="alert">{{ reviewAi.error || 'La revisión no pudo completarse.' }}</p></section></aside></div>
<footer class="de-actions"><span>{{ dirty ? 'Cambios sin guardar' : saved ? 'Sin cambios pendientes' : 'Borrador sin guardar' }}</span><div><Button v-if="step > 0 && !protectWord" type="button" class="de-btn de-btn--back" severity="secondary" outlined @click="go(step - 1)"><ArrowLeft :size="17" aria-hidden="true" /><span>Anterior</span></Button><Button type="button" class="de-btn de-btn--save" severity="secondary" outlined :loading="busy" @click="submit('guardar')"><Save :size="17" aria-hidden="true" /><span>Guardar borrador</span></Button><Button v-if="step < 4" type="button" class="de-btn de-btn--primary" @click="go(step + 1)"><span>{{ step === 3 ? 'Revisar y enviar' : 'Continuar' }}</span><ArrowRight :size="17" aria-hidden="true" /></Button><Button v-else type="button" class="de-btn de-btn--primary" :loading="busy" @click="submit('enviar')"><span>Revisar y enviar</span><Send :size="17" aria-hidden="true" /></Button></div></footer>
        </main></div>
    </form>
    <DocumentoWordEditor v-if="wordOpen" :tid="wordDocument.tid" :edition="wordDocument.edition" :user="Number(c.autor_id)" @closed="closeWord" @saved="closeWord" />
    <Dialog v-model:visible="wordErrorVisible" modal header="No se pudo abrir Word" :style="{ width: 'min(540px, 94vw)' }" @after-hide="focusPendingField">
      <p>{{ message }}</p><p>Lo escrito permanece en este formulario.</p>
      <template #footer><Button type="button" label="Revisar formulario" severity="secondary" outlined @click="pendingField = wordErrorField; wordErrorVisible = false" /><Button type="button" label="Reintentar abrir Word" @click="wordErrorVisible = false; openWord()" /></template>
    </Dialog>
    <Dialog v-model:visible="confirmWordReset" modal header="Volver al formulario" :style="{ width: 'min(520px, 94vw)' }" @after-hide="discardWord ? focusPendingField() : pendingField = ''">
      <p>Se recuperarán los campos tal como estaban antes de editar en Word. Copie primero los cambios que desee conservar. Al guardar se generará el documento desde esos campos. Los cambios realizados directamente en Word dejarán de usarse; su copia anterior permanecerá en el historial.</p>
      <template #footer><Button type="button" label="Conservar Word editado" severity="secondary" outlined @click="confirmWordReset = false; pendingField = ''" /><Button type="button" label="Editar desde el formulario" @click="editForm" /></template>
    </Dialog>
    <Dialog v-model:visible="responseDialog" modal class="de-response-dialog" :style="{ width: 'min(600px, 94vw)' }" @show="nextTick(() => document.getElementById('respuesta-modal')?.focus())">
      <template #header><div class="de-response-dialog__header"><span class="de-response-dialog__header-icon" aria-hidden="true"><MessageSquareWarning :size="22" /></span><div><span class="de-response-dialog__eyebrow">DOCUMENTO OBSERVADO</span><h2>Explique cómo atendió la observación</h2><p>Describa el cambio realizado antes de volver a enviar el documento.</p></div></div></template>
      <div class="de-response-dialog__body">
        <div v-if="c.observacion" class="de-response-dialog__observation"><span>El analista solicitó</span><strong v-if="c.campo_observado && c.campo_observado !== 'general'">{{ c.etiquetas[c.campo_observado] || c.campo_observado }}</strong><p>{{ c.observacion }}</p></div>
        <div class="de-response-dialog__field"><label for="respuesta-modal">¿Qué corrigió?</label><span>Explique el cambio concreto que podrá comprobar el revisor.</span>
          <Textarea id="respuesta-modal" v-model="response" rows="5" maxlength="4000" autoResize :aria-invalid="responseError && !response.trim()" placeholder="Ejemplo: Actualicé el apartado observado con la información solicitada." @input="responseError = false" />
          <small>{{ response.length }} / 4 000 caracteres</small>
        </div>
        <small v-if="responseError && !response.trim()" class="de-response-dialog__error" role="alert">Escriba cómo atendió la observación para continuar.</small>
      </div>
      <template #footer><Button type="button" label="Seguir editando" severity="secondary" outlined @click="responseDialog = false" /><Button type="button" @click="continueWithResponse"><span>Continuar al envío</span><ArrowRight :size="17" aria-hidden="true" /></Button></template>
    </Dialog>
    <Dialog v-model:visible="preview" modal header="Confirmar envío a revisión" class="de-send-dialog" :style="{ width: 'min(620px, 96vw)' }">
      <div class="de-send-dialog__body">
        <p class="de-send-dialog__lead">Revise estos datos antes de enviar. Se guardará el contenido actual y comenzará la revisión técnica de su {{ tipo === 'TDR' ? 'TDR de servicios' : 'EETT de bienes' }}.</p>
        <p v-if="protectWord">Se enviará el PDF generado desde el Word guardado. Compruebe en ese PDF la denominación, el área usuaria y el contenido antes de confirmar.</p><div class="de-send-dialog__facts">
          <div v-if="!protectWord" class="de-send-dialog__facts--wide"><span>{{ protectWord ? 'Contratación registrada en el formulario' : 'Contratación' }}</span><strong>{{ String(values.denominacion || '').trim() || 'Sin denominación' }}</strong><small v-if="c.codigo">{{ c.codigo }} · {{ tipo }}</small><small v-else>{{ tipo }} · Se asignará un código al guardar</small></div>
          <div v-if="!protectWord"><span>Área usuaria</span><strong>{{ c.areas.find(area => area.valor === values.area_usuaria)?.etiqueta || values.area_usuaria || 'Sin seleccionar' }}</strong></div>
          <div v-if="!protectWord"><span>Contenido completado</span><strong>{{ filled }} de {{ allKeys.length }} apartados</strong></div>
          <div class="de-send-dialog__facts--wide"><span>Jefe seleccionado para la firma posterior</span><strong>{{ chief ? c.jefes.find(j => String(j.id) === chief)?.nombre : 'Sin jefe seleccionado' }}</strong></div>
        </div>
        <p class="de-send-dialog__hint">Después del envío, el documento pasará a revisión. Si necesita cambiar algún dato, vuelva al editor ahora.</p>
        <label class="de-confirm de-send-dialog__confirm"><input v-model="reviewed" type="checkbox"><span>He revisado estos datos y el contenido del documento. Quiero enviarlo a revisión.</span></label>
      </div>
      <template #footer><Button type="button" label="Seguir revisando" severity="secondary" outlined @click="preview = false" /><Button type="button" label="Confirmar y enviar" :disabled="!reviewed || busy" :loading="busy" @click="post('enviar')" /></template>
    </Dialog>
    <Dialog v-model:visible="exportErrorVisible" modal :header="`No se pudo descargar el ${exportErrorFormat === 'pdf' ? 'PDF' : 'Word'}`" class="de-export-error-dialog" :style="{ width: 'min(520px, 94vw)' }" @after-hide="focusPendingField">
      <div class="de-export-error-dialog__content" role="alert">
        <span class="de-export-error-dialog__icon" aria-hidden="true"><AlertCircle :size="25" /></span>
        <div><strong>{{ exportErrorField ? 'Hay un dato que necesita corregir' : 'No pudimos generar el documento' }}</strong><p>{{ exportError }}</p><small v-if="exportErrorField">Corrija ese dato y vuelva a descargar el documento. Lo que escribió permanece en el formulario.</small><small v-else>Sus datos permanecen en el formulario. Puede volver a intentarlo.</small></div>
      </div>
      <template #footer><Button type="button" :label="exportErrorField ? 'Cerrar' : 'Entendido'" severity="secondary" outlined @click="exportErrorVisible = false" /><Button v-if="exportErrorField" type="button" label="Ir al campo" @click="pendingField = exportErrorField; exportErrorVisible = false" /></template>
    </Dialog>
    <DocumentoLoadingDialog :visible="operationBusy" :title="operationTitle" />
  </div>
</template>

<style>
.de-recovery{display:flex;align-items:center;flex-wrap:wrap;gap:12px;padding:18px;border:1px solid var(--info-bd);border-radius:12px;background:var(--info-bg);color:var(--c-text)}
.de-recovery>div{flex:1;min-width:220px}.de-recovery p{margin:6px 0 0;font-size:13px;line-height:1.5;color:var(--c-muted)}
.de-recovery-status{margin:0;padding:10px 14px;border-radius:9px;background:var(--c-surface-2);color:var(--c-muted);font-size:12px;line-height:1.5}
@keyframes de-field-attention{0%,100%{box-shadow:0 0 0 0 rgba(0,133,119,0);background-color:transparent}18%,58%{box-shadow:0 0 0 5px rgba(0,133,119,.2);background-color:rgba(0,133,119,.08)}38%,78%{box-shadow:0 0 0 2px rgba(0,133,119,.38);background-color:rgba(0,133,119,.13)}}
.de-field.de-field--flash,.de-fin-table__cell.de-field--flash{position:relative;z-index:1;border-radius:10px;animation:de-field-attention 1.35s ease-in-out 2;scroll-margin-top:100px}
@media(prefers-reduced-motion:reduce){.de-field.de-field--flash,.de-fin-table__cell.de-field--flash{animation:none;outline:3px solid #087f72;outline-offset:4px;background:rgba(0,133,119,.1)}}
.de-correction-banner{display:grid;grid-template-columns:42px minmax(0,1fr) auto;align-items:center;gap:15px;margin:0 0 16px;padding:17px 20px;border:1px solid var(--warning-bd);border-radius:13px;background:var(--warning-bg);box-shadow:0 3px 12px rgba(73,51,12,.04)}
.de-correction-banner__icon{display:grid;place-items:center;width:42px;height:42px;border-radius:11px;background:#ffedc4;color:#915b00}
.de-correction-banner__content{min-width:0}
.de-correction-banner__eyebrow{display:block;margin-bottom:3px;color:#8b5900;font-size:10px;font-weight:800;letter-spacing:.07em}
.de-correction-banner h2{margin:0;color:var(--de-ink);font-size:16px;font-weight:750;line-height:1.3}
.de-correction-banner__field{margin:7px 0 0;color:var(--de-muted);font-size:12px;line-height:1.4}
.de-correction-banner__field strong{color:var(--de-ink);font-weight:700}
.de-correction-banner__note{max-width:780px;margin:10px 0 0;color:var(--de-ink);font-size:13px;line-height:1.55;white-space:pre-wrap;overflow-wrap:anywhere}
.de-correction-banner .de-correction-banner__action{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:39px;border-radius:9px;white-space:nowrap;font-size:12px;font-weight:700}
@media(max-width:700px){.de-correction-banner{grid-template-columns:38px minmax(0,1fr);align-items:start;padding:15px;gap:11px}.de-correction-banner__icon{width:38px;height:38px}.de-correction-banner .de-correction-banner__action{grid-column:2;justify-self:start;white-space:normal}}
.de-response-summary{display:flex;align-items:center;justify-content:space-between;gap:16px;margin-top:18px;padding:15px 17px;border:1px solid var(--de-accent-border,#9bd5c9);border-radius:11px;background:var(--de-accent-soft,#edf8f5)}
.de-response-summary strong{display:block;margin-bottom:4px;font-size:13px;color:var(--de-ink)}
.de-response-summary p{margin:0;color:var(--de-muted);font-size:12px;line-height:1.5;white-space:pre-wrap;overflow-wrap:anywhere}
.de-response-summary .p-button{flex:none}
.de-response-dialog.p-dialog{--de-line:var(--c-border,#dce5ed);--de-muted:var(--c-muted,#61758b);--de-ink:var(--c-text,#10243d);overflow:hidden;border:1px solid var(--de-line);border-radius:16px;background:var(--c-surface,#fff);box-shadow:0 24px 64px rgba(15,34,56,.22)}
.de-response-dialog .p-dialog-header{align-items:flex-start;gap:14px;padding:24px 26px 19px;border-bottom:1px solid var(--de-line);background:var(--c-surface-2)}
.de-response-dialog .p-dialog-header-actions{flex:none}
.de-response-dialog__header{display:flex;align-items:flex-start;gap:13px;min-width:0}
.de-response-dialog__header-icon{display:grid;place-items:center;flex:none;width:43px;height:43px;border-radius:12px;background:#dff3ee;color:#087f72}
.de-response-dialog__eyebrow{display:block;margin:1px 0 4px;color:#087f72;font-size:10px;font-weight:800;letter-spacing:.09em}
.de-response-dialog__header h2{margin:0;color:var(--de-ink);font-size:20px;font-weight:750;line-height:1.3;letter-spacing:-.025em}
.de-response-dialog__header p{margin:6px 0 0;color:var(--de-muted);font-size:12px;line-height:1.5}
.de-response-dialog .p-dialog-content{padding:22px 26px 6px;background:var(--c-surface,#fff)}
.de-response-dialog__body{display:grid;gap:20px}
.de-response-dialog__observation{display:grid;gap:5px;padding:15px 17px;border:1px solid #f1dbaa;border-left:4px solid #b77900;border-radius:10px;background:#fffaf0}
.de-response-dialog__observation>span{color:#8a5900;font-size:10px;font-weight:800;letter-spacing:.055em;text-transform:uppercase}
.de-response-dialog__observation strong{color:var(--de-ink);font-size:14px;line-height:1.4}
.de-response-dialog__observation p{margin:2px 0 0;color:var(--de-ink);font-size:13px;line-height:1.55;white-space:pre-wrap;overflow-wrap:anywhere}
.de-response-dialog__field{display:grid;gap:6px}
.de-response-dialog__field label{color:var(--de-ink);font-size:13px;font-weight:750}
.de-response-dialog__field>span,.de-response-dialog__field>small{color:var(--de-muted);font-size:11px;line-height:1.4}
.de-response-dialog__field>small{text-align:right}
.de-response-dialog__field textarea{width:100%;min-height:125px;margin-top:4px;padding:12px 14px;border:1px solid var(--de-line);border-radius:10px;background:var(--c-surface,#fff);color:var(--de-ink);font:inherit;font-size:13px;line-height:1.55;resize:vertical}
.de-response-dialog__field textarea:focus{outline:2px solid #087f72;outline-offset:1px;border-color:#087f72}
.de-response-dialog__field textarea[aria-invalid="true"]{border-color:#b42318;outline-color:#b42318}
.de-response-dialog__error{margin-top:-12px;color:#b42318;font-size:12px}
.de-response-dialog .p-dialog-footer{display:flex;justify-content:flex-end;gap:10px;padding:17px 26px 24px;background:var(--c-surface,#fff)}
.de-response-dialog .p-dialog-footer .p-button{display:inline-flex;justify-content:center;align-items:center;gap:8px;min-height:42px;border-radius:9px;font-weight:700}
@media(max-width:600px){.de-response-summary{align-items:stretch;flex-direction:column}.de-response-summary .p-button{width:100%}.de-response-dialog .p-dialog-header{padding:18px}.de-response-dialog__header-icon{width:37px;height:37px}.de-response-dialog__header h2{font-size:17px}.de-response-dialog .p-dialog-content{padding:18px 18px 4px}.de-response-dialog .p-dialog-footer{flex-direction:column-reverse;padding:16px 18px 20px}.de-response-dialog .p-dialog-footer .p-button{width:100%}}
.de-live-preview__line[data-template-level="1"]{font-size:14px;font-weight:750;margin-top:18px}.de-live-preview__line[data-template-level="2"]{font-size:13px;font-weight:700;margin-top:14px}.de-live-preview__line[data-template-level="3"]{font-size:12px;font-weight:650;margin-top:10px;padding-inline-start:12px;border-inline-start:2px solid var(--de-line)}
.de-live-preview__title{margin:0 0 14px;color:var(--de-ink);font-size:14px;font-weight:700;line-height:1.4}
</style>
<style src="./documentReviewTheme.css"></style>

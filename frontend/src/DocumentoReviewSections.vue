<script setup>
import { ref } from 'vue';
import { ChevronDown, Pencil, Rows3 } from '@lucide/vue';
import DocumentoFormattedText from './DocumentoFormattedText.vue';

const props = defineProps({
  groups: { type: Array, required: true },
  values: { type: Object, required: true },
  labels: { type: Object, required: true },
  columns: { type: Object, required: true },
  richFields: { type: Object, required: true },
  tableFields: { type: Object, required: true },
});
const emit = defineEmits(['edit']);
const open = ref({});
function isOpen(group, index) { return open.value[group.id] ?? index === 0; }
function toggle(group, index) { open.value[group.id] = !isOpen(group, index); }
function setAll(value) { open.value = Object.fromEntries(props.groups.map(group => [group.id, value])); }
function populatedRows(key) {
  return (Array.isArray(props.values[key]) ? props.values[key] : [])
    .filter(row => row.some(cell => String(cell || '').trim()));
}
</script>

<template>
  <div class="de-review-sections">
    <div class="de-review-sections__heading"><div><Rows3 :size="18" aria-hidden="true" /><strong>Contenido para revisar</strong></div><div class="de-review-sections__controls"><button type="button" @click="setAll(true)">Expandir todo</button><button type="button" @click="setAll(false)">Contraer todo</button></div></div>
    <section v-for="(group, index) in groups" :key="group.id" class="de-review-section" :class="{ 'de-review-section--open': isOpen(group, index) }">
      <button type="button" class="de-review-section__trigger" :aria-expanded="isOpen(group, index)" :aria-controls="`de-review-group-${index}`" @click="toggle(group, index)"><span class="de-review-section__number">{{ index + 1 }}</span><span class="de-review-section__name">{{ group.name }}<small>{{ group.fields.length }} {{ group.fields.length === 1 ? 'apartado completado' : 'apartados completados' }}</small></span><ChevronDown :size="18" class="de-review-section__chevron" aria-hidden="true" /></button>
      <div v-show="isOpen(group, index)" :id="`de-review-group-${index}`" class="de-review-grid">
        <article v-for="key in group.fields" :key="key" class="de-review-card" :class="{ 'de-review-card--wide': richFields.has(key) || tableFields.has(key) }"><div class="de-review-card__head"><h4>{{ labels[key] || key }}</h4><button type="button" :aria-label="`Editar ${labels[key] || key}`" @click="emit('edit', key)"><Pencil :size="14" aria-hidden="true" /><span>Editar</span></button></div>
          <div v-if="tableFields.has(key)" class="de-review-card__table-scroll"><table><thead><tr><th v-for="(column, columnIndex) in columns[key] || []" :key="columnIndex" scope="col">{{ column }}</th></tr></thead><tbody><tr v-for="(row, rowIndex) in populatedRows(key)" :key="rowIndex"><td v-for="(cell, cellIndex) in row" :key="cellIndex">{{ cell || '—' }}</td></tr></tbody></table></div>
          <DocumentoFormattedText v-else-if="richFields.has(key)" :text="String(values[key] || '')" />
          <p v-else class="de-review-card__value">{{ String(values[key] || '') }}</p>
        </article>
      </div>
    </section>
  </div>
</template>

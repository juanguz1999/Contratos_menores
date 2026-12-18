<script setup>
import { computed, nextTick, ref } from 'vue';
import Button from 'primevue/button';
import InputText from 'primevue/inputtext';
import Textarea from 'primevue/textarea';
import { Plus, Trash2 } from '@lucide/vue';

const props = defineProps({
  field: { type: String, required: true },
  label: { type: String, required: true },
  columns: { type: Array, required: true },
  rows: { type: Array, required: true },
  numbered: Boolean,
  canAdd: { type: Boolean, default: true },
  cellError: { type: Function, required: true },
});
const emit = defineEmits(['update-cell', 'add', 'remove']);
const root = ref(null);
const fields = computed(() => props.columns.map((label, index) => {
  const plain = label.normalize('NFD').replace(/\p{Diacritic}/gu, '').toLowerCase();
  const kind = index === 0 && props.numbered ? 'item' : /cantidad/.test(plain) ? 'quantity' : /codigo/.test(plain) ? 'code' : 'text';
  return { label, kind, compact: kind !== 'text', inputmode: kind === 'item' ? 'numeric' : kind === 'quantity' ? 'decimal' : 'text' };
}));
const inputId = (row, column) => `table-${props.field}-${row}-${column}`;
function focusRow(index) {
  root.value?.querySelectorAll('tbody tr')[index]?.querySelector('input,textarea')?.focus();
}
async function add() {
  const before = props.rows.length;
  emit('add');
  await nextTick();
  if (props.rows.length > before) focusRow(props.rows.length - 1);
}
async function remove(index) {
  emit('remove', index);
  await nextTick();
  focusRow(Math.min(index, props.rows.length - 1));
}
</script>

<template>
  <div ref="root" class="de-table-editor">
    <div class="de-table-wrap de-table-editor__scroll">
      <table :aria-label="label">
        <colgroup><col v-for="(field, index) in fields" :key="index" :class="[`de-table-editor__col--${field.kind}`, { 'de-table-editor__col--item-long': field.kind === 'item' && field.label.length > 8 }]" /><col class="de-table-editor__col--action" /></colgroup>
        <thead><tr><th v-for="(field, index) in fields" :key="index" scope="col">{{ field.label }}</th><th scope="col"><span class="de-table-editor__sr">Acciones</span></th></tr></thead>
        <tbody>
          <tr v-for="(row, rowIndex) in rows" :key="rowIndex">
            <td v-for="(field, columnIndex) in fields" :key="columnIndex" :class="{ 'de-table-editor__cell--text': !field.compact }">
              <label class="de-table-editor__mobile-label" :for="inputId(rowIndex, columnIndex)">{{ field.label }}</label>
              <InputText v-if="field.compact" :id="inputId(rowIndex, columnIndex)" :model-value="row[columnIndex]" :name="`${props.field}__${columnIndex}`" :aria-label="`${field.label}, fila ${rowIndex + 1}`" :inputmode="field.inputmode" :placeholder="field.kind === 'item' ? '1' : field.kind === 'quantity' ? 'Ej. 1' : 'Código'" maxlength="1500" :aria-invalid="!!cellError(rowIndex, columnIndex)" :aria-describedby="cellError(rowIndex, columnIndex) ? `${inputId(rowIndex, columnIndex)}-error` : undefined" :class="{ 'de-input-invalid': cellError(rowIndex, columnIndex) }" @update:model-value="emit('update-cell', rowIndex, columnIndex, $event)" />
              <Textarea v-else :id="inputId(rowIndex, columnIndex)" :model-value="row[columnIndex]" :name="`${props.field}__${columnIndex}`" :aria-label="`${field.label}, fila ${rowIndex + 1}`" placeholder="Escriba el detalle…" rows="3" maxlength="1500" autoResize :aria-invalid="!!cellError(rowIndex, columnIndex)" :aria-describedby="cellError(rowIndex, columnIndex) ? `${inputId(rowIndex, columnIndex)}-error` : undefined" :class="{ 'de-input-invalid': cellError(rowIndex, columnIndex) }" @update:model-value="emit('update-cell', rowIndex, columnIndex, $event)" />
              <small v-if="cellError(rowIndex, columnIndex)" :id="`${inputId(rowIndex, columnIndex)}-error`" class="de-field__error" role="alert">{{ cellError(rowIndex, columnIndex) }}</small>
            </td>
            <td class="de-table-editor__action"><Button type="button" severity="secondary" text :aria-label="`Quitar fila ${rowIndex + 1}`" :title="`Quitar fila ${rowIndex + 1}`" @click="remove(rowIndex)"><Trash2 :size="17" aria-hidden="true" /><span class="de-table-editor__remove-label">Quitar fila</span></Button></td>
          </tr>
        </tbody>
      </table>
    </div>
    <footer class="de-table-editor__footer">
      <span class="de-table-editor__count" role="status">{{ rows.length }} {{ rows.length === 1 ? 'fila' : 'filas' }}<small v-if="!canAdd"> · Límite de filas alcanzado</small></span>
      <Button type="button" severity="secondary" outlined size="small" :disabled="!canAdd" @click="add"><Plus :size="16" aria-hidden="true" />Añadir fila</Button>
    </footer>
  </div>
</template>

<style src="./documentEditableTable.css"></style>

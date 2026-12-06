<script setup>
import { computed } from 'vue';

const props = defineProps({
  label: { type: String, required: true },
  showTitle: { type: Boolean, default: true },
  columns: { type: Array, required: true },
  rows: { type: Array, default: () => [] },
  emptyMessage: { type: String, default: 'A\u00f1ada una fila para ver el cuadro.' },
});
const visibleRows = computed(() => props.rows.filter(row => Array.isArray(row) && row.some(cell => String(cell ?? '').trim())));
</script>

<template>
  <div class="de-preview-table">
    <div v-if="showTitle" class="de-preview-table__title">{{ label }}</div>
    <div class="de-preview-table__scroll">
      <table :aria-label="label">
        <thead><tr><th v-for="(column, index) in columns" :key="index" scope="col">{{ column }}</th></tr></thead>
        <tbody>
          <tr v-for="(row, rowIndex) in visibleRows" :key="rowIndex">
            <td v-for="(column, columnIndex) in columns" :key="columnIndex">{{ row[columnIndex] || '—' }}</td>
          </tr>
          <tr v-if="!visibleRows.length"><td :colspan="columns.length" class="de-preview-table__empty">{{ emptyMessage }}</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

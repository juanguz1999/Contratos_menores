<script setup>
import { computed, ref, watch } from 'vue';

const props = defineProps({ items: { type: Array, required: true }, selected: String, busy: Boolean });
const emit = defineEmits(['choose']);
const search = ref('');
const group = ref('TDR/EETT');
const groups = computed(() => [...new Set(props.items.map(item => item.grupo))]);
watch(() => props.selected, code => {
  const item = props.items.find(candidate => candidate.codigo === code);
  if (item) group.value = item.grupo;
  search.value = '';
});
const normalize = value => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
const filtered = computed(() => props.items.filter(item => search.value.trim()
  ? normalize(`${item.nombre} ${item.grupo} ${item.descripcion}`).includes(normalize(search.value.trim()))
  : item.grupo === group.value));
const descriptions = {
  'Administración': 'Asignación y cambio de responsables de expedientes.',
  'TDR/EETT': 'Elaboración, revisión, observaciones, anexos y firmas del documento técnico.',
  'Expedientes': 'Aprobación, devolución y cierre del expediente de contratación.',
  'Cotizaciones y portal': 'Invitaciones a proveedores, acceso al portal y recepción de ofertas.',
  'Presupuesto': 'Revisión, conformidad y firmas de la ficha presupuestal.',
  'Órdenes': 'Selección del proveedor, emisión y firmas de la orden.',
  'Alertas': 'Seguimiento periódico de vencimientos y procesos pendientes.',
  'Compatibilidad': 'Mensajes antiguos sin un tipo identificado. No reemplaza los demás avisos.',
};
</script>

<template>
  <div class="mail-directory">
    <div class="directory-heading"><div><span class="eyebrow">1 · Elija el proceso</span><h2>¿Qué correo desea cambiar?</h2><p>Cada aviso tiene su propio asunto, diseño e interruptor de envío.</p></div>
      <div class="search"><label for="correo-buscar">Buscar un correo</label><input id="correo-buscar" v-model="search" type="search" placeholder="Ej. firma, proveedor, observación…"></div>
    </div>
    <nav class="processes" aria-label="Procesos de correos"><button v-for="name in groups" :key="name" type="button" :aria-pressed="group === name && !search.trim()" @click="group = name; search = ''">{{ name }} <span>{{ items.filter(item => item.grupo === name).length }}</span></button></nav>
    <div class="directory-caption"><strong>{{ search.trim() ? 'Resultados de búsqueda' : group }}</strong><p>{{ search.trim() ? `${filtered.length} correos encontrados en todos los procesos.` : descriptions[group] }}</p></div>
    <div class="mail-cards">
      <button v-for="item in filtered" :key="item.codigo" type="button" class="mail-option" :class="{ selected: selected === item.codigo }" :aria-pressed="selected === item.codigo" :disabled="busy" @click="emit('choose', item.codigo)">
        <span class="mail-group">{{ item.grupo }}<span v-if="item.critico" class="critical">Acceso al portal</span></span>
        <strong>{{ item.nombre }}</strong><span class="purpose">{{ item.descripcion }}</span><span class="open-label">{{ selected === item.codigo ? 'Configurando este correo' : 'Configurar correo →' }}</span>
      </button>
    </div>
    <p v-if="!filtered.length" role="status">No hay coincidencias. Pruebe con otro nombre o elija un proceso.</p>
    <button type="button" class="global-option" :disabled="busy" :aria-pressed="selected === 'general'" @click="emit('choose', 'general')"><span><strong>Configuración general</strong><span>Control de todos los envíos y diseño común que heredan los correos.</span></span><b aria-hidden="true">→</b></button>
  </div>
</template>

<style scoped>
.mail-directory {
  display:grid;
  gap:1rem
}
.directory-heading {
  display:flex;
  justify-content:space-between;
  gap:1.5rem;
  align-items:center
}
.directory-heading h2 {
  font-size:1.35rem;
  margin:.4rem 0
}
.directory-heading p,.directory-caption p {
  color:var(--c-text-2);
  margin:.3rem 0;
  line-height:1.5
}
.eyebrow {
  font-size:.8rem;
  font-weight:750;
  color:var(--c-brand-text);
  text-transform:uppercase;
  letter-spacing:.06em
}
.search {
  min-width:16rem
}
.search label {
  display:block;
  font-weight:650;
  margin-bottom:.4rem
}
.search input {
  width:100%;
  box-sizing:border-box;
  padding:.8rem;
  border:1px solid var(--c-border);
  border-radius:.6rem;
  background:var(--c-surface);
  color:var(--c-text);
  font:inherit
}
.processes {
  display:flex;
  flex-wrap:wrap;
  gap:.5rem
}
.processes button {
  padding:.6rem .8rem;
  border:1px solid var(--c-border);
  background:var(--c-surface-2);
  border-radius:.6rem;
  color:var(--c-text);
  font:inherit;
  cursor:pointer
}
.processes button[aria-pressed=true] {
  background:var(--c-text);
  color:var(--c-surface);
  border-color:var(--c-text)
}
.processes button span {
  font-size:.75rem;
  margin-left:.4rem;
  opacity:.8
}
.directory-caption {
  padding:1rem;
  background:var(--c-surface-2);
  border-radius:.6rem
}
.mail-cards {
  display:grid;
  grid-template-columns:repeat(3,minmax(0,1fr));
  gap:.75rem
}
.mail-option {
  display:flex;
  flex-direction:column;
  gap:.65rem;
  text-align:left;
  padding:1rem;
  border:1px solid var(--c-border);
  border-radius:.75rem;
  background:var(--c-surface);
  color:var(--c-text);
  font:inherit;
  cursor:pointer;
  min-width:0;
  overflow-wrap:anywhere
}
.mail-option:hover,.mail-option.selected {
  border-color:var(--c-brand-text);
  box-shadow:inset 0 0 0 1px var(--c-brand-text)
}
.mail-group {
  display:flex;
  gap:.4rem;
  flex-wrap:wrap;
  font-size:.75rem;
  color:var(--c-text-2)
}
.critical {
  font-weight:750;
  color:var(--c-brand-text)
}
.purpose {
  font-size:.9rem;
  line-height:1.5;
  color:var(--c-text-2)
}
.open-label {
  margin-top:auto;
  font-size:.8rem;
  font-weight:700;
  color:var(--c-brand-text)
}
.global-option {
  display:flex;
  justify-content:space-between;
  gap:1rem;
  padding:1rem;
  border:1px solid var(--c-border);
  border-radius:.7rem;
  background:var(--c-surface-2);
  color:var(--c-text);
  text-align:left;
  font:inherit;
  cursor:pointer
}
.global-option span span {
  display:block;
  color:var(--c-text-2);
  font-size:.9rem;
  margin-top:.4rem
}
button:focus-visible,input:focus-visible {
  outline:3px solid var(--c-brand-text);
  outline-offset:3px
}
button:disabled {
  opacity:.6;
  cursor:wait
}
@media(max-width:1100px) {
  .mail-cards {
  grid-template-columns:repeat(2,minmax(0,1fr))
}

}
@media(max-width:600px) {
  .directory-heading {
  display:block
}
.search {
  min-width:0;
  margin-top:1rem
}
.mail-cards {
  grid-template-columns:1fr
}
.processes button {
  font-size:.85rem
}

}

</style>

<script setup>
import { computed, ref } from 'vue';
import Button from 'primevue/button';
import Dialog from 'primevue/dialog';

const props = defineProps({ state: { type: Object, required: true } });
const selected = ref(String(props.state.jefe || ''));
const reason = ref('');
const busy = ref(false);
const error = ref('');
const open = ref(false);
const valid = computed(() => selected.value && selected.value !== String(props.state.jefe || '')
  && reason.value.trim().length >= 10 && reason.value.trim().length <= 500);
async function save() {
  if (busy.value || !valid.value) return;
  busy.value = true;
  error.value = '';
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 30000);
  const body = new URLSearchParams({ jefe_id: selected.value, edicion: String(props.state.edicion), motivo: reason.value.trim() });
  if (props.state.jefe) body.set('anterior_id', String(props.state.jefe));
  try {
    const response = await fetch(`/tdr-eett/${props.state.id}/jefe-admin`, { method: 'POST', body, signal: controller.signal });
    if (!response.ok) {
      const result = await response.json().catch(() => ({}));
      throw new Error(typeof result.detail === 'string' ? result.detail : 'No se pudo guardar. Actualice la página y revise el jefe actual.');
    }
    if (!response.redirected || new URL(response.url).pathname === '/login') throw new Error('Su sesión venció. Actualice la página.');
    window.location.assign(response.url);
  } catch (failure) {
    error.value = failure.name === 'AbortError'
      ? 'La respuesta está demorando. Actualice la página para comprobar si se guardó antes de reintentar.'
      : failure.message;
    busy.value = false;
  } finally { clearTimeout(timer); }
}
</script>

<template>
  <section class="card jefe-admin" aria-labelledby="jefe-admin-title">
    <div><span class="eyebrow">Administración</span><h2 id="jefe-admin-title">Jefe que firmará el documento</h2>
      <p>Puede designar a un usuario activo de otro departamento. El motivo quedará registrado en el historial.</p></div>
    <Button label="Cambiar jefe manualmente" severity="secondary" outlined @click="open = true" />
    <Dialog v-model:visible="open" modal header="Designar jefe firmante" :closable="!busy" :close-on-escape="!busy" :style="{ width: '34rem', maxWidth: '95vw' }">
      <form class="jefe-admin__form" :aria-busy="busy" @submit.prevent="save">
        <label for="jefe-admin-persona">Nuevo jefe firmante</label>
        <select id="jefe-admin-persona" v-model="selected" required :disabled="busy">
          <option value="">Seleccione un usuario activo</option>
          <option v-for="person in state.opciones" :key="person.id" :value="String(person.id)">{{ person.nombre_completo }} · {{ person.correo }}</option>
        </select>
        <label for="jefe-admin-motivo">Motivo del cambio</label>
        <textarea id="jefe-admin-motivo" v-model="reason" required minlength="10" maxlength="500" rows="3" :disabled="busy" />
        <small>Entre 10 y 500 caracteres. El elaborador no puede ser su propio jefe firmante.</small>
        <p v-if="error" role="alert" class="notice warning">{{ error }}</p>
        <p v-if="busy" role="status">Guardando la designación y registrando el motivo…</p>
        <Button type="submit" label="Guardar designación" :loading="busy" :disabled="!valid || busy" />
      </form>
    </Dialog>
  </section>
</template>

<style scoped>
.jefe-admin{display:flex;align-items:center;justify-content:space-between;gap:1rem;flex-wrap:wrap;margin-block:1rem}.jefe-admin h2{margin-block:.3rem}.jefe-admin p{margin-block:.4rem}.jefe-admin__form{display:grid;gap:.8rem}.jefe-admin__form select,.jefe-admin__form textarea{width:100%;font:inherit;color:var(--c-text);background:var(--c-surface);border:1px solid var(--c-border);border-radius:8px;padding:.8rem}
</style>

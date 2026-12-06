<script setup>
import { ref, onUnmounted } from 'vue';

const props = defineProps({ state: { type: Object, required: true } });
const file = ref(null);
const remove = ref(false);
const preview = ref(props.state.hasImage ? '/mi-sello/imagen' : '/static/img/logo-amsac.png');
const dragover = ref(false);
const reason = ref('Soy autor del documento');
const name = ref(props.state.name || props.state.entraName || '');
const role = ref(props.state.role || props.state.entraRole || '');
let objectUrl = '';
function selectFile(event) {
  const next = event.target.files?.[0];
  file.value = next || null;
  if (objectUrl) URL.revokeObjectURL(objectUrl);
  objectUrl = next ? URL.createObjectURL(next) : '';
  preview.value = objectUrl || (props.state.hasImage ? '/mi-sello/imagen' : '/static/img/logo-amsac.png');
  if (next) remove.value = false;
}
function removeImage() {
  if (remove.value) {
    const input = document.getElementById('ms-vue-imagen');
    if (input) input.value = '';
    file.value = null;
    if (objectUrl) URL.revokeObjectURL(objectUrl);
    objectUrl = '';
  }
  preview.value = remove.value ? '/static/img/logo-amsac.png' : (objectUrl || '/mi-sello/imagen');
}
function drop(event) {
  dragover.value = false;
  const next = event.dataTransfer?.files?.[0];
  if (!next) return;
  const input = document.getElementById('ms-vue-imagen');
  const transfer = new DataTransfer();
  transfer.items.add(next);
  input.files = transfer.files;
  selectFile({ target: input });
}
onUnmounted(() => { if (objectUrl) URL.revokeObjectURL(objectUrl); });
</script>

<template>
  <div class="ms-intro">
    <span class="ms-eyebrow">IDENTIDAD DIGITAL</span>
    <p>Personalice la imagen que acompaña sus firmas. Firma Perú obtiene el nombre del certificado que seleccione.</p>
  </div>

  <section class="ms-panel" aria-labelledby="ms-panel-title">
    <header class="ms-panel-head">
      <div class="ms-panel-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20h16M6 15l9-9 3 3-9 9-4 1zM13 8l3 3"/></svg></div>
      <div><span class="ms-eyebrow">MI SELLO PERSONAL</span><h2 id="ms-panel-title">Imagen para Firma Perú</h2><p>Revise el logo y los datos que acompañarán su firma.</p></div>
    </header>

    <div class="ms-layout">
      <div class="ms-preview" aria-label="Referencia de la firma de Firma Perú">
        <div class="ms-preview-top"><span class="ms-preview-dot"></span><span>REFERENCIA DEL FORMATO</span><span class="ms-preview-format">Firma Perú</span></div>
        <div class="ms-paper">
          <div class="ms-native-stamp">
            <img class="ms-native-logo" :src="preview" alt="Imagen que se enviará a Firma Perú">
            <div class="ms-native-copy">
              <span>Firmado digitalmente por</span>
              <strong>Nombre del certificado seleccionado</strong>
              <span v-if="role.trim()">Cargo: {{ role.trim() }}</span>
              <span>Motivo: {{ reason }}</span>
              <span>Fecha: Se completa al firmar</span>
            </div>
          </div>
        </div>
        <div class="ms-preview-bottom"><span>El nombre real lo incorpora Firma Perú desde el certificado.</span><span>La presentación exacta se confirma en el PDF firmado.</span></div>
      </div>

      <form class="ms-settings" action="/mi-sello" method="post" enctype="multipart/form-data">
        <div class="ms-section-title"><span class="ms-section-number">01</span><div><h3>Imagen del sello</h3><p>Use su imagen o el logo institucional.</p></div></div>
        <label class="ms-upload" :class="{ 'is-dragover': dragover }" for="ms-vue-imagen" @dragenter.prevent="dragover = true" @dragover.prevent="dragover = true" @dragleave.prevent="dragover = false" @drop.prevent="drop">
          <input id="ms-vue-imagen" name="imagen" type="file" accept="image/png,image/jpeg" @change="selectFile">
          <span class="ms-upload-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 16V4m0 0-4 4m4-4 4 4M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3"/></svg></span>
          <span class="ms-upload-copy"><strong>{{ file?.name || (state.hasImage ? 'Cambiar imagen actual' : 'Subir una imagen') }}</strong><small>Arrastre aquí o haga clic para elegir · PNG o JPG, máximo 2 MB</small></span>
        </label>
        <div v-if="file" class="ms-selected"><img :src="preview" alt="Imagen elegida"><span><strong>Imagen lista para guardar</strong><small>Ya aparece en la referencia; guárdela para usarla al firmar.</small></span></div>
        <label v-if="state.hasImage" class="ms-remove"><input v-model="remove" type="checkbox" name="quitar_imagen" value="1" @change="removeImage"><span>Usar el logo institucional en lugar de mi imagen</span></label>

        <div class="ms-divider"></div>
        <div class="ms-section-title"><span class="ms-section-number">02</span><div><h3>Datos de la firma</h3><p>El cargo se envía a Firma Perú; el nombre se toma del certificado.</p></div></div>
        <div class="ms-identity">
          <div><label for="ms-name">Nombre de referencia en su cuenta</label><input id="ms-name" v-model="name" name="nombre" class="input" type="text" minlength="3" maxlength="150" required autocomplete="name"><button v-if="name !== state.entraName" type="button" class="ms-reset" @click="name = state.entraName">Usar nombre de Entra ID</button></div>
          <div><label for="ms-role">Cargo visible</label><input id="ms-role" v-model="role" name="cargo" class="input" type="text" maxlength="150" autocomplete="organization-title"><button v-if="role !== state.entraRole" type="button" class="ms-reset" @click="role = state.entraRole">Usar cargo de Entra ID</button></div>
        </div>
        <label class="ms-reason" for="ms-motivo">Motivo para la vista previa</label>
        <select id="ms-motivo" v-model="reason" class="input ms-select"><option>Soy autor del documento</option><option>Doy V° B°</option><option>En señal de conformidad</option></select>
        <p class="ms-note">El nombre de referencia no altera el nombre que Firma Perú imprime desde el certificado. La imagen y el cargo se aplican en el siguiente intento de firma.</p>
        <div class="ms-actions"><button class="btn" type="submit" data-busy-text="Guardando…">Guardar mi sello</button><a class="btn ghost" href="/firmas">Ir a Por firmar</a></div>
      </form>
    </div>
  </section>
</template>



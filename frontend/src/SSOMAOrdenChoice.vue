<script setup>
import { Bell } from '@lucide/vue';
const selected = defineModel({ type: Boolean, default: false });
</script>

<template>
  <label class="ssoma-order-choice">
    <input v-model="selected" type="checkbox" name="notificar_orden_ssoma" value="1" />
    <span class="ssoma-order-choice__icon" aria-hidden="true"><Bell :size="20" /></span>
    <span><strong>Quiero recibir el aviso de la orden de servicio</strong><small>Se enviará a mi cuenta cuando la orden del expediente sea notificada al proveedor. Esta elección se guarda con mi conformidad como SSOMA.</small></span>
  </label>
</template>

<style scoped>
.ssoma-order-choice { display:flex; align-items:flex-start; gap:12px; margin:18px 0; padding:16px; border:1px solid var(--c-border-strong); border-radius:10px; background:var(--c-surface-2); cursor:pointer; }
.ssoma-order-choice input { flex:none; width:19px; height:19px; margin:3px 0 0; accent-color:var(--c-brand-text); cursor:pointer; }
.ssoma-order-choice input:focus-visible { outline:2px solid var(--c-brand-text); outline-offset:3px; }
.ssoma-order-choice__icon { flex:none; color:var(--c-brand-text); margin-top:2px; }
.ssoma-order-choice strong { display:block; color:var(--c-text); font-size:13px; line-height:1.5; }
.ssoma-order-choice small { display:block; margin-top:4px; color:var(--c-muted); font-size:12px; line-height:1.6; }
@media(max-width:420px) { .ssoma-order-choice { padding:13px; gap:10px; } .ssoma-order-choice__icon { display:none; } }
</style>

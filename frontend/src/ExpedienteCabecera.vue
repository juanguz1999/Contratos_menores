<script setup>
import { Building2, ClipboardList, FolderOpen, Wallet } from '@lucide/vue';

defineProps({ state: { type: Object, required: true } });
</script>

<template>
  <header class="exph-hero" aria-label="Datos principales del expediente">
    <div class="exph-hero__identity"><span class="exph-hero__icon" aria-hidden="true"><FolderOpen :size="25" :stroke-width="1.6" /></span><div><span class="exph-hero__eyebrow">EXPEDIENTE DE CONTRATACIÓN</span><strong class="exph-hero__code">{{ state.code }}</strong></div><span class="status exph-hero__status" :class="state.statusTone">{{ state.statusLabel }}</span></div>
    <h2 class="exph-hero__title">{{ state.title }}</h2>
    <dl class="exph-hero__facts">
      <div><dt><ClipboardList :size="15" aria-hidden="true" />Requerimiento</dt><dd>{{ state.number || 'No disponible' }}</dd></div>
      <div><dt><Building2 :size="15" aria-hidden="true" />Área usuaria</dt><dd>{{ state.area }}</dd></div>
      <div><dt><Wallet :size="15" aria-hidden="true" />Monto de la contratación</dt><dd class="exph-hero__amount">{{ state.amount }}</dd></div>
    </dl>
  </header>
</template>

<style scoped>
.exph-hero { padding: 25px 28px 27px; background: #12354a; color: #fff; }
.exph-hero__identity { display: flex; align-items: center; flex-wrap: wrap; gap: 12px; }
.exph-hero__icon { display: grid; place-items: center; flex: none; width: 45px; height: 49px; border: 1px solid #467085; border-radius: 10px; background: #1c4358; color: #b9e6e1; }
.exph-hero__identity > div { display: grid; gap: 5px; min-width: 0; }
.exph-hero__eyebrow { color: #b9d6e3; font-size: 10px; font-weight: 650; letter-spacing: .08em; }
.exph-hero__code { color: #fff; font-size: 13px; font-weight: 650; overflow-wrap: anywhere; }
.exph-hero .exph-hero__status { margin: 0 0 0 auto; font-size: 12px; line-height: 1.4; }
.exph-hero .exph-hero__title { display: block; max-width: none; margin: 20px 0 23px; color: #fff; font-size: clamp(20px, 2vw, 26px); font-weight: 650; line-height: 1.45; letter-spacing: -.02em; overflow-wrap: anywhere; }
.exph-hero__facts { display: grid; grid-template-columns: minmax(0, .8fr) minmax(0, 1.7fr) minmax(0, 1fr); gap: 18px; margin: 0; padding-top: 18px; border-top: 1px solid #467085; }
.exph-hero__facts > div { display: grid; align-content: start; gap: 8px; min-width: 0; }
.exph-hero__facts > div + div { padding-left: 22px; border-left: 1px solid #467085; }
.exph-hero__facts dt { display: flex; align-items: center; gap: 7px; color: #c4dce7; font-size: 12px; line-height: 1.4; }
.exph-hero__facts svg { flex: none; }
.exph-hero__facts dd { margin: 0; color: #fff; font-size: 14px; font-weight: 600; line-height: 1.5; overflow-wrap: anywhere; }
.exph-hero__facts .exph-hero__amount { font-size: 19px; font-variant-numeric: tabular-nums; }
@media (max-width: 700px) {
  .exph-hero { padding: 22px 20px; }
  .exph-hero__identity { gap: 10px; }
  .exph-hero__identity > div { flex: 1 1 calc(100% - 55px); }
  .exph-hero__eyebrow { font-size: 9px; }
  .exph-hero .exph-hero__status { margin: 5px 0 0; }
  .exph-hero .exph-hero__title { margin: 18px 0 20px; font-size: 20px; }
  .exph-hero__facts { grid-template-columns: minmax(0, 1fr); gap: 17px; }
  .exph-hero__facts > div + div { padding-left: 0; border-left: 0; }
}
</style>

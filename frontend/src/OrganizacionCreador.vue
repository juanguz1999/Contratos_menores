<script setup>
import { UserRound } from '@lucide/vue';

defineProps({ creador: { type: Object, default: () => ({}) }, compact: { type: Boolean, default: false } });
</script>

<template>
  <section class="creator-origin" :class="{ 'creator-origin--compact': compact }" aria-label="Organización del creador">
    <div class="creator-origin__person">
      <span class="creator-origin__icon"><UserRound :size="20" aria-hidden="true" /></span>
      <div><span class="creator-origin__label">Creado por</span><strong>{{ creador.nombre || 'Sin registrar' }}</strong></div>
    </div>
    <dl>
      <div><dt>{{ compact ? 'Gerencia' : 'Gerencia del creador' }}</dt><dd :class="{ 'creator-origin__missing': !creador.gerencia }">{{ creador.gerencia || 'No registrada al crear' }}</dd></div>
      <div><dt>{{ compact ? 'Área' : 'Área del creador' }}</dt><dd :class="{ 'creator-origin__missing': !creador.area }">{{ creador.area || 'No registrada al crear' }}</dd></div>
    </dl>
    <p v-if="!compact">Datos conservados desde la creación.</p>
  </section>
</template>

<style scoped>
.creator-origin--compact { padding:16px !important; border:1px solid var(--c-border) !important; border-radius:10px !important; background:var(--c-surface-2) !important; grid-template-columns:minmax(180px,1.4fr) minmax(0,2fr); }
.creator-origin--compact .creator-origin__label,.creator-origin--compact dt { font-size:11px; margin-bottom:5px; }
.creator-origin--compact strong,.creator-origin--compact dd { font-size:13px; font-weight:600; }
.creator-origin--compact .creator-origin__icon { width:32px; height:32px; border-radius:9px; }
.creator-origin{display:grid;grid-template-columns:minmax(180px,1fr) minmax(0,2fr);gap:10px 24px;width:100%;box-sizing:border-box;padding:18px 20px;background:var(--c-surface);border:1px solid var(--c-border);border-radius:12px;color:var(--c-text);text-align:left}
.creator-origin__person{display:flex;align-items:center;gap:12px;min-width:0}
.creator-origin__person>div{min-width:0}
.creator-origin__icon{display:grid;place-items:center;flex:none;width:38px;height:38px;border-radius:11px;background:var(--success-bg);color:var(--c-brand-text)}
.creator-origin__label,.creator-origin dt{display:block;margin:0 0 5px;font-size:12px;font-weight:500;line-height:1.4;color:var(--c-muted)}
.creator-origin strong,.creator-origin dd{display:block;margin:0;font-size:14px;font-weight:600;line-height:1.5;overflow-wrap:anywhere}
.creator-origin dl{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px;margin:0;align-items:center}
.creator-origin dl>div{min-width:0;padding-left:20px;border-left:1px solid var(--c-border)}
.creator-origin .creator-origin__missing{font-weight:400;color:var(--c-muted)}
.creator-origin p{grid-column:1/-1;margin:0;font-size:12px;line-height:1.5;color:var(--c-muted)}
@media(max-width:680px){.creator-origin{grid-template-columns:1fr;padding:16px;gap:16px}.creator-origin dl{gap:12px;grid-template-columns:1fr}.creator-origin dl>div{padding:0;border:0}.creator-origin p{margin-top:0}}
</style>

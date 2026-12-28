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

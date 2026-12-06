<script setup>
import { MailCheck, Clock3 } from '@lucide/vue';
defineProps({ state: { type: Object, required: true } });
</script>

<template>
  <details class="exp-invitations">
    <summary><span class="exp-invitations__heading"><MailCheck :size="18" /> Historial de invitaciones</span><span class="exp-invitations__count">{{ state.items.length }} {{ state.items.length === 1 ? 'envío' : 'envíos' }}</span></summary>
    <div class="exp-invitations__body">
      <p>Cada invitación y reenvío queda registrado con su destinatario y fecha. El estado de entrega del correo se consulta en Auditoría.</p>
      <ol>
        <li v-for="(item, index) in state.items" :key="index">
          <span class="exp-invitations__type">{{ item.type }}</span>
          <span>{{ item.detail }}</span>
          <time><Clock3 :size="14" /> {{ item.date }}</time>
        </li>
      </ol>
    </div>
  </details>
</template>

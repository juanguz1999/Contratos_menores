<script setup>
import { computed } from 'vue';

const props = defineProps({ state: { type: Object, required: true } });
const page = computed(() => Number(props.state.pagination?.page || 1));
const totalPages = computed(() => Number(props.state.pagination?.total_pages || 1));
const pages = computed(() => {
  const start = Math.max(1, Math.min(page.value - 2, totalPages.value - 4));
  return Array.from({ length: Math.min(5, totalPages.value) }, (_, i) => start + i);
});
function pageUrl(number) {
  const params = new URLSearchParams();
  if (props.state.onlyUnread) params.set('filtro', 'no_leidas');
  if (number > 1) params.set('page', String(number));
  return `/notificaciones${params.size ? `?${params}` : ''}`;
}
</script>

<template>
  <div class="page-header">
    <div class="ntf-filtro" role="group" aria-label="Mostrar">
      <a class="btn sm" :class="{ ghost: state.onlyUnread }" href="/notificaciones" :aria-current="!state.onlyUnread ? 'page' : undefined">Todos</a>
      <a class="btn sm" :class="{ ghost: !state.onlyUnread }" href="/notificaciones?filtro=no_leidas" :aria-current="state.onlyUnread ? 'page' : undefined">No leídos<span v-if="state.unread"> ({{ state.unread }})</span></a>
    </div>
    <div v-if="state.unread" class="page-header-actions"><form method="post" action="/notificaciones/marcar-todas" data-busy-text="Marcando…"><button class="btn ghost sm" type="submit">Marcar todas como leídas</button></form></div>
  </div>
  <section class="card ntf-card" aria-label="Lista de avisos">
    <ul v-if="state.items.length" class="ntf-lista">
      <li v-for="notice in state.items" :key="notice.id" class="ntf-item" :class="{ 'no-leida': !notice.leida }">
        <span class="ntf-punto" :class="notice.tipo" aria-hidden="true"></span>
        <a class="ntf-enlace" :href="notice.abrir">
          <span class="ntf-titulo"><span v-if="!notice.leida" class="sr-only">Sin leer: </span>{{ notice.titulo }}</span>
          <span v-if="notice.mensaje" class="ntf-mensaje clamp-2" :title="notice.mensaje">{{ notice.mensaje }}</span>
          <span class="ntf-hace" :title="notice.fecha">{{ notice.hace }}</span>
        </a>
      </li>
    </ul>
    <div v-else class="empty-state">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><use :href="'/static/vendor/lucide/icons.svg#lucide-bell'" /></svg>
      <template v-if="!state.available"><strong>Los avisos aún no están disponibles</strong><p>El sistema se está actualizando. Mientras tanto, los avisos le siguen llegando por correo.</p></template>
      <template v-else-if="state.onlyUnread"><strong>No tiene avisos sin leer</strong><p>Está al día. Puede revisar los anteriores en «Todos».</p></template>
      <template v-else><strong>Todavía no tiene avisos</strong><p>Aquí aparecerán los avisos que el sistema le envíe, por ejemplo cuando un expediente espere su aprobación.</p></template>
    </div>
  </section>
  <nav v-if="totalPages > 1" class="lt-pag" aria-label="Páginas de avisos">
    <a v-if="page > 1" class="lt-pag-btn" :href="pageUrl(page - 1)" aria-label="Página anterior">‹</a>
    <a v-for="number in pages" :key="number" class="lt-pag-btn" :class="{ active: number === page }" :href="pageUrl(number)" :aria-current="number === page ? 'page' : undefined">{{ number }}</a>
    <a v-if="page < totalPages" class="lt-pag-btn" :href="pageUrl(page + 1)" aria-label="Página siguiente">›</a>
  </nav>
</template>

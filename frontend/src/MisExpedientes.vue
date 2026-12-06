<script setup>
import { computed, ref } from 'vue';

const props = defineProps({ state: { type: Object, required: true } });
const selectedStage = ref(props.state.etapa);
const s = computed(() => props.state);
const title = computed(() => {
  if (s.value.etapa) return s.value.etapaNombre;
  return ({ me_toca: 'Por hacer', en_aprobacion: 'En aprobación', devueltos: 'Devueltos con observaciones', completados: 'Culminados', cancelados: 'Cancelados o rechazados' })[s.value.vista] || (s.value.verCerrados ? 'Todos los expedientes' : 'En curso');
});
const emptyTitle = computed(() => {
  if (s.value.etapa) return `No hay expedientes en ${s.value.etapaNombre}`;
  if (s.value.vista === 'me_toca') return 'No tiene acciones pendientes';
  if (s.value.vista) return 'No hay expedientes en esta categoría';
  if (s.value.totalCerrados) return 'No tiene expedientes en curso';
  return 'Aún no tiene expedientes a su cargo';
});
function applyStage() {
  window.location.assign(selectedStage.value ? `/mis-expedientes?etapa=${encodeURIComponent(selectedStage.value)}` : '/mis-expedientes');
}
</script>

<template>
  <div class="mx-page">
    <div v-if="!s.erpDisponible" class="notice warning" role="status">No se pudo consultar el ERP Spring; el objeto, área y monto pueden aparecer incompletos.</div>
    <header class="mx-hero ds-page-feature"><div class="mx-hero-copy"><span class="mx-kicker">SU BANDEJA DE TRABAJO</span><h2>{{ s.summary.me_toca ? `Tiene ${s.summary.me_toca} expediente${s.summary.me_toca === 1 ? '' : 's'} por atender` : 'Sus expedientes están al día' }}</h2><p>{{ s.summary.me_toca ? 'Empiece por la acción indicada en cada expediente. También puede consultar los que esperan aprobación o ya terminaron.' : 'Consulte los expedientes a su cargo y revise cómo avanzan.' }}</p></div><div class="mx-hero-count" :aria-label="`${s.summary.me_toca} expedientes requieren su acción`"><strong>{{ s.summary.me_toca }}</strong><span>requieren<br>su acción</span></div></header>
    <nav class="mx-filtros" aria-label="Filtrar expedientes">
      <a href="/mis-expedientes?vista=me_toca" class="mx-filtro" :class="{ 'is-active': s.vista === 'me_toca' }" :aria-current="s.vista === 'me_toca' ? 'page' : undefined">Por hacer <b>{{ s.summary.me_toca }}</b></a>
      <a href="/mis-expedientes" class="mx-filtro" :class="{ 'is-active': !s.vista && !s.etapa && !s.verCerrados }" :aria-current="!s.vista && !s.etapa && !s.verCerrados ? 'page' : undefined">En curso <b>{{ s.barra.total - s.totalCerrados }}</b></a>
      <a href="/mis-expedientes?vista=en_aprobacion" class="mx-filtro" :class="{ 'is-active': s.vista === 'en_aprobacion' }" :aria-current="s.vista === 'en_aprobacion' ? 'page' : undefined">En aprobación <b>{{ s.summary.en_aprobacion }}</b></a>
      <a v-if="s.summary.devueltos" href="/mis-expedientes?vista=devueltos" class="mx-filtro mx-filtro-warning" :class="{ 'is-active': s.vista === 'devueltos' }" :aria-current="s.vista === 'devueltos' ? 'page' : undefined">Devueltos <b>{{ s.summary.devueltos }}</b></a>
      <a href="/mis-expedientes?cerrados=true" class="mx-filtro" :class="{ 'is-active': s.verCerrados }" :aria-current="s.verCerrados ? 'page' : undefined">Ver todos <b>{{ s.barra.total }}</b></a>
    </nav>
    <section class="mx-resultados" aria-labelledby="vue-mx-resultados-title"><div class="mx-resultados-head"><div><span class="mx-kicker">EXPEDIENTES A SU CARGO</span><h2 id="vue-mx-resultados-title">{{ title }}</h2></div><div class="mx-resultados-tools"><span class="mx-resultados-count">{{ s.items.length }} expediente{{ s.items.length === 1 ? '' : 's' }}</span><form v-if="s.barra.total" class="mx-etapa-form" @submit.prevent="applyStage"><label class="mx-etapa-filter">Etapa <select v-model="selectedStage" aria-label="Filtrar por etapa"><option value="">Todas las etapas</option><option v-for="stage in s.barra.etapas" :key="stage.clave" :value="stage.clave" :disabled="!stage.cantidad">{{ stage.nombre }} ({{ stage.cantidad }})</option></select></label><button class="btn ghost sm" type="submit">Ver etapa</button></form><a v-if="s.barra.cancelados.cantidad" class="mx-cancelados" href="/mis-expedientes?vista=cancelados">Cancelados o rechazados ({{ s.barra.cancelados.cantidad }})</a></div></div>
      <div v-if="s.items.length" class="mx-list"><article v-for="item in s.items" :key="item.id" class="mx-item" :class="{ 'mx-item-warning': item.devuelto }"><div class="mx-item-main"><div class="mx-item-top"><a :href="`/expedientes/${item.id}`" class="mx-code">{{ item.codigo }}</a><span class="mx-req">Requerimiento {{ item.requisicion }}</span></div><h3>{{ item.erpDisponible ? item.objeto : 'Objeto no disponible' }}</h3><div class="mx-item-bottom"><span v-if="item.area" class="mx-area">{{ item.area }}</span><span class="status" :class="item.estadoColor">{{ item.estadoTexto }}</span><span v-if="item.nivelActual" class="mx-level">Nivel {{ item.nivelActual }} de {{ item.totalNiveles }}</span><a v-if="item.alerta" class="rpt-marca" :class="item.alerta.gravedad" :href="item.alerta.url" :title="item.alerta.detalle">{{ item.alerta.marca || item.alerta.detalle }}</a></div></div><div class="mx-item-next"><span>PRÓXIMO PASO</span><template v-if="['CULMINADO', 'CANCELADO', 'PENDIENTE_APROBACION'].includes(item.estado)"><strong>{{ item.siguientePaso }}</strong><a class="mx-open" :href="`/expedientes/${item.id}`">Ver expediente ↗</a></template><a v-else class="mx-action" :href="item.siguientePasoUrl">{{ item.siguientePaso }} <span aria-hidden="true">→</span></a></div></article></div>
      <div v-else class="mx-empty"><div class="mx-empty-icon" aria-hidden="true">✓</div><h3>{{ emptyTitle }}</h3><p>{{ s.totalCerrados && !s.vista && !s.etapa ? 'Puede consultar los expedientes terminados en «Ver todos».' : !s.barra.total && !s.barra.cancelados.cantidad ? 'Los expedientes que cree o le asignen aparecerán aquí.' : 'Seleccione otro filtro para consultar sus expedientes.' }}</p><a v-if="s.vista || s.etapa" href="/mis-expedientes" class="btn secondary sm">Ver expedientes en curso</a><a v-else-if="!s.barra.total && !s.barra.cancelados.cantidad" href="/requerimientos" class="btn secondary sm">Ir a Requerimientos</a></div>
    </section>
  </div>
</template>

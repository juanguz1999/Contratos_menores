<script setup>
import { computed } from 'vue';
import { ArrowUpRight, Download, FileCheck2, Search } from '@lucide/vue';
import RequerimientosSearch from './RequerimientosSearch.vue';
import RequerimientoItem from './RequerimientoItem.vue';

const props = defineProps({ state: { type: Object, required: true } });
const page = computed(() => props.state.pagination || {});
const currentUrl = `${window.location.pathname}${window.location.search}`;
const pageNumbers = computed(() => {
  const pages = [];
  for (let number = 1; number <= page.value.total_pages; number++) {
    if (number === 1 || number === page.value.total_pages || Math.abs(number - page.value.page) <= 1) pages.push(number);
  }
  return pages;
});
function pageUrl(number) {
  const params = new URLSearchParams(window.location.search);
  params.set('page', String(number));
  return `/requerimientos?${params}`;
}
</script>

<template>
  <div class="rq-page">
    <section class="rq-page__finder" aria-label="Buscar requerimientos">
      <header class="rq-page__intro">
        <span class="rq-page__intro-icon"><Search :size="23" aria-hidden="true" /></span>
        <div><span class="rq-page__eyebrow">DEL PEDIDO AL EXPEDIENTE</span><h2>Encuentre su requerimiento</h2><p>Consulte los pedidos de Spring y continúe con el documento que los respalda.</p></div>
        <small v-if="!state.canCreate">Vista de consulta</small>
      </header>
      <RequerimientosSearch :options="state.filters" />
      <div v-if="state.source === 'erp' && state.canCreate && !state.hasTdr" class="rq-page__notice rq-page__notice--guide" role="status">
        <span class="rq-page__guide-icon"><FileCheck2 :size="19" aria-hidden="true" /></span>
        <div><strong>¿Va a generar un expediente?</strong><p>Necesita un TDR/EETT conforme y la confirmación de los documentos opcionales por el área usuaria.</p></div>
        <a href="/tdr-eett#bandeja">Ir a TDR/EETT <ArrowUpRight :size="15" aria-hidden="true" /></a>
      </div>
    </section>
    <div v-if="state.source === 'error'" class="rq-page__notice" role="alert"><strong>No fue posible consultar el ERP.</strong><p>{{ state.error || 'Revise la conexión con el ERP Spring.' }}</p></div>
    <div v-else-if="state.source !== 'erp'" class="rq-page__notice" role="status"><strong>Integración ERP deshabilitada</strong><p>Contacte a TI para consultar los requerimientos.</p></div>
    <div v-if="state.source === 'erp'" class="rq-page__results">
      <header class="rq-page__results-head"><div><h2><b>{{ page.total_items }}</b> {{ page.total_items === 1 ? 'requerimiento' : 'requerimientos' }}</h2><p v-if="page.total_items">Mostrando {{ page.desde }}–{{ page.hasta }} de {{ page.total_items }} · Año {{ state.filters.year || 'todos' }} · {{ state.filters.incluir_completados ? 'Aprobados y completados' : 'Aprobados' }}</p></div><a v-if="state.exportUrl && page.total_items" class="rq-page__export" :href="state.exportUrl" download><Download :size="15" aria-hidden="true" /> Exportar a Excel</a></header>
      <div v-if="state.items.length" id="requirements-grid" class="rq-page__list"><RequerimientoItem v-for="item in state.items" :key="`${item.compania}-${item.numero}`" :item="item" :can-create="state.canCreate" :return-url="currentUrl" /></div>
      <div v-else class="rq-page__empty"><strong>No hay requerimientos que coincidan con la búsqueda.</strong><p>Pruebe otro año, incluya los completados o cambie los filtros.</p><a href="/requerimientos">Limpiar filtros</a></div>
      <p v-if="page.limite_alcanzado" class="rq-page__limit">El ERP alcanzó el límite de resultados de esta consulta. Use el número o un filtro más específico para encontrar pedidos anteriores.</p>
      <nav v-if="page.total_pages > 1" class="rq-page__pagination" aria-label="Páginas de requerimientos"><a v-if="page.has_prev" :href="pageUrl(page.page - 1)" rel="prev">Anterior</a><template v-for="(number, index) in pageNumbers" :key="number"><span v-if="index && number > pageNumbers[index - 1] + 1" aria-hidden="true">…</span><span v-if="number === page.page" class="current" aria-current="page">{{ number }}</span><a v-else :href="pageUrl(number)">{{ number }}</a></template><a v-if="page.has_next" :href="pageUrl(page.page + 1)" rel="next">Siguiente</a></nav>
    </div>
  </div>
</template>

<style scoped>
.rq-page { display:grid; gap:24px; min-width:0; }
.rq-page__finder {
  min-width:0; border:1px solid var(--c-border); border-radius:16px;
  background:var(--c-surface); box-shadow:none;
}
.rq-page__intro { display:flex; align-items:center; gap:16px; padding:18px 22px; border-radius:15px 15px 0 0; background:#12354a; color:#fff; }
.rq-page__intro>div { flex:1; min-width:0; }
.rq-page__intro-icon { display:grid; place-items:center; flex:none; width:43px; height:47px; border:1px solid #467085; border-radius:10px; background:#1c4358; color:#b9e6e1; }
.rq-page__guide-icon { display:grid; place-items:center; flex:none; border-radius:12px; }
.rq-page__eyebrow { color:#b9d6e3; font-size:10px; font-weight:700; letter-spacing:.09em; }
.rq-page__intro h2 { margin:4px 0 5px; color:#fff; font-size:21px; line-height:1.3; letter-spacing:-.025em; }
.rq-page__intro p { margin:0; color:#dbe8ee; font-size:12px; line-height:1.6; }
.rq-page__results-head p { margin:0; color:var(--c-muted); font-size:12px; line-height:1.6; }
.rq-page__intro small { flex:none; margin-left:auto; padding:8px 11px; border:1px solid #467085; border-radius:8px; background:#1c4358; color:#dbe8ee; font-size:12px; }
.rq-page__notice { padding:17px 20px; border:1px solid var(--c-border); border-radius:12px; background:var(--c-surface); color:var(--c-text); font-size:13px; }
.rq-page__notice p { margin:5px 0 0; color:var(--c-muted); font-size:12px; line-height:1.6; }
.rq-page .rq-page__notice--guide { display:flex; align-items:center; gap:12px; padding:12px 22px; border:0; border-top:1px solid var(--c-border); border-radius:0 0 15px 15px; background:var(--c-surface-2); }
.rq-page__notice--guide strong { font-size:12px; font-weight:650; }
.rq-page__notice--guide p { margin-top:3px; font-size:11px; }
.rq-page__guide-icon { width:32px; height:35px; background:var(--info-bg); color:var(--info-fg); border:0; }
.rq-page__notice a { display:inline-flex; align-items:center; gap:7px; flex:none; margin-left:auto; color:var(--c-link); font-size:12px; font-weight:650; text-decoration:none; }
.rq-page__notice a:hover { text-decoration:underline; }
.rq-page__results { display:grid; gap:16px; min-width:0; }
.rq-page__results-head { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:14px; padding:4px 0; }
.rq-page__results-head h2 { margin:0 0 5px; color:var(--c-text); font-size:17px; font-weight:500; }
.rq-page__results-head h2 b { font-size:24px; font-weight:700; letter-spacing:-.03em; }
.rq-page__export { display:inline-flex; align-items:center; gap:7px; flex:none; padding:10px 13px; border:1px solid var(--c-border); border-radius:9px; background:var(--c-surface); color:var(--c-link); font-size:12px; font-weight:650; text-decoration:none; }
.rq-page__list { display:grid; gap:13px; min-width:0; }
.rq-page__empty { padding:30px; border:1px solid var(--c-border); border-radius:12px; background:var(--c-surface); text-align:center; }
.rq-page__empty p { color:var(--c-muted); font-size:13px; }
.rq-page__limit { padding:10px 12px; border-radius:8px; background:var(--c-surface-2); color:var(--c-muted); font-size:12px; }
.rq-page__pagination { display:flex; justify-content:center; align-items:center; flex-wrap:wrap; gap:6px; padding:10px; }
.rq-page__pagination a,.rq-page__pagination .current { display:grid; place-items:center; min-width:36px; min-height:36px; padding:6px 9px; border:1px solid var(--c-border); border-radius:7px; color:var(--c-link); font-size:12px; text-decoration:none; }
.rq-page__pagination .current { border-color:var(--success-fg); background:var(--success-bg); color:var(--success-fg); font-weight:700; }
.rq-page__pagination a:hover,.rq-page__export:hover { background:var(--c-surface-2); }
@media(max-width:600px) {
  .rq-page { gap:18px; }
  .rq-page__intro { padding:18px 16px; gap:12px; flex-wrap:wrap; }
  .rq-page__intro-icon { width:43px; height:49px; }
  .rq-page__intro>div { flex:1 1 calc(100% - 55px); }
  .rq-page__intro h2 { font-size:19px; }
  .rq-page__intro small { margin:0; }
  .rq-page__notice { padding:16px; }
  .rq-page .rq-page__notice--guide { flex-wrap:wrap; gap:10px; padding:12px 16px; }
  .rq-page__notice--guide>div { flex:1; min-width:170px; }
  .rq-page__notice a { margin:0 0 0 42px; }
  .rq-page__results-head { align-items:start; }
}
</style>

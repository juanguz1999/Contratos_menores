<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue';

const props = defineProps({ state: { type: Object, required: true } });
const tab = ref('revision-tdr');
const filters = ref({ ...props.state.filters });
const hasFilters = computed(() => Object.values(props.state.filters).some(Boolean));
const page = props.state.pagination;
const visiblePages = computed(() => {
  const pages = [];
  for (let n = 1; n <= page.total_pages; n++) {
    if (n === 1 || n === page.total_pages || Math.abs(n - page.page) <= 1) pages.push(n);
  }
  return pages;
});
function pageUrl(number) {
  const params = new URLSearchParams({ ...props.state.filters, page: String(number) });
  return `?${params}#asignacion-expedientes`;
}
function selectTab(name, updateUrl = true) {
  tab.value = name;
  if (updateUrl) history.replaceState(null, '', `#${name}`);
}
function tabFromUrl() {
  return location.hash === '#asignacion-expedientes' || location.hash.startsWith('#exp-') ||
    (location.search && location.hash !== '#revision-tdr') ||
    (!props.state.tdr.length && props.state.stats.total && location.hash !== '#revision-tdr')
    ? 'asignacion-expedientes' : 'revision-tdr';
}
function onHashChange() { selectTab(tabFromUrl(), false); }
function onTabKey(event, index) {
  if (!['ArrowRight', 'ArrowLeft'].includes(event.key)) return;
  event.preventDefault();
  const next = (index + 1) % 2;
  selectTab(next ? 'asignacion-expedientes' : 'revision-tdr');
  document.getElementById(next ? 'tab-asignacion-expedientes' : 'tab-revision-tdr')?.focus();
}
function confirmAction(event, message) {
  if (!window.confirm(message)) event.preventDefault();
}
onMounted(() => { selectTab(tabFromUrl(), false); window.addEventListener('hashchange', onHashChange); });
onUnmounted(() => window.removeEventListener('hashchange', onHashChange));
</script>

<template>
  <header class="asig-hero ds-page-feature"><div><span class="asig-kicker">GESTIÓN DE RESPONSABLES</span><h2>Asigne a cada documento la persona que continuará el trámite</h2><p>Primero elija quién revisa el TDR/EETT. Después asigne al analista responsable del expediente. Son tareas distintas.</p></div><a class="btn secondary sm" href="/admin/usuarios">Usuarios y roles</a></header>
  <nav class="asig-secciones" aria-label="Tipo de asignación" role="tablist">
    <button id="tab-revision-tdr" type="button" role="tab" aria-controls="revision-tdr" :aria-selected="tab === 'revision-tdr'" :tabindex="tab === 'revision-tdr' ? 0 : -1" @click="selectTab('revision-tdr')" @keydown="onTabKey($event, 0)"><span class="asig-tab-num">01</span><span class="asig-tab-copy"><strong>Revisión de TDR/EETT</strong><small>Quién revisa el documento técnico</small></span><b class="asig-tab-count">{{ state.tdr.length }}</b></button>
    <button id="tab-asignacion-expedientes" type="button" role="tab" aria-controls="asignacion-expedientes" :aria-selected="tab === 'asignacion-expedientes'" :tabindex="tab === 'asignacion-expedientes' ? 0 : -1" @click="selectTab('asignacion-expedientes')" @keydown="onTabKey($event, 1)"><span class="asig-tab-num">02</span><span class="asig-tab-copy"><strong>Gestión de expedientes</strong><small>Quién lleva la contratación</small></span><b class="asig-tab-count" :class="{ attention: state.stats.unassigned }">{{ state.stats.unassigned }} sin asignar</b></button>
  </nav>

  <div v-show="tab === 'revision-tdr'" id="revision-tdr" class="asig-panel" role="tabpanel" aria-labelledby="tab-revision-tdr">
    <div class="asig-bloque"><span class="eyebrow">Documentos técnicos · TDR y EETT</span><h2>Analista revisor de TDR/EETT</h2><p>Esta asignación corresponde a la revisión del documento antes de su firma.</p></div>
    <section class="card lt-tabla-card"><div class="lt-tabla-bar"><h3 class="lt-h3">TDR/EETT pendientes de revisión</h3></div><p class="hint-text" style="padding:0 16px">Seleccione al analista de compras que atenderá la revisión. Las conformidades registradas se conservan.</p>
      <div v-if="state.tdr.length" class="table-responsive table-cards"><table class="data-table"><thead><tr><th>Documento</th><th>Estado</th><th>Analista revisor</th><th>Asignación</th></tr></thead><tbody><tr v-for="item in state.tdr" :key="item.id"><td data-label="Documento"><a class="t-code" :href="`/tdr-eett/${item.id}`">{{ item.code }}</a><small class="lt-muted">{{ item.title }}</small><small class="lt-muted">Elaborado por: {{ item.author }}</small></td><td data-label="Estado"><span class="status" :class="item.statusClass">{{ item.status }}</span></td><td data-label="Analista revisor">{{ item.reviewer }}</td><td data-label="Asignación"><form v-if="item.canAssign" class="admin-inline-form asig-form" :action="`/admin/tdr-eett/${item.id}/asignar-analista`" method="post"><select name="analista_id" :aria-label="`Analista para ${item.code}`" :value="item.reviewerId || ''" required><option value="">Seleccione analista</option><option v-for="person in state.analysts.filter(a => a.id !== item.authorId)" :key="person.id" :value="person.id">{{ person.name }} · {{ person.email }}</option></select><small class="lt-muted">Quien elaboró el TDR/EETT no puede revisarlo.</small><input name="motivo" type="text" maxlength="500" placeholder="Motivo al reasignar" :aria-label="`Motivo para ${item.code}`"><button class="btn sm" type="submit">{{ item.reviewerId ? 'Reasignar' : 'Asignar' }}</button></form><span v-else class="lt-muted">Sin paso pendiente de Analista de compras</span></td></tr></tbody></table></div>
      <div v-else class="asig-empty"><span class="asig-empty-icon" aria-hidden="true">✓</span><strong>No hay TDR/EETT esperando revisor</strong><p>Cuando un documento técnico llegue a revisión, aparecerá aquí.</p><button v-if="state.stats.unassigned" type="button" class="btn secondary sm" @click="selectTab('asignacion-expedientes')">Ir a {{ state.stats.unassigned }} expediente{{ state.stats.unassigned === 1 ? '' : 's' }} sin asignar</button></div>
    </section>
  </div>

  <div v-show="tab === 'asignacion-expedientes'" id="asignacion-expedientes" class="asig-panel" role="tabpanel" aria-labelledby="tab-asignacion-expedientes">
    <div class="asig-bloque"><span class="eyebrow">Contratación · Expedientes</span><h2>Analista responsable del expediente</h2><p>Esta asignación corresponde a la gestión del expediente después de vincular el TDR/EETT.</p></div>
    <div class="kpi-grid lt-kpis"><div class="kpi"><strong class="kpi-value">{{ state.stats.total }}</strong><span class="kpi-label">Total de expedientes</span></div><a class="kpi kpi-enlace" href="/admin/asignaciones?analista_id=none#asignacion-expedientes"><strong class="kpi-value">{{ state.stats.unassigned }}</strong><span class="kpi-label">Sin asignar · Ver</span></a><div class="kpi"><strong class="kpi-value">{{ state.stats.assigned }}</strong><span class="kpi-label">Asignados</span></div><div class="kpi"><strong class="kpi-value">{{ state.stats.activeAnalysts }}</strong><span class="kpi-label">Analistas activos</span></div><div class="kpi"><strong class="kpi-value">{{ state.stats.avgLoad }}</strong><span class="kpi-label">Carga promedio</span></div></div>
    <section v-if="state.workload.length" class="card lt-tabla-card"><div class="lt-tabla-bar"><h3 class="lt-h3">Expedientes por analista</h3></div><div class="table-responsive table-cards"><table class="data-table"><thead><tr><th>Analista</th><th>Correo</th><th>Expedientes asignados</th></tr></thead><tbody><tr v-for="person in state.workload" :key="person.email"><td data-label="Analista">{{ person.name }}</td><td data-label="Correo">{{ person.email }}</td><td data-label="Expedientes asignados">{{ person.count }}<div class="workload-bar-track" aria-hidden="true"><div class="workload-bar-fill" :style="{ width: `${state.stats.assigned ? person.count / state.stats.assigned * 100 : 0}%` }"></div></div></td></tr></tbody></table></div></section>
    <form method="get" class="lt-filtros" aria-label="Filtros de asignaciones"><div class="lt-campo lt-campo-buscar"><label for="filter-q">Buscar</label><input id="filter-q" v-model="filters.q" type="search" name="q" placeholder="Código de expediente o requerimiento"></div><div class="lt-campo lt-campo-lg"><label for="filter-estado">Estado</label><select id="filter-estado" v-model="filters.estado" name="estado"><option value="">Todos los estados</option><option v-for="status in state.statuses" :key="status.value" :value="status.value">{{ status.label }}</option></select></div><div class="lt-campo lt-campo-lg"><label for="filter-analista">Analista</label><select id="filter-analista" v-model="filters.analista_id" name="analista_id"><option value="">Todos los analistas</option><option value="none">Solo sin asignar</option><option v-for="person in state.analysts" :key="person.id" :value="String(person.id)">{{ person.name }}</option></select></div><div class="lt-filtros-acc"><button class="btn" type="submit">Filtrar</button><a v-if="hasFilters" class="btn ghost" href="/admin/asignaciones#asignacion-expedientes">Limpiar</a></div></form>
    <section class="card lt-tabla-card"><div v-if="state.cases.length" class="table-responsive table-cards"><table class="data-table"><thead><tr><th>Expediente</th><th>Requerimiento</th><th>Estado</th><th>Analista actual</th><th>Asignación</th></tr></thead><tbody><tr v-for="item in state.cases" :id="`exp-${item.id}`" :key="item.id"><td data-label="Expediente"><a class="t-code" :href="`/expedientes/${item.id}`">{{ item.code }}</a></td><td data-label="Requerimiento">{{ item.requisition }}</td><td data-label="Estado"><span class="status" :class="item.statusClass">{{ item.status }}</span></td><td data-label="Analista actual"><template v-if="item.analystId"><span class="lt-strong">{{ item.analyst }}</span><small class="lt-muted">{{ item.analystEmail }}</small></template><span v-else class="status warning">Sin asignar</span></td><td data-label="Asignación"><span v-if="item.closed" class="status-text">Expediente cerrado</span><form v-else class="admin-inline-form asig-form" :action="`/admin/expedientes/${item.id}/asignar`" method="post"><input type="hidden" name="volver" :value="state.returnUrl"><select name="analista_id" :value="item.analystId || ''" required :aria-label="`Analista para ${item.code}`"><option value="">Seleccionar analista</option><option v-for="person in state.analysts" :key="person.id" :value="person.id">{{ person.name }} · {{ person.email }}</option></select><div class="asig-acciones"><input class="motivo-input" type="text" name="motivo" :required="!!item.analystId" :placeholder="item.analystId ? 'Motivo (obligatorio al reasignar o retirar)' : 'Motivo (opcional)'" :aria-label="`Motivo para ${item.code}`"><button class="btn sm" type="submit" data-busy-text="Guardando…" @click="confirmAction($event, `¿Confirma ${item.analystId ? 'reasignar' : 'asignar'} el expediente ${item.code}?`)">{{ item.analystId ? 'Reasignar' : 'Asignar' }}</button><button v-if="item.analystId" class="btn danger ghost sm" type="submit" :formaction="`/admin/expedientes/${item.id}/retirar-analista`" data-busy-text="Retirando…" @click="confirmAction($event, `¿Confirma retirar al analista del expediente ${item.code}?`)">Retirar</button></div></form></td></tr></tbody></table></div><div v-else class="empty-state"><strong>No hay expedientes que coincidan con los filtros</strong><p>Ajuste los criterios o <a href="/admin/asignaciones">limpie los filtros</a>.</p></div>
      <nav v-if="page.total_pages > 1" class="lt-pag lt-pag-bottom" aria-label="Paginación"><p class="lt-pag-info">Mostrando <b>{{ (page.page - 1) * page.per_page + 1 }}–{{ Math.min(page.page * page.per_page, page.total_items) }}</b> de <b>{{ page.total_items }}</b> expedientes</p><div class="lt-pag-ctrl"><a v-if="page.has_prev" class="lt-pag-btn" :href="pageUrl(page.page - 1)" rel="prev" aria-label="Página anterior">‹</a><template v-for="(number, index) in visiblePages" :key="number"><span v-if="index && number > visiblePages[index - 1] + 1" class="lt-pag-gap">…</span><span v-if="number === page.page" class="lt-pag-btn current" aria-current="page">{{ number }}</span><a v-else class="lt-pag-btn" :href="pageUrl(number)">{{ number }}</a></template><a v-if="page.has_next" class="lt-pag-btn" :href="pageUrl(page.page + 1)" rel="next" aria-label="Página siguiente">›</a></div></nav>
    </section>
  </div>
</template>


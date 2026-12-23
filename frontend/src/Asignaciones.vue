<script setup>
import { UserRoundPlus, FolderOpen, UsersRound } from '@lucide/vue';
import './asignaciones.css';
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
  <header class="asig-hero asig-hero-compact"><span class="asig-hero-icon"><UserRoundPlus :size="26" aria-hidden="true" /></span><div><span class="asig-kicker">RESPONSABLES</span><h2>{{ tab === 'asignacion-expedientes' ? 'Asigne el analista del expediente' : 'Asigne al revisor del documento' }}</h2><p>{{ tab === 'asignacion-expedientes' ? 'Seleccione quién gestionará la contratación.' : 'Seleccione quién atenderá la revisión del TDR/EETT.' }}</p></div><a class="btn ghost sm" href="/admin/usuarios"><UsersRound :size="16" aria-hidden="true" />Usuarios y roles</a></header>
  <nav class="asig-secciones" aria-label="Tipo de asignación" role="tablist">
    <button id="tab-revision-tdr" type="button" role="tab" aria-controls="revision-tdr" :aria-selected="tab === 'revision-tdr'" :tabindex="tab === 'revision-tdr' ? 0 : -1" @click="selectTab('revision-tdr')" @keydown="onTabKey($event, 0)"><span class="asig-tab-num">01</span><span class="asig-tab-copy"><strong>Revisión de TDR/EETT</strong><small>Quién revisa el documento técnico</small></span><b class="asig-tab-count">{{ state.tdr.length }}</b></button>
    <button id="tab-asignacion-expedientes" type="button" role="tab" aria-controls="asignacion-expedientes" :aria-selected="tab === 'asignacion-expedientes'" :tabindex="tab === 'asignacion-expedientes' ? 0 : -1" @click="selectTab('asignacion-expedientes')" @keydown="onTabKey($event, 1)"><span class="asig-tab-num">02</span><span class="asig-tab-copy"><strong>Gestión de expedientes</strong><small>Quién lleva la contratación</small></span><b class="asig-tab-count" :class="{ attention: state.stats.unassigned }">{{ state.stats.unassigned }} sin asignar</b></button>
  </nav>

  <div v-show="tab === 'revision-tdr'" id="revision-tdr" class="asig-panel" role="tabpanel" aria-labelledby="tab-revision-tdr">
    <section class="card lt-tabla-card asig-revisores-card" :class="{ 'sin-pendientes': !state.tdr.length }"><div v-if="state.tdr.length" class="asig-revisores-cab"><div><h3>Documentos pendientes</h3><p>Seleccione al revisor. Las conformidades registradas se conservan.</p></div><span>{{ state.tdr.length }} pendientes</span></div>
      <div v-if="state.tdr.length" class="table-responsive table-cards"><table class="data-table"><thead><tr><th>Documento</th><th>Estado</th><th>Analista revisor</th><th>Asignación</th></tr></thead><tbody><tr v-for="item in state.tdr" :key="item.id"><td data-label="Documento"><a class="t-code" :href="`/tdr-eett/${item.id}`">{{ item.code }}</a><small class="lt-muted">{{ item.title }}</small><small class="lt-muted">Elaborado por: {{ item.author }}</small></td><td data-label="Estado"><span class="status" :class="item.statusClass">{{ item.status }}</span></td><td data-label="Analista revisor">{{ item.reviewer }}</td><td data-label="Asignación"><form v-if="item.canAssign" class="admin-inline-form asig-form" :action="`/admin/tdr-eett/${item.id}/asignar-analista`" method="post"><select name="analista_id" :aria-label="`Analista para ${item.code}`" :value="item.reviewerId || ''" required><option value="">Seleccione analista</option><option v-for="person in state.analysts.filter(a => a.id !== item.authorId)" :key="person.id" :value="person.id">{{ person.name }} · {{ person.email }}</option></select><small class="lt-muted">Quien elaboró el TDR/EETT no puede revisarlo.</small><input name="motivo" type="text" maxlength="500" placeholder="Motivo al reasignar" :aria-label="`Motivo para ${item.code}`"><button class="btn sm" type="submit">{{ item.reviewerId ? 'Reasignar' : 'Asignar' }}</button></form><span v-else class="lt-muted">Sin paso pendiente de Analista de compras</span></td></tr></tbody></table></div>
      <div v-else class="asig-revision-vacia"><span class="asig-revision-vacia-icono" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-4"/><path d="m9 11 3 3L22 4"/></svg></span><div><span class="asig-revision-vacia-etiqueta">AL DÍA</span><strong>No hay documentos pendientes de asignación</strong><p>Los TDR/EETT que requieran un revisor aparecerán aquí.</p></div></div>
      <div v-if="!state.tdr.length && state.stats.unassigned" class="asig-pendiente-enlace"><span class="asig-pendiente-enlace-icono"><FolderOpen :size="20" aria-hidden="true" /></span><div><strong>{{ state.stats.unassigned }} expediente{{ state.stats.unassigned === 1 ? '' : 's' }} sin responsable</strong><p>Puede continuar con la asignación del analista.</p></div><button type="button" class="btn" @click="selectTab('asignacion-expedientes')">Asignar analista<span aria-hidden="true">→</span></button></div>
    </section>
  </div>

  <div v-show="tab === 'asignacion-expedientes'" id="asignacion-expedientes" class="asig-panel" role="tabpanel" aria-labelledby="tab-asignacion-expedientes">
    <section class="asig-carga asig-default"><div class="asig-default-cab"><UserRoundPlus :size="18" aria-hidden="true" /><strong>Analista por defecto</strong></div><p v-if="!state.defaultAnalyst" class="asig-default-aviso" role="status">La configuración no está disponible: el servidor debe cargar la versión actualizada. No se ha modificado ninguna asignación.</p><template v-else><div class="asig-default-estado"><span>{{ state.defaultAnalyst.id ? (state.defaultAnalyst.available ? 'Configurado' : 'Requiere actualizarse') : 'Asignación manual' }}</span></div><form class="asig-default-form" action="/admin/asignaciones/analista-predeterminado" method="post"><input type="hidden" name="version" :value="state.defaultAnalyst.version"><div><label for="analista-default">Responsable de expedientes nuevos</label><select id="analista-default" name="analista_id" :value="state.defaultAnalyst.id || ''"><option value="">Sin analista por defecto</option><option v-if="state.defaultAnalyst.id && !state.defaultAnalyst.available" :value="state.defaultAnalyst.id" disabled>Analista no disponible</option><option v-for="person in state.analysts" :key="person.id" :value="person.id">{{ person.name }}</option></select><small>Se aplica a expedientes nuevos sin responsable. Las asignaciones existentes se conservan.</small></div><button class="btn" type="submit">Guardar preferencia</button></form></template></section>
    <div class="asig-resumen">
      <a class="asig-metrica pendiente" href="/admin/asignaciones?analista_id=none#asignacion-expedientes"><span>Sin asignar</span><strong>{{ state.stats.unassigned }}</strong><small>Esperan responsable</small></a>
      <div class="asig-metrica"><span>Asignados</span><strong>{{ state.stats.assigned }}</strong><small>Expedientes con responsable</small></div>
      <div class="asig-metrica analistas"><span>Analistas disponibles</span><strong>{{ state.stats.activeAnalysts }}</strong><small>Usuarios activos</small></div>
    </div>
    <form method="get" class="lt-filtros" aria-label="Filtros de asignaciones"><div class="lt-campo lt-campo-buscar"><label for="filter-q">Buscar</label><input id="filter-q" v-model="filters.q" type="search" name="q" placeholder="Código de expediente o requerimiento"></div><div class="lt-campo lt-campo-lg"><label for="filter-estado">Estado</label><select id="filter-estado" v-model="filters.estado" name="estado"><option value="">Todos los estados</option><option v-for="status in state.statuses" :key="status.value" :value="status.value">{{ status.label }}</option></select></div><div class="lt-campo lt-campo-lg"><label for="filter-analista">Analista</label><select id="filter-analista" v-model="filters.analista_id" name="analista_id"><option value="">Todos los analistas</option><option value="none">Solo sin asignar</option><option v-for="person in state.analysts" :key="person.id" :value="String(person.id)">{{ person.name }}</option></select></div><div class="lt-filtros-acc"><button class="btn" type="submit">Filtrar</button><a v-if="hasFilters" class="btn ghost" href="/admin/asignaciones#asignacion-expedientes">Limpiar</a></div></form>
    <section class="asig-expedientes">
      <div v-if="state.cases.length" class="asig-expedientes-lista">
        <article v-for="item in state.cases" :id="`exp-${item.id}`" :key="item.id" class="asig-expediente">
          <div class="asig-expediente-info"><div class="asig-expediente-codigo"><span class="asig-expediente-icon"><FolderOpen :size="22" aria-hidden="true" /></span><div><small>Expediente</small><a class="t-code" :href="`/expedientes/${item.id}`">{{ item.code }}</a></div><span class="status" :class="item.statusClass">{{ item.status }}</span></div>
            <dl class="asig-expediente-datos"><div><dt>Requerimiento</dt><dd>{{ item.requisition }}</dd></div><div><dt>Responsable actual</dt><dd v-if="item.analystId">{{ item.analyst }}<small>{{ item.analystEmail }}</small></dd><dd v-else class="asig-sin-responsable">Sin asignar</dd></div></dl>
          </div>
          <div class="asig-expediente-asignar"><span v-if="item.closed" class="status-text">Expediente cerrado</span>
            <form v-else class="asig-expediente-form" :action="`/admin/expedientes/${item.id}/asignar`" method="post">
              <input type="hidden" name="volver" :value="state.returnUrl">
              <label :for="`analista-exp-${item.id}`">{{ item.analystId ? 'Cambiar responsable' : 'Asignar responsable' }}</label>
              <select :id="`analista-exp-${item.id}`" name="analista_id" :value="item.analystId || ''" required :aria-label="`Analista para ${item.code}`"><option value="">Seleccionar analista</option><option v-for="person in state.analysts" :key="person.id" :value="person.id">{{ person.name }} · {{ person.email }}</option></select>
              <input v-if="item.analystId" type="text" name="motivo" required maxlength="500" placeholder="Motivo de la reasignación" :aria-label="`Motivo para ${item.code}`">
              <div v-else class="asig-motivo"><label :for="`motivo-exp-${item.id}`">Motivo <span>(opcional)</span></label><input :id="`motivo-exp-${item.id}`" name="motivo" type="text" maxlength="500" placeholder="Escriba un motivo" :aria-label="`Motivo para ${item.code}`"></div>
              <div class="asig-expediente-botones"><button class="btn" type="submit" data-busy-text="Guardando…" @click="confirmAction($event, `¿Confirma ${item.analystId ? 'reasignar' : 'asignar'} el expediente ${item.code}?`)"><UserRoundPlus :size="16" aria-hidden="true" />{{ item.analystId ? 'Reasignar' : 'Asignar analista' }}</button><button v-if="item.analystId" class="btn danger ghost sm" type="submit" :formaction="`/admin/expedientes/${item.id}/retirar-analista`" data-busy-text="Retirando…" @click="confirmAction($event, `¿Confirma retirar al analista del expediente ${item.code}?`)">Retirar</button></div>
            </form>
          </div>
        </article>
      </div>
      <div v-else class="empty-state"><strong>No hay expedientes que coincidan con los filtros</strong><p>Ajuste los criterios o <a href="/admin/asignaciones">limpie los filtros</a>.</p></div>
      <nav v-if="page.total_pages > 1" class="lt-pag lt-pag-bottom" aria-label="Paginación"><p class="lt-pag-info">Mostrando <b>{{ (page.page - 1) * page.per_page + 1 }}–{{ Math.min(page.page * page.per_page, page.total_items) }}</b> de <b>{{ page.total_items }}</b> expedientes</p><div class="lt-pag-ctrl"><a v-if="page.has_prev" class="lt-pag-btn" :href="pageUrl(page.page - 1)" rel="prev" aria-label="Página anterior">‹</a><template v-for="(number, index) in visiblePages" :key="number"><span v-if="index && number > visiblePages[index - 1] + 1" class="lt-pag-gap">…</span><span v-if="number === page.page" class="lt-pag-btn current" aria-current="page">{{ number }}</span><a v-else class="lt-pag-btn" :href="pageUrl(number)">{{ number }}</a></template><a v-if="page.has_next" class="lt-pag-btn" :href="pageUrl(page.page + 1)" rel="next" aria-label="Página siguiente">›</a></div></nav>
    </section>
    <details v-if="state.workload.length" class="asig-carga"><summary><UsersRound :size="18" aria-hidden="true" />Carga de los analistas<span>{{ state.stats.activeAnalysts }} activos</span></summary><div class="asig-carga-lista"><article v-for="person in state.workload" :key="person.email"><strong>{{ person.name }}</strong><small>{{ person.email }}</small><b>{{ person.count }} expedientes</b></article></div></details>
  </div>
</template>


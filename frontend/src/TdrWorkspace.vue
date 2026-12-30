<script setup>
import { computed } from 'vue';
import Button from 'primevue/button';
import { ArrowRight, Check, FilePlus2, FileText, FileUp, Inbox, PenLine, Search, SlidersHorizontal, X } from '@lucide/vue';
import TdrListas from './TdrListas.vue';
import { documentQuery, documentStatuses, useTdrWorkspace } from './tdrWorkspace';

const props = defineProps({ state: { type: Object, required: true } });
const s = props.state;
const { lists, tabs, panel, filters, items, message, queueTotal, selectPanel, search, clear, removed } = useTdrWorkspace(s);
const title = computed(() => tabs.find(tab => tab.key === panel.value)?.label);
const total = computed(() => panel.value === 'bandeja' ? queueTotal.value : lists[panel.value].length);
const filtered = computed(() => Object.values(filters.value).some(Boolean));
const pages = computed(() => Array.from({ length: s.pagination.total_pages || 0 }, (_, i) => i + 1)
  .filter(n => n === 1 || n === s.pagination.total_pages || Math.abs(n - s.pagination.page) <= 1));
const description = computed(() => ({ mis: 'Sus borradores y documentos enviados, con su estado actual.',
  bandeja: 'Consulte el estado de todos los TDR/EETT, incluidos los vinculados a un expediente.',
  firmar: 'Revise y firme los documentos que requieren su intervención.' })[panel.value]);
function tabCount(key) { return key === 'bandeja' ? queueTotal.value : lists[key].length; }
</script>

<template>
  <div id="documentos-tdr" class="tw-workspace">
    <section v-if="s.canUpload" class="tw-create" aria-label="Crear un documento técnico">
      <div class="tw-create__icon" aria-hidden="true"><FilePlus2 :size="25" :stroke-width="1.6" /></div>
      <div class="tw-create__copy"><h2>Prepare su próximo documento</h2><p>Complete un TDR o EETT en línea, o adjunte uno que ya tenga preparado.</p></div>
      <div class="tw-create__actions">
        <Button as="a" href="/tdr-eett/subir" data-tour="td-adjuntar"><FileUp :size="17" aria-hidden="true" />Subir PDF</Button>
        <Button as="a" href="/tdr-eett/nuevo"><FilePlus2 :size="17" aria-hidden="true" />Elaborar TDR/EETT</Button>
      </div>
    </section>

    <div class="tw-summary" aria-label="Resumen de documentos">
      <button v-if="s.canUpload || lists.mis.length" type="button" class="tw-stat" @click="selectPanel('mis')">
        <span class="tw-stat__icon"><FileText :size="19" aria-hidden="true" /></span><span>Mis documentos<strong>{{ lists.mis.length }}</strong></span><ArrowRight :size="15" aria-hidden="true" />
      </button>
      <button v-if="s.showQueue" type="button" class="tw-stat" @click="selectPanel('bandeja')">
        <span class="tw-stat__icon tw-stat__icon--review"><Inbox :size="19" aria-hidden="true" /></span><span>Pendientes de revisión<strong>{{ s.summary.pendientes || 0 }}</strong></span><ArrowRight :size="15" aria-hidden="true" />
      </button>
      <button type="button" class="tw-stat" :disabled="!lists.firmar.length" @click="selectPanel('firmar')">
        <span class="tw-stat__icon tw-stat__icon--sign"><PenLine :size="19" aria-hidden="true" /></span><span>Esperan mi firma<strong>{{ lists.firmar.length }}</strong></span><ArrowRight v-if="lists.firmar.length" :size="15" aria-hidden="true" />
      </button>
    </div>

    <p v-if="message" class="tw-notice" role="status"><Check :size="18" aria-hidden="true" />{{ message }}<button type="button" aria-label="Cerrar aviso" @click="message = ''"><X :size="16" /></button></p>
    <section class="tw-library" aria-label="Documentos técnicos">
      <nav class="tw-tabs" aria-label="Secciones de documentos">
        <button v-for="tab in tabs" :key="tab.key" type="button" :aria-current="panel === tab.key ? 'page' : undefined" aria-controls="tw-documents" @click="selectPanel(tab.key)">
          {{ tab.label }}<span>{{ tabCount(tab.key) }}</span>
        </button>
      </nav>
      <div id="tw-documents">
        <header class="tw-library__heading"><div><h2>{{ title }}</h2><p>{{ description }}</p></div><span class="tw-library__count" aria-live="polite">{{ items.length }}{{ panel !== 'bandeja' && filtered ? ` de ${total}` : '' }} {{ items.length === 1 ? 'documento' : 'documentos' }}</span></header>
        <form class="tw-filters" role="search" aria-label="Buscar documentos" @submit.prevent="search">
          <label class="tw-search"><Search :size="18" aria-hidden="true" /><span class="tw-sr-only">Buscar documentos</span><input v-model="filters.q" type="search" placeholder="Buscar por código, título o área…" /></label>
          <label class="tw-select"><span class="tw-sr-only">Tipo de documento</span><select v-model="filters.tipo"><option value="">Todos los tipos</option><option v-for="type in s.types" :key="type" :value="type">{{ type }}</option></select></label>
          <label class="tw-select"><SlidersHorizontal :size="15" aria-hidden="true" /><span class="tw-sr-only">Estado del documento</span><select v-model="filters.estado"><option v-for="status in documentStatuses" :key="status.value" :value="status.value">{{ status.label }}</option></select></label>
          <Button v-if="panel === 'bandeja'" type="submit" severity="secondary" outlined label="Buscar" />
          <button v-if="filtered" type="button" class="tw-clear" @click="clear"><X :size="14" aria-hidden="true" />Limpiar</button>
        </form>
        <TdrListas v-if="items.length" :items="items" :own="panel === 'mis'" @deleted="removed" />
        <div v-else class="tw-empty"><span><Search v-if="filtered" :size="28" aria-hidden="true" /><FileText v-else :size="28" aria-hidden="true" /></span><h3>{{ filtered ? 'No encontramos documentos' : 'Todavía no hay documentos aquí' }}</h3><p>{{ filtered ? 'Pruebe con otro texto o quite los filtros para ver más resultados.' : 'Sus documentos aparecerán en esta sección cuando estén disponibles.' }}</p><Button v-if="filtered" type="button" severity="secondary" outlined label="Limpiar filtros" @click="clear" /><Button v-else-if="s.canUpload && panel === 'mis'" as="a" href="/tdr-eett/nuevo" label="Elaborar mi primer documento" /></div>
        <nav v-if="panel === 'bandeja' && s.pagination.total_pages > 1" class="tw-pagination" aria-label="Paginación">
          <span>Página {{ s.pagination.page }} de {{ s.pagination.total_pages }} · {{ queueTotal }} documentos</span><div>
            <a v-if="s.pagination.has_prev" :href="documentQuery(s.filters, s.pagination.page - 1)" aria-label="Página anterior">‹</a>
            <template v-for="(n, index) in pages" :key="n"><span v-if="index && n > pages[index - 1] + 1">…</span><a :href="documentQuery(s.filters, n)" :aria-current="n === s.pagination.page ? 'page' : undefined">{{ n }}</a></template>
            <a v-if="s.pagination.has_next" :href="documentQuery(s.filters, s.pagination.page + 1)" aria-label="Página siguiente">›</a>
          </div>
        </nav>
      </div>
    </section>
  </div>
</template>

<style scoped src="./tdrWorkspace.css"></style>

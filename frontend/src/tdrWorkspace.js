import { computed, onMounted, onUnmounted, reactive, ref } from 'vue';

export const documentStatuses = [
  { value: '', label: 'Todos los estados' },
  { value: 'BORRADOR', label: 'Borrador' },
  { value: 'PENDIENTE_VERIFICACION', label: 'En validación' },
  { value: 'OBSERVADO', label: 'Observado' },
  { value: 'PENDIENTE_FIRMA', label: 'Pendiente de firma' },
  { value: 'CONFORME', label: 'Conforme' },
  { value: 'DISPONIBLE', label: 'Conforme disponible' },
];
const statusLabels = { BORRADOR: 'Borrador', PENDIENTE_VERIFICACION: 'En validación',
  OBSERVADO: 'Observado', PENDIENTE_FIRMA: 'Pendiente de firma', CONFORME: 'Conforme' };
const normalized = value => String(value || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('es');

export function filterDocuments(items, filters) {
  const query = normalized(filters.q).trim();
  return items.filter(item => (!filters.tipo || item.type === filters.tipo)
    && (!filters.estado || (filters.estado === 'DISPONIBLE'
      ? item.status === 'Conforme' && !item.caseId && !item.optionalPending
      : filters.estado === 'CONFORME' ? ['Conforme', 'En expediente'].includes(item.status)
        : item.status === statusLabels[filters.estado]))
    && (!query || normalized([item.code, item.title, item.area, item.author].join(' ')).includes(query)));
}

export function documentQuery(filters, page = 1) {
  const params = new URLSearchParams();
  for (const key of ['q', 'tipo', 'estado']) if (filters[key]) params.set(key, filters[key]);
  if (page > 1) params.set('page', String(page));
  return `/tdr-eett${params.size ? `?${params}` : ''}#bandeja`;
}

export function useTdrWorkspace(state) {
  const lists = reactive(Object.fromEntries(['mis', 'bandeja', 'firmar'].map(key => [key, [...state.lists[key]]])));
  const queueTotal = ref(state.pagination.total_items ?? lists.bandeja.length);
  const tabs = [
    ...(state.canUpload || lists.mis.length ? [{ key: 'mis', label: 'Mis documentos' }] : []),
    ...(state.showQueue ? [{ key: 'bandeja', label: state.isReviewer ? 'Por revisar' : 'Todos los documentos' }] : []),
    ...(lists.firmar.length ? [{ key: 'firmar', label: 'Por firmar' }] : []),
  ];
  if (!tabs.length) tabs.push({ key: 'mis', label: 'Mis documentos' });
  const hasTab = key => tabs.some(tab => tab.key === key);
  const initial = typeof window === 'undefined' ? '' : window.location.hash.slice(1);
  const fallback = lists.firmar.length ? 'firmar' : tabs[0].key;
  const panel = ref(hasTab(initial) ? initial : Object.values(state.filters).some(Boolean) && hasTab('bandeja') ? 'bandeja' : fallback);
  const remoteFilters = reactive({ ...state.filters });
  const localFilters = reactive({ q: '', tipo: '', estado: '' });
  const filters = computed(() => panel.value === 'bandeja' ? remoteFilters : localFilters);
  const items = computed(() => panel.value === 'bandeja' ? lists.bandeja : filterDocuments(lists[panel.value], localFilters));
  const message = ref('');
  function selectPanel(key) {
    if (!hasTab(key)) return;
    panel.value = key;
    history.replaceState(null, '', `#${key}`);
  }
  function syncHash() { if (hasTab(window.location.hash.slice(1))) panel.value = window.location.hash.slice(1); }
  function search() { if (panel.value === 'bandeja') location.assign(documentQuery(remoteFilters)); }
  function clear() {
    if (panel.value === 'bandeja') location.assign(documentQuery({}));
    else Object.assign(localFilters, { q: '', tipo: '', estado: '' });
  }
  function removed(result) {
    if (lists.bandeja.some(item => item.id === result.id)) queueTotal.value = Math.max(0, queueTotal.value - 1);
    for (const key of Object.keys(lists)) lists[key] = lists[key].filter(item => item.id !== result.id);
    message.value = result.mensaje || 'Borrador y archivos asociados eliminados.';
  }
  onMounted(() => window.addEventListener('hashchange', syncHash));
  onUnmounted(() => window.removeEventListener('hashchange', syncHash));
  return { lists, tabs, panel, filters, items, message, queueTotal, selectPanel, search, clear, removed };
}

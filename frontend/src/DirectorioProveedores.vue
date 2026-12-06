<script setup>
import { computed, ref } from 'vue';
import { ArrowRight, Building2, Mail, MapPin, Pencil, Phone, Search, UserRound } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const query = ref(String(props.state.query || ''));
const contracted = ref(Boolean(props.state.contracted));
const resultLabel = computed(() => `${props.state.total} ${props.state.total === 1 ? 'empresa encontrada' : 'empresas encontradas'}`);

function submitSearch() {
  const params = new URLSearchParams();
  if (query.value.trim()) params.set('q', query.value.trim());
  if (contracted.value) params.set('contratados', 'true');
  window.location.assign(`/directorio-proveedores${params.size ? `?${params}` : ''}`);
}

function pageUrl(number) {
  const params = new URLSearchParams();
  if (props.state.query) params.set('q', props.state.query);
  if (props.state.contracted) params.set('contratados', 'true');
  params.set('page', String(number));
  return `/directorio-proveedores?${params}`;
}
</script>

<template>
  <div class="dp-page">
    <header class="dp-intro ds-page-feature" aria-labelledby="dp-title">
      <div class="dp-intro__copy">
        <span class="dp-kicker">DIRECTORIO DE PROVEEDORES</span>
        <h2 id="dp-title">Encuentre la empresa que necesita</h2>
        <p>Busque proveedores por nombre o documento y consulte sus datos y contrataciones notificadas.</p>
      </div>
      <a v-if="state.canEdit" class="btn dp-nuevo" href="/directorio-proveedores/nuevo"><Building2 :size="17" aria-hidden="true" /> Registrar empresa</a>
    </header>

    <section class="dp-search" aria-labelledby="dp-search-title">
      <div class="dp-section-heading"><div><span class="dp-kicker">BÚSQUEDA</span><h2 id="dp-search-title">Buscar proveedores</h2></div><p>Use el RUC, DNI o parte de la razón social.</p></div>
      <form role="search" aria-label="Buscar proveedores" @submit.prevent="submitSearch">
        <div class="dp-search-main">
          <div class="dp-field"><label for="dp-query">RUC, DNI o razón social</label><div class="dp-field__control"><Search :size="18" aria-hidden="true" /><input id="dp-query" v-model="query" type="search" placeholder="Escriba un número o nombre" autocomplete="off"></div></div>
          <button class="btn" type="submit">Buscar <ArrowRight :size="17" aria-hidden="true" /></button>
        </div>
        <div class="dp-search-options"><label class="dp-check"><input v-model="contracted" type="checkbox"> Solo empresas con contrataciones notificadas</label><a v-if="state.query || state.contracted" class="dp-clear" href="/directorio-proveedores">Limpiar filtros</a></div>
      </form>
    </section>

    <section class="dp-results" aria-labelledby="dp-results-title">
      <div class="dp-results-head"><div><span class="dp-kicker">RESULTADOS</span><h2 id="dp-results-title">{{ resultLabel }}</h2></div><span v-if="state.page > 1 || state.hasNext" class="dp-page-number">Página {{ state.page }}</span></div>
      <div v-if="state.items.length" class="dp-list">
        <article v-for="item in state.items" :key="item.id" class="dp-provider">
          <div class="dp-provider__head"><div class="dp-provider__identity"><span class="dp-provider__icon" aria-hidden="true"><Building2 :size="21" /></span><div><span class="dp-provider__documento">{{ item.documento }}</span><h3>{{ item.nombre }}</h3></div></div><span class="dp-count" :class="{ 'has-orders': item.contrataciones }">{{ item.contrataciones }} {{ item.contrataciones === 1 ? 'contratación notificada' : 'contrataciones notificadas' }}</span></div>
          <dl class="dp-provider__facts"><div><dt><MapPin :size="15" aria-hidden="true" /> Domicilio legal</dt><dd>{{ item.domicilio || 'Sin registrar' }}</dd></div><div><dt><UserRound :size="15" aria-hidden="true" /> Representante legal</dt><dd>{{ item.representante || 'Sin registrar' }}</dd></div></dl>
          <div class="dp-provider__foot"><div class="dp-provider__contact"><a v-if="item.correo" :href="`mailto:${item.correo}`"><Mail :size="15" aria-hidden="true" />{{ item.correo }}</a><span v-if="item.telefono"><Phone :size="15" aria-hidden="true" />{{ item.telefono }}</span><span v-if="!item.correo && !item.telefono">Contacto sin registrar</span></div><a v-if="state.canEdit" class="dp-edit" :href="`/directorio-proveedores/${item.id}/editar`" :aria-label="`Actualizar datos de ${item.nombre}`"><Pencil :size="15" aria-hidden="true" /> Actualizar datos</a></div>
        </article>
      </div>
      <div v-else class="dp-empty"><Search :size="25" aria-hidden="true" /><h3>No encontramos proveedores con esos filtros</h3><p>Pruebe con otro RUC, DNI o nombre, o quite el filtro de contrataciones.</p><a class="btn ghost" href="/directorio-proveedores">Ver todos los proveedores</a></div>
      <nav v-if="state.page > 1 || state.hasNext" class="dp-pagination" aria-label="Páginas de proveedores"><a v-if="state.page > 1" :href="pageUrl(state.page - 1)">← Anterior</a><span>Página {{ state.page }}</span><a v-if="state.hasNext" :href="pageUrl(state.page + 1)">Siguiente →</a></nav>
    </section>
  </div>
</template>

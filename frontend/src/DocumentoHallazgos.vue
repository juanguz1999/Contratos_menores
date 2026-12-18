<script setup>
import { computed, ref, watch } from 'vue';
import Button from 'primevue/button';
import { findingPriority } from './documentReview';

const props = defineProps({ result: { type: Object, required: true }, restored: Boolean });
const filter = ref('todos'), query = ref(''), limit = ref(10);
const order = { alta: 0, media: 1, baja: 2 };
const findings = computed(() => (props.result.hallazgos || []).slice().sort((a, b) =>
  (order[findingPriority(a)] ?? 3) - (order[findingPriority(b)] ?? 3)));
const visible = computed(() => findings.value.filter(item => (filter.value === 'todos' || findingPriority(item) === filter.value)
  && (!query.value || [item.tipo, item.pagina, item.evidencia, item.explicacion, item.sugerencia]
    .some(value => String(value || '').toLocaleLowerCase().includes(query.value.toLocaleLowerCase())))));
watch(() => props.result, () => { filter.value = 'todos'; query.value = ''; limit.value = 10; });
watch([filter, query], () => { limit.value = 10; });
</script>

<template>
  <div class="revision-integral-resultados">
    <div class="dt-ai-resumen">
      <strong>{{ findings.length }} posibles hallazgos · {{ result.paginas || 'Todas las' }} páginas revisadas</strong>
      <small v-if="restored">Última revisión previa{{ result.archivo_nombre ? ` · ${result.archivo_nombre}` : '' }}. Verifique que corresponde al PDF que va a enviar.</small>
      <p v-if="result.resumen">{{ result.resumen }}</p>
    </div>
    <template v-if="findings.length">
      <div class="dt-ai-controles">
        <div class="dt-ai-filtros" role="group" aria-label="Filtrar hallazgos por prioridad">
          <Button v-for="option in ['todos', 'alta', 'media', 'baja']" :key="option" type="button" severity="secondary" :outlined="filter !== option" :aria-pressed="filter === option" size="small" @click="filter = option">
            {{ option === 'todos' ? 'Todos' : option }} · {{ option === 'todos' ? findings.length : findings.filter(item => findingPriority(item) === option).length }}
          </Button>
        </div>
        <input v-model="query" type="search" aria-label="Buscar en los hallazgos" placeholder="Buscar en los hallazgos…" />
      </div>
      <div class="dt-ai-lista">
        <details v-for="(item, index) in visible.slice(0, limit)" :key="index" class="dt-ai-hallazgo" :class="`dt-ai-${findingPriority(item).replace(' ', '-')}`">
          <summary><span class="dt-ai-numero">{{ String(index + 1).padStart(2, '0') }}</span><strong>{{ item.tipo || 'Posible inconsistencia' }}</strong><span class="dt-ai-pagina">{{ item.pagina ? `Pág. ${item.pagina}` : 'Página no indicada' }}</span><span class="dt-ai-prioridad">{{ findingPriority(item) }}</span></summary>
          <div class="dt-ai-cuerpo"><p v-if="item.evidencia"><strong>Evidencia:</strong> {{ item.evidencia }}</p><p v-if="item.explicacion"><strong>Por qué revisarlo:</strong> {{ item.explicacion }}</p><p v-if="item.sugerencia"><strong>Sugerencia:</strong> {{ item.sugerencia }}</p></div>
        </details>
        <p v-if="!visible.length">No hay hallazgos con este filtro.</p>
      </div>
      <div class="dt-ai-pie"><span>Mostrando {{ Math.min(limit, visible.length) }} de {{ visible.length }} hallazgos</span><Button v-if="visible.length > limit" type="button" severity="secondary" text size="small" @click="limit += 10">Mostrar 10 más</Button></div>
    </template>
    <p v-else>La IA no señaló inconsistencias. Revise el PDF de todos modos.</p>
  </div>
</template>

<style scoped>
.revision-integral-resultados { display:grid; gap:16px; min-width:0; }
.dt-ai-hallazgo summary::after { content:''; flex:none; width:7px; height:7px; margin-left:5px; border-right:2px solid currentColor; border-bottom:2px solid currentColor; transform:rotate(45deg); }
.dt-ai-hallazgo[open] summary::after { transform:rotate(225deg); }
</style>

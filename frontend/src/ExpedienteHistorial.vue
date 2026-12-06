<script setup>
import { computed, ref } from 'vue';
import { Clock3, History, ArrowRight, CheckCircle2 } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const stages = computed(() => props.state.timing?.stages || []);
const events = computed(() => props.state.events || []);
const showAllEvents = ref(false);
const visibleEvents = computed(() => showAllEvents.value ? events.value : events.value.slice(0, 5));
const remainingEvents = computed(() => Math.max(0, events.value.length - 5));
</script>

<template>
  <div class="exp-history-vue">
    <section v-if="stages.length" id="seccion-tiempos" class="card card-detail exp-history-vue__timing" data-tour="exp-tiempos">
      <div class="exp-history-vue__heading"><div><span class="eyebrow">DURACIÓN DEL PROCESO</span><h3><Clock3 :size="19" aria-hidden="true" /> Tiempos del expediente</h3><p>Duración de cada etapa desde su inicio hasta el siguiente hito.</p></div><div class="exp-history-vue__total"><small>{{ state.timing.active ? 'EN CURSO' : 'DURACIÓN TOTAL' }}</small><strong>{{ state.timing.total }}</strong><span>{{ state.timing.businessDays }}</span></div></div>
      <div class="exp-history-vue__stages" aria-label="Duración por etapa"><div v-for="(stage, index) in stages" :key="index" class="exp-history-vue__stage" :class="{ 'is-current': stage.active, 'is-slow': stage.slowest }"><span class="exp-history-vue__number">{{ index + 1 }}</span><div><strong>{{ stage.name }}</strong><small>{{ stage.duration }} · {{ stage.businessDays }}</small></div><span v-if="stage.active" class="status info">En curso</span><span v-else-if="stage.slowest" class="status warning">Más lenta</span></div></div>
      <details class="exp-history-vue__details"><summary>Ver fechas y responsables de cada etapa</summary><div class="table-responsive"><table class="data-table"><caption class="sr-only">Fechas y responsables de las etapas</caption><thead><tr><th>Etapa</th><th>Inicio</th><th>Fin</th><th>Duración</th><th>Actuó</th></tr></thead><tbody><tr v-for="(stage, index) in stages" :key="index"><th scope="row">{{ stage.name }}</th><td>{{ stage.start }}<small>{{ stage.from }}</small></td><td>{{ stage.active ? 'En curso' : stage.end }}<small v-if="!stage.active">{{ stage.milestone }}</small></td><td>{{ stage.duration }}<small>{{ stage.businessDays }}</small></td><td>{{ stage.actor }}</td></tr></tbody></table></div></details>
    </section>
    <section id="seccion-historial" class="card card-detail exp-history-vue__events" data-tour="exp-historial"><div class="exp-history-vue__heading"><div><span class="eyebrow">TRAZABILIDAD</span><h3><History :size="19" aria-hidden="true" /> Cambios del expediente</h3><p>Decisiones y movimientos registrados, del más reciente al más antiguo.</p></div><span class="exp-history-vue__count">{{ events.length }} registros</span></div>
      <ol v-if="events.length" class="exp-history-vue__timeline"><li v-for="(event, index) in visibleEvents" :key="index" :class="{ 'is-adjustment': event.adjustment }"><span class="exp-history-vue__dot"><CheckCircle2 v-if="index === 0" :size="17" aria-hidden="true" /><ArrowRight v-else :size="15" aria-hidden="true" /></span><div class="exp-history-vue__event"><div><strong>{{ event.title }}</strong><time>{{ event.date }}</time></div><p v-if="event.description">{{ event.description }}</p><details v-if="event.adjustment && event.note"><summary>Ver nota del ajuste</summary><p>{{ event.note }}</p></details><small>{{ event.actor }}</small></div></li></ol>
      <button v-if="remainingEvents" class="exp-history-vue__more" type="button" :aria-expanded="showAllEvents" @click="showAllEvents = !showAllEvents">{{ showAllEvents ? 'Mostrar solo los recientes' : `Mostrar ${remainingEvents} registros anteriores` }}</button>
      <div v-else class="exp-history-vue__empty"><History :size="24" aria-hidden="true" /><strong>Sin cambios registrados</strong><p>Las decisiones y los cambios de estado aparecerán aquí.</p></div>
    </section>
    <section v-if="state.legacy?.length" id="seccion-flujo-anterior" class="card card-detail exp-history-vue__legacy"><h3>Decisiones del flujo anterior <span class="status neutral">Ya no aplica</span></h3><p>Se conservan para consulta histórica y no requieren ninguna acción.</p><div v-for="(item, index) in state.legacy" :key="index" class="exp-history-vue__legacy-item"><span class="status neutral">{{ item.decision }}</span><div><strong>{{ item.approver }}</strong><small>{{ item.date }}</small><p v-if="item.notes">{{ item.notes }}</p></div></div></section>
  </div>
</template>

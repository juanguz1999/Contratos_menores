<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import Button from 'primevue/button';
import { ChevronDown, Clock3, FileClock, History } from '@lucide/vue';

const props = defineProps({ state: { type: Object, required: true } });
const open = ref(false);
const changesOpen = ref(false);
const eventsOpen = ref(false);
const editions = computed(() => [...(props.state.editions || [])].sort((a, b) => b.number - a.number));
const events = computed(() => [...(props.state.events || [])].sort((a, b) => b.iso.localeCompare(a.iso) || b.id - a.id));
const eventGroups = computed(() => {
  const groups = [];
  for (const event of events.value) {
    let group = groups.find((item) => item.version === event.version);
    if (!group) {
      group = { version: event.version, events: [] };
      groups.push(group);
    }
    group.events.push(event);
  }
  return groups;
});
function onNavigate(event) { if (event.detail?.href === '#historial-documento') open.value = true; }
onMounted(() => window.addEventListener('documento:navigate', onNavigate));
onBeforeUnmount(() => window.removeEventListener('documento:navigate', onNavigate));
</script>

<template>
  <section id="historial-documento" class="dv-secondary-disclosure dv-secondary-vue">
    <Button type="button" severity="secondary" text class="dv-secondary-vue__toggle" :aria-expanded="open" aria-controls="dv-history-content" @click="open = !open">
      <span class="dv-secondary-disclosure__icon" aria-hidden="true"><Clock3 :size="19" /></span>
      <span><strong>Historial</strong><small>Revisiones, firmas y cambios conservados.</small></span>
      <span class="dv-secondary-disclosure__action">{{ open ? 'Ocultar' : 'Mostrar' }}</span>
      <ChevronDown :size="17" class="dv-secondary-vue__chevron" :class="{ 'is-open': open }" aria-hidden="true" />
    </Button>
    <div v-if="open" id="dv-history-content" class="dv-secondary-disclosure__body dv-history-layout">
      <section class="card dv-history dv-history-vue">
        <Button type="button" severity="secondary" text class="dv-history-summary" :aria-expanded="changesOpen" aria-controls="dv-history-editions" @click="changesOpen = !changesOpen">
          <span class="dv-history-icon" aria-hidden="true"><History :size="18" /></span>
          <span><strong>Cambios de contenido</strong><small>{{ editions.length }} {{ editions.length === 1 ? 'guardado conservado' : 'guardados conservados' }}</small></span>
          <ChevronDown :size="16" aria-hidden="true" />
        </Button>
        <div v-if="changesOpen" id="dv-history-editions" class="dv-compact-editions">
          <p class="dv-compact-note">Guardados del más reciente al más antiguo. La edición interna es una referencia técnica y puede tener saltos.</p>
          <details v-for="(edition, index) in editions" :key="edition.number" class="dv-compact-edition">
            <summary>
              <span class="dv-compact-edition__main"><strong>{{ edition.providers ? 'Proveedores registrados' : edition.sent ? 'Documento enviado a revisión' : edition.word ? 'Borrador Word conservado' : 'Borrador guardado' }}</strong><small>Versión {{ edition.version }} · Guardado {{ editions.length - index }} de {{ editions.length }} · {{ edition.author }}</small></span>
              <span class="dv-compact-edition__meta"><time :datetime="edition.iso">{{ edition.date }} · {{ edition.time }}</time><small>{{ edition.word ? 'Copia Word disponible' : `${edition.changes.length} ${edition.changes.length === 1 ? 'cambio' : 'cambios'}` }}</small></span>
              <ChevronDown :size="16" aria-hidden="true" />
            </summary>
            <div class="dv-compact-edition__body">
              <div v-if="edition.sent || edition.word || edition.providers" class="dv-compact-links">
                <a v-if="edition.sent || edition.word" :href="`/documentos-tecnicos/${state.id}/word?edicion=${edition.number}`">Descargar Word conservado</a>
                <a v-if="edition.providers" :href="`/documentos-tecnicos/${state.id}/proveedores?edicion=${edition.number}`">Ver documento de proveedores</a>
              </div>
              <p v-if="edition.word || !edition.changes.length" class="dv-history-empty">{{ edition.word ? 'Este guardado conserva el contenido y el formato de la copia Word. Puede descargarla para consultarla.' : 'No hubo cambios de contenido en este guardado.' }}</p>
              <details v-for="(change, changeIndex) in (edition.word ? [] : edition.changes)" :key="changeIndex" class="dv-compact-change">
                <summary><span>{{ change.label }}</span><span>Ver antes y después</span><ChevronDown :size="15" aria-hidden="true" /></summary>
                <div class="dv-compact-change__values"><div><small>Antes</small><pre>{{ change.before ?? 'Sin dato' }}</pre></div><div><small>Después</small><pre>{{ change.after ?? 'Sin dato' }}</pre></div></div>
              </details>
            </div>
          </details>
          <p v-if="!editions.length" class="dv-history-empty">Todavía no hay guardados conservados.</p>
        </div>
      </section>
      <section class="card dv-history dv-history-vue">
        <Button type="button" severity="secondary" text class="dv-history-summary" :aria-expanded="eventsOpen" aria-controls="dv-history-events" @click="eventsOpen = !eventsOpen">
          <span class="dv-history-icon review" aria-hidden="true"><FileClock :size="18" /></span>
          <span><strong>Eventos del documento</strong><small>{{ events.length }} eventos · del más reciente al más antiguo</small></span>
          <ChevronDown :size="16" aria-hidden="true" />
        </Button>
        <div v-if="eventsOpen" id="dv-history-events" class="dv-compact-events">
          <section v-for="group in eventGroups" :key="group.version" class="dv-compact-event-group" :aria-label="`Versión ${group.version}`">
            <h3>Versión {{ group.version }} <small>{{ group.events.length }} {{ group.events.length === 1 ? 'evento' : 'eventos' }}</small></h3>
            <ol>
              <li v-for="event in group.events" :key="event.id">
                <details class="dv-compact-event" :class="event.tone">
                  <summary>
                    <span class="dv-compact-event__dot" aria-hidden="true" />
                    <strong>{{ event.label }}</strong>
                    <time :datetime="event.iso">{{ event.date }}</time>
                    <ChevronDown :size="16" aria-hidden="true" />
                  </summary>
                  <div class="dv-compact-event__body">
                    <p v-if="event.comment">{{ event.comment }}</p>
                    <a v-if="event.hasPdf" class="btn ghost sm" :href="`/tdr-eett/${state.id}/archivo?rev=${event.id}`" target="_blank" rel="noopener">Abrir PDF conservado</a>
                    <p v-if="!event.comment && !event.hasPdf">No hay más detalles para este evento.</p>
                  </div>
                </details>
              </li>
            </ol>
          </section>
          <p v-if="!events.length" class="dv-history-empty">Todavía no hay eventos registrados.</p>
        </div>
      </section>
      <details v-if="state.isAdmin" class="card dv-history-notices"><summary>Entrega de avisos</summary><p v-for="(notice, index) in state.notices" :key="index">{{ notice.subject }} · {{ notice.status }} · Intentos: {{ notice.attempts }}<br v-if="notice.error" />{{ notice.error }}</p><form :action="`/documentos-tecnicos/${state.id}/reintentar-avisos`" method="post"><Button type="submit" severity="secondary" outlined>Reintentar avisos pendientes</Button></form></details>
    </div>
  </section>
</template>

<style scoped>
.dv-secondary-vue__toggle.p-button { background: var(--c-surface-2); color: var(--c-text); }
.dv-secondary-vue__toggle.p-button:is(:hover, :focus-visible) { background: var(--c-hover); }
.dv-secondary-vue__toggle :is(strong, small) { color: var(--c-text); }
.dv-secondary-vue__chevron{flex:none;color:var(--c-muted);transition:transform .2s}
.dv-secondary-vue__chevron.is-open{transform:rotate(180deg)}

.dv-history-layout{grid-template-columns:minmax(0,1fr)}
.dv-history-layout>.dv-history,.dv-history-notices{grid-column:1}
.dv-history-layout .dv-history-summary{min-height:74px}
.dv-compact-editions{padding:0 20px 18px}
.dv-compact-note{margin:0;padding:0 0 14px;color:var(--c-muted);font-size:12px;line-height:1.5}
.dv-compact-edition{border-top:1px solid var(--c-border)}
.dv-compact-edition>summary{display:flex;align-items:center;gap:16px;min-height:72px;padding:11px 4px;list-style:none;cursor:pointer}
.dv-compact-edition>summary::-webkit-details-marker,.dv-compact-change>summary::-webkit-details-marker{display:none}
.dv-compact-edition__main{display:grid;gap:5px;flex:1;min-width:0}
.dv-compact-edition__main strong{color:var(--c-text);font-size:13px}
.dv-compact-edition__main small,.dv-compact-edition__meta{color:var(--c-muted);font-size:11px}
.dv-compact-edition__meta{display:grid;gap:4px;text-align:right;white-space:nowrap}
.dv-compact-edition>summary>svg,.dv-compact-change>summary>svg{flex:none;color:var(--c-muted);transition:transform .2s}
.dv-compact-edition[open]>summary>svg,.dv-compact-change[open]>summary>svg{transform:rotate(180deg)}
.dv-compact-edition__body{display:grid;gap:8px;padding:0 4px 16px}
.dv-compact-links{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:2px}
.dv-compact-links a{padding:7px 10px;border:1px solid var(--c-border);border-radius:8px;color:var(--c-brand-text);font-size:12px;font-weight:700;text-decoration:none}
.dv-compact-change{border:1px solid var(--c-border);border-radius:9px;background:var(--c-surface-2);overflow:hidden}
.dv-compact-change>summary{display:flex;align-items:center;gap:12px;min-height:45px;padding:9px 12px;list-style:none;cursor:pointer}
.dv-compact-change>summary span:first-child{flex:1;color:var(--c-text);font-size:12px;font-weight:650}
.dv-compact-change>summary span:nth-child(2){color:var(--c-brand-text);font-size:11px}
.dv-compact-change__values{display:grid;gap:10px;padding:12px;border-top:1px solid var(--c-border)}
.dv-compact-change__values>div{min-width:0}
.dv-compact-change__values small{display:block;margin-bottom:5px;color:var(--c-muted);font-size:11px;font-weight:700}
.dv-compact-change__values pre{max-height:260px;margin:0;padding:10px;border:1px solid var(--c-border);border-radius:7px;background:var(--c-surface);color:var(--c-text);font:inherit;font-size:12px;line-height:1.5;white-space:pre-wrap;overflow:auto;overflow-wrap:anywhere}
.dv-compact-events{padding:0 20px 18px}
.dv-compact-event-group{border-top:1px solid var(--c-border);padding-top:14px}
.dv-compact-event-group+.dv-compact-event-group{margin-top:14px}
.dv-compact-event-group h3{display:flex;align-items:center;gap:10px;margin:0 0 5px;color:var(--c-text);font-size:13px}
.dv-compact-event-group h3 small{color:var(--c-muted);font-size:11px;font-weight:400}
.dv-compact-event-group ol{margin:0;padding:0;list-style:none}
.dv-compact-event{border-bottom:1px solid var(--c-border)}
.dv-compact-event>summary{display:flex;align-items:center;gap:12px;min-height:52px;padding:8px 4px;list-style:none;cursor:pointer}
.dv-compact-event>summary::-webkit-details-marker{display:none}
.dv-compact-event>summary strong{flex:1;min-width:0;color:var(--c-text);font-size:12px}
.dv-compact-event>summary time{color:var(--c-muted);font-size:11px;white-space:nowrap}
.dv-compact-event>summary svg{flex:none;color:var(--c-muted);transition:transform .2s}
.dv-compact-event[open]>summary svg{transform:rotate(180deg)}
.dv-compact-event__dot{width:8px;height:8px;flex:none;border-radius:50%;background:var(--c-brand);box-shadow:0 0 0 4px var(--c-surface-2)}
.dv-compact-event__body{display:grid;justify-items:start;gap:10px;padding:0 28px 14px}
.dv-compact-event__body p{max-width:100%;margin:0;color:var(--c-muted);font-size:12px;line-height:1.5;overflow-wrap:anywhere}
@media(max-width:600px){.dv-secondary-disclosure__action{display:none}.dv-compact-edition>summary{flex-wrap:wrap}.dv-compact-edition__meta{margin-left:0;text-align:left;white-space:normal}.dv-compact-editions,.dv-compact-events{padding-inline:12px}.dv-compact-change>summary span:nth-child(2){display:none}.dv-compact-event>summary{flex-wrap:wrap}.dv-compact-event>summary time{order:3;width:100%;padding-left:20px}.dv-compact-event__body{padding-left:20px}}
</style>

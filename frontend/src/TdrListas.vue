<script setup>
import Button from 'primevue/button';
import { ArrowRight, CalendarDays, CircleAlert, FileText, FolderOpen, Paperclip, Pencil, UserRound } from '@lucide/vue';
import EliminarBorrador from './EliminarBorrador.vue';

defineProps({ items: { type: Array, required: true }, own: { type: Boolean, default: false } });
const emit = defineEmits(['deleted']);
const isDraft = (item, own) => own && item.status === 'Borrador';
const action = (item, own) => isDraft(item, own) ? 'Continuar borrador' : item.action || (item.caseId ? 'Ver expediente' : 'Ver documento');
const target = (item, own) => isDraft(item, own) ? `/documentos-tecnicos/${item.id}/editar`
  : item.caseId && !item.action ? `/expedientes/${item.caseId}` : item.actionUrl;
</script>

<template>
  <ul class="tw-list" aria-label="Documentos técnicos">
    <li v-for="item in items" :key="item.id" class="tw-row">
      <div class="tw-row__icon" :class="{ 'tw-row__icon--goods': item.type === 'EETT' }" aria-hidden="true"><FileText :size="23" :stroke-width="1.6" /><span>{{ item.type }}</span></div>
      <div class="tw-row__content">
        <div class="tw-row__identity"><a :href="`/tdr-eett/${item.id}`">{{ item.code }}</a><span>{{ item.originLabel || `Versión ${item.version}` }}</span><span class="tw-state" :class="`tw-state--${item.statusClass || 'neutral'}`"><i aria-hidden="true"></i>{{ item.status }}</span></div>
        <a class="tw-row__title" :href="`/tdr-eett/${item.id}`">{{ item.title }}</a>
        <div class="tw-row__meta">
          <span v-if="item.date"><CalendarDays :size="13" aria-hidden="true" />{{ item.date }}</span>
          <span v-if="!own && (item.area || item.author)"><UserRound :size="13" aria-hidden="true" />{{ item.area || item.author }}</span>
          <a v-if="item.caseId" :href="`/expedientes/${item.caseId}`"><FolderOpen :size="13" aria-hidden="true" />{{ item.caseCode }}</a>
          <a v-if="item.originId" :href="`/tdr-eett/${item.originId}`">Ver versión anterior</a>
        </div>
        <p v-if="item.optionalPending" class="tw-row__attention"><CircleAlert :size="15" aria-hidden="true" />{{ item.canConfirmOptional ? 'Confirme si presentará documentos opcionales para continuar.' : 'El área usuaria debe confirmar los documentos opcionales.' }}</p>
        <p v-else-if="item.next && !item.caseId" class="tw-row__next">{{ item.next }}</p>
        <div class="tw-row__footer">
          <span class="tw-row__files"><Paperclip :size="13" aria-hidden="true" />Documento principal<span v-if="item.providersAttached"> · Proveedores</span><span v-if="item.extraAttached"> · Adicional</span></span>
          <div class="tw-row__actions">
            <EliminarBorrador v-if="item.canDelete" :item="item" @deleted="emit('deleted', $event)" />
            <Button as="a" :href="target(item, own)" :severity="item.action ? undefined : 'secondary'" :outlined="!item.action" class="tw-row__open" :class="{ 'btn-signature': target(item, own)?.endsWith('#firma-tdr') }"><Pencil v-if="isDraft(item, own)" :size="14" aria-hidden="true" /><span>{{ action(item, own) }}</span><ArrowRight :size="14" aria-hidden="true" /></Button>
          </div>
        </div>
      </div>
    </li>
  </ul>
</template>

<style scoped>
.tw-list { margin:0; padding:0; list-style:none; }
.tw-row { display:flex; align-items:flex-start; gap:18px; padding:24px 26px; border-top:1px solid var(--c-border); }
.tw-row:hover { background:var(--c-hover); }
.tw-row__icon { display:grid; justify-items:center; gap:7px; flex:none; width:52px; padding:13px 8px 9px; border:1px solid var(--c-border); border-radius:10px; background:var(--success-bg); color:var(--success-fg); }
.tw-row__icon span { font-size:9px; font-weight:750; letter-spacing:.04em; }
.tw-row__icon--goods { background:var(--info-bg); color:var(--info-fg); }
.tw-row__content { flex:1; min-width:0; }
.tw-row__identity { display:flex; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:8px; }
.tw-row__identity > a { color:var(--c-brand-text); font-size:12px; font-weight:700; text-decoration:none; }
.tw-row__identity > span:not(.tw-state) { color:var(--c-muted); font-size:11px; }
.tw-row .tw-row__title { display:block; color:var(--c-text); font-size:16px; font-weight:650; line-height:1.6; text-wrap:pretty; text-decoration:none; overflow-wrap:break-word; }
.tw-row__title:hover,.tw-row__identity > a:hover { text-decoration:underline; text-underline-offset:3px; }
.tw-row__meta { display:flex; align-items:center; flex-wrap:wrap; gap:9px 18px; margin-top:9px; color:var(--c-muted); font-size:11px; line-height:1.5; }
.tw-row__meta > :is(span,a) { display:inline-flex; align-items:center; gap:6px; }
.tw-row__meta a { color:var(--c-link); text-decoration:none; }
.tw-row__meta a:hover { text-decoration:underline; }
.tw-row__meta svg { flex:none; }
.tw-state { display:inline-flex; align-items:center; gap:5px; padding:3px 8px; border-radius:6px; background:var(--c-surface-2); color:var(--c-muted); font-size:10px; font-weight:650; line-height:1.5; }
.tw-state i { width:5px; height:5px; border-radius:50%; background:currentColor; }
.tw-state--success { background:var(--success-bg); color:var(--success-fg); }
.tw-state--info { background:var(--info-bg); color:var(--info-fg); }
.tw-state--warning { background:var(--warning-bg); color:var(--warning-fg); }
.tw-state--danger { background:var(--danger-bg); color:var(--danger-fg); }
.tw-row__attention { display:flex; align-items:center; gap:7px; margin:12px 0 0; color:var(--warning-fg); font-size:12px; line-height:1.6; }
.tw-row__attention svg { flex:none; }
.tw-row__next { margin:10px 0 0; color:var(--c-muted); font-size:12px; }
.tw-row__footer { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:12px 20px; margin-top:17px; }
.tw-row__files { display:inline-flex; align-items:center; flex-wrap:wrap; gap:4px; color:var(--c-muted); font-size:11px; }
.tw-row__files > svg { margin-right:3px; }
.tw-row__actions { display:flex; align-items:center; justify-content:flex-end; flex-wrap:wrap; gap:14px; margin-left:auto; }
.tw-row__actions .tw-row__open { display:inline-flex; align-items:center; justify-content:center; gap:8px; min-height:36px; padding:8px 12px; border-radius:8px; font-size:12px; font-weight:650; text-decoration:none; box-shadow:none; }
.tw-row__actions .tw-row__open.p-button-outlined { color:var(--c-brand-text); border-color:var(--c-border-strong); background:var(--c-surface); }
.tw-row__actions :deep(.tdr-delete-draft.p-button) { margin:0; padding:7px 3px; font-size:11px; }
@media(max-width:680px) {
  .tw-row { gap:12px; padding:20px 18px; }
  .tw-row__icon { width:38px; padding:10px 5px 8px; gap:5px; }
  .tw-row__icon svg { width:20px; }
  .tw-row__icon span { font-size:8px; }
  .tw-row .tw-row__title { font-size:14px; line-height:1.65; }
  .tw-row__identity { gap:7px; }
  .tw-row__identity > a { font-size:11px; }
  .tw-row__meta { gap:8px 12px; }
  .tw-row__footer { gap:14px; margin-top:15px; }
  .tw-row__actions { justify-content:flex-start; gap:8px; width:100%; margin:0; }
  .tw-row__actions .tw-row__open { order:-1; }
  .tw-row__actions :deep(.tdr-delete-draft.p-button) { padding:8px 0; font-size:10px; }
}
</style>

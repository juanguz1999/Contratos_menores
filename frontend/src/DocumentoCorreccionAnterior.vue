<script setup>
import { ChevronDown, MessageSquare } from '@lucide/vue';

defineProps({ attention: { type: Object, required: true }, pending: Boolean });
</script>

<template>
  <details class="dv-correction-thread" :open="pending">
    <summary><span class="dv-chat-heading-icon" aria-hidden="true"><MessageSquare :size="17" /></span><span class="dv-chat-heading-copy"><strong>Observación y respuesta</strong><small>Seguimiento de la corrección</small></span><span v-if="attention.version != null" class="dv-chat-version">v{{ attention.version }}<span aria-hidden="true">→</span>v{{ attention.version + 1 }}</span><ChevronDown :size="15" class="dv-chat-heading-chevron" aria-hidden="true" /></summary>
    <div class="dv-correction-thread__body">
      <div v-if="attention.version != null" class="dv-chat-divider">Revisión de la versión {{ attention.version }}</div>
      <div class="dv-chat-message dv-chat-message--reviewer">
        <span class="dv-chat-avatar" aria-hidden="true">{{ attention.reviewer.trim().charAt(0).toUpperCase() }}</span>
        <div class="dv-chat-message__content">
          <header><strong>{{ attention.reviewer }}</strong><small>{{ attention.reviewerRole || 'Revisor' }}</small></header>
          <article class="dv-correction-thread__observation">
            <span class="dv-chat-subject">{{ attention.fieldLabel }}</span>
            <p>{{ attention.observation }}</p>
          </article>
        </div>
      </div>
      <div class="dv-chat-message dv-chat-message--author">
        <span class="dv-chat-avatar" aria-hidden="true">{{ attention.author.trim().charAt(0).toUpperCase() }}</span>
        <div class="dv-chat-message__content">
          <header><strong>{{ attention.author }}</strong><small>{{ attention.authorRole || 'Elaborador' }}</small></header>
          <article class="dv-correction-thread__response">
            <span v-if="attention.general" class="dv-chat-general">Respuesta a todas las observaciones</span>
            <p>{{ attention.response || 'No indicó una respuesta. Revisa los cambios en el documento.' }}</p>
          </article>
          <footer><span v-if="attention.version != null">Versión {{ attention.version + 1 }} enviada</span><time v-if="attention.submitted">{{ attention.submitted }}</time></footer>
        </div>
      </div>
    </div>
  </details>
</template>

<style scoped>
.dv-correction-thread { margin-top:14px; border:1px solid var(--c-border); border-radius:10px; overflow:hidden; background:var(--c-surface); }
.dv-correction-thread>summary { display:flex; align-items:center; gap:10px; padding:14px; color:var(--c-text); list-style:none; cursor:pointer; font-size:12px; font-weight:600; background:var(--c-surface); }
.dv-correction-thread>summary::-webkit-details-marker { display:none; }
.dv-chat-heading-icon { display:grid; place-items:center; flex:none; width:34px; height:34px; border-radius:11px; background:var(--success-bg); color:var(--c-brand-text); }
.dv-chat-heading-copy { display:grid; flex:1; min-width:0; gap:4px; }
.dv-chat-heading-copy strong { font-size:12px; line-height:1.5; font-weight:650; }
.dv-chat-version { display:flex; align-items:center; gap:5px; flex:none; padding:5px 8px; border-radius:7px; background:var(--c-surface-2); color:var(--c-muted); font-size:10px; font-weight:500; }
.dv-chat-version>span { color:var(--c-brand-text); }
.dv-chat-heading-chevron { flex:none; color:var(--c-muted); }
@container (max-width:280px) { .dv-chat-version { display:none; } }
.dv-correction-thread summary small { color:var(--c-muted); font-size:10px; font-weight:400; }
.dv-correction-thread[open]>summary>svg:last-child { transform:rotate(180deg); }
.dv-correction-thread__body { display:grid; gap:20px; padding:6px 16px 18px; background:var(--c-surface-2); }
.dv-chat-divider { justify-self:center; margin-top:7px; padding:5px 10px; border-radius:20px; background:var(--c-surface); color:var(--c-muted); font-size:10px; }
.dv-chat-message { display:flex; align-items:flex-start; gap:8px; max-width:88%; min-width:0; }
.dv-chat-message--reviewer { justify-self:start; }
.dv-chat-message--author { justify-self:end; flex-direction:row-reverse; }
.dv-chat-avatar { display:grid; place-items:center; flex:none; width:28px; height:28px; margin-top:2px; border-radius:50%; background:var(--warning-bg); color:var(--warning-fg); font-size:11px; font-weight:700; }
.dv-chat-message--author .dv-chat-avatar { background:var(--success-bg); color:var(--c-brand-text); }
.dv-chat-message__content { min-width:0; }
.dv-chat-message header { display:flex; flex-wrap:wrap; align-items:baseline; gap:4px 7px; margin:0 0 7px; }
.dv-chat-message header strong { color:var(--c-text); font-size:11px; font-weight:650; }
.dv-chat-message header small { color:var(--c-muted); font-size:10px; }
.dv-chat-message--author header { justify-content:flex-end; }
.dv-correction-thread article { padding:13px 15px; border-radius:0 14px 14px 14px; }
.dv-correction-thread__observation { background:color-mix(in srgb,var(--warning-bg) 80%,var(--c-surface)); }
.dv-correction-thread .dv-correction-thread__response { border-radius:14px 0 14px 14px; background:color-mix(in srgb,var(--success-bg) 80%,var(--c-surface)); }
.dv-chat-subject { display:block; margin-bottom:9px; color:var(--c-muted); font-size:10px; line-height:1.7; overflow-wrap:anywhere; }
.dv-chat-general { display:block; margin-bottom:7px; color:var(--c-brand-text); font-size:10px; font-weight:600; }
.dv-correction-thread article p { margin:0; white-space:pre-wrap; overflow-wrap:anywhere; color:var(--c-text); font-size:12px; line-height:1.7; }
.dv-chat-message footer { display:flex; justify-content:flex-end; flex-wrap:wrap; gap:4px 9px; margin-top:7px; color:var(--c-muted); font-size:9px; line-height:1.6; }
@media(max-width:600px) { .dv-correction-thread__body { padding:6px 10px 14px; gap:17px; } .dv-chat-message { max-width:96%; gap:6px; } .dv-chat-avatar { width:24px; height:24px; font-size:10px; } .dv-correction-thread article { padding:11px 12px; } }
.dv-correction-thread>summary:focus-visible { outline:2px solid var(--c-brand-text); outline-offset:-2px; }
</style>

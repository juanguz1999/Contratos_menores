<script setup>
import { computed } from 'vue';

const props = defineProps({ text: { type: String, default: '' }, inlineMode: { type: Boolean, default: false } });

// El editor conserva este formato sencillo en texto; crear HTML solo desde texto escapado.
function escapeHtml(value) {
  return value.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}
function inline(value) {
  return escapeHtml(value).replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>');
}
function readFormat(raw) {
  const match = raw.match(/^\[\[p:([a-z0-9;,=.]+)\]\]/);
  if (!match) return { text: raw, attrs: '' };
  const style = Object.fromEntries(match[1].split(';').map(pair => pair.split('=')));
  const css = [];
  if (['left', 'center', 'right', 'justify'].includes(style.a)) css.push(`text-align:${style.a}`);
  if (/^[1-5]$/.test(style.i || '')) css.push(`margin-left:${Number(style.i) * 22}px`);
  if (['1', '1.5', '2'].includes(style.s)) css.push(`line-height:${style.s}`);
  if (style.h === '1') css.push('background:#e8f6f1');
  if (style.b === '1') css.push('border:1px solid #9bb9b3;padding:4px 7px');
  return { text: raw.slice(match[0].length), attrs: css.length ? ` style="${css.join(';')}"` : '' };
}
const html = computed(() => {
  if (props.inlineMode && !/[\r\n]/.test(props.text) && !/^(?:\[\[p:|\s*(?:## |\d+[.)]\s|[-•]\s))/.test(props.text)) return `<span>${inline(props.text.trim())}</span>`;
  const blocks = [];
  let list = null;
  let lastNumber = 0;
  for (const source of props.text.split(/\r?\n/)) {
    const { text: raw, attrs } = readFormat(source);
    const line = raw.trim();
    if (!line) { if (list) blocks.push(`</${list.tag}>`); list = null; blocks.push('<div class="de-formatted__spacer" aria-hidden="true"></div>'); continue; }
    const numbered = line.match(/^(\d+)[.)]\s+(.+)$/);
    const bulleted = /^(?:- |• )/.test(line);
    if (numbered) {
      const nextNumber = Math.max(Number(numbered[1]), lastNumber + 1);
      if (list?.kind !== 'number' || list.next !== nextNumber) {
        if (list) blocks.push(`</${list.tag}>`);
        blocks.push(`<ol start="${nextNumber}">`);
        list = { tag: 'ol', kind: 'number', next: nextNumber };
      }
      blocks.push(`<li${attrs}>${inline(numbered[2])}</li>`);
      lastNumber = nextNumber;
      list.next = nextNumber + 1;
    } else if (bulleted) {
      const kind = line.startsWith('- ') ? 'dash' : 'bullet';
      if (list?.kind !== kind) { if (list) blocks.push(`</${list.tag}>`); blocks.push(`<ul${kind === 'dash' ? ' class="de-formatted__dashes"' : ''}>`); list = { tag: 'ul', kind }; }
      blocks.push(`<li${attrs}>${inline(line.replace(/^(?:- |• )/, ''))}</li>`);
    } else {
      if (list) { blocks.push(`</${list.tag}>`); list = null; }
      const heading = line.startsWith('## ');
      const content = (heading ? line.slice(3) : line).replace(/^(\d+)\)\s+/, '$1. ');
      blocks.push(heading ? `<h3${attrs}>${inline(content)}</h3>` : `<p${raw.startsWith('\t') ? ' class="de-formatted__indented"' : ''}${attrs}>${inline(content)}</p>`);
    }
  }
  if (list) blocks.push(`</${list.tag}>`);
  return blocks.join('');
});
</script>

<template><span v-if="inlineMode && !/[\r\n]/.test(text) && !/^(?:\[\[p:|\s*(?:## |\d+[.)]\s|[-•]\s))/.test(text)" class="de-formatted de-formatted--inline" v-html="html"></span><div v-else class="de-formatted" v-html="html"></div></template>

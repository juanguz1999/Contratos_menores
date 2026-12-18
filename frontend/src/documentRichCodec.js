import { listHtml, openList } from './documentRichLists.js';

const escapeHtml = value => String(value).replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);
export const inlineHtml = value => escapeHtml(value).replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>');

function parseLine(source) {
  const match = source.match(/^\[\[p:([a-z0-9;,=.]+)\]\]/);
  if (!match) return { text: source, attrs: {} };
  return { text: source.slice(match[0].length), attrs: Object.fromEntries(match[1].split(';').map(pair => pair.split('='))) };
}

export function inlineRichText(value) {
  const source = String(value || '');
  if (/[\r\n\t]/.test(source)) return null;
  const { text, attrs } = parseLine(source);
  if (Object.keys(attrs).some(key => key !== 'a')) return null;
  if (attrs.a && !['left', 'center', 'right', 'justify'].includes(attrs.a)) return null;
  if (/^\s*(?:\[\[p:|## |\d+[.)]\s|[-•*]\s)/.test(text)) return null;
  return { text: text.trim(), alignment: attrs.a || null };
}

function htmlAttrs(attrs, empty = false) {
  const properties = [];
  const styles = [];
  if (['left', 'center', 'right', 'justify'].includes(attrs.a)) styles.push(`text-align:${attrs.a}`);
  if (/^[1-5]$/.test(attrs.i || '')) { properties.push(`data-indent="${attrs.i}"`); styles.push(`margin-left:${Number(attrs.i) * 22}px`); }
  if (['1', '1.5', '2'].includes(attrs.s)) { properties.push(`data-spacing="${attrs.s}"`); styles.push(`line-height:${attrs.s}`); }
  if (attrs.h === '1') { properties.push('data-shade="1"'); styles.push('background:#e8f6f1'); }
  if (attrs.b === '1') { properties.push('data-border="1"'); styles.push('border:1px solid #9bb9b3;padding:4px 7px'); }
  if (empty) styles.push('min-height:1lh');
  if (styles.length) properties.push(`style="${styles.join(';')}"`);
  return properties.length ? ` ${properties.join(' ')}` : '';
}

export function legacyToHtml(value) {
  const result = [];
  let list = null;
  let lastNumber = 0;
  let explicitList = [];
  const flushList = () => { if (explicitList.length) result.push(listHtml(explicitList, htmlAttrs, inlineHtml)); explicitList = []; };
  const close = () => { if (list) result.push(`</${list.tag}>`); list = null; };
  for (const source of String(value || '').split(/\r?\n/)) {
    const { text: raw, attrs } = parseLine(source);
    const line = raw.trim();
    if (['n', 'b', 'd'].includes(attrs.l)) { close(); explicitList.push({ text: line, attrs }); continue; }
    flushList();
    if (!line) { close(); result.push(`<p${htmlAttrs(attrs, true)}></p>`); continue; }
    const number = line.match(/^(\d+)[.)]\s+(.+)$/);
    const bullet = /^(?:- |• )/.test(line);
    if (number || bullet) {
      const tag = number ? 'ol' : 'ul';
      const kind = number ? 'number' : line.startsWith('- ') ? 'dash' : 'bullet';
      const nextNumber = number ? Math.max(Number(number[1]), lastNumber + 1) : 0;
      if (!list || list.kind !== kind || (number && list.next !== nextNumber)) {
        close();
        result.push(openList(number ? 'n' : kind === 'dash' ? 'd' : 'b', nextNumber));
        list = { tag, kind, next: nextNumber };
      }
      result.push(`<li${htmlAttrs(attrs)}><p>${inlineHtml(number ? number[2] : line.slice(2))}</p></li>`);
      if (number) { lastNumber = nextNumber; list.next = nextNumber + 1; }
      continue;
    }
    close();
    const heading = line.startsWith('## ');
    const tag = heading ? 'h3' : 'p';
    const indent = raw.startsWith('\t') && !attrs.i ? { ...attrs, i: '1' } : attrs;
    result.push(`<${tag}${htmlAttrs(indent)}>${inlineHtml(heading ? line.slice(3) : line.replace(/^(\d+)\)\s+/, '$1. '))}</${tag}>`);
  }
  close();
  flushList();
  return result.join('') || '<p></p>';
}

function textOf(node) {
  if (node.type === 'text') {
    const value = node.text || '';
    return node.marks?.some(mark => mark.type === 'bold') ? value.split('\n').map(line => line ? `**${line}**` : '').join('\n') : value;
  }
  if (node.type === 'hardBreak') return '\n';
  return (node.content || []).map(textOf).join('');
}

function formatPrefix(attrs = {}) {
  const parts = [];
  if (['left', 'center', 'right', 'justify'].includes(attrs.textAlign)) parts.push(`a=${attrs.textAlign}`);
  if (Number(attrs.indent)) parts.push(`i=${Math.min(5, Number(attrs.indent))}`);
  if (['1', '1.5', '2'].includes(String(attrs.spacing))) parts.push(`s=${attrs.spacing}`);
  if (attrs.shade) parts.push('h=1');
  if (attrs.border) parts.push('b=1');
  if (attrs.listKind) parts.push(`l=${attrs.listKind}`, `d=${attrs.listDepth || 0}`);
  if (attrs.listKind === 'n') parts.push(`n=${attrs.listNumber}`);
  return parts.length ? `[[p:${parts.join(';')}]]` : '';
}

export function jsonToLegacy(document, explicit = false) {
  const lines = [];
  let lastNumber = 0;
  const paragraphPrefix = (attrs = {}) => formatPrefix(explicit && !attrs.textAlign ? { ...attrs, textAlign: 'left' } : attrs);
  function visit(node, listPrefix = '', listAttrs = {}, depth = 0) {
    if (node.type === 'orderedList' || node.type === 'bulletList') {
      let number = Math.max(Number(node.attrs?.start || 1), explicit ? 1 : lastNumber + 1);
      for (const item of node.content || []) {
        const prefix = node.type === 'orderedList' ? `${number++}. ` : node.attrs?.listStyle === 'dash' ? '- ' : '• ';
        const attrs = { ...(item.attrs || {}) };
        if (explicit) Object.assign(attrs, { listKind: node.type === 'orderedList' ? 'n' : node.attrs?.listStyle === 'dash' ? 'd' : 'b', listDepth: depth, listNumber: number - 1 });
        visit(item, prefix, attrs, depth);
        if (node.type === 'orderedList') lastNumber = number - 1;
      }
      return;
    }
    if (node.type === 'listItem') {
      const children = node.content || [];
      const first = children.find(child => child.type === 'paragraph');
      if (first) {
        const attrs = { ...listAttrs };
        for (const [key, value] of Object.entries(first.attrs || {})) if (value !== null && value !== undefined && value !== 0 && value !== false) attrs[key] = value;
        const parts = textOf(first).split('\n');
        parts.forEach((part, index) => lines.push(`${paragraphPrefix(index ? first.attrs || {} : attrs)}${index ? '' : listPrefix}${part}`));
      }
      children.filter(child => child !== first).forEach(child => visit(child, '', {}, ['orderedList', 'bulletList'].includes(child.type) ? depth + 1 : depth));
      return;
    }
    if (node.type === 'paragraph' || node.type === 'heading') {
      const content = textOf(node);
      const prefix = node.type === 'heading' ? '## ' : '';
      content.split('\n').forEach(part => lines.push(part ? `${paragraphPrefix(node.attrs)}${prefix}${part}` : ''));
    }
  }
  (document?.content || []).forEach(node => visit(node));
  return lines.join('\n').replace(/\n+$/, '');
}

const escapeHtml = value => String(value).replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);
const inlineHtml = value => escapeHtml(value).replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>');

function parseLine(source) {
  const match = source.match(/^\[\[p:([a-z0-9;,=.]+)\]\]/);
  if (!match) return { text: source, attrs: {} };
  return { text: source.slice(match[0].length), attrs: Object.fromEntries(match[1].split(';').map(pair => pair.split('='))) };
}

function htmlAttrs(attrs) {
  const properties = [];
  const styles = [];
  if (['left', 'center', 'right', 'justify'].includes(attrs.a)) styles.push(`text-align:${attrs.a}`);
  if (/^[1-5]$/.test(attrs.i || '')) properties.push(`data-indent="${attrs.i}"`);
  if (['1', '1.5', '2'].includes(attrs.s)) properties.push(`data-spacing="${attrs.s}"`);
  if (attrs.h === '1') properties.push('data-shade="1"');
  if (attrs.b === '1') properties.push('data-border="1"');
  if (styles.length) properties.push(`style="${styles.join(';')}"`);
  return properties.length ? ` ${properties.join(' ')}` : '';
}

export function legacyToHtml(value) {
  const result = [];
  let list = null;
  let lastNumber = 0;
  const close = () => { if (list) result.push(`</${list.tag}>`); list = null; };
  for (const source of String(value || '').split(/\r?\n/)) {
    const { text: raw, attrs } = parseLine(source);
    const line = raw.trim();
    if (!line) { close(); result.push('<p></p>'); continue; }
    const number = line.match(/^(\d+)[.)]\s+(.+)$/);
    const bullet = /^(?:- |• )/.test(line);
    if (number || bullet) {
      const tag = number ? 'ol' : 'ul';
      const kind = number ? 'number' : line.startsWith('- ') ? 'dash' : 'bullet';
      const nextNumber = number ? Math.max(Number(number[1]), lastNumber + 1) : 0;
      if (!list || list.kind !== kind || (number && list.next !== nextNumber)) {
        close();
        result.push(number ? `<ol start="${nextNumber}">` : `<ul data-list-style="${kind}">`);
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
  return result.join('') || '<p></p>';
}

function textOf(node) {
  if (node.type === 'text') {
    const value = node.text || '';
    return node.marks?.some(mark => mark.type === 'bold') ? `**${value}**` : value;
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
  return parts.length ? `[[p:${parts.join(';')}]]` : '';
}

export function jsonToLegacy(document) {
  const lines = [];
  let lastNumber = 0;
  function visit(node, listPrefix = '', listAttrs = {}) {
    if (node.type === 'orderedList' || node.type === 'bulletList') {
      let number = Math.max(Number(node.attrs?.start || 1), lastNumber + 1);
      for (const item of node.content || []) {
        const prefix = node.type === 'orderedList' ? `${number++}. ` : node.attrs?.listStyle === 'dash' ? '- ' : '• ';
        visit(item, prefix, item.attrs || {});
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
        lines.push(`${formatPrefix(attrs)}${listPrefix}${textOf(first)}`);
      }
      children.filter(child => child !== first).forEach(child => visit(child));
      return;
    }
    if (node.type === 'paragraph' || node.type === 'heading') {
      const content = textOf(node);
      const prefix = node.type === 'heading' ? '## ' : '';
      lines.push(content ? `${formatPrefix(node.attrs)}${prefix}${content}` : '');
    }
  }
  (document?.content || []).forEach(node => visit(node));
  return lines.join('\n').replace(/\n+$/, '');
}

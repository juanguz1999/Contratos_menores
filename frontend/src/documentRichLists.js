// Reconstruye únicamente listas con metadatos explícitos del editor.
export function openList(kind, number = 1) {
  return kind === 'n' ? `<ol start="${number}">` : `<ul data-list-style="${kind === 'd' ? 'dash' : 'bullet'}"${kind === 'd' ? ` style="list-style-type:'– '"` : ''}>`;
}

export function listHtml(items, htmlAttrs, inlineHtml) {
  const result = [];
  const stack = [];
  const close = () => { const list = stack.pop(); result.push(`</li></${list.tag}>`); };
  for (const item of items) {
    const depth = Math.min(5, Math.max(0, Number(item.attrs.d) || 0), stack.length);
    const kind = item.attrs.l;
    const number = Math.max(1, Number(item.attrs.n) || 1);
    while (stack.length > depth + 1) close();
    let current = stack[depth];
    if (current && (current.kind !== kind || (kind === 'n' && current.next !== number))) {
      close();
      current = null;
    }
    if (current) result.push('</li>');
    else {
      const tag = kind === 'n' ? 'ol' : 'ul';
      result.push(openList(kind, number));
      current = { kind, tag, next: number };
      stack.push(current);
    }
    current.next = number + 1;
    const text = item.text.replace(/^(?:\d+[.)]\s+|[•-]\s+)/, '');
    result.push(`<li${htmlAttrs(item.attrs)}><p>${inlineHtml(text)}</p>`);
  }
  while (stack.length) close();
  return result.join('');
}

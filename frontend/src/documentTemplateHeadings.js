// Jerarquía de la plantilla institucional; independiente del texto enriquecido editable.
export function templateHeading(line) {
  const match = String(line || '').match(/^(#{1,3})\s+(.+)$/);
  return match ? { level: match[1].length, text: match[2] } : null;
}

export function templateLineText(line) {
  const heading = templateHeading(line);
  if (heading) return heading.text;
  return /^[-*] /.test(line) ? line.slice(2) : line;
}

export function distinctTemplateHeadings(lines) {
  return lines.filter((line, index) => {
    const current = templateHeading(line);
    const previous = templateHeading(lines[index - 1]);
    if (!current || !previous || current.level !== previous.level) return true;
    const a = previous.text.trim().toLocaleLowerCase('es');
    const b = current.text.trim().toLocaleLowerCase('es');
    return a !== b;
  });
}

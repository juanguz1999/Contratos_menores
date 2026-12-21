// Solo modifica la vista aislada: conserva el HTML que el administrador publica.
export function mailPreviewDocument(html) {
  const policy = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; form-action 'none'; base-uri 'none'";
  const fitting = '<style>html,body{max-width:100%!important;min-width:0!important}'
    + 'table{max-width:100%!important}td{overflow-wrap:anywhere}'
    + 'img{max-width:100%;object-fit:contain}</style>';
  return `<meta http-equiv="Content-Security-Policy" content="${policy}">`
    + '<meta name="viewport" content="width=device-width,initial-scale=1">' + String(html) + fitting;
}

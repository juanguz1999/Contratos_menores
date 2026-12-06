/* Selector de campos: mejora progresiva; el select original conserva el envio. */
(function () {
 "use strict";
 const select = document.querySelector('.dv-documento select[name="campo"]');
 if (!select || select.dataset.pickerReady || !window.HTMLDialogElement || !HTMLDialogElement.prototype.showModal) return;
 const root = select.closest('.dv-documento');
 function element(tag, cls, value) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (value) node.textContent = value;
  return node;
 }
 function normalizar(value) { return value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim(); }
 const trigger = element('button', 'dv-campo-trigger');
 trigger.type = 'button'; trigger.id = 'dv-campo-trigger';
 trigger.setAttribute('aria-haspopup', 'dialog'); trigger.setAttribute('aria-expanded', 'false');
 const actual = element('span', 'dv-campo-actual');
 const ayuda = element('span', 'dv-campo-buscar', 'Buscar o cambiar');
 trigger.append(actual, ayuda);
 const dialog = element('dialog', 'dv-campo-dialog');
 dialog.id = 'dv-campo-dialog'; dialog.setAttribute('aria-labelledby', 'dv-campo-titulo');
 trigger.setAttribute('aria-controls', dialog.id);
 const header = element('div', 'dv-campo-header');
 const title = element('h2', '', '¿Qué campo necesita corregirse?'); title.id = 'dv-campo-titulo';
 const close = element('button', 'dv-campo-cerrar', 'Cerrar'); close.type = 'button';
 header.append(title, close);
 const searchLabel = element('label', '', 'Buscar campo'); searchLabel.htmlFor = 'dv-campo-search';
 const search = element('input'); search.type = 'search'; search.id = 'dv-campo-search'; search.autocomplete = 'off';
 search.placeholder = 'Ej. plazo, entregables, proveedores';
 const counter = element('p', 'dv-campo-contador'); counter.setAttribute('role', 'status');
 const list = element('ul', 'dv-campo-lista');
 const empty = element('p', 'dv-campo-vacio', 'No se encontraron campos. Pruebe con otra palabra.'); empty.hidden = true;
 const choices = Array.from(select.options).filter(option => !option.disabled).map(option => {
  const row = element('li');
  const button = element('button', 'dv-campo-opcion', option.textContent.trim()); button.type = 'button';
  button.dataset.value = option.value;
  button.addEventListener('click', () => {
   select.value = option.value;
   select.dispatchEvent(new Event('change', {bubbles:true}));
   trigger.dataset.enfocarRevision = 'true';
   dialog.close();
  });
  row.append(button); list.append(row);
  return {row, button, text:normalizar(option.textContent)};
 });
 function actualizar() {
  actual.textContent = select.selectedOptions[0] ? select.selectedOptions[0].textContent.trim() : 'Seleccione el campo';
  choices.forEach(choice => choice.button.setAttribute('aria-pressed', String(choice.button.dataset.value === select.value)));
 }
 function filtrar() {
  const terms = normalizar(search.value).split(/\s+/).filter(Boolean);
  choices.forEach(choice => choice.row.hidden = !terms.every(term => choice.text.includes(term)));
  const total = choices.filter(choice => !choice.row.hidden).length;
  counter.textContent = total + (total === 1 ? ' campo disponible' : ' campos disponibles');
  empty.hidden = total > 0;
 }
 search.addEventListener('input', filtrar);
 search.addEventListener('keydown', event => {
  if (event.key === 'Enter') event.preventDefault();
  if (event.key === 'ArrowDown') {
   const first = choices.find(choice => !choice.row.hidden);
   if (first) { event.preventDefault(); first.button.focus(); }
  }
 });
 list.addEventListener('keydown', event => {
  const visible = choices.filter(choice => !choice.row.hidden);
  const index = visible.findIndex(choice => choice.button === document.activeElement);
  let target;
  if (event.key === 'ArrowDown') target = visible[index + 1];
  if (event.key === 'ArrowUp') target = visible[index - 1];
  if (event.key === 'Home') target = visible[0];
  if (event.key === 'End') target = visible[visible.length - 1];
  if (target) { event.preventDefault(); target.button.focus(); }
  else if (event.key === 'ArrowUp' && index === 0) { event.preventDefault(); search.focus(); }
 });
 dialog.addEventListener('keydown', event => {
  if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); dialog.close(); }
 });
 close.addEventListener('click', () => dialog.close());
 function enfocarRevision() {
  const form = select.closest('form');
  const textarea = form && form.querySelector('textarea[name="observacion"]');
  const section = form && form.closest('#revision-documento');
  if (section) section.scrollIntoView({block:'center', behavior:'smooth'});
  if (textarea) window.setTimeout(() => textarea.focus({preventScroll:true}), 350);
 }
 dialog.addEventListener('close', () => {
  trigger.setAttribute('aria-expanded', 'false');
  if (trigger.dataset.enfocarRevision === 'true') {
   delete trigger.dataset.enfocarRevision;
   enfocarRevision();
  } else trigger.focus();
 });
 dialog.append(header, searchLabel, search, counter, list, empty);
 root.append(dialog);
 trigger.addEventListener('click', () => {
  search.value = ''; actualizar(); filtrar(); list.scrollTop = 0;
  dialog.showModal(); trigger.setAttribute('aria-expanded', 'true'); search.focus();
 });
 select.addEventListener('change', actualizar);
 select.after(trigger); actualizar();
 const label = root.querySelector('label[for="' + select.id + '"]');
 if (label) label.htmlFor = trigger.id;
 select.hidden = true; select.dataset.pickerReady = 'true';
 root.querySelectorAll('[data-observar-campo]').forEach(button => {
  button.addEventListener('click', () => {
   const value = button.dataset.observarCampo;
   if (!Array.from(select.options).some(option => option.value === value)) return;
   select.value = value;
   select.dispatchEvent(new Event('change', {bubbles:true}));
   const field = button.closest('[data-campo-clave]');
   if (field) {
    field.classList.add('dv-campo-marcado');
    window.setTimeout(() => field.classList.remove('dv-campo-marcado'), 1800);
   }
   enfocarRevision();
  });
 });
})();

document.querySelectorAll('.dv-secciones-nav a[href^="#"]').forEach(link => {
 link.addEventListener('click', () => {
  const target = document.getElementById(link.hash.slice(1));
  if (target?.tagName === 'DETAILS') target.open = true;
 });
});

/* Lectura de datos independiente del permiso para revisar. */
(function () {
 "use strict";
 const form = document.querySelector('[data-revision-documento]');
 if (!form) return;
 const observation = form.querySelector('[name="observacion"]');
 form.querySelectorAll('[name="decision"]').forEach(button => {
  button.addEventListener('click', () => {
   observation.required = button.value === 'OBSERVADO';
  });
 });
})();



(function () {
 "use strict";
 const root = document.getElementById('datos-edicion');
 if (!root || root.dataset.lecturaReady) return;
 root.dataset.lecturaReady = 'true';
 const toolbar = root.querySelector('.dv-data-toolbar');
 const input = root.querySelector('#dv-data-search');
 const toggle = root.querySelector('#dv-data-expand');
 const groups = Array.from(root.querySelectorAll('.dv-data-section'));
 const links = Array.from(root.querySelectorAll('[data-lectura-link]'));
 const empty = root.querySelector('.dv-data-no-resultados');
 let previous = null;
 function normalizar(texto) { return texto.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase(); }
 function estado() {
  const all = groups.filter(group => !group.hidden).every(group => group.open);
  toggle.textContent = all ? 'Contraer todo' : 'Expandir todo';
  toggle.setAttribute('aria-expanded', String(all));
 }
 links.forEach(link => link.addEventListener('click', event => {
  const target = document.getElementById(link.hash.slice(1));
  if (!target) return;
  event.preventDefault(); root.open = true; target.open = true;
  target.scrollIntoView({block:'start',behavior:'auto'});
  target.querySelector('summary').focus({preventScroll:true});
 }));
 toggle.addEventListener('click', () => {
  const expandir = toggle.getAttribute('aria-expanded') !== 'true';
  groups.filter(group => !group.hidden).forEach(group => group.open = expandir);
  estado();
 });
 groups.forEach(group => group.addEventListener('toggle', estado));
 input.addEventListener('input', () => {
  const terms = normalizar(input.value).trim().split(/\s+/).filter(Boolean);
  if (terms.length && !previous) previous = groups.map(group => group.open);
  let matches = 0;
  groups.forEach((group, index) => {
   const title = normalizar(group.querySelector('summary').textContent);
   const campos = Array.from(group.querySelectorAll('.dv-dato-campo, .dv-proveedor'));
   campos.forEach(campo => {
    const text = title + ' ' + normalizar(campo.textContent);
    campo.hidden = !terms.every(term => text.includes(term));
   });
   group.hidden = campos.length > 0 && campos.every(campo => campo.hidden);
   if (!group.hidden) matches++;
   if (terms.length) group.open = !group.hidden;
   else if (previous) group.open = previous[index];
  });
  links.forEach(link => { const group = document.getElementById(link.hash.slice(1)); link.hidden = group && group.hidden; });
  empty.hidden = matches > 0;
  if (!terms.length) previous = null;
  estado();
 });
 toolbar.hidden = false; estado();
})();

(() => {
  const normalize = value => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

  function filterRows(form, rows) {
    const query = normalize(form.querySelector('[data-buscar-apartados]').value.trim());
    const visible = new Set();
    rows.forEach(row => {
      if (!query || normalize(row.dataset.busqueda).includes(query)) {
        visible.add(row.querySelector('input').value);
        JSON.parse(row.dataset.ancestros).forEach(id => visible.add(id));
      }
    });
    rows.forEach(row => { row.hidden = !visible.has(row.querySelector('input').value); });
    form.querySelector('[data-sin-resultados]').hidden = visible.size > 0;
  }

  function updateScope(form, rows, dirty = false) {
    const all = form.querySelector('[data-todos]').checked;
    const role = form.querySelector('[name=rol]').value;
    const explicit = new Set(rows.filter(row => row.querySelector('input').checked)
      .map(row => row.querySelector('input').value));
    let count = 0;
    rows.forEach(row => {
      const input = row.querySelector('input');
      const included = JSON.parse(row.dataset.ancestros).some(id => explicit.has(id));
      input.disabled = all || included;
      input.indeterminate = included && !input.checked;
      row.classList.toggle('is-included', included);
      row.querySelector('.sr-included').hidden = !included;
      if (input.checked || included) count += 1;
    });
    form.querySelector('[data-seleccion-cantidad]').textContent = `${count} habilitados`;
    form.querySelector('[data-selector-apartados]').hidden = all;
    form.querySelector('[data-todos-resumen]').hidden = !all;
    form.querySelector('[data-secciones-opciones]').hidden = !role;
    form.querySelector('[data-secciones-placeholder]').hidden = Boolean(role);
    form.querySelector('button[type=submit]').disabled = !role;
    const status = form.querySelector('[data-secciones-estado]');
    status.classList.toggle('is-dirty', dirty);
    const saved = Object.hasOwn(JSON.parse(form.dataset.asignaciones), role);
    status.textContent = !role ? 'Selecciona una especialidad.' : dirty ? 'Cambios sin guardar'
      : saved ? (all ? 'Guardado: todo el documento.' : `Guardado: ${count} apartados habilitados`)
      : 'Sin asignación específica: puede revisar todo el documento.';
  }

  function initialize(form) {
    const assignments = JSON.parse(form.dataset.asignaciones);
    const role = form.querySelector('[name=rol]');
    const rows = Array.from(form.querySelectorAll('[data-apartado]'));
    role.addEventListener('change', () => {
      const selected = assignments[role.value] || [];
      form.querySelector('[data-todos]').checked = selected.length === 0;
      rows.forEach(row => { row.querySelector('input').checked = selected.includes(row.querySelector('input').value); });
      form.querySelector('[data-buscar-apartados]').value = '';
      filterRows(form, rows);
      updateScope(form, rows);
    });
    form.addEventListener('change', event => {
      if (event.target.matches('[data-todos], [name=secciones]')) updateScope(form, rows, true);
    });
    form.querySelector('[data-buscar-apartados]').addEventListener('input', () => filterRows(form, rows));
    form.addEventListener('submit', event => {
      if (!form.querySelector('[data-todos]').checked && !rows.some(row => row.querySelector('input').checked)) {
        event.preventDefault();
        form.querySelector('[data-secciones-estado]').textContent = 'Seleccione al menos un apartado antes de guardar.';
        form.querySelector('[data-buscar-apartados]').focus();
      }
    });
    const params = new URLSearchParams(window.location.search);
    const tipo = form.querySelector('[name=tipo]').value;
    const requested = params.get('revision_tipo') === tipo ? params.get('revision_rol') : null;
    if (requested && Array.from(role.options).some(option => option.value === requested)) {
      role.value = requested;
      role.dispatchEvent(new Event('change'));
    } else {
      updateScope(form, rows);
    }
  }

  document.querySelectorAll('[data-secciones-revision]').forEach(initialize);
})();

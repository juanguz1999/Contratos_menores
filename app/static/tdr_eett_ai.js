(function () {
    const form = document.getElementById('tdrf-form');
    const boton = document.getElementById('tdrf-ai-iniciar');
    if (!form || !boton) return;
    const archivo = document.getElementById('tdrf-archivo');
    const tipo = form.querySelector('[name="tipo_documento"]');
    const estado = document.getElementById('tdrf-ai-estado');
    const avance = document.getElementById('tdrf-ai-avance');
    const avanceDetalle = document.getElementById('tdrf-ai-avance-detalle');
    const avancePorcentaje = document.getElementById('tdrf-ai-avance-porcentaje');
    const avanceProgreso = document.getElementById('tdrf-ai-avance-progreso');
    const avanceRelleno = document.getElementById('tdrf-ai-avance-relleno');
    const textoBoton = boton.querySelector('span');
    const resultados = document.getElementById('tdrf-ai-resultados');
    const modal = document.getElementById('tdrf-ai-modal');
    const modalMeta = document.getElementById('tdrf-ai-modal-meta');
    const barra = document.getElementById('tdrf-ai-barra');
    const progreso = document.getElementById('tdrf-ai-progreso');
    const ocultar = document.getElementById('tdrf-ai-ocultar');
    let revision = 0;
    let timer;
    let focoAnterior;
    let modalOcultado = false;
    function mostrarAvance(revisados, total) {
        const porcentaje = total ? Math.min(99, Math.round(revisados / total * 100)) : 0;
        avance.hidden = false;
        avanceDetalle.textContent = total
            ? 'Revisando ' + revisados + ' de ' + total + ' partes del PDFâ€¦'
            : 'Preparando el PDF para analizarloâ€¦';
        avancePorcentaje.textContent = porcentaje + ' %';
        avanceRelleno.style.width = porcentaje + '%';
        avanceProgreso.setAttribute('aria-valuenow', String(porcentaje));
        boton.disabled = true;
        textoBoton.textContent = 'Revisando documentoâ€¦';
        estado.textContent = '';
    }
    function ocultarAvance() {
        avance.hidden = true;
        avanceRelleno.style.width = '0%';
        avanceProgreso.setAttribute('aria-valuenow', '0');
        textoBoton.textContent = 'Evaluar documento con IA';
    }
    function cerrarModal() {
        if (!modal.classList.contains('active')) return;
        modal.classList.remove('active');
        modal.setAttribute('aria-hidden', 'true');
        document.removeEventListener('keydown', teclaModal);
        if (focoAnterior && focoAnterior.focus) focoAnterior.focus();
    }
    function teclaModal(evento) {
        if (evento.key === 'Escape') { evento.preventDefault(); ocultar.click(); }
        if (evento.key === 'Tab') { evento.preventDefault(); ocultar.focus(); }
    }
    function abrirModal() {
        focoAnterior = document.activeElement;
        modalOcultado = false;
        modalMeta.textContent = 'Preparando el PDF para analizarlo completo.';
        barra.style.width = '0%';
        progreso.setAttribute('aria-valuenow', '0');
        modal.classList.add('active');
        modal.setAttribute('aria-hidden', 'false');
        document.addEventListener('keydown', teclaModal);
        ocultar.focus();
    }
    ocultar.addEventListener('click', function () { modalOcultado = true; cerrarModal(); });
    function linea(destino, etiqueta, valor) {
        if (!valor) return;
        const p = document.createElement('p');
        const nombre = document.createElement('b');
        nombre.textContent = etiqueta + ': ';
        p.append(nombre, document.createTextNode(valor));
        destino.append(p);
    }
    function mostrarHallazgos(datos, restaurado) {
        const hallazgos = Array.isArray(datos.hallazgos) ? datos.hallazgos : [];
        const prioridad = item => {
            const valor = String(item.severidad || '').toLowerCase().trim();
            return ['alta', 'media', 'baja'].includes(valor) ? valor : 'sin clasificar';
        };
        const orden = {alta: 0, media: 1, baja: 2, 'sin clasificar': 3};
        const lista = hallazgos.map((item, indice) => ({item, indice})).sort((a, b) =>
            orden[prioridad(a.item)] - orden[prioridad(b.item)] || a.indice - b.indice);
        const conteos = Object.fromEntries(['alta', 'media', 'baja'].map(p => [p, hallazgos.filter(h => prioridad(h) === p).length]));
        resultados.replaceChildren();
        resultados.hidden = false;
        const cabecera = document.createElement('div');
        cabecera.className = 'dt-ai-resumen';
        const titulo = document.createElement('strong');
        titulo.textContent = hallazgos.length + ' posibles hallazgos Â· ' + (datos.paginas || 'Todas las') + ' pÃ¡ginas revisadas';
        cabecera.append(titulo);
        if (restaurado) {
            const nota = document.createElement('small');
            nota.textContent = 'Ãšltima revisiÃ³n previa' + (datos.archivo_nombre ? ' Â· ' + datos.archivo_nombre : '') + '. Verifique que corresponde al PDF que va a enviar.';
            cabecera.append(nota);
        }
        if (datos.resumen) linea(cabecera, 'Resumen', datos.resumen);
        resultados.append(cabecera);
        if (!hallazgos.length) {
            const vacio = document.createElement('p');
            vacio.textContent = 'La IA no seÃ±alÃ³ inconsistencias. Revise el PDF de todos modos.';
            resultados.append(vacio);
            return;
        }
        const controles = document.createElement('div');
        controles.className = 'dt-ai-controles';
        const filtros = document.createElement('div');
        filtros.className = 'dt-ai-filtros';
        filtros.setAttribute('role', 'group');
        filtros.setAttribute('aria-label', 'Filtrar hallazgos por prioridad');
        const buscar = document.createElement('input');
        buscar.type = 'search';
        buscar.placeholder = 'Buscar en los hallazgosâ€¦';
        buscar.setAttribute('aria-label', 'Buscar en los hallazgos');
        controles.append(filtros, buscar);
        resultados.append(controles);
        const listaVisible = document.createElement('div');
        listaVisible.className = 'dt-ai-lista';
        resultados.append(listaVisible);
        const pie = document.createElement('div');
        pie.className = 'dt-ai-pie';
        const contador = document.createElement('span');
        const mas = document.createElement('button');
        mas.type = 'button';
        mas.className = 'dt-ai-mas';
        mas.textContent = 'Mostrar 10 mÃ¡s';
        pie.append(contador, mas);
        resultados.append(pie);
        let filtro = 'todos';
        let limite = 10;
        function pintar() {
            const termino = buscar.value.toLocaleLowerCase().trim();
            const coincidencias = lista.filter(({item}) =>
                (filtro === 'todos' || prioridad(item) === filtro) &&
                (!termino || [item.tipo, item.pagina, item.evidencia, item.explicacion, item.sugerencia]
                    .some(valor => String(valor || '').toLocaleLowerCase().includes(termino))));
            listaVisible.replaceChildren();
            coincidencias.slice(0, limite).forEach(({item, indice}, posicion) => {
                const tarjeta = document.createElement('details');
                tarjeta.className = 'dt-ai-hallazgo dt-ai-' + prioridad(item).replace(' ', '-');
                if (!termino && filtro === 'todos' && posicion === 0) tarjeta.open = true;
                const sumario = document.createElement('summary');
                const numero = document.createElement('span');
                numero.className = 'dt-ai-numero';
                numero.textContent = String(indice + 1).padStart(2, '0');
                const nombre = document.createElement('strong');
                nombre.textContent = item.tipo || 'Posible inconsistencia';
                const pagina = document.createElement('span');
                pagina.className = 'dt-ai-pagina';
                pagina.textContent = item.pagina ? 'PÃ¡g. ' + item.pagina : 'PÃ¡gina no indicada';
                const badge = document.createElement('span');
                badge.className = 'dt-ai-prioridad dt-ai-' + prioridad(item).replace(' ', '-');
                badge.textContent = prioridad(item);
                sumario.append(numero, nombre, pagina, badge);
                tarjeta.append(sumario);
                const cuerpo = document.createElement('div');
                cuerpo.className = 'dt-ai-cuerpo';
                linea(cuerpo, 'Evidencia', item.evidencia);
                linea(cuerpo, 'Por quÃ© revisarlo', item.explicacion);
                linea(cuerpo, 'Sugerencia', item.sugerencia);
                tarjeta.append(cuerpo);
                listaVisible.append(tarjeta);
            });
            if (!coincidencias.length) {
                const vacio = document.createElement('p');
                vacio.className = 'dt-ai-vacio';
                vacio.textContent = 'No hay hallazgos con este filtro.';
                listaVisible.append(vacio);
            }
            contador.textContent = 'Mostrando ' + Math.min(limite, coincidencias.length) + ' de ' + coincidencias.length + ' hallazgos';
            mas.hidden = coincidencias.length <= limite;
        }
        [['todos', hallazgos.length], ['alta', conteos.alta], ['media', conteos.media], ['baja', conteos.baja]].forEach(([valor, cantidad]) => {
            const opcion = document.createElement('button');
            opcion.type = 'button';
            opcion.className = 'dt-ai-filtro';
            opcion.textContent = (valor === 'todos' ? 'Todos' : valor[0].toUpperCase() + valor.slice(1)) + ' Â· ' + cantidad;
            opcion.setAttribute('aria-pressed', String(filtro === valor));
            opcion.addEventListener('click', () => {
                filtro = valor;
                limite = 10;
                filtros.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b === opcion)));
                pintar();
            });
            filtros.append(opcion);
        });
        buscar.addEventListener('input', () => { limite = 10; pintar(); });
        mas.addEventListener('click', () => { limite += 10; pintar(); });
        pintar();
    }
    async function respuestaJson(respuesta) {
        if (!(respuesta.headers.get('content-type') || '').includes('application/json')) {
            throw new Error(respuesta.status >= 500
                ? 'El servidor no pudo iniciar la revisiÃ³n. IntÃ©ntelo de nuevo; si persiste, avise a TI.'
                : 'La sesiÃ³n o la solicitud no son vÃ¡lidas. Recargue la pÃ¡gina e intÃ©ntelo de nuevo.');
        }
        return respuesta.json();
    }
    function limpiar() {
        revision++;
        clearTimeout(timer);
        cerrarModal();
        boton.disabled = false;
        ocultarAvance();
        estado.textContent = '';
        resultados.replaceChildren();
        resultados.hidden = true;
    }
    archivo.addEventListener('change', limpiar);
    tipo.addEventListener('change', limpiar);
    async function consultar(token, actual, restaurado = false) {
        if (actual !== revision) return;
        try {
            const respuesta = await fetch('/tdr-eett/revision-ia-previa/' + encodeURIComponent(token), {credentials: 'same-origin', cache: 'no-store'});
            const datos = await respuestaJson(respuesta);
            if (!respuesta.ok) throw new Error(datos.detail || 'No se pudo consultar la revisiÃ³n.');
            if (actual !== revision) return;
            if (datos.estado === 'EN_CURSO') {
                const revisados = datos.bloques_revisados || 0;
                const total = datos.total_bloques || 0;
                mostrarAvance(revisados, total);
                modalMeta.textContent = total ? 'Revisando ' + revisados + ' de ' + total + ' partes del PDF.' : 'Extrayendo y preparando el texto del PDFâ€¦';
                const porcentaje = total ? Math.min(95, Math.round(revisados / total * 90)) : 5;
                barra.style.width = porcentaje + '%';
                progreso.setAttribute('aria-valuenow', String(porcentaje));
                timer = setTimeout(() => consultar(token, actual, restaurado), 4000);
                return;
            }
            boton.disabled = false;
            if (datos.estado === 'ERROR') throw new Error(datos.error || 'La revisiÃ³n no pudo completarse.');
            ocultarAvance();
            barra.style.width = '100%';
            progreso.setAttribute('aria-valuenow', '100');
            cerrarModal();
            estado.textContent = '';
            mostrarHallazgos(datos, restaurado);
            if (!modalOcultado) resultados.scrollIntoView({behavior: 'smooth', block: 'nearest'});
        } catch (error) {
            if (actual !== revision) return;
            cerrarModal();
            boton.disabled = false;
            ocultarAvance();
            estado.textContent = error.message;
        }
    }
    boton.addEventListener('click', async () => {
        if (!archivo.files.length) { estado.textContent = 'Primero seleccione el PDF que desea revisar.'; archivo.focus(); return; }
        if (!tipo.value) { estado.textContent = 'Primero seleccione si es TDR o EETT.'; tipo.focus(); return; }
        limpiar();
        const actual = revision;
        mostrarAvance(0, 0);
        abrirModal();
        const datos = new FormData();
        datos.append('file', archivo.files[0]);
        datos.append('tipo_documento', tipo.value);
        const csrf = form.querySelector('[name="csrf_token"]');
        const headers = {};
        if (csrf) { datos.append('csrf_token', csrf.value); headers['X-CSRFToken'] = csrf.value; }
        try {
            const respuesta = await fetch('/tdr-eett/revision-ia-previa', {method: 'POST', body: datos, headers, credentials: 'same-origin'});
            const data = await respuestaJson(respuesta);
            if (!respuesta.ok) throw new Error(data.error || data.detail || 'No se pudo iniciar la revisiÃ³n.');
            consultar(data.token, actual);
        } catch (error) {
            if (actual !== revision) return;
            cerrarModal();
            boton.disabled = false;
            ocultarAvance();
            estado.textContent = error.message;
        }
    });
    if (!archivo.files.length) {
        fetch('/tdr-eett/revision-ia-previa/ultima', {credentials: 'same-origin', cache: 'no-store'})
            .then(respuestaJson)
            .then(data => {
                if (archivo.files.length || data.estado === 'SIN_REVISION' || !data.token) return;
                consultar(data.token, revision, true);
            })
            .catch(() => {});
    }
})();

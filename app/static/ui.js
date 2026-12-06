/*
 * Comportamiento común de la interfaz (lo carga base.html al final del body,
 * después de sus propios scripts):
 *
 *  1. Diálogo de confirmación del sistema: window.AmsacConfirmar(mensaje,
 *     opciones) -> Promise<boolean>, y el manejador global de data-confirm.
 *  2. Zona de arrastrar y soltar alrededor de cada <input type="file">
 *     (excluir con data-sin-zona en el input).
 *  3. Envío con barra de progreso de los formularios POST con archivos
 *     (XMLHttpRequest; excluir con data-sin-progreso en el form).
 *  4. Borrador de seguridad: antes de enviar un formulario POST se guarda lo
 *     escrito en sessionStorage y se recupera si el envío no llegó (p. ej.
 *     la sesión había vencido). Excluir con data-sin-borrador en el form.
 *  5. Aviso de vencimiento de la sesión (5 minutos antes).
 *  6. Campana de avisos de la cabecera.
 *  7. Apariencia (tema claro u oscuro).
 *  8. Tablas que no caben en su ancho: se muestran como tarjetas.
 *
 * Todo va dentro de try/catch: un fallo aquí nunca debe impedir usar la
 * página. Puede ejecutarse dos veces en la misma ventana (cuando una subida
 * reemplaza el documento con la respuesta), por eso los temporizadores se
 * guardan en window.__amsacUi y se reinician.
 */
(function () {
    "use strict";

    var estadoPrevio = window.__amsacUi;
    if (estadoPrevio && estadoPrevio.timers) {
        estadoPrevio.timers.forEach(function (t) { clearInterval(t); clearTimeout(t); });
    }
    if (estadoPrevio && estadoPrevio.limpiarSesion) estadoPrevio.limpiarSesion();
    var UI = window.__amsacUi = { timers: [] };

    function seguro(nombre, fn) {
        try { fn(); } catch (error) {
            if (window.console && console.warn) console.warn("[ui.js] " + nombre + ":", error);
        }
    }

    function crear(etiqueta, clase, texto) {
        var el = document.createElement(etiqueta);
        if (clase) el.className = clase;
        if (texto != null) el.textContent = texto;
        return el;
    }

    function tamanoLegible(bytes) {
        if (bytes < 1024) return bytes + " B";
        if (bytes < 1024 * 1024) return Math.max(1, Math.round(bytes / 1024)) + " KB";
        return (bytes / (1024 * 1024)).toFixed(1).replace(".", ",") + " MB";
    }

    var ICONO_ALERTA = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><use href="/static/vendor/lucide/icons.svg#lucide-triangle-alert"></use></svg>';
    var ICONO_PREGUNTA = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><use href="/static/vendor/lucide/icons.svg#lucide-circle-help"></use></svg>';
    var ICONO_RELOJ = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><use href="/static/vendor/lucide/icons.svg#lucide-clock-3"></use></svg>';
    var ICONO_SUBIR = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><use href="/static/vendor/lucide/icons.svg#lucide-upload"></use></svg>';

    // =====================================================================
    // 1. DIÁLOGO DE CONFIRMACIÓN
    // =====================================================================
    var dialogo = null;
    var resolverPendiente = null;

    function construirDialogo() {
        if (dialogo && document.body.contains(dialogo)) return dialogo;
        dialogo = document.createElement("dialog");
        dialogo.className = "amsac-dialogo";
        dialogo.setAttribute("role", "alertdialog");
        dialogo.setAttribute("aria-modal", "true");
        dialogo.setAttribute("aria-labelledby", "amsac-dialogo-titulo");
        dialogo.setAttribute("aria-describedby", "amsac-dialogo-mensaje");
        dialogo.innerHTML =
            '<div class="amsac-dialogo-cuerpo">' +
            '<span class="amsac-dialogo-icono" aria-hidden="true"></span>' +
            '<div class="amsac-dialogo-texto">' +
            '<h2 id="amsac-dialogo-titulo"></h2>' +
            '<p id="amsac-dialogo-mensaje"></p>' +
            '</div></div>' +
            '<div class="amsac-dialogo-acciones">' +
            '<button type="button" class="btn ghost" data-respuesta="no">Cancelar</button>' +
            '<button type="button" class="btn" data-respuesta="si">Aceptar</button>' +
            '</div>';
        document.body.appendChild(dialogo);
        dialogo.addEventListener("click", function (event) {
            var boton = event.target.closest("[data-respuesta]");
            if (boton) cerrarDialogo(boton.getAttribute("data-respuesta") === "si");
        });
        // Esc: el navegador dispara "cancel"; se responde "no".
        dialogo.addEventListener("cancel", function (event) {
            event.preventDefault();
            cerrarDialogo(false);
        });
        // Si el navegador lo cierra por su cuenta, cuenta como "no".
        dialogo.addEventListener("close", function () {
            if (resolverPendiente) cerrarDialogo(false);
        });
        return dialogo;
    }

    var focoAntesDelDialogo = null;

    function cerrarDialogo(respuesta) {
        if (dialogo && dialogo.open) dialogo.close();
        var resolver = resolverPendiente;
        resolverPendiente = null;
        var foco = focoAntesDelDialogo;
        focoAntesDelDialogo = null;
        if (foco && document.body.contains(foco) && foco.focus) {
            try { foco.focus({ preventScroll: true }); } catch (e) { foco.focus(); }
        }
        if (resolver) resolver(respuesta);
    }

    /**
     * Pide confirmación con el diálogo del sistema.
     * opciones: { titulo, boton (texto del botón de confirmar), cancelar,
     *             peligro (estilo rojo y foco inicial en Cancelar) }
     * Devuelve una promesa con true (confirmó) o false.
     */
    window.AmsacConfirmar = function (mensaje, opciones) {
        opciones = opciones || {};
        var dlg;
        try {
            dlg = construirDialogo();
            if (typeof dlg.showModal !== "function") throw new Error("sin <dialog>");
        } catch (e) {
            return Promise.resolve(window.confirm(mensaje));
        }
        if (resolverPendiente) cerrarDialogo(false);
        var peligro = !!opciones.peligro;
        dlg.classList.toggle("peligro", peligro);
        dlg.querySelector(".amsac-dialogo-icono").innerHTML = peligro ? ICONO_ALERTA : ICONO_PREGUNTA;
        dlg.querySelector("#amsac-dialogo-titulo").textContent =
            opciones.titulo || (peligro ? "Confirme esta acción" : "Confirmar");
        dlg.querySelector("#amsac-dialogo-mensaje").textContent = String(mensaje || "");
        var si = dlg.querySelector('[data-respuesta="si"]');
        var no = dlg.querySelector('[data-respuesta="no"]');
        si.textContent = opciones.boton || "Aceptar";
        no.textContent = opciones.cancelar || "Cancelar";
        si.className = "btn" + (peligro ? " danger" : "");
        focoAntesDelDialogo = document.activeElement;
        return new Promise(function (resolve) {
            resolverPendiente = resolve;
            dlg.showModal();
            (peligro ? no : si).focus();
        });
    };

    // Texto del botón que envía, sin espacios de sobra (para "Enviar a
    // aprobación" en lugar de un genérico "Aceptar").
    function textoDeBoton(boton) {
        if (!boton) return "";
        var texto = (boton.value && boton.tagName === "INPUT") ? boton.value : boton.textContent;
        texto = (texto || "").replace(/\s+/g, " ").trim();
        return texto.length > 0 && texto.length <= 40 ? texto : "";
    }

    function atributo(nombre, boton, form) {
        if (boton && boton.hasAttribute(nombre)) return boton.getAttribute(nombre);
        if (form && form.hasAttribute(nombre)) return form.getAttribute(nombre);
        return null;
    }

    // <form data-confirm="..."> o <button data-confirm="...">. Opcionales:
    // data-confirm-boton (texto del botón), data-confirm-titulo y
    // data-confirm-peligro. Se registra en captura para correr antes que
    // los demás manejadores: si se confirma, el formulario se vuelve a
    // enviar con requestSubmit() y siguen los demás (bloqueo, subida…).
    document.addEventListener("submit", function (event) {
        var form = event.target;
        var boton = event.submitter || null;
        var mensaje = atributo("data-confirm", boton, form);
        if (!mensaje) return;
        if (form.__amsacConfirmado) {
            form.__amsacConfirmado = false;
            return;
        }
        event.preventDefault();
        event.stopImmediatePropagation();
        if (form.dataset.enviando === "1") return;

        var peligro = atributo("data-confirm-peligro", boton, form) !== null
            || !!(boton && boton.classList.contains("danger"))
            || /no se puede deshacer/i.test(mensaje);
        window.AmsacConfirmar(mensaje, {
            titulo: atributo("data-confirm-titulo", boton, form) || undefined,
            boton: atributo("data-confirm-boton", boton, form) || textoDeBoton(boton) || "Aceptar",
            peligro: peligro
        }).then(function (ok) {
            if (!ok) return;
            form.__amsacConfirmado = true;
            try {
                if (typeof form.requestSubmit === "function") {
                    if (boton && boton.form === form) form.requestSubmit(boton);
                    else form.requestSubmit();
                    // Si la validación del navegador detuvo el envío, no hubo
                    // evento submit: el próximo intento debe confirmarse de nuevo.
                    form.__amsacConfirmado = false;
                } else {
                    form.__amsacConfirmado = false;
                    if (boton && boton.name) {
                        var oculto = document.createElement("input");
                        oculto.type = "hidden";
                        oculto.name = boton.name;
                        oculto.value = boton.value;
                        form.appendChild(oculto);
                    }
                    form.submit();
                }
            } catch (e) {
                form.__amsacConfirmado = false;
                form.submit();
            }
        });
    }, true);

    // =====================================================================
    // 2. ZONA DE ARRASTRAR Y SOLTAR
    // =====================================================================
    function describirAccept(input) {
        var accept = (input.getAttribute("accept") || "").toLowerCase();
        var extensiones = [];
        accept.split(",").forEach(function (parte) {
            parte = parte.trim();
            if (!parte) return;
            var nombre = parte === "application/pdf" ? "pdf" : (parte.charAt(0) === "." ? parte.slice(1) : "");
            if (nombre && extensiones.indexOf(nombre) === -1) extensiones.push(nombre);
        });
        return extensiones.map(function (e) { return e.toUpperCase(); }).join(", ");
    }

    function aceptaArchivo(input, archivo) {
        var accept = (input.getAttribute("accept") || "").toLowerCase();
        if (!accept) return true;
        var nombre = (archivo.name || "").toLowerCase();
        var tipo = (archivo.type || "").toLowerCase();
        return accept.split(",").some(function (parte) {
            parte = parte.trim();
            if (!parte) return false;
            if (parte.charAt(0) === ".") return nombre.slice(-parte.length) === parte;
            if (parte.slice(-2) === "/*") return tipo.indexOf(parte.slice(0, -1)) === 0;
            return tipo === parte;
        });
    }

    function pintarArchivos(zona, input) {
        var salida = zona.querySelector(".amsac-zona-archivo");
        var quitar = zona.querySelector(".amsac-zona-quitar");
        var archivos = input.files ? Array.prototype.slice.call(input.files) : [];
        zona.classList.toggle("con-archivo", archivos.length > 0);
        if (!archivos.length) {
            salida.textContent = "";
            quitar.hidden = true;
            return;
        }
        salida.textContent = archivos.map(function (f) {
            return f.name + " · " + tamanoLegible(f.size);
        }).join("; ");
        quitar.hidden = false;
    }

    function prepararZona(input) {
        if (input.__amsacZona || input.hasAttribute("data-sin-zona")) return;
        input.__amsacZona = true;
        var zona = crear("div", "amsac-zona");
        var formatos = describirAccept(input);
        var max = input.getAttribute("data-max-mb");
        var detalle = [formatos, max ? "máximo " + max + " MB" : ""].filter(Boolean).join(" · ");
        var varios = input.multiple;
        var guia = crear("div", "amsac-zona-guia");
        guia.setAttribute("aria-hidden", "true");
        guia.innerHTML = '<span class="amsac-zona-icono">' + ICONO_SUBIR + '</span>';
        var textos = crear("span", "amsac-zona-textos");
        var principal = crear("span", "amsac-zona-principal");
        principal.appendChild(document.createTextNode(varios ? "Arrastre los archivos aquí o " : "Arrastre el archivo aquí o "));
        principal.appendChild(crear("span", "amsac-zona-elegir", "elíjalo de su equipo"));
        textos.appendChild(principal);
        if (detalle) textos.appendChild(crear("span", "amsac-zona-detalle", detalle));
        guia.appendChild(textos);

        var estado = crear("div", "amsac-zona-estado");
        var salida = crear("span", "amsac-zona-archivo");
        salida.setAttribute("aria-live", "polite");
        var quitar = crear("button", "amsac-zona-quitar", "Quitar");
        quitar.type = "button";
        quitar.hidden = true;
        quitar.setAttribute("aria-label", "Quitar el archivo elegido");
        estado.appendChild(salida);
        estado.appendChild(quitar);

        input.parentNode.insertBefore(zona, input);
        zona.appendChild(guia);
        zona.appendChild(input);
        zona.appendChild(estado);
        input.classList.add("amsac-zona-input");

        input.addEventListener("change", function () { pintarArchivos(zona, input); });
        quitar.addEventListener("click", function () {
            input.value = "";
            input.dispatchEvent(new Event("change", { bubbles: true }));
            input.focus();
        });

        var profundidad = 0;
        zona.addEventListener("dragenter", function (event) {
            if (!event.dataTransfer || Array.prototype.indexOf.call(event.dataTransfer.types || [], "Files") === -1) return;
            event.preventDefault();
            profundidad++;
            zona.classList.add("arrastrando");
        });
        zona.addEventListener("dragover", function (event) {
            if (!event.dataTransfer) return;
            event.preventDefault();
            event.dataTransfer.dropEffect = input.disabled ? "none" : "copy";
        });
        zona.addEventListener("dragleave", function () {
            profundidad = Math.max(0, profundidad - 1);
            if (!profundidad) zona.classList.remove("arrastrando");
        });
        zona.addEventListener("drop", function (event) {
            event.preventDefault();
            profundidad = 0;
            zona.classList.remove("arrastrando");
            if (input.disabled || !event.dataTransfer || !event.dataTransfer.files.length) return;
            var elegidos = Array.prototype.slice.call(event.dataTransfer.files);
            if (!varios) elegidos = elegidos.slice(0, 1);
            var rechazados = elegidos.filter(function (f) { return !aceptaArchivo(input, f); });
            var previo = zona.querySelector(".file-size-error");
            if (previo) previo.remove();
            if (rechazados.length) {
                var aviso = crear("div", "file-size-error",
                    "El archivo " + rechazados[0].name + " no es del tipo permitido" +
                    (formatos ? " (" + formatos + ")" : "") + ". Elija otro archivo.");
                aviso.setAttribute("role", "alert");
                zona.appendChild(aviso);
                return;
            }
            try {
                var dt = new DataTransfer();
                elegidos.forEach(function (f) { dt.items.add(f); });
                input.files = dt.files;
            } catch (e) {
                input.files = event.dataTransfer.files;
            }
            // Mismo camino que al elegir con el botón: validación de tamaño
            // (base.html), validación previa de firma (TDR), etc.
            input.dispatchEvent(new Event("change", { bubbles: true }));
            input.focus({ preventScroll: true });
        });
        pintarArchivos(zona, input);
    }

    function prepararZonas(raiz) {
        (raiz || document).querySelectorAll("input[type=file]").forEach(function (input) {
            seguro("zona de arrastre", function () { prepararZona(input); });
        });
    }

    // Soltar un archivo fuera de una zona no debe abrirlo en la pestaña (se
    // perdería lo escrito en la página).
    window.addEventListener("dragover", function (event) {
        if (!event.target.closest || !event.target.closest(".amsac-zona")) event.preventDefault();
    });
    window.addEventListener("drop", function (event) {
        if (!event.target.closest || !event.target.closest(".amsac-zona")) event.preventDefault();
    });

    // =====================================================================
    // 4. BORRADOR DE SEGURIDAD DE LOS FORMULARIOS
    // =====================================================================
    var CLAVE_PENDIENTE = "amsac-envio-pendiente";
    var PREFIJO_BORRADOR = "amsac-borrador:";
    var VIGENCIA_BORRADOR = 12 * 60 * 60 * 1000;

    function almacen() {
        try { return window.sessionStorage; } catch (e) { return null; }
    }

    function claveBorrador(form) {
        var nombre = form.getAttribute("name") || form.id || "";
        if (!nombre) {
            var formularios = Array.prototype.slice.call(document.querySelectorAll("form"));
            nombre = (form.getAttribute("action") || "") + "#" + formularios.indexOf(form);
        }
        return PREFIJO_BORRADOR + location.pathname + ":" + nombre;
    }

    function camposDeTexto(form) {
        return Array.prototype.filter.call(form.elements || [], function (el) {
            if (!el.name || el.disabled || el.readOnly) return false;
            if (el.tagName === "TEXTAREA") return true;
            if (el.tagName !== "INPUT") return false;
            return /^(text|email|number|tel|url|search|date)$/i.test(el.type || "text");
        });
    }

    function guardarBorrador(form) {
        var ss = almacen();
        if (!ss || form.hasAttribute("data-sin-borrador")) return;
        var campos = camposDeTexto(form).map(function (el) { return { n: el.name, v: el.value }; });
        if (!campos.some(function (c) { return (c.v || "").trim(); })) return;
        var clave = claveBorrador(form);
        ss.setItem(clave, JSON.stringify({ ruta: location.pathname, t: Date.now(), campos: campos }));
        ss.setItem(CLAVE_PENDIENTE, clave);
    }

    function olvidarBorrador(ss, clave) {
        try {
            ss.removeItem(CLAVE_PENDIENTE);
            if (clave) ss.removeItem(clave);
        } catch (e) { /* sin almacenamiento */ }
    }

    // Al cargar: ¿el último envío llegó? Éxito = mensaje de éxito o
    // navegación a otra página sin mensaje de error. Si se volvió a la misma
    // página sin éxito (p. ej. tras iniciar sesión otra vez), se rellenan los
    // campos que estén vacíos.
    function revisarBorrador() {
        var ss = almacen();
        if (!ss) return;
        var clave = ss.getItem(CLAVE_PENDIENTE);
        if (!clave) return;
        var datos = null;
        try { datos = JSON.parse(ss.getItem(clave) || "null"); } catch (e) { datos = null; }
        if (!datos || !datos.campos || Date.now() - (datos.t || 0) > VIGENCIA_BORRADOR) {
            olvidarBorrador(ss, clave);
            return;
        }
        var ruta = location.pathname;
        if (/^\/(login|auth)(\/|$)/.test(ruta)) return;  // se espera el regreso
        var exito = document.querySelector(".flash-stack .notice.success");
        var error = document.querySelector(".flash-stack .notice.danger, .flash-stack .notice.warning");
        if (exito) { olvidarBorrador(ss, clave); return; }
        if (ruta !== datos.ruta) {
            if (!error) olvidarBorrador(ss, clave);
            return;
        }
        var form = null;
        document.querySelectorAll("form").forEach(function (f) {
            if (!form && claveBorrador(f) === clave) form = f;
        });
        olvidarBorrador(ss, clave);
        if (!form) return;
        var porNombre = {};
        datos.campos.forEach(function (c) { (porNombre[c.n] = porNombre[c.n] || []).push(c.v); });
        var vistos = {};
        var restaurados = 0;
        camposDeTexto(form).forEach(function (el) {
            var i = vistos[el.name] = (vistos[el.name] || 0) + 1;
            var lista = porNombre[el.name];
            var valor = lista && lista[i - 1];
            if (!valor || !String(valor).trim() || (el.value || "").trim()) return;
            el.value = valor;
            el.dispatchEvent(new Event("input", { bubbles: true }));
            el.dispatchEvent(new Event("change", { bubbles: true }));
            restaurados++;
        });
        if (!restaurados) return;
        var aviso = crear("div", "notice info amsac-recuperado");
        aviso.setAttribute("role", "status");
        aviso.innerHTML = ICONO_RELOJ;
        var texto = crear("div", "amsac-recuperado-texto");
        texto.appendChild(crear("b", "", "Recuperamos lo que había escrito."));
        texto.appendChild(document.createTextNode(
            " El envío anterior no se completó (por ejemplo, porque la sesión venció). Revise los datos y vuelva a enviarlos."
            + (form.querySelector("input[type=file]") ? " Los archivos adjuntos deben elegirse de nuevo." : "")));
        aviso.appendChild(texto);
        form.parentNode.insertBefore(aviso, form);
    }

    // =====================================================================
    // 3. ENVÍO CON BARRA DE PROGRESO
    // =====================================================================
    var panelSubida = null;

    function mostrarPanelSubida() {
        if (panelSubida && document.body.contains(panelSubida)) return panelSubida;
        panelSubida = crear("div", "amsac-subida");
        panelSubida.setAttribute("role", "status");
        panelSubida.innerHTML =
            '<div class="amsac-subida-cab"><span class="amsac-subida-icono" aria-hidden="true">' + ICONO_SUBIR + '</span>' +
            '<span class="amsac-subida-titulo"></span></div>' +
            '<div class="amsac-subida-barra" role="progressbar" aria-label="Avance de la subida" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0">' +
            '<span class="amsac-subida-relleno"></span></div>' +
            '<p class="amsac-subida-detalle"></p>';
        document.body.appendChild(panelSubida);
        return panelSubida;
    }

    function actualizarSubida(titulo, porcentaje, detalle, tono) {
        var panel = mostrarPanelSubida();
        panel.classList.toggle("error", tono === "error");
        panel.classList.toggle("indeterminado", porcentaje === null);
        panel.setAttribute("role", tono === "error" ? "alert" : "status");
        panel.querySelector(".amsac-subida-titulo").textContent = titulo;
        panel.querySelector(".amsac-subida-detalle").textContent = detalle || "";
        var barra = panel.querySelector(".amsac-subida-barra");
        var relleno = panel.querySelector(".amsac-subida-relleno");
        if (porcentaje === null) {
            barra.removeAttribute("aria-valuenow");
            relleno.style.width = "";
        } else {
            barra.setAttribute("aria-valuenow", String(porcentaje));
            relleno.style.width = porcentaje + "%";
        }
        var cerrar = panel.querySelector(".amsac-subida-cerrar");
        if (tono === "error" && !cerrar) {
            cerrar = crear("button", "btn ghost sm amsac-subida-cerrar", "Cerrar");
            cerrar.type = "button";
            cerrar.addEventListener("click", function () { panel.remove(); });
            panel.appendChild(cerrar);
        } else if (tono !== "error" && cerrar) {
            cerrar.remove();
        }
    }

    // Deshace el bloqueo de doble envío de base.html (solo los botones que
    // bloqueó él: los que la página deshabilitó a propósito siguen así).
    function liberarFormulario(form) {
        delete form.dataset.enviando;
        form.__amsacSubiendo = false;
        form.removeAttribute("aria-busy");
        form.querySelectorAll("button, input[type=submit]").forEach(function (b) {
            if (b.dataset.bloqueoEnvio) {
                b.disabled = false;
                delete b.dataset.bloqueoEnvio;
            }
            if (b.dataset.textoOriginal) {
                b.innerHTML = b.dataset.textoOriginal;
                delete b.dataset.textoOriginal;
            }
        });
    }

    function errorDeSubida(form, mensaje, foco) {
        // El bloqueo de base.html se aplica en el ciclo siguiente al envío:
        // se libera después de él.
        setTimeout(function () {
            liberarFormulario(form);
            actualizarSubida("No se pudo enviar", 0, mensaje, "error");
            var destino = foco && document.body.contains(foco) ? foco : form.querySelector("button[type=submit], button:not([type])");
            if (destino && destino.focus) destino.focus();
        }, 0);
    }

    function sinFragmento(url) {
        return String(url || "").split("#")[0];
    }

    function archivosElegidos(form) {
        return Array.prototype.filter.call(form.elements || [], function (el) {
            return el.type === "file" && !el.disabled && el.files && el.files.length;
        });
    }

    // Reemplaza la página por la respuesta HTML del servidor (formularios
    // que responden una página, o la página de error). La URL se cambia
    // ANTES de escribir, para que los scripts de la página nueva lean la
    // ruta y el ancla correctas.
    function mostrarRespuesta(xhr) {
        // Un error HTML vuelve a mostrar el formulario. Mantener su ruta GET,
        // para que recargar no abra el endpoint POST de guardado.
        var destino = xhr.status >= 400 ? location.href : xhr.responseURL || location.href;
        var hash = "";
        if (sinFragmento(destino).split("?")[0] === location.pathname) hash = location.hash;
        try { history.replaceState(null, "", sinFragmento(destino) + hash); } catch (e) { /* otra URL */ }
        document.open();
        document.write(xhr.responseText);
        document.close();
        if (hash) {
            setTimeout(function () {
                var el = document.getElementById(decodeURIComponent(hash.slice(1)));
                if (el && el.scrollIntoView) el.scrollIntoView();
            }, 0);
        }
    }

    function navegarA(destino) {
        var actual = sinFragmento(location.href);
        var nuevo = new URL(destino, location.href);
        if (sinFragmento(nuevo.href) === actual) {
            // Misma página con otra ancla: asignar la URL solo movería el
            // scroll, sin mostrar el resultado; se recarga.
            history.replaceState(null, "", nuevo.href);
            location.reload();
        } else {
            location.assign(nuevo.href);
        }
    }

    function enviarConProgreso(form, submitter) {
        var datos;
        try {
            datos = new FormData(form, submitter || undefined);
        } catch (e) {
            datos = new FormData(form);
            if (submitter && submitter.name) datos.append(submitter.name, submitter.value || "");
        }
        var archivos = archivosElegidos(form);
        var nombres = [];
        archivos.forEach(function (input) {
            Array.prototype.forEach.call(input.files, function (f) { nombres.push(f.name); });
        });
        var titulo = nombres.length === 1 ? "Subiendo «" + nombres[0] + "»" : "Subiendo " + nombres.length + " archivos";
        form.__amsacSubiendo = true;
        actualizarSubida(titulo, 0, "Preparando el envío…");

        var xhr = new XMLHttpRequest();
        var accion = form.getAttribute("action") ? form.action : location.href;
        xhr.open("POST", accion, true);
        xhr.setRequestHeader("X-Amsac-Subida", "1");
        xhr.setRequestHeader("Accept", "text/html,application/json;q=0.9");

        xhr.upload.onprogress = function (event) {
            if (!event.lengthComputable) {
                actualizarSubida(titulo, null, "Enviando…");
                return;
            }
            var pct = Math.min(100, Math.round(event.loaded / event.total * 100));
            actualizarSubida(titulo, pct, pct + " % · " + tamanoLegible(event.loaded) + " de " + tamanoLegible(event.total));
        };
        xhr.upload.onload = function () {
            actualizarSubida("Archivo recibido", null, "El servidor está revisando y guardando el documento. No cierre esta página.");
        };
        xhr.onerror = function () {
            errorDeSubida(form, "Se perdió la conexión con el servidor. Revise su conexión e intente nuevamente; lo escrito sigue en el formulario.", submitter);
        };
        xhr.onabort = function () {
            errorDeSubida(form, "El envío se canceló antes de terminar. Puede volver a intentarlo.", submitter);
        };
        xhr.onload = function () {
            var tipo = (xhr.getResponseHeader("Content-Type") || "").toLowerCase();
            if (xhr.status === 413) {
                var max = archivos.length ? archivos[0].getAttribute("data-max-mb") : null;
                errorDeSubida(form, "El archivo es demasiado grande para el servidor" +
                    (max ? " (máximo " + max + " MB)" : "") + ". Redúzcalo y vuelva a intentarlo.", submitter);
                return;
            }
            if (xhr.status === 200 && tipo.indexOf("application/json") !== -1) {
                var respuesta = null;
                try { respuesta = JSON.parse(xhr.responseText); } catch (e) { respuesta = null; }
                if (respuesta && respuesta.redirect) {
                    actualizarSubida("Listo", 100, "Abriendo el resultado…");
                    navegarA(respuesta.redirect);
                    return;
                }
            }
            // Página completa de la aplicación (resultado o página de error).
            if (tipo.indexOf("text/html") !== -1 && /id=["']contenido["']/.test(xhr.responseText)) {
                mostrarRespuesta(xhr);
                return;
            }
            errorDeSubida(form, "El servidor respondió con un error (código " + xhr.status +
                "). Intente nuevamente en unos minutos; si se repite, comuníquese con TI.", submitter);
        };
        xhr.send(datos);
    }

    // Manejador en burbuja, registrado después del bloqueo de doble envío de
    // base.html: solo actúa si nadie canceló el envío (validaciones de la
    // página, confirmación rechazada, firma inválida…).
    document.addEventListener("submit", function (event) {
        if (event.defaultPrevented) return;
        var form = event.target;
        if ((form.getAttribute("method") || "get").toLowerCase() !== "post") return;
        if (form.getAttribute("target") === "_blank") return;
        seguro("borrador", function () { guardarBorrador(form); });
        if (form.hasAttribute("data-sin-progreso")) return;
        if (!window.XMLHttpRequest || !window.FormData) return;
        if (!archivosElegidos(form).length) return;
        if (form.__amsacSubiendo) { event.preventDefault(); return; }
        event.preventDefault();
        try {
            enviarConProgreso(form, event.submitter || null);
        } catch (error) {
            // Si algo falla al preparar el envío, se envía de la forma normal.
            if (window.console) console.warn("[ui.js] subida:", error);
            form.__amsacSubiendo = false;
            form.submit();
        }
    });

    // =====================================================================
    // 5. AVISO DE VENCIMIENTO DE LA SESIÓN
    // =====================================================================
    // La cookie de sesión dura el plazo configurado desde la última petición (SessionMiddleware
    // la vuelve a emitir en cada respuesta). Cada carga de página la renueva;
    // la marca se comparte entre pestañas con localStorage.
    function iniciarAvisoSesion() {
        var segundos = parseInt(document.body.getAttribute("data-sesion-segundos") || "0", 10);
        if (!segundos || !document.body.getAttribute("data-usuario")) return;
        var CLAVE = "amsac-sesion-renovada";
        var ANTICIPO = 5 * 60 * 1000;
        var MARGEN = 30 * 1000;
        var ultima = Date.now();
        var actividad = ultima;
        var intento = 0;
        var renovando = false;
        var sinSesion = false;
        var INTERVALO = Math.min(5 * 60 * 1000, segundos * 1000 / 3);
        var descartado = false;
        var aviso = null;

        function marcar() {
            ultima = Date.now();
            descartado = false;
            try { localStorage.setItem(CLAVE, String(ultima)); } catch (e) { /* sin almacenamiento */ }
        }
        function vence() {
            var otra = 0;
            try { otra = parseInt(localStorage.getItem(CLAVE) || "0", 10) || 0; } catch (e) { otra = 0; }
            return Math.max(ultima, otra) + segundos * 1000 - MARGEN;
        }
        function quitar() {
            if (aviso) aviso.remove();
            aviso = null;
        }
        function pintar(vencida, minutos, detalleError) {
            if (!aviso || !document.body.contains(aviso)) {
                aviso = crear("div", "amsac-sesion");
                aviso.setAttribute("role", "alert");
                aviso.innerHTML = '<span class="amsac-sesion-icono" aria-hidden="true">' + ICONO_RELOJ + '</span>' +
                    '<div class="amsac-sesion-texto"><b class="amsac-sesion-titulo"></b><p class="amsac-sesion-detalle"></p>' +
                    '<div class="amsac-sesion-acciones"></div></div>' +
                    '<button type="button" class="amsac-sesion-cerrar" aria-label="Cerrar aviso" title="Cerrar">&times;</button>';
                aviso.querySelector(".amsac-sesion-cerrar").addEventListener("click", function () {
                    descartado = true;
                    quitar();
                });
                document.body.appendChild(aviso);
            }
            var clave = (vencida ? "v" : "p" + minutos) + (detalleError || "");
            if (aviso.getAttribute("data-estado") === clave) return;
            aviso.setAttribute("data-estado", clave);
            aviso.classList.toggle("vencida", vencida);
            aviso.querySelector(".amsac-sesion-titulo").textContent = vencida
                ? "Su sesión venció por inactividad."
                : "Su sesión vencerá en " + (minutos <= 1 ? "1 minuto" : minutos + " minutos") + ". Guarde su trabajo.";
            aviso.querySelector(".amsac-sesion-detalle").textContent = detalleError || (vencida
                ? "Inicie sesión en otra pestaña para no perder lo que tiene en esta página; luego podrá enviarlo con normalidad."
                : "Si sigue trabajando, renueve la sesión para no perder lo que está escribiendo.");
            var acciones = aviso.querySelector(".amsac-sesion-acciones");
            acciones.innerHTML = "";
            if (!vencida) {
                var seguir = crear("button", "btn sm", "Seguir conectado");
                seguir.type = "button";
                seguir.addEventListener("click", renovar);
                acciones.appendChild(seguir);
            }
            var login = crear("a", vencida ? "btn sm" : "btn link sm", "Iniciar sesión en otra pestaña");
            login.href = "/login";
            login.target = "_blank";
            login.rel = "noopener";
            acciones.appendChild(login);
        }
        function renovar(automatica) {
            automatica = automatica === true;
            if (renovando) return;
            renovando = true;
            intento = Date.now();
            var boton = aviso && aviso.querySelector(".amsac-sesion-acciones .btn");
            if (boton) { boton.disabled = true; boton.textContent = "Renovando…"; }
            fetch("/sesion/renovar", {
                credentials: "same-origin", cache: "no-store",
                headers: { "Accept": "application/json" }
            }).then(function (r) {
                if (r.ok) {
                    sinSesion = false;
                    marcar();
                    quitar();
                } else if (r.status === 401) {
                    sinSesion = true;
                    ultima = 0;
                    try { localStorage.removeItem(CLAVE); } catch (e) { /* nada */ }
                    pintar(true, 0);
                } else {
                    throw new Error("HTTP " + r.status);
                }
            }).catch(function () {
                if (automatica) return;
                pintar(false, Math.max(1, Math.ceil((vence() - Date.now()) / 60000)),
                    "No se pudo renovar la sesión. Revise su conexión o inicie sesión en otra pestaña.");
            }).finally(function () { renovando = false; });
        }
        function mantenerActiva() {
            // Solo renueva con interacción reciente: una pestaña olvidada no basta.
            if (document.hidden || sinSesion || renovando) return;
            var ahora = Date.now();
            if (ahora - actividad > 2 * 60 * 1000 || ahora - intento < 60000) return;
            var otra = 0;
            try { otra = Number(localStorage.getItem(CLAVE)) || 0; } catch (e) { /* sin almacenamiento */ }
            if (ahora - Math.max(ultima, otra) >= INTERVALO) renovar(true);
        }
        function registrarActividad() {
            if (document.hidden) return;
            actividad = Date.now();
            mantenerActiva();
        }
        function revisar() {
            mantenerActiva();
            if (sinSesion) return;
            var restante = vence() - Date.now();
            if (restante > ANTICIPO) { quitar(); descartado = false; return; }
            if (descartado && restante > 0) return;
            if (restante <= 0) { descartado = false; pintar(true, 0); return; }
            pintar(false, Math.ceil(restante / 60000));
        }

        marcar();
        revisar();
        UI.timers.push(setInterval(revisar, 15000));
        document.addEventListener("visibilitychange", function () { if (!document.hidden) revisar(); });
        window.addEventListener("storage", function (event) { if (event.key === CLAVE) revisar(); });
        ["pointerdown", "keydown", "input", "scroll"].forEach(function (nombre) {
            document.addEventListener(nombre, registrarActividad, { passive: true, capture: true });
        });
        UI.limpiarSesion = function () {
            ["pointerdown", "keydown", "input", "scroll"].forEach(function (nombre) {
                document.removeEventListener(nombre, registrarActividad, true);
            });
        };
        UI.renovarSesion = renovar;
        UI.revisarSesion = revisar;
    }

    // =====================================================================
    // 6. CAMPANA DE AVISOS
    // =====================================================================
    function iniciarCampana() {
        var boton = document.getElementById("campana-btn");
        var panel = document.getElementById("campana-panel");
        if (!boton || !panel || !window.fetch) return;
        var numero = document.getElementById("campana-num");
        var lista = document.getElementById("campana-lista");
        var marcarTodas = document.getElementById("campana-todas");
        var escritorio = document.getElementById("campana-escritorio");
        var escritorioTexto = document.getElementById("campana-escritorio-texto");
        var activar = document.getElementById("campana-activar");
        var probar = document.getElementById("campana-probar");
        var activa = true;
        var consultando = false;
        var consultaPendiente = false;
        var ultimoConteo = 0;
        var canalEventos = null;
        var canalConectado = false;

        // Avisos del navegador: los avisos nuevos salen también como
        // notificación del sistema mientras la página esté abierta en alguna
        // pestaña (aunque no se esté mirando). El último aviso ya visto se
        // comparte entre pestañas (localStorage) para no repetirlo.
        var ULTIMA = "cm-avisos-ultima-" + (boton.closest(".amsac-campana").dataset.userId || "sin-usuario");
        var ios = /iPhone|iPad|iPod/.test(navigator.userAgent) ||
            (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
        var soporta = !ios && "Notification" in window && window.isSecureContext;
        function permitidos() { return soporta && Notification.permission === "granted"; }
        function leerUltima() {
            try { return parseInt(localStorage.getItem(ULTIMA), 10) || 0; } catch (e) { return 0; }
        }
        function guardarUltima(id) {
            try { if (id > leerUltima()) localStorage.setItem(ULTIMA, String(id)); } catch (e) { /* sin almacenamiento */ }
        }
        function pintarEscritorio() {
            if (!escritorio) return;
            escritorio.hidden = !soporta;
            if (escritorio.hidden) return;
            var bloqueados = Notification.permission === "denied";
            var permitidosAhora = Notification.permission === "granted";
            activar.hidden = bloqueados || permitidosAhora;
            if (probar) probar.hidden = !permitidosAhora;
            escritorioTexto.textContent = permitidosAhora
                ? "Los avisos del navegador están activados. Puede enviar una prueba."
                : bloqueados
                ? "Los avisos del navegador están bloqueados. Permita las notificaciones para este sitio en Chrome o Edge y recargue la página."
                : "Active los avisos del navegador para recibir las novedades mientras la aplicación esté abierta.";
        }
        function mostrarAviso(a) {
            if (!permitidos()) return;
            var opciones = {
                body: a.mensaje || "", tag: "cm-aviso-" + a.id,
                icon: "/static/img/icon-192.png?v=logo-cm-1",
                data: { path: a.abrir || "/notificaciones" }
            };
            function alternativa() {
                try {
                    var aviso = new Notification(a.titulo, opciones);
                    aviso.onclick = function () {
                        window.focus(); aviso.close(); window.location.href = a.abrir || "/notificaciones";
                    };
                } catch (error) {
                    console.warn("[avisos] No se pudo mostrar la notificación:", error);
                }
            }
            if (!("serviceWorker" in navigator)) { alternativa(); return; }
            navigator.serviceWorker.getRegistration("/").then(function (registro) {
                if (registro && registro.active && registro.showNotification) {
                    return registro.showNotification(a.titulo, opciones).catch(alternativa);
                }
                alternativa();
            }).catch(alternativa);
        }
        function notificar(items) {
            if (!permitidos()) return;
            items.slice().reverse().forEach(mostrarAviso);
        }
        function respuestaPermiso(permiso) {
            pintarEscritorio();
            activar.disabled = false;
            if (permiso === "granted") {
                try { localStorage.removeItem(ULTIMA); } catch (error) { /* sin almacenamiento */ }
                notificar([{ id: "prueba", titulo: "Avisos del navegador activados",
                    mensaje: "Así le llegarán los avisos de Contratos Menores.", abrir: "/notificaciones" }]);
                actualizarContador();
            } else if (permiso !== "denied") {
                escritorioTexto.textContent = "El navegador no mostró la pregunta. Abra los permisos del sitio junto a la dirección, permita las notificaciones y recargue la página.";
            }
        }
        if (activar) {
            activar.addEventListener("click", function () {
                activar.disabled = true;
                escritorioTexto.textContent = "Responda Permitir en la pregunta del navegador.";
                var respondido = false;
                function una(permiso) { if (!respondido) { respondido = true; respuestaPermiso(permiso); } }
                try {
                    var pedido = Notification.requestPermission(una);
                    if (pedido && pedido.then) pedido.then(una, function () { una(Notification.permission); });
                } catch (error) {
                    una(Notification.permission);
                }
            });
        }
        if (probar) probar.addEventListener("click", function () {
            mostrarAviso({ id: "prueba-" + Date.now(), titulo: "Prueba de avisos",
                mensaje: "Las notificaciones del navegador funcionan.", abrir: "/notificaciones" });
        });

        function pintarContador(n) {
            n = Math.max(0, parseInt(n, 10) || 0);
            numero.hidden = n === 0;
            numero.textContent = n > 9 ? "9+" : String(n);
            var etiqueta = n === 0 ? "Avisos: ninguno sin leer" : (n === 1 ? "Avisos: 1 aviso sin leer" : "Avisos: " + n + " avisos sin leer");
            boton.setAttribute("aria-label", etiqueta);
            boton.title = n === 0 ? "Avisos" : (n === 1 ? "1 aviso sin leer" : n + " avisos sin leer");
            marcarTodas.hidden = n === 0;
        }

        function pedir(url, opciones) {
            opciones = opciones || {};
            var cabeceras = { "Accept": "application/json" };
            if (opciones.pasiva) cabeceras["X-Sesion-Pasiva"] = "1";
            return fetch(url, {
                method: opciones.method || "GET", credentials: "same-origin", cache: "no-store", headers: cabeceras
            }).then(function (r) {
                if (r.status === 401) { activa = false; throw new Error("sin sesión"); }
                if (!r.ok) throw new Error("HTTP " + r.status);
                return r.json();
            });
        }

        function actualizarContador() {
            // Con la pestaña oculta solo se consulta si hay avisos del navegador.
            if (!activa || (document.hidden && !permitidos())) return;
            if (consultando) {
                consultaPendiente = true;
                return;
            }
            consultando = true;
            var ultima = leerUltima();
            // Petición pasiva: consultar avisos no mantiene viva la sesión.
            pedir("/notificaciones/contador" + (ultima ? "?desde=" + ultima : ""), { pasiva: true })
                .then(function (j) {
                    var conteoCambio = ultimoConteo !== Number(j.no_leidas || 0);
                    ultimoConteo = Number(j.no_leidas || 0);
                    pintarContador(j.no_leidas);
                    // Otra pestaña pudo avisar ya de algunos mientras tanto.
                    var vista = leerUltima();
                    var nuevas = (j.nuevas || []).filter(function (a) { return a.id > vista; });
                    guardarUltima(j.ultima_id || 0);
                    // Avisar también cuando la pestaña está visible.
                    if (nuevas.length) notificar(nuevas);
                    if (!panel.hidden && (nuevas.length || conteoCambio)) {
                        pedir("/notificaciones/recientes", { pasiva: true }).then(function (r) {
                            ultimoConteo = Number(r.no_leidas || 0);
                            pintarContador(r.no_leidas);
                            pintarLista(r.items || []);
                        }).catch(function () { /* conserva la lista visible */ });
                    }
                })
                .catch(function () { /* se reintenta en el siguiente ciclo */ })
                .then(function () {
                    consultando = false;
                    if (consultaPendiente) {
                        consultaPendiente = false;
                        actualizarContador();
                    }
                });
        }

        function pintarLista(items) {
            lista.innerHTML = "";
            if (!items.length) {
                lista.appendChild(crear("p", "amsac-campana-vacio", "No tiene avisos por ahora."));
                return;
            }
            var ul = crear("ul", "amsac-campana-items");
            items.forEach(function (a) {
                var li = crear("li", "amsac-campana-item" + (a.leida ? "" : " no-leida"));
                var enlace = crear("a", "amsac-campana-enlace");
                enlace.href = a.abrir;
                var punto = crear("span", "ntf-punto " + (a.tipo || "info"));
                punto.setAttribute("aria-hidden", "true");
                var textos = crear("span", "amsac-campana-textos");
                var titulo = crear("span", "amsac-campana-titulo");
                if (!a.leida) titulo.appendChild(crear("span", "sr-only", "Sin leer: "));
                titulo.appendChild(document.createTextNode(a.titulo));
                textos.appendChild(titulo);
                if (a.mensaje) {
                    var msg = crear("span", "amsac-campana-mensaje clamp-2", a.mensaje);
                    msg.title = a.mensaje;
                    textos.appendChild(msg);
                }
                var hace = crear("span", "amsac-campana-hace", a.hace);
                hace.title = a.fecha;
                textos.appendChild(hace);
                enlace.appendChild(punto);
                enlace.appendChild(textos);
                li.appendChild(enlace);
                ul.appendChild(li);
            });
            lista.appendChild(ul);
        }

        function abrir() {
            panel.hidden = false;
            boton.setAttribute("aria-expanded", "true");
            lista.innerHTML = "";
            lista.appendChild(crear("p", "amsac-campana-vacio", "Cargando avisos…"));
            pedir("/notificaciones/recientes").then(function (j) {
                ultimoConteo = Number(j.no_leidas || 0);
                pintarContador(j.no_leidas);
                pintarLista(j.items || []);
            }).catch(function () {
                lista.innerHTML = "";
                lista.appendChild(crear("p", "amsac-campana-vacio", "No se pudieron cargar los avisos. Intente nuevamente."));
            });
        }

        function cerrar(devolverFoco) {
            if (panel.hidden) return;
            panel.hidden = true;
            boton.setAttribute("aria-expanded", "false");
            if (devolverFoco) boton.focus();
        }

        boton.addEventListener("click", function () {
            if (panel.hidden) { pintarEscritorio(); abrir(); } else cerrar(false);
        });
        marcarTodas.addEventListener("click", function () {
            marcarTodas.disabled = true;
            pedir("/notificaciones/marcar-todas", { method: "POST" }).then(function () {
                pintarContador(0);
                lista.querySelectorAll(".no-leida").forEach(function (li) {
                    li.classList.remove("no-leida");
                    var sr = li.querySelector(".sr-only");
                    if (sr) sr.remove();
                });
                boton.focus();
            }).catch(function () { /* sin cambios */ }).then(function () {
                marcarTodas.disabled = false;
            });
        });
        document.addEventListener("keydown", function (event) {
            if (event.key === "Escape" && !panel.hidden) cerrar(true);
        });
        document.addEventListener("click", function (event) {
            if (!panel.hidden && !event.target.closest(".amsac-campana")) cerrar(false);
        });

        pintarContador(0);
        actualizarContador();
        // El servidor avisa en cuanto cambia una notificación. EventSource se
        // reconecta automáticamente; el AJAX periódico queda como respaldo
        // para navegadores o redes que bloqueen conexiones persistentes.
        if (window.EventSource) {
            canalEventos = new EventSource("/notificaciones/eventos");
            canalEventos.addEventListener("open", function () { canalConectado = true; });
            canalEventos.addEventListener("notificaciones", function () {
                canalConectado = true;
                actualizarContador();
            });
            canalEventos.addEventListener("error", function () { canalConectado = false; });
        }
        UI.timers.push(setInterval(function () {
            if (!canalConectado) actualizarContador();
        }, 15 * 1000));
        UI.timers.push(setInterval(function () {
            if (canalConectado) actualizarContador();
        }, 60 * 1000));
        document.addEventListener("visibilitychange", function () { if (!document.hidden) actualizarContador(); });
        window.addEventListener("focus", actualizarContador);
        window.addEventListener("beforeunload", function () {
            if (canalEventos) canalEventos.close();
        });
        UI.actualizarContador = actualizarContador;
    }

    // =====================================================================
    // 7. APARIENCIA (clara / oscura / automática)
    // =====================================================================
    // base.html aplica la elección guardada antes del primer pintado; aquí
    // solo se cambia y se recuerda. Otras pestañas se enteran por «storage».
    function iniciarTema() {
        var selector = document.getElementById("tema-selector");
        if (!selector) return;
        var CLAVE = "amsac-tema";
        var sistemaOscuro = window.matchMedia("(prefers-color-scheme: dark)");
        function aplicar(tema) {
            if (tema === "light" || tema === "dark") document.documentElement.setAttribute("data-theme", tema);
            else document.documentElement.removeAttribute("data-theme");
            document.documentElement.setAttribute("data-effective-theme", tema === "light" || tema === "dark" ? tema : (sistemaOscuro.matches ? "dark" : "light"));
            var radio = selector.querySelector('input[value="' + (tema === "light" || tema === "dark" ? tema : "auto") + '"]');
            if (radio) radio.checked = true;
        }
        var guardado = null;
        try { guardado = window.localStorage.getItem(CLAVE); } catch (e) { /* sin almacenamiento */ }
        aplicar(guardado);
        selector.addEventListener("change", function (event) {
            var tema = event.target.value;
            try {
                if (tema === "auto") window.localStorage.removeItem(CLAVE); else window.localStorage.setItem(CLAVE, tema);
            } catch (e) { /* sin almacenamiento: solo esta página */ }
            aplicar(tema);
        });
        window.addEventListener("storage", function (event) { if (event.key === CLAVE) aplicar(event.newValue); });
        sistemaOscuro.addEventListener("change", function () {
            var tema = null;
            try { tema = window.localStorage.getItem(CLAVE); } catch (e) { /* sin almacenamiento */ }
            if (tema !== "light" && tema !== "dark") aplicar("auto");
        });
    }

    // =====================================================================
    // 8. TABLAS QUE NO CABEN -> TARJETAS
    // =====================================================================
    // Si una tabla es más ancha que su contenedor (habría que desplazarse
    // hacia los lados), cada fila se muestra como una tarjeta con sus
    // columnas apiladas y etiquetadas (clase «en-tarjetas», ver app.css).
    // Se vuelve a medir cuando cambia el ancho (ventana, menú lateral).
    // Las celdas sin data-label toman el texto de su encabezado. Excluir una
    // tabla con data-sin-tarjetas.
    function etiquetarCeldas(tabla) {
        var filasEnc = tabla.tHead ? tabla.tHead.rows : [];
        if (!filasEnc.length) return;
        var nombres = [];
        Array.prototype.forEach.call(filasEnc[filasEnc.length - 1].cells, function (th) {
            var texto = (th.textContent || "").replace(/\s+/g, " ").trim();
            for (var i = 0; i < (th.colSpan || 1); i++) nombres.push(texto);
        });
        Array.prototype.forEach.call(tabla.tBodies, function (cuerpo) {
            Array.prototype.forEach.call(cuerpo.rows, function (fila) {
                var col = 0;
                Array.prototype.forEach.call(fila.cells, function (celda) {
                    if (!celda.hasAttribute("data-label")) celda.setAttribute("data-label", nombres[col] || "");
                    col += celda.colSpan || 1;
                });
            });
        });
    }

    // Tono de cada fila (tabla o tarjeta): el de su estado (columna «Estado»
    // o, si no hay, la primera insignia). Ver «Tablas: tono por estado» en app.css.
    function marcarTonos(tabla) {
        Array.prototype.forEach.call(tabla.tBodies, function (cuerpo) {
            Array.prototype.forEach.call(cuerpo.rows, function (fila) {
                var celdaEstado = Array.prototype.filter.call(fila.cells, function (c) {
                    return /^estado/i.test(c.getAttribute("data-label") || "");
                })[0];
                var insignia = (celdaEstado && celdaEstado.querySelector(".status")) || fila.querySelector(".status");
                var tono = "neutro";
                if (insignia) {
                    ["ok", "info", "danger", "neutral", "warning"].some(function (t) {
                        if (insignia.classList.contains(t)) { tono = t === "neutral" ? "neutro" : t; return true; }
                        return false;
                    });
                    if (tono === "neutro" && !insignia.classList.contains("neutral")) tono = "warning";
                }
                fila.setAttribute("data-tono", tono);
            });
        });
    }

    // Papel de cada celda en la tarjeta (ver «Tablas que no caben» en app.css).
    function clasificarCeldas(tabla) {
        Array.prototype.forEach.call(tabla.tBodies, function (cuerpo) {
            Array.prototype.forEach.call(cuerpo.rows, function (fila) {
                var celdas = Array.prototype.filter.call(fila.cells, function (c) { return c.tagName === "TD"; });
                if (!celdas.length || (fila.cells.length === 1 && fila.cells[0].colSpan > 1)) return;
                var conCabecera = Array.prototype.some.call(fila.cells, function (c) { return c.tagName === "TH"; });
                celdas.forEach(function (celda, i) {
                    celda.classList.remove("tc-cabecera", "tc-ancha", "tc-acciones", "tc-compacta", "tc-estado", "tc-vacia");
                    var texto = (celda.textContent || "").replace(/\s+/g, " ").trim();
                    var campos = celda.querySelectorAll("input:not([type=hidden]):not([type=submit]):not([type=button]), select, textarea");
                    var botones = celda.querySelectorAll("button, .btn, input[type=submit], a.fl-btn");
                    var textoBotones = Array.prototype.reduce.call(botones, function (n, b) { return n + (b.textContent || b.value || "").trim().length; }, 0);
                    if (!conCabecera && i === 0) {
                        celda.classList.add("tc-cabecera");
                    } else if (celda.classList.contains("t-actions") || (botones.length && !campos.length && texto.length - textoBotones < 30)) {
                        celda.classList.add("tc-acciones");
                        // Un solo botón corto («Ver»): va en la esquina de la cabecera.
                        // Texto visible: sin el que solo leen los lectores de pantalla.
                        var oculto = Array.prototype.reduce.call(celda.querySelectorAll(".sr-only"), function (n, e) {
                            return n + (e.textContent || "").replace(/\s+/g, " ").length;
                        }, 0);
                        var interactivos = celda.querySelectorAll("a[href], button, input[type=submit]");
                        if (interactivos.length === 1 && texto.length - oculto <= 14) celda.classList.add("tc-compacta");
                    } else if (celda.classList.contains("t-obj") || campos.length > 1 || texto.length > 160
                               || celda.querySelector("table, textarea")) {
                        celda.classList.add("tc-ancha");
                    }
                });
                // El estado sube a la cabecera (sobre el título) para leer la
                // tarjeta de un vistazo; en la columna «Estado» queda solo su
                // detalle. Fuera del modo tarjeta la copia no se muestra.
                var cabecera = fila.querySelector(".tc-cabecera");
                var celdaEstado = celdas.filter(function (c) { return /^estado/i.test(c.getAttribute("data-label") || ""); })[0];
                var insignia = celdaEstado && celdaEstado.querySelector(".status");
                if (cabecera && insignia && !cabecera.querySelector(".tc-estado-cabecera")) {
                    var copia = insignia.cloneNode(true);
                    copia.classList.add("tc-estado-cabecera");
                    copia.setAttribute("aria-hidden", "true");
                    cabecera.insertBefore(copia, cabecera.firstChild);
                }
                if (celdaEstado && insignia) {
                    celdaEstado.classList.add("tc-estado");
                    var resto = (celdaEstado.textContent || "").replace(insignia.textContent || "", "").replace(/\s+/g, " ").trim();
                    celdaEstado.classList.toggle("tc-vacia", !resto);
                }
                // Cuántos datos cortos tiene la tarjeta: tantas columnas como
                // quepan, sin dejar huecos a la derecha.
                var cortos = celdas.filter(function (c) {
                    return !c.classList.contains("tc-cabecera") && !c.classList.contains("tc-ancha") && !c.classList.contains("tc-acciones")
                    && !c.classList.contains("tc-vacia");
                }).length;
                fila.style.setProperty("--tc-n", String(Math.max(cortos, 1)));
            });
        });
    }

    function contenedorDe(tabla) {
        return tabla.closest(".table-responsive, .cc-scroll, .tp-tabla-wrap") || tabla.parentElement;
    }

    function medirTabla(tabla) {
        var cont = contenedorDe(tabla);
        if (!cont || !cont.clientWidth) return;  // oculta (p. ej. otra pestaña): se mide al mostrarse
        cont.classList.remove("en-tarjetas");
        // No cabe si la tabla es más ancha que el espacio disponible, o si
        // alguna celda aprieta su contenido hasta que se sale de ella
        // (casillas o textos montados unos sobre otros).
        var sobra = tabla.scrollWidth - cont.clientWidth > 2;
        // En el celular, las tablas que ya tenían vista de tarjetas (.table-cards)
        // usan siempre este mismo diseño.
        if (cont.classList.contains("table-cards") && window.matchMedia("(max-width: 700px)").matches) sobra = true;
        if (!sobra) {
            // Celdas y lo que llevan dentro (una palabra que no entra en su
            // casilla se sale aunque la celda no crezca).
            // Los recortes hechos a propósito («…», texto en 2 líneas) no
            // cuentan: solo el contenido que se sale y se monta sobre otro.
            var piezas = tabla.querySelectorAll("tbody td, tbody td label, tbody td span, tbody td div, tbody td a, tbody td b");
            for (var i = 0; i < piezas.length && i < 3000; i++) {
                var el = piezas[i];
                if (!el.clientWidth || el.scrollWidth - el.clientWidth <= 2) continue;
                var estilo = window.getComputedStyle(el);
                var recortado = estilo.overflowX !== "visible" || estilo.textOverflow === "ellipsis"
                    || (estilo.webkitLineClamp && estilo.webkitLineClamp !== "none");
                if (!recortado) { sobra = true; break; }
            }
        }
        if (sobra) {
            etiquetarCeldas(tabla);
            clasificarCeldas(tabla);
            cont.classList.add("en-tarjetas");
        }
    }

    function iniciarTablasTarjeta() {
        var tablas = Array.prototype.filter.call(document.querySelectorAll("main table"), function (t) {
            return !t.hasAttribute("data-sin-tarjetas") && t.tBodies.length;
        });
        if (!tablas.length) return;
        var pendiente = null;
        tablas.forEach(function (t) { seguro("tonos", function () { etiquetarCeldas(t); marcarTonos(t); }); });
        function medirTodas() {
            pendiente = null;
            tablas.forEach(function (t) { seguro("tabla", function () { medirTabla(t); }); });
        }
        function programar() {
            if (pendiente === null) pendiente = window.requestAnimationFrame(medirTodas);
        }
        medirTodas();
        if (window.ResizeObserver) {
            var ultimo = new WeakMap();
            var observador = new ResizeObserver(function (entradas) {
                // Solo los cambios de ancho (pasar a tarjetas cambia el alto).
                var cambio = entradas.some(function (e) {
                    var ancho = Math.round(e.contentRect.width);
                    var antes = ultimo.get(e.target);
                    ultimo.set(e.target, ancho);
                    return antes !== undefined && antes !== ancho;
                });
                if (cambio) programar();
            });
            tablas.forEach(function (t) { var c = contenedorDe(t); if (c) observador.observe(c); });
        } else {
            window.addEventListener("resize", programar);
        }
        // Pestañas o secciones que se muestran después: medir al hacerse visibles.
        document.addEventListener("click", function () { window.setTimeout(programar, 50); });
    }

    // =====================================================================
    // ARRANQUE
    // =====================================================================
    function prepararTablasDesplazables() {
        var contenedores = Array.from(document.querySelectorAll("main .table-responsive, main .dt-tabla"));
        function actualizar(contenedor) {
            var tabla = contenedor.querySelector("table");
            if (!tabla || (contenedor.hasAttribute("tabindex") && !contenedor.hasAttribute("data-scrollable-table"))) return;
            if (contenedor.scrollWidth <= contenedor.clientWidth + 1) {
                if (contenedor.hasAttribute("data-scrollable-table")) {
                    contenedor.removeAttribute("role");
                    contenedor.removeAttribute("aria-label");
                    contenedor.removeAttribute("tabindex");
                    contenedor.removeAttribute("data-scrollable-table");
                }
                return;
            }
            // Preserve the native table semantics; label only its scroll container.
            var titulo = tabla.querySelector("caption");
            var nombre = titulo && titulo.textContent.trim();
            if (!nombre) {
                var seccion = contenedor.closest("section, article, .card");
                var encabezado = seccion && seccion.querySelector("h2, h3, h4");
                nombre = encabezado && encabezado.textContent.trim();
            }
            contenedor.setAttribute("role", "region");
            contenedor.setAttribute("aria-label", "Tabla desplazable: " + (nombre || "datos"));
            contenedor.setAttribute("tabindex", "0");
            contenedor.setAttribute("data-scrollable-table", "true");
        }
        contenedores.forEach(actualizar);
        if (window.ResizeObserver) {
            var observador = new ResizeObserver(function () { contenedores.forEach(actualizar); });
            contenedores.forEach(function (contenedor) { observador.observe(contenedor); });
        } else {
            window.addEventListener("resize", function () { contenedores.forEach(actualizar); });
        }
    }

    function arrancar() {
        seguro("zonas", function () { prepararZonas(document); });
        seguro("borrador", revisarBorrador);
        seguro("sesión", iniciarAvisoSesion);
        seguro("campana", iniciarCampana);
        seguro("apariencia", iniciarTema);
        seguro("tablas", iniciarTablasTarjeta);
        seguro("tablas desplazables", prepararTablasDesplazables);
    }
    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", arrancar);
    } else {
        arrancar();
    }
})();

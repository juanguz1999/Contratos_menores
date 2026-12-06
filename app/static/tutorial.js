/*
 * Recorridos guiados de Contratos Menores AMSAC (sin librerías externas).
 *
 * API:
 *   AmsacTutorial.iniciar(nombre?)  arranca un recorrido (por defecto, el de
 *                                   la pantalla actual o "Primeros pasos").
 *   AmsacTutorial.hayRecorrido()    true si la pantalla actual tiene uno.
 *   AmsacTutorial.cerrar()
 *
 * Marcado:
 *   [data-tutorial-abrir]           abre el menú de ayuda (recorrido de la
 *                                   pantalla, primeros pasos, ayuda completa).
 *   [data-tutorial-iniciar="x"]     arranca el recorrido "x" directamente.
 *   ?tour=1 en la URL               arranca el recorrido de la pantalla.
 *   <body data-usuario="correo">    (opcional) clave para recordar lo visto.
 *   <body data-tutorial-pantalla="detalle"> (opcional) fuerza la pantalla.
 *
 * Cada paso: { el: selector | [selectores], titulo, texto, abrir?: selector,
 *              cuando?: función, practica?: {...} }
 *   - Sin "el", el globo aparece centrado.
 *   - Si ningún selector encuentra un elemento visible, el paso se salta.
 *   - "el", "titulo" y "texto" pueden ser funciones: se evalúan al mostrar
 *     el paso ("titulo" y "texto" reciben el elemento resaltado). Así el
 *     mismo recorrido dice una cosa u otra según el rol del usuario y el
 *     estado de la pantalla, en vez de describir botones que no están.
 *   - "cuando": función; si devuelve false, el paso se omite.
 *   - "abrir": elemento que se pulsa antes (p. ej. una pestaña) cuando el
 *     objetivo existe pero está oculto.
 *   - "practica" (opcional, "aprender haciendo"):
 *       { esperar: "click" | "input" | "change", el?: selector, texto,
 *         ejemplo?: "texto para «Hacerlo por mí»", logro?: "texto tras hacerlo",
 *         pausa?: ms antes de avanzar solo }
 *     El elemento de práctica ("el" de la práctica o, si falta, el del paso)
 *     queda clicable; el resto de la página sigue bloqueado. El paso avanza
 *     solo cuando el usuario hace la acción ("Hacerlo por mí" y "Siguiente"
 *     son la alternativa). REGLA: nunca pedir una acción que guarde, envíe o
 *     borre algo. Salvaguarda: si el elemento es (o contiene, o está dentro
 *     de) un botón de envío, un formulario POST, un enlace a otra página o al
 *     cierre de sesión, el paso se degrada a explicación normal. Durante la
 *     práctica, Enter no envía el buscador y un <select> no aplica el filtro.
 *
 * Anclas: se prefieren atributos data-tour="..." (estables) a las clases.
 */
(function () {
    "use strict";
    // Protección contra doble carga en el mismo documento. Si una subida con
    // progreso (ui.js) reemplazó la página con document.write, el documento
    // es otro y sus manejadores se borraron: hay que volver a iniciarse.
    if (window.AmsacTutorial && window.AmsacTutorial._raiz === document.documentElement) return;

    var PREFIJO = "amsac-tutorial:";
    var reducido = false;
    try { reducido = window.matchMedia("(prefers-reduced-motion: reduce)").matches; } catch (e) { /* sin soporte */ }

    // =================================================================
    // CONTEXTO: rol del usuario y estado de la pantalla
    // =================================================================
    // Roles del usuario: los nombres del panel de la cuenta (base.html) y,
    // si faltan, lo que muestra el menú. Un usuario puede tener varios.
    function rolesUsuario() {
        var r = { admin: false, analista: false, aprobador: false, consulta: false, area: false };
        var tags = todos("#menu-usuario .tb-rol");
        tags.forEach(function (t) {
            var s = (t.textContent || "").toLowerCase();
            if (s.indexOf("administrador") >= 0) r.admin = true;
            else if (s.indexOf("analista") >= 0) r.analista = true;
            else if (s.indexOf("aprobador") >= 0 || s.indexOf("aprobador") >= 0 || s.indexOf("gerente general") >= 0) r.aprobador = true;
            else if (s.indexOf("consulta") >= 0) r.consulta = true;
        });
        if (!tags.length) {
            if (document.getElementById("menu-admin-btn")) r.admin = true;
            if (todos(".riel-nav a[href='/mis-expedientes']").length) r.analista = true;
            if (todos(".riel-nav a[href='/aprobaciones']").length) r.aprobador = true;
            if (todos(".riel-nav a[href='/requerimientos']").length && !r.admin && !r.analista && !r.aprobador) r.consulta = true;
        }
        r.area = !r.admin && !r.analista && !r.aprobador && !r.consulta;
        return r;
    }

    // Texto del primer elemento que exista (visible o no), sin espacios de más.
    function contenido(sel) {
        var els = todos(sel);
        return els.length ? (els[0].textContent || "").replace(/\s+/g, " ").trim() : "";
    }

    function hijos(el, sel) {
        try { return Array.prototype.slice.call(el.querySelectorAll(sel)); } catch (e) { return []; }
    }

    // "a, b y c"
    function unir(partes) {
        if (partes.length <= 1) return partes.join("");
        return partes.slice(0, -1).join(", ") + " y " + partes[partes.length - 1];
    }

    function enInicio() { return location.pathname.replace(/\/+$/, "") === ""; }

    // Las pantallas del menú tal como las ve este usuario, por grupo.
    function textoMenu(el) {
        var grupos = [];
        todos(".riel-nav .riel-grupo").forEach(function (g) {
            var n = g.querySelector(".riel-seccion");
            var items = hijos(g, ".riel-txt-largo, .nav-text").map(function (i) { return (i.textContent || "").trim(); }).filter(Boolean);
            if (n && items.length) grupos.push("<b>" + (n.textContent || "").trim() + "</b> (" + items.join(", ") + ")");
        });
        var t = "Aquí están las pantallas de su rol" + (grupos.length ? ", agrupadas en " + unir(grupos) : "") +
            ". La opción resaltada es la pantalla actual; un número en rojo o ámbar indica pendientes.";
        if (el && el.id === "nav-toggle") t = "Pulse ☰ para abrir el menú. " + t;
        else if (el && el.id === "riel-mostrar") t = "El menú está oculto: pulse este botón (o Ctrl+B) para mostrarlo. " + t;
        return t;
    }

    // Último paso de "Primeros pasos": qué hacer según el rol (uno o varios).
    var SIGUIENTE = {
        admin: "Como <b>administrador</b>: en <b>Usuarios y roles</b> asigne los roles, en <b>Flujos de aprobación</b> defina quién verifica los TDR/EETT y quién aprueba los expedientes, y en <b>Asignar analistas</b> dé un analista a cada expediente (el número rojo del menú indica cuántos faltan).",
        analista: "Como <b>analista de compras</b>: verifique los TDR/EETT en <b>Documentos TDR/EETT</b>, genere el expediente desde <b>Requerimientos</b>, envíelo a aprobación y, cuando esté aprobado, invite a cotizar a los proveedores desde la pestaña <b>Proveedores</b>. <b>Mis expedientes</b> reúne lo que le toca.",
        aprobador: "Como <b>aprobador</b>: su bandeja es <b>Por aprobar</b>. Abra un expediente, pulse <b>Revisar y decidir</b>, lea los documentos y elija <b>Aprobar</b>, <b>Devolver con observaciones</b> o <b>Rechazar</b>. Recibirá un correo cuando uno llegue a su turno.",
        consulta: "Como usuario de <b>consulta</b>: puede ver <b>Requerimientos</b>, <b>Expedientes</b> y <b>Documentos TDR/EETT</b> sin modificar nada. El buscador encuentra un expediente por código, N.° de requerimiento, objeto o área.",
        area: "Como <b>área usuaria</b>: prepare el TDR (servicios) o las EETT (bienes) en <b>Documentos TDR/EETT</b>: complete la plantilla o suba un PDF sin firmar. Prepare los proveedores referidos por separado. Después de la revisión de las especialidades, firman el elaborador y el jefe."
    };

    function textoSiguientePaso() {
        var r = rolesUsuario(), partes = [];
        ["admin", "analista", "aprobador", "consulta"].forEach(function (k) { if (r[k]) partes.push(SIGUIENTE[k]); });
        if (!partes.length) partes.push(SIGUIENTE.area);
        return partes.join("<br><br>") +
            "<br><br>Si una pantalla no le queda clara, pulse <b>Ayuda</b>, en <b>Recorrido de esta pantalla</b>. En <b>Ayuda y tutorial</b> está el proceso completo, las guías por rol y las preguntas frecuentes.";
    }

    // Pestaña Aprobación del expediente, según su estado (detalle.html).
    function textoAprobacion() {
        var h = contenido("#seccion-aprobacion h3").toLowerCase();
        var s = document.getElementById("seccion-aprobacion");
        if (h.indexOf("listo para enviar") >= 0) {
            return "Están todos los documentos: el analista responsable pulsa <b>Enviar a aprobación</b> y se avisa por correo al nivel 1. Luego cada aprobador decide en su turno desde <b>Por aprobar</b>.";
        }
        if (h.indexOf("devuelto") >= 0) {
            return "Un aprobador lo devolvió: su observación está aquí. El analista corrige y pulsa <b>Volver a enviar a aprobación</b>; la aprobación empieza otra vez desde el nivel 1.";
        }
        if (h.indexOf("en preparaci") >= 0) {
            return "Todavía falta un documento: la lista dice cuál y <b>Adjuntar</b> lleva a la pestaña Resumen y documentos. Con todo cargado, el estado pasa a <i>Listo para enviar a aprobación</i> y el analista responsable pulsa <b>Enviar a aprobación</b>.";
        }
        if (h.indexOf("en aprobaci") >= 0) {
            var t = "Los niveles de aprobación y quién ya aprobó. Cada aprobador decide en su turno desde <b>Por aprobar</b>: <b>Aprobar</b>, <b>Devolver con observaciones</b> o <b>Rechazar</b>.";
            if (s && s.querySelector("a[href$='/revision']")) t += " Le toca a usted: pulse <b>Revisar y decidir</b>.";
            return t;
        }
        if (h.indexOf("aprobado") >= 0) {
            return "Aprobaron todos los niveles: ya se puede registrar proveedores e invitar a cotizar en la pestaña <b>Proveedores</b>. El historial de aprobación queda plegado abajo.";
        }
        if (h.indexOf("rechazado") >= 0 || h.indexOf("cancelado") >= 0) {
            return "El expediente está cerrado; el historial de aprobación muestra la decisión y su motivo.";
        }
        return "El analista responsable pulsa <b>Enviar a aprobación</b>; luego cada aprobador decide en su turno desde <b>Por aprobar</b>. Si falta un documento obligatorio no se puede enviar ni aprobar.";
    }

    // Pestaña Proveedores del expediente: quien gestiona ve los botones; los
    // demás, solo lectura.
    function textoProveedores() {
        var s = document.getElementById("seccion-proveedores");
        var gestiona = !!(s && (s.querySelector("#provider-form") || s.querySelector(".provider-invitar form") || s.querySelector(".recepcion-acciones")));
        if (gestiona) {
            return "1) <b>Registrar proveedor</b> por su RUC (la razón social y el RNP se consultan solos) con su correo. " +
                "2) <b>Fijar plazo</b> e <b>Invitar a cotizar</b> (o <b>Invitar a cotizar a todos</b>): el proveedor recibe un correo, entra al <b>Portal del postor</b> con un código y sube su monto total con IGV y el PDF de su cotización; aquí verá «Cotizó por el portal el…». " +
                "3) Cuando todos coticen, venza el plazo o pulse <b>Cerrar recepción</b>, pulse <b>Evaluar a este proveedor con IA</b> en cada uno, revise cada criterio (Cumple, No cumple o Requiere subsanación con plazo) y pulse <b>Guardar evaluación</b>. " +
                "4) Con todos evaluados, pase a la pestaña <b>Selección</b>.";
        }
        return "Cada proveedor que registró el analista: si ya fue invitado a cotizar, si cotizó por el <b>Portal del postor</b>, su monto, su PDF, sus documentos y la evaluación. Solo el analista responsable puede editar.";
    }

    function textoSeleccion() {
        var s = document.getElementById("seccion-seleccion");
        if (s && s.classList.contains("etapa-bloqueada")) {
            return "Se habilita cuando termine de evaluar con IA a los proveedores (pestaña Proveedores). Aquí verá el cuadro comparativo, la recomendación con IA y el registro de la selección.";
        }
        if (document.getElementById("seleccion-form")) {
            return "Compare a los proveedores en el <b>Cuadro comparativo</b> (montos y requisitos del TDR), pida la <b>Recomendación con IA</b> si la necesita y registre el proveedor elegido, el monto y el sustento (<b>Registrar selección</b>). Los demás proveedores pasan a <i>No seleccionado</i> y reciben un correo de agradecimiento.";
        }
        return "El proveedor seleccionado, el monto y el sustento de la elección. Los demás proveedores quedaron como <i>No seleccionado</i> y recibieron un correo de agradecimiento.";
    }

    // Panel de decisión de la revisión del aprobador, según el estado
    // (revision_aprobador.html).
    function pasoDecision() {
        var p = document.querySelector(".decision-panel");
        if (!p) return null;
        if (p.querySelector("#decision-form")) {
            var t = "<b>Aprobar</b> lo pasa al siguiente nivel (si es el último, el expediente queda aprobado y el analista puede invitar a cotizar). " +
                "<b>Devolver con observaciones</b> lo regresa al analista: corrige y lo vuelve a enviar desde el nivel 1. <b>Rechazar</b> lo cierra. " +
                "Las observaciones son obligatorias para devolver o rechazar; el botón de abajo dice exactamente qué va a pasar.";
            if (p.querySelector("#decision-form input[value='APROBAR'][disabled]")) {
                t += " Hoy no puede aprobar porque falta un documento obligatorio: devuélvalo para que el analista lo adjunte.";
            }
            return { titulo: "Su decisión", texto: t };
        }
        var h = contenido(".decision-panel h3").toLowerCase();
        var alerta = contenido(".decision-panel .alert-box strong").toLowerCase();
        if (h.indexOf("no enviado") >= 0) {
            return { titulo: "Aún no enviado a aprobación",
                     texto: "El analista todavía no envía este expediente. No tiene nada que hacer por ahora: cuando llegue a su turno recibirá un correo y aquí aparecerán las opciones <b>Aprobar</b>, <b>Devolver con observaciones</b> y <b>Rechazar</b>." };
        }
        if (alerta.indexOf("ya registr") >= 0) {
            return { titulo: "Ya aprobó", texto: "Ya registró su aprobación; el expediente sigue su curso por los demás niveles. No tiene nada más que hacer aquí." };
        }
        if (alerta.indexOf("no es su turno") >= 0) {
            return { titulo: "Todavía no es su turno",
                     texto: "El expediente está en otro nivel. Cuando llegue al suyo recibirá un correo y aquí aparecerán las opciones <b>Aprobar</b>, <b>Devolver con observaciones</b> y <b>Rechazar</b>." };
        }
        if (alerta.indexOf("no puede decidir") >= 0) {
            return { titulo: "No puede decidir", texto: "El motivo está en el recuadro (por ejemplo, usted es el analista responsable de este expediente): lo deciden los demás aprobadores del nivel." };
        }
        if (h.indexOf("aprobado") >= 0) {
            return { titulo: "Expediente aprobado", texto: "Aprobaron todos los niveles; el analista ya puede invitar a cotizar a los proveedores. No hay nada que decidir." };
        }
        if (h.indexOf("rechazado") >= 0 || h.indexOf("cancelado") >= 0) {
            return { titulo: "Expediente cerrado", texto: "El expediente está " + (h.indexOf("rechazado") >= 0 ? "rechazado" : "cancelado") + ": no hay nada que decidir. Las decisiones registradas quedan en el historial." };
        }
        return { titulo: "Aprobación escalonada", texto: "En qué nivel está el expediente y qué le toca a usted." };
    }

    // Documentos TDR/EETT: las secciones que ve este usuario.
    var DESC_SECCION_TDR = {
        "bandeja de validación": "documentos que las especialidades revisan según su turno",
        "bandeja de verificación": "documentos pendientes de revisión",
        "todos los documentos": "los documentos de todas las áreas, con su estado",
        "mis documentos": "lo que usted subió y en qué estado está",
        "subir tdr/eett": "para subir un PDF sin firmar",
        "subir documento": "para adjuntar un PDF sin firmar"
    };
    function textoSeccionesTdr() {
        var partes = todos(".dt-tabs .dt-tab, .td-tabs .td-tab").map(function (t) {
            var nombre = (t.textContent || "").replace(/\s+/g, " ").replace(/\s*\d+\s*$/, "").trim();
            var d = DESC_SECCION_TDR[nombre.toLowerCase()];
            return "<b>" + nombre + "</b>" + (d ? " (" + d + ")" : "");
        });
        if (!partes.length) return "Las secciones se cambian sin salir de la página.";
        return (partes.length === 1 ? "La sección de esta pantalla: " : "Las secciones de esta pantalla: ") + unir(partes) + ".";
    }

    // Sin pestaña "Bandeja de verificación" ni "Todos los documentos": es el
    // área usuaria, que sube documentos y sigue los suyos.
    function sinBandejaTdr() { return !document.querySelector(".td-tab[data-td='bandeja']"); }

    function textoTablaDocs() {
        var activa = document.querySelector(".td-panel[data-td].activo");
        var clave = activa ? activa.getAttribute("data-td") : "";
        if (clave === "bandeja") {
            if (contenido(".td-tab[data-td='bandeja']").toLowerCase().indexOf("todos") >= 0) {
                return "Los documentos de todas las áreas: qué contiene cada paquete (TDR/EETT con su firma, proveedores propuestos, informe), el estado y qué sigue. Usted solo consulta: <b>Ver</b> abre el detalle.";
            }
            return "Qué contiene cada paquete (TDR/EETT con su firma, proveedores propuestos, informe), el estado y qué sigue. <i>Le toca verificar a usted</i> indica su turno en la verificación secuencial: pulse <b>Verificar</b>.";
        }
        return "Sus documentos: qué contiene cada paquete, el estado (<i>Pendiente de verificación</i>, <i>Conforme</i>, <i>Observado</i> o <i>Usado en expediente</i>) y qué sigue. Si uno está <i>Observado</i>, pulse <b>Corregir</b> para subir la versión corregida.";
    }

    function textoResumenPanel() {
        var titulo = contenido("#mt-resumen-titulo");
        return "Las cifras de «" + (titulo || "su resumen") + "». Cada tarjeta explica si requiere su acción o solo informa; una cifra en cero no es enlace. Las demás abren el listado correspondiente.";
    }

    function textoAccionPrincipal(el) {
        var t = el ? (el.textContent || "").replace(/\s+/g, " ").trim() : "";
        return "El atajo a lo que más hace en el sistema" + (t ? ": <b>" + t + "</b>." : ".");
    }

    function textoTareas(el) {
        if (el && el.classList.contains("mt-aldia")) {
            return "Hoy no tiene tareas pendientes. Cuando algo requiera su acción aparecerá aquí, ordenado por urgencia, con un botón que lo lleva al lugar exacto donde se resuelve.";
        }
        return "Arriba lo urgente: <b>rojo</b>, plazo vencido o muy atrasado; <b>ámbar</b>, plazo cerca. Luego lo devuelto u observado y el resto, del más antiguo al más reciente. El botón de cada tarea lo lleva al lugar exacto donde se resuelve.";
    }

    // =================================================================
    // RECORRIDOS
    // =================================================================
    // Menú principal: menú lateral expandido o contraído (en móvil, panel
    // tras el botón ☰; en escritorio con el menú oculto, el botón Mostrar).
    var MENU = ["[data-tour='menu']", ".riel-nav", "[data-tour='menu-toggle']", "#nav-toggle", "[data-tour='menu-mostrar']"];
    var R = {};

    // Siete pasos como máximo: bienvenida, menú, Mi trabajo, buscador (si el
    // rol lo tiene), avisos, ayuda y el siguiente paso según el rol.
    R.primeros = {
        titulo: "Primeros pasos",
        pasos: [
            { titulo: "Bienvenido a Contratos Menores AMSAC",
              texto: "En un minuto le mostramos dónde está cada cosa y por dónde empezar según su rol. Puede salir cuando quiera con <b>Saltar</b> o la tecla Esc." },
            { el: MENU, titulo: "Menú principal", texto: textoMenu },
            { el: ["[data-tour='panel-pendientes']", "[data-tour='menu-panel']"], titulo: "Mi trabajo",
              texto: function (el) {
                  var enMenu = el && el.getAttribute("data-tour") === "menu-panel";
                  return (enMenu ? "<b>Mi trabajo</b>, la primera opción del menú, es su punto de partida" : "Esta pantalla, <b>Mi trabajo</b>, es su punto de partida") +
                      ": lo que hoy espera su acción, ordenado por urgencia, con un botón que lo lleva al lugar exacto donde se resuelve. Si no tiene nada pendiente, se lo dice.";
              } },
            { el: ["[data-tour='buscador']", ".global-search"], titulo: "Buscador de expedientes",
              texto: "Escriba el código (EXP-…), el N.° de requerimiento, el objeto o el área y pulse Enter. Busca en todos los años." },
            { el: ["[data-tour='notificaciones']", "#campana-btn"], titulo: "Avisos",
              texto: "La campana le avisa cuando algo espera su acción o cambia de estado; también recibe un correo. El número indica los avisos sin leer." },
            { el: ["[data-tour='ayuda']", "[data-tutorial-abrir]"], titulo: "Ayuda siempre a mano",
              texto: "Desde aquí puede ver el recorrido de la pantalla en la que está, repetir este o abrir la ayuda completa.",
              practica: { esperar: "click", pausa: 2200,
                          texto: "Pulse el botón <b>Ayuda</b> para abrir el menú.",
                          logro: "Ese es el menú de ayuda. Seguimos en un momento." } },
            { el: function () { return enInicio() ? "[data-tour='panel-accion']" : null; },
              titulo: "Su siguiente paso", texto: textoSiguientePaso }
        ]
    };

    R.panel = {
        titulo: "Mi trabajo",
        pasos: [
            { el: ["[data-tour='titulo']", "main > header h1", "main h1"], titulo: "Mi trabajo",
              texto: "Su punto de partida: la lista de lo que hoy espera <b>su</b> acción, según sus roles." },
            { el: ["[data-tour='panel-tareas']", "[data-tour='panel-pendientes']"], titulo: "Sus tareas, por urgencia", texto: textoTareas },
            { el: ["[data-tour='panel-filtros'] [data-filtro='urgentes']", "[data-tour='panel-filtros']"], titulo: "Pruébelo: filtrar",
              texto: "Puede ver solo una parte de la lista: lo urgente, los expedientes o los documentos TDR/EETT.",
              practica: { esperar: "click",
                          texto: "Pulse <b>Urgentes</b> para ver solo lo que no puede esperar. No cambia de pantalla.",
                          logro: "Así ve solo lo urgente. Pulse <b>Todas</b> para volver a ver la lista completa." } },
            { el: [".mt-como-sigue"], titulo: "Cómo sigue su requerimiento",
              texto: "Despliegue para ver los cuatro pasos de su requerimiento: preparar el TDR/EETT y los referidos, completar la revisión y las firmas, registrar el requerimiento en el ERP Spring y continuar al expediente." },
            { el: ["[data-tour='panel-plazos']"], titulo: "Plazos",
              texto: "Las alertas de plazos: expedientes sin movimiento, aprobaciones que esperan de más, subsanaciones por vencer y documentos por verificar. <b>Vencido</b> es un plazo con fecha ya pasada; <b>atrasado</b>, una espera larga sin fecha límite. Pulse una para ir a ella." },
            { el: ["[data-tour='panel-resumen']"], titulo: "Resumen", texto: textoResumenPanel },
            { el: ["[data-tour='panel-accion']"], titulo: "Su acción principal", texto: textoAccionPrincipal }
        ]
    };

    R.requerimientos = {
        titulo: "Requerimientos",
        pasos: [
            { el: [".rq-sin-tdr"], titulo: "Primero, un TDR/EETT verificado",
              texto: "Sin un TDR/EETT verificado no se puede generar ningún expediente. <b>Ir a verificar</b> lleva a Documentos TDR/EETT; cuando uno quede conforme, vuelva aquí." },
            { el: ["[data-tour='rq-filtros']", "#rq-filtros", "main .lt-filtros"], titulo: "Buscar y filtrar",
              texto: "Busque por N.°, descripción, área o solicitante, y filtre por clasificación y año. Pulse <b>Buscar</b> para aplicar." },
            { el: ["[data-tour='rq-buscar']", "#requirement-search"], titulo: "Pruébelo: el buscador",
              texto: "Escriba parte del número, del objeto, del área o del solicitante.",
              practica: { esperar: "input", ejemplo: "servicio",
                          texto: "Escriba una palabra, por ejemplo <b>servicio</b>. En el recorrido no se envía la búsqueda.",
                          logro: "Fuera del recorrido, pulse <b>Buscar</b> o Enter para aplicarla." } },
            { el: ["[data-tour='rq-anio']", "#year-filter"], titulo: "Pruébelo: el año",
              texto: "Los requerimientos se muestran por año de aprobación.",
              practica: { esperar: "click",
                          texto: "Pulse el selector de <b>año</b> para ver los años disponibles. No hace falta elegir uno: en el recorrido no se aplica." } },
            { el: [".lt-leyenda"], titulo: "Colores",
              texto: "Verde: aprobado en el ERP Spring y listo para generar su expediente. Azul: ya tiene orden en el ERP." },
            { el: ["[data-tour='rq-lista'] .lt-req", ".lt-req", "#requirements-grid"], titulo: "Un requerimiento",
              texto: "Número, objeto de contratación, área, fecha de aprobación y monto estimado." },
            { el: [".lt-req-acc .req-tdr-form", ".lt-req-acc .lt-bloqueo-link", ".lt-req-acc"],
              titulo: function (el) {
                  if (el && el.classList.contains("req-tdr-form")) return "Generar el expediente";
                  if (el && el.classList.contains("lt-bloqueo-link")) return "Primero verifique un TDR/EETT";
                  return "El expediente del requerimiento";
              },
              texto: function (el) {
                  if (el && el.classList.contains("req-tdr-form")) {
                      return "Elija el TDR/EETT verificado que respalda el requerimiento y pulse <b>Generar</b>. El documento queda vinculado al expediente y ya no puede usarse en otro.";
                  }
                  if (el && el.classList.contains("lt-bloqueo-link")) {
                      return "Este requerimiento no tiene todavía un TDR/EETT verificado que lo respalde: <b>Primero verifique su TDR/EETT</b> lo lleva a Documentos TDR/EETT. Cuando uno quede conforme, aquí aparecerá el botón <b>Generar</b>.";
                  }
                  return "Aquí se ve si el requerimiento ya tiene expediente (<b>Ver expediente</b>), si lo lleva otro analista o si ya tiene orden en el ERP. Solo el analista de compras o el administrador generan expedientes.";
              } },
            { el: [".lt-pag, nav[aria-label*='aginación']"], titulo: "Más resultados",
              texto: "Avance de página o acote la búsqueda para encontrar más rápido." }
        ]
    };

    R.expedientes = {
        titulo: "Expedientes",
        pasos: [
            { el: ["[data-tour='exp-filtros']", ".exp-filtros", "main .lt-filtros"], titulo: "Filtros",
              texto: "Filtre por año, estado, analista o texto. Los filtros se conservan al paginar." },
            { el: ["[data-tour='barra-proceso']", "main .pb-barra"], titulo: "Expedientes por etapa",
              texto: "Las siete etapas del proceso con cuántos expedientes hay en cada una (según el año y la búsqueda). Pulse una etapa para ver solo esos expedientes; <b>Todas las etapas</b> quita el filtro. Los cancelados o rechazados van aparte." },
            { el: ["[data-tour='exp-tabla']", "main .lt-tabla-card .data-table", "main .data-table"], titulo: "Listado",
              texto: "Cada fila es un expediente. Pulse la fila para abrir su detalle." },
            { el: ["main .data-table tbody .status"], titulo: "Estado",
              texto: "Verde: completado. Azul: en curso o esperando a otra persona. Ámbar: requiere acción o corrección. Rojo: rechazado o cancelado. En la primera etapa dice <i>En preparación</i> mientras falte un documento y <i>Listo para enviar a aprobación</i> cuando están todos." },
            { el: ["main .empty-state"], titulo: "Sin resultados",
              texto: "No hay expedientes con estos filtros. Cambie el año o el estado, o quite la búsqueda." }
        ]
    };

    R.mis_expedientes = {
        titulo: "Mis expedientes",
        pasos: [
            { el: ["[data-tour='barra-proceso']", "main .pb-barra"], titulo: "Sus expedientes por etapa",
              texto: "Las siete etapas del proceso con cuántos expedientes suyos hay en cada una. Pulse una etapa para ver solo esos." },
            { el: ["main .pb-rapidos"], titulo: "Lo que le toca",
              texto: "<b>Me toca</b> reúne lo que espera su acción, incluidos los devueltos con observaciones. Púlselo para filtrar." },
            { el: ["[data-tour='mis-tabla']", "main .lt-tabla-card"], titulo: "Sus expedientes",
              texto: "Solo los que tiene a su cargo, con el siguiente paso de cada uno. Por defecto se ocultan los culminados, cancelados y con orden notificada." },
            { el: ["main .data-table tbody tr"], titulo: "Abrir un expediente",
              texto: "Pulse la fila. En el detalle, el recuadro <b>Próximo paso</b> le dice qué hacer y lo lleva al lugar exacto." }
        ]
    };

    R.detalle = {
        titulo: "Detalle del expediente",
        pasos: [
            { el: ["[data-tour='exp-cabecera']", ".exp-header .exp-header-main", ".exp-header"], titulo: "Datos clave",
              texto: "Estado, objeto de contratación, N.° de requerimiento, área y monto." },
            { el: ["[data-tour='exp-avance']", ".pb-avance"], titulo: "Avance",
              texto: "Las siete etapas del proceso, las mismas de la barra de Expedientes. La actual va resaltada en verde; las completadas tienen ✓ y las siguientes, en gris. Pulse una para ir a su pestaña." },
            { el: ["[data-tour='exp-proximo']", ".next-step"], titulo: "Próximo paso",
              texto: function (el) {
                  if (el && el.classList.contains("mine")) return "Qué falta y un botón para ir al lugar exacto. El borde verde indica que este paso le toca a usted.";
                  return "Qué falta, quién debe hacerlo y un botón para ir. Si el borde es verde, le toca a usted; si no, le toca a otra persona y aquí se dice a quién.";
              } },
            { el: ["[data-tour='exp-pestanas']", ".exp-tabs"], titulo: "Pestañas por etapa",
              texto: "<b>Resumen y documentos</b>, <b>Aprobación</b>, <b>Proveedores</b>, <b>Orden</b> e <b>Historial</b>: una por etapa. El candado indica que esa etapa aún no está disponible." },
            { el: ["[data-tour='exp-documentos']", "#seccion-documentos"], abrir: "#tabbtn-resumen", titulo: "Documentos del expediente",
              texto: "Todo lo que sustenta el requerimiento en un solo visor: el TDR/EETT verificado conforme, los proveedores propuestos o referidos, el documento adicional (si lo hay) y el formato de requerimiento del ERP Spring. Pulse cada uno para verlo." },
            { el: ["#tabbtn-aprobacion"], titulo: "Pruébelo: cambie de pestaña",
              texto: "Cada pestaña muestra una etapa sin salir de la página.",
              practica: { esperar: "click", texto: "Pulse la pestaña <b>Aprobación</b>." } },
            { el: ["[data-tour='exp-aprobacion']", "#seccion-aprobacion"], abrir: "#tabbtn-aprobacion", titulo: "Aprobación", texto: textoAprobacion },
            { el: ["#tabbtn-proveedores:not(.bloqueada)"], titulo: "Pruébelo: proveedores",
              texto: "Aquí se registran los proveedores, se les invita a cotizar y se evalúan sus cotizaciones.",
              practica: { esperar: "click", texto: "Pulse la pestaña <b>Proveedores</b>." } },
            { el: ["#tabbtn-proveedores.bloqueada"], titulo: "Proveedores: todavía no",
              texto: "Esta etapa se abre cuando el expediente lo aprueban todos los niveles. Entonces el analista registra a cada proveedor por su RUC, fija el plazo e <b>invita a cotizar</b>: el proveedor recibe un correo, entra al <b>Portal del postor</b> con un código y sube su monto (con IGV) y su PDF. Cuando todos coticen, venza el plazo o se cierre la recepción, se evalúa con IA, se registra la selección y, después, la orden." },
            { el: ["[data-tour='exp-proveedores']", "#seccion-proveedores"], abrir: "#tabbtn-proveedores", titulo: "Proveedores y cotizaciones", texto: textoProveedores },
            { el: ["#recepcion-cotizaciones"], abrir: "#tabbtn-proveedores", titulo: "Recepción de cotizaciones",
              texto: "Cuántos proveedores están registrados, invitados y ya cotizaron, y hasta cuándo pueden cotizar. <b>Fijar plazo</b> (o <b>Ampliar plazo</b>) avisa por correo a los invitados; <b>Invitar a cotizar a todos</b> envía las invitaciones que faltan; <b>Cerrar recepción</b> deja de recibir cotizaciones y habilita la evaluación y la selección." },
            { el: ["[data-tour='exp-seleccion']", "#seccion-seleccion"], abrir: "#tabbtn-seleccion", titulo: "Selección", texto: textoSeleccion },
            { el: ["[data-tour='exp-orden']", "#seccion-orden"], abrir: "#tabbtn-orden", titulo: "Orden y cierre",
              texto: "Registre la orden de compra o de servicio con su PDF (<b>Registrar orden</b>). Al final, <b>Notificar y cerrar expediente</b> avisa al área usuaria y al proveedor seleccionado." },
            { el: ["#tabbtn-orden.bloqueada"], cuando: function () { return !document.querySelector("#tabbtn-proveedores.bloqueada"); },
              titulo: "Orden: después de la selección",
              texto: "La orden se registra después de seleccionar al proveedor: tipo, número, fecha, monto, plazo y el PDF. Al final, <b>Notificar y cerrar expediente</b> avisa al área usuaria y al proveedor." },
            { el: ["#tabbtn-historial"], titulo: "Pruébelo: el historial",
              texto: "El historial guarda cada cambio del expediente y cuánto tardó cada etapa.",
              practica: { esperar: "click", texto: "Pulse la pestaña <b>Historial</b>." } },
            { el: ["[data-tour='exp-tiempos']"], abrir: "#tabbtn-historial", titulo: "Tiempos del proceso",
              texto: "Cada etapa recorrida con su inicio, fin, duración (en días naturales y hábiles) y quién actuó. La barra muestra el peso de cada etapa; la más lenta aparece en ámbar." },
            { el: ["[data-tour='exp-historial']", "#tab-historial"], abrir: "#tabbtn-historial", titulo: "Historial",
              texto: "Cada cambio de estado con su fecha, responsable y comentario. Las notas «Ajuste del sistema» no requieren su acción; las «Decisiones del flujo anterior» ya no aplican." }
        ]
    };

    R.revision = {
        titulo: "Revisión del aprobador",
        pasos: [
            { el: [".exp-header"], titulo: "Lo esencial",
              texto: "Objeto completo, requerimiento, área, monto y analista a cargo del expediente que va a decidir." },
            { el: [".apr-docs"], titulo: "Documentos para revisar",
              texto: function () {
                  if (esMovil()) return "Pulse <b>Abrir</b> en cada documento para leerlo en otra pestaña: formato de requerimiento, TDR/EETT, proveedores propuestos y documento adicional (si existe). Los obligatorios que faltan aparecen marcados.";
                  return "Pulse <b>Ver</b> en un documento para mostrarlo en el visor de abajo («Mostrando abajo» marca el que está a la vista): formato de requerimiento, TDR/EETT, proveedores propuestos y documento adicional (si existe). Los obligatorios que faltan aparecen marcados; si el expediente aún no se envió, dicen «Pendiente: lo adjunta el analista».";
              } },
            { el: [".aprob-timeline"], titulo: "Niveles de aprobación",
              texto: "En qué nivel está el expediente y quién ya aprobó. Usted decide cuando llega su turno." },
            { el: [".decision-panel", "#decision-form"],
              titulo: function () { var d = pasoDecision(); return d ? d.titulo : "Su decisión"; },
              texto: function () { var d = pasoDecision(); return d ? d.texto : ""; } }
        ]
    };

    R.aprobaciones = {
        titulo: "Por aprobar",
        pasos: [
            { el: ["main .lt-ayuda"], titulo: "Cómo funciona",
              texto: "Despliegue para recordar las reglas de la aprobación escalonada y cómo se arman los niveles hoy." },
            { el: ["[data-tour='apr-tabla']", "main .lt-tabla-card"], cuando: function () { return !document.querySelector("main .lt-tabla-card .empty-state"); },
              titulo: "Su bandeja",
              texto: "Solo los expedientes que están en su nivel y que usted aún no decidió, con cuánto llevan esperando. Primero los que esperan hace más tiempo." },
            { el: ["main .data-table tbody tr"], titulo: "Revisar y decidir",
              texto: "Pulse la fila (o <b>Revisar y decidir</b>) para leer los documentos y elegir Aprobar, Devolver con observaciones o Rechazar." },
            { el: ["main .empty-state"], titulo: "Sin pendientes",
              texto: "No hay expedientes esperando su decisión. Cuando uno llegue a su nivel aparecerá aquí, el número junto a <b>Por aprobar</b> en el menú lo indicará y recibirá un correo." }
        ]
    };

    // Generador de TDR/EETT (/tdr): la ruta sigue activa aunque el enlace del
    // menú esté oculto; la Ayuda no lo menciona mientras siga así.
    R.tdr = {
        titulo: "Generar TDR/EETT",
        pasos: [
            { el: [".tdr-indice"], titulo: "Secciones",
              texto: "Avance por secciones. La ✓ indica que los campos obligatorios están completos." },
            { el: ["#sec-tipo"], titulo: "Tipo de documento",
              texto: "TDR para servicios; EETT para bienes. El formulario se adapta a su elección." },
            { el: ["#sec-generales"], titulo: "Datos generales",
              texto: "Si el monto supera 8 UIT, el sistema le avisa: ya no sería un contrato menor." },
            { el: [".tdr-acciones"], titulo: "Preparar el documento",
              texto: "Genere el .docx y conviértalo a PDF para subirlo sin firmar en <b>Documentos TDR/EETT</b>. La firma se realiza después de la revisión. Lo que escribe se guarda como borrador en este navegador." }
        ]
    };

    R.tdr_eett = {
        titulo: "Documentos TDR/EETT",
        pasos: [
            {el:"#documentos-tdr .dt-hero",titulo:"Prepare y siga sus documentos",
             texto:"Puede elaborar el TDR/EETT con la plantilla institucional o adjuntar un PDF <b>sin firmar</b>. Los proveedores referidos se presentan en un documento independiente. Primero se revisa; después se firma."},
            {el:"[data-tour='td-adjuntar']",titulo:"Subir un PDF existente",
             texto:"Use esta opción si ya preparó su TDR o EETT. Adjunte el PDF sin firmar y el documento independiente de proveedores propuestos. El documento adicional es opcional."},
            {el:"#documentos-tdr a[href='/tdr-eett/nuevo']",titulo:"Elaborar con la plantilla",
             texto:"Complete los campos que necesite de la plantilla y prepare los referidos por separado. Puede guardar borradores. <b>Revisar y enviar</b> permite comprobar ambos resúmenes antes de confirmar el envío."},
            {el:"#documentos-tdr .dt-uploads",abrir:"[data-tour='td-adjuntar']",titulo:"Archivos para revisión",
             texto:"Adjunte el TDR/EETT sin firmar y el PDF independiente de proveedores. Si necesita otro sustento, use Documento adicional. La revisión y las firmas ocurren después del envío."},
            {el:"#documentos-tdr .dt-tabs",titulo:"Secciones de documentos",texto:textoSeccionesTdr},
            {el:"#documentos-tdr .dt-filters",titulo:"Filtrar por estado",
             texto:"Use <b>En validación</b>, <b>Observados</b>, <b>En firma</b> o <b>Conformes disponibles</b>. Los contadores muestran cuántos documentos hay en cada estado."},
            {el:"#documentos-tdr input[name='q']",titulo:"Buscar un documento",
             texto:"Busque por código, denominación, área o especialista y seleccione el tipo de documento. Pulse <b>Buscar</b> para aplicar los filtros."},
            {el:"#tdrf-jefe",abrir:"[data-tour='td-adjuntar']",titulo:"Jefe que firmará",
             texto:"Confirme quién firmará después del elaborador. Si Microsoft 365 propone a su manager, puede cambiarlo antes de enviar. La ruta de revisión se configura en <b>Flujos de aprobación</b>."},
            {el:"#documentos-tdr [data-doc-open='mis']",titulo:"Seguimiento del envío",
             texto:"Después de enviar, consulte <b>Mis documentos</b> para ver observaciones, revisiones y firmas pendientes."}
        ]
    };

    R.documento_tecnico_editor = {
        titulo: "Elaborar TDR o EETT",
        pasos: [
            { el: ".dt-inicio", titulo: "Elija el tipo de documento",
              texto: "Use <b>TDR</b> para servicios o <b>EETT</b> para bienes. La plantilla adapta sus campos y cláusulas al tipo elegido." },
            { el: ".dt-orientacion", titulo: "Complete solo lo necesario",
              texto: "Los campos técnicos son opcionales. Abra esta orientación cuando necesite recordar cómo se construye el documento institucional." },
            { el: ".dt-documentos-nav", titulo: "Etapas del documento",
              texto: "Complete el TDR/EETT, prepare los proveedores referidos, adjunte un documento adicional si corresponde y revise todo antes de enviar." },
            { el: ".dt-indice", titulo: "Avance por apartados",
              texto: "El índice muestra los cuatro apartados del TDR/EETT, cuántos campos tienen datos y cuál está editando. Puede avanzar aunque deje campos vacíos." },
            { el: "#referidos", abrir: "[data-editor-documento='referidos']", titulo: "Proveedores referidos",
              texto: "Seleccione las empresas y escriba el sustento individual de cada una, o adjunte un PDF ya preparado. Este documento se genera y revisa por separado." },
            { el: "#documento-adicional", abrir: "[data-editor-documento='adicional']", titulo: "Documento adicional",
              texto: "Adjunte un PDF de sustento cuando el requerimiento necesite información complementaria. Este archivo es opcional y los revisores podrán consultarlo." },
            { el: "#dt-resumen-envio", abrir: "[data-editor-documento='envio']", titulo: "Revisión y responsable de firma",
              texto: "Compruebe los pendientes y confirme el jefe que firmará después del elaborador. La ruta y los plazos provienen de Flujos de aprobación." },
            { el: ".dt-guardar", titulo: "Guardar, continuar o enviar",
              texto: "Guarde el borrador para continuar después. Al llegar a la última etapa, <b>Revisar y enviar</b> muestra ambos documentos antes de crear la ruta de revisión." }
        ]
    };

    R.tdr_firmado = {
        titulo: "Detalle del documento",
        pasos: [
            { el: ["[data-tour='td-cabecera']", ".exp-header"], titulo: "Datos del documento",
              texto: "Tipo, código, versión, área, estado y el resultado de la firma digital." },
            { el: ["[data-tour='td-proximo']", ".tdrd-proximo"], titulo: "Próximo paso",
              texto: "Qué toca hacer ahora y a quién le corresponde. Si dice «Le corresponde a usted», el botón lo lleva al lugar exacto." },
            { el: ["[data-tour='td-visor']", ".tdrd-visor-card"], titulo: "Documentos de esta versión",
              texto: "Cambie entre el TDR/EETT, los proveedores y el documento adicional desde las pestañas. Revise cada PDF antes de decidir. Las firmas se consultan después, en <b>Firma digital</b>." },
            { el: ["[data-tour='td-verificar']", "#form-verificar", ".tdrd-decision"], titulo: "¿El documento está conforme?",
              texto: "Le toca a usted: revise el contenido de la versión presentada y sus documentos relacionados. Las firmas se completan después de la validación. Pulse <b>Marcar conforme</b>, u <b>Observar</b> escribiendo qué debe corregir el área (la observación es obligatoria)." },
            { el: ["[data-tour='td-nueva-version']", ".tdrd-file"], titulo: "Subir versión corregida",
              texto: "Le toca a usted: atienda la observación del analista (arriba se muestra lo que pidió). Suba aquí el PDF corregido sin firmar, los anexos si cambian y, si quiere, una respuesta explicando qué hizo. Vuelve a quedar pendiente de verificación." },
            { el: ["[data-tour='td-secuencia']", ".tdrd-secuencia"], titulo: "Secuencia de verificación",
              texto: "Quién verifica y en qué orden. El documento pasa a la siguiente persona solo cuando la anterior lo marca conforme." },
            { el: ["[data-tour='td-firma']", ".firma-resumen"], titulo: "Firma digital",
              texto: "Un solo veredicto: la insignia, el resumen y qué hacer. El porqué, cada firma y los datos técnicos están en <b>Ver detalle técnico</b>." },
            { el: ["[data-tour='td-historial']", ".tdrd-hist"], titulo: "Historial",
              texto: "Cargas, versiones, conformidades y observaciones con fecha y responsable." }
        ]
    };

    R.cmn = {
        titulo: "Cuadro de necesidades",
        pasos: [
            { el: [".upload-zone"], titulo: "Cargar el cuadro",
              texto: "Suba el Excel del Cuadro Multianual de Necesidades (CMN) y pulse <b>Analizar Excel</b>. Verá un resumen antes de confirmar el registro." },
            { el: ["main .lt-kpis"], titulo: "Resumen",
              texto: "Período, ítems, monto total y áreas usuarias del cuadro." },
            { el: ["#cmn-table", "main .data-table"], titulo: "Ítems",
              texto: "Detalle de lo que cada área planifica contratar en el período." }
        ]
    };

    R.admin_usuarios = {
        titulo: "Usuarios y roles",
        pasos: [
            { el: ["#usuarios-filtro"], titulo: "Buscar",
              texto: "Filtre por nombre o correo. Los usuarios aparecen tras su primer ingreso con Microsoft 365." },
            { el: [".roles-ayuda"], titulo: "¿Qué hace cada rol?",
              texto: "Despliegue para ver, en una línea, qué permite cada rol: Administrador, Analista de compras, Gerente General y Área usuaria." },
            { el: ["#usuarios-tabla .role-checkboxes", "#usuarios-tabla"], titulo: "Roles",
              texto: "Marque los roles y pulse <b>Actualizar roles</b>. Un usuario puede tener varios; Administrador no se combina con roles operativos." },
            { el: ["#usuarios-tabla td[data-label='Nivel de aprobación'] .admin-inline-form", "#nivel-ayuda"], titulo: "Nivel de aprobación",
              texto: "Solo para aprobadores: <b>No participa</b> o <b>Nivel 1…9</b>, y <b>Guardar nivel</b>. Se usa únicamente cuando el flujo «Aprobación del expediente» no tiene personas: aprueban todos los del nivel 1, luego los del 2… Si nadie tiene nivel, todos los aprobadores activos en un solo paso. La línea sobre la tabla dice si hoy se usa." },
            { el: ["main .lt-intro-acc"], titulo: "Flujos y asignaciones",
              texto: "El orden de quienes verifican y aprueban se define en <b>Flujos de aprobación</b>; el analista de cada expediente, en <b>Asignar analistas</b>." }
        ]
    };

    R.admin_asignaciones = {
        titulo: "Asignar analistas",
        pasos: [
            { el: [".kpi-enlace", "main .lt-kpis"], titulo: "Sin asignar",
              texto: "<b>Sin asignar · Ver</b> filtra los expedientes que esperan analista. En la lista aparecen siempre primero." },
            { el: ["main .lt-filtros"], titulo: "Filtros",
              texto: "Busque por código y filtre por estado o analista." },
            { el: [".asig-form", ".admin-inline-form"], titulo: "Asignar, reasignar o retirar",
              texto: "Elija al analista y pulse <b>Asignar</b> (primera vez) o <b>Reasignar</b>; <b>Retirar</b> deja el expediente sin analista. El motivo es obligatorio al reasignar o retirar." }
        ]
    };

    R.admin_flujos = {
        titulo: "Flujos de aprobación",
        pasos: [
            { el: [".fl-intro"], titulo: "Aprobación secuencial",
              texto: "El documento pasa a la siguiente persona solo cuando la anterior aprueba. Si alguien observa o devuelve, vuelve al paso 1 cuando se corrige." },
            { el: ["#flujo-tdr"], titulo: "Flujo 1: verificación de TDR/EETT",
              texto: "Analistas de compras que verifican los documentos, en orden. Sin personas, cualquier analista verifica en un solo paso." },
            { el: ["#flujo-expediente"], titulo: "Flujo 2: aprobación del expediente",
              texto: "Aprobadores que aprueban el expediente, una persona por paso. Sin personas, se aprueba por el nivel de aprobación de cada aprobador (Usuarios y roles) y, si nadie tiene nivel, todos los aprobadores activos en un solo paso." },
            { el: [".fl-vacio"], titulo: "Sin flujo configurado",
              texto: "Mientras no agregue personas, aquí se explica quién aprueba o verifica hoy." },
            { el: [".fl-pasos"], titulo: "Orden",
              texto: "Use los botones <b>Subir</b> y <b>Bajar</b> para cambiar el orden, o <b>Quitar</b>. Los cambios se aplican de inmediato, también a lo que está en curso." },
            { el: [".fl-agregar"], titulo: "Agregar",
              texto: "Elija una persona con el rol adecuado y pulse <b>Agregar al flujo</b>: queda como siguiente paso." }
        ]
    };

    R.auditoria = {
        titulo: "Auditoría",
        pasos: [
            { el: ["main .lt-filtros"], titulo: "Filtros",
              texto: "Acote por usuario, expediente, evento, resultado o fechas. También puede imprimir la página o exportar a Excel." },
            { el: [".audit-table", "main .data-table"], titulo: "Registro",
              texto: "Quién hizo cada acción, cuándo y sobre qué registro, en lenguaje de usuario. Las acciones repetidas seguidas van agrupadas en una fila («en N expedientes · ver lista»); el texto interno queda en <b>Detalle técnico</b>." }
        ]
    };

    R.integraciones = {
        titulo: "Integraciones",
        pasos: [
            { el: [".config-ajustes"], titulo: "Lo que usted puede configurar",
              texto: "Las tres pantallas que se ajustan desde la aplicación: <b>Usuarios y roles</b>, <b>Flujos de aprobación</b> y <b>Asignar analistas</b>." },
            { el: [".integrations"], titulo: "Estado de las integraciones",
              texto: "ERP Spring, Evaluación con IA, Microsoft 365 y SharePoint: cada tarjeta dice si está activa y qué implica para el trabajo diario. Las conexiones las cambia TI en el servidor." }
        ]
    };

    R.ayuda = {
        titulo: "Ayuda y tutorial",
        pasos: [
            { el: ["#ay-buscar-input"], titulo: "Buscar en la ayuda",
              texto: "Escriba una palabra (por ejemplo, «firma», «invitar» o «aprobar») y la página se filtra al instante." },
            { el: ["#ay-proceso"], titulo: "El proceso",
              texto: "Los pasos de un contrato menor y quién actúa en cada uno." },
            { el: ["#ay-roles"], titulo: "Guías por rol",
              texto: "Pasos concretos para su perfil; la de su rol aparece abierta." },
            { el: ["#ay-recorridos"], titulo: "Recorridos guiados",
              texto: "Abra cualquier pantalla con su recorrido." },
            { el: ["#ay-glosario"], titulo: "Glosario",
              texto: "Las siglas y los nombres que usa el sistema: TDR, EETT, RNP, Portal del postor, Recepción de cotizaciones…" },
            { el: ["#ay-faq"], titulo: "Preguntas frecuentes",
              texto: "Respuestas a las dudas más comunes, con qué hacer en cada caso." }
        ]
    };

    // Ruta -> recorrido (el orden importa: lo específico primero).
    var RUTAS = [
        [/^\/$/, "panel"],
        [/^\/requerimientos$/, "requerimientos"],
        [/^\/expedientes$/, "expedientes"],
        [/^\/expedientes\/\d+\/revision$/, "revision"],
        [/^\/expedientes\/\d+$/, "detalle"],
        [/^\/mis-expedientes$/, "mis_expedientes"],
        [/^\/aprobaciones$/, "aprobaciones"],
        [/^\/tdr$/, "tdr"],
        [/^\/tdr-eett$/, "tdr_eett"],
        [/^\/tdr-eett\/\d+$/, "tdr_firmado"],
        [/^\/(?:documentos-tecnicos|tdr-eett)\/nuevo$/, "documento_tecnico_editor"],
        [/^\/documentos-tecnicos\/\d+\/editar$/, "documento_tecnico_editor"],
        [/^\/cmn$/, "cmn"],
        [/^\/admin\/usuarios$/, "admin_usuarios"],
        [/^\/admin\/asignaciones$/, "admin_asignaciones"],
        [/^\/admin\/flujos$/, "admin_flujos"],
        [/^\/auditoria$/, "auditoria"],
        [/^\/configuracion$/, "integraciones"],
        [/^\/ayuda$/, "ayuda"]
    ];

    function pantallaActual() {
        var forzada = document.body && document.body.getAttribute("data-tutorial-pantalla");
        if (forzada && R[forzada]) return forzada;
        var ruta = location.pathname.replace(/\/+$/, "") || "/";
        for (var i = 0; i < RUTAS.length; i++) {
            if (RUTAS[i][0].test(ruta)) return RUTAS[i][1];
        }
        return null;
    }

    // =================================================================
    // UTILIDADES
    // =================================================================
    function lista(sel) { return Array.isArray(sel) ? sel : (sel ? [sel] : []); }

    function todos(sel) {
        try { return Array.prototype.slice.call(document.querySelectorAll(sel)); } catch (e) { return []; }
    }

    // Selector del paso (puede ser una función que decide según la pantalla).
    function selDe(paso) { return typeof paso.el === "function" ? paso.el() : paso.el; }

    // Título o texto del paso (puede ser una función del elemento resaltado).
    function valorDe(v, el) {
        if (typeof v === "function") { try { return v(el) || ""; } catch (e) { return ""; } }
        return v || "";
    }

    function visible(el) {
        if (!el || !el.isConnected) return false;
        if (el.closest("[hidden]") || el.closest(".amt-capa, .amt-globo")) return false;
        var cs = window.getComputedStyle(el);
        if (cs.display === "none" || cs.visibility === "hidden" || parseFloat(cs.opacity) === 0) return false;
        var r = el.getBoundingClientRect();
        if (r.width < 2 || r.height < 2) return false;
        // Fuera de la pantalla en horizontal (p. ej. menú lateral cerrado en
        // móvil), salvo dentro de una barra con desplazamiento horizontal (las
        // pestañas del expediente en móvil): ahí se alcanza desplazándola.
        if (r.right <= 0 || r.left >= window.innerWidth) return enBarraDesplazable(el);
        return true;
    }

    function enBarraDesplazable(el) {
        for (var p = el.parentElement; p && p !== document.body; p = p.parentElement) {
            var ov = window.getComputedStyle(p).overflowX;
            if ((ov === "auto" || ov === "scroll") && p.scrollWidth > p.clientWidth) return true;
        }
        return false;
    }

    function buscar(sel) {
        var sels = lista(sel);
        for (var i = 0; i < sels.length; i++) {
            var els = todos(sels[i]);
            for (var j = 0; j < els.length; j++) if (visible(els[j])) return els[j];
        }
        return null;
    }

    function existe(sel) {
        return lista(sel).some(function (s) { return todos(s).length > 0; });
    }

    function usuarioClave() {
        var u = document.body && document.body.getAttribute("data-usuario");
        if (!u) {
            var el = document.querySelector("#menu-usuario [title*='@'], [data-tour='usuario'] [title*='@']");
            if (el) u = el.getAttribute("title");
        }
        return (u || "general").trim().toLowerCase();
    }

    function leer(clave) {
        try { return window.localStorage.getItem(PREFIJO + usuarioClave() + ":" + clave); } catch (e) { return null; }
    }

    function guardar(clave, valor) {
        try { window.localStorage.setItem(PREFIJO + usuarioClave() + ":" + clave, valor); } catch (e) { /* sin almacenamiento */ }
    }

    function crear(tag, clase, html) {
        var el = document.createElement(tag);
        if (clase) el.className = clase;
        if (html != null) el.innerHTML = html;
        return el;
    }

    function enfocables(raiz) {
        return Array.prototype.slice.call(raiz.querySelectorAll(
            "a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex='-1'])"
        )).filter(function (el) { return el.offsetParent !== null || el === document.activeElement; });
    }

    function esMovil() { return window.innerWidth <= 640; }

    // Salvaguarda de los pasos de práctica: true si pulsar o escribir en `el`
    // podría guardar, enviar, borrar, salir de la página o cerrar la sesión.
    var SEL_ENVIO = "button[type='submit'], input[type='submit'], input[type='image'], " +
        "button[formaction], input[formaction], input[type='file'], a[href*='/auth/logout'], a[href*='logout']";

    function esAccionPeligrosa(el) {
        if (!el || !el.closest) return true;
        if (el.tagName === "FORM" || el.closest(SEL_ENVIO)) return true;
        if (el.querySelector && el.querySelector(SEL_ENVIO + ", form")) return true;
        // <button> sin type dentro de un formulario: envía.
        var boton = el.closest("button");
        if (boton && !boton.getAttribute("type") && boton.form) return true;
        // Cualquier control dentro de un formulario POST.
        var form = el.closest("form") || (el.form || null);
        if (form && (form.getAttribute("method") || "get").toLowerCase() === "post") return true;
        // Un enlace que lleva a otra página (los anclas "#..." y el botón de
        // ayuda no navegan).
        var a = el.closest("a[href]");
        if (a && !a.hasAttribute("data-tutorial-abrir")) {
            var href = a.getAttribute("href") || "";
            if (href && href.charAt(0) !== "#") {
                try {
                    var u = new URL(href, location.href);
                    if (u.origin !== location.origin || u.pathname !== location.pathname || u.search !== location.search) return true;
                } catch (e) { return true; }
            }
        }
        return false;
    }

    // =================================================================
    // MOTOR DEL RECORRIDO
    // =================================================================
    var st = null; // estado del recorrido activo

    function iniciar(nombre) {
        cerrarMenu();
        quitarAviso();
        if (st) cerrar(false);
        var clave = nombre && R[nombre] ? nombre : (pantallaActual() || "primeros");
        var def = R[clave];
        // Pasos que aplican a esta pantalla y a este usuario: se omiten los
        // que su condición descarta y los que no tienen elemento a la vista.
        var pasos = def.pasos.filter(function (p) {
            if (p.cuando) { try { if (!p.cuando()) return false; } catch (e) { return false; } }
            var sel = selDe(p);
            if (!sel) return true;
            if (buscar(sel)) return true;
            return !!(p.abrir && buscar(p.abrir) && existe(sel));
        });
        if (!pasos.length) {
            pasos = [{ titulo: def.titulo, texto: "Esta pantalla no tiene ahora elementos para mostrar. Pruebe el recorrido <b>Primeros pasos</b> o abra la ayuda completa." }];
        }

        var capa = crear("div", "amt-capa");
        var spot = crear("div", "amt-spot");
        spot.setAttribute("aria-hidden", "true");
        var globo = crear("div", "amt-globo");
        globo.setAttribute("role", "dialog");
        globo.setAttribute("aria-modal", "true");
        globo.setAttribute("aria-labelledby", "amt-titulo");
        globo.setAttribute("aria-describedby", "amt-texto");
        globo.innerHTML =
            '<div class="amt-cabecera">' +
                '<span class="amt-recorrido"></span>' +
                '<button type="button" class="amt-cerrar" data-amt="saltar" aria-label="Cerrar recorrido" title="Cerrar (Esc)">' +
                    '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><use href="/static/vendor/lucide/icons.svg#lucide-x"></use></svg>' +
                '</button>' +
            '</div>' +
            '<h2 class="amt-titulo" id="amt-titulo" tabindex="-1"></h2>' +
            '<p class="amt-texto" id="amt-texto"></p>' +
            '<div class="amt-practica" hidden>' +
                '<span class="amt-practica-etiqueta">' +
                    '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><use href="/static/vendor/lucide/icons.svg#lucide-hand"></use></svg>' +
                    'Pruébelo' +
                '</span>' +
                '<p class="amt-practica-texto" id="amt-practica-texto"></p>' +
            '</div>' +
            '<p class="amt-logro" role="status" aria-live="polite"></p>' +
            '<div class="amt-pie">' +
                '<span class="amt-contador" aria-live="polite"></span>' +
                '<div class="amt-botones">' +
                    '<button type="button" class="amt-btn amt-btn-link" data-amt="saltar">Saltar</button>' +
                    '<button type="button" class="amt-btn amt-btn-sec" data-amt="hacer" hidden>Hacerlo por mí</button>' +
                    '<button type="button" class="amt-btn amt-btn-sec" data-amt="anterior">Anterior</button>' +
                    '<button type="button" class="amt-btn amt-btn-pri" data-amt="siguiente">Siguiente</button>' +
                '</div>' +
            '</div>';
        globo.querySelector(".amt-recorrido").textContent = def.titulo;

        document.body.appendChild(capa);
        document.body.appendChild(spot);
        document.body.appendChild(globo);
        document.documentElement.classList.add("amt-activo");

        st = {
            nombre: clave, def: def, pasos: pasos, i: 0,
            capa: capa, spot: spot, globo: globo, objetivo: null,
            foco: document.activeElement, raf: 0
        };

        globo.addEventListener("click", alPulsarGlobo);
        document.addEventListener("keydown", alTeclear, true);
        document.addEventListener("focusin", alEnfocar, true);
        document.addEventListener("click", alPracticarClic, true);
        document.addEventListener("input", alPracticarEscribir, true);
        document.addEventListener("change", alPracticarCambio, true);
        window.addEventListener("scroll", programar, true);
        window.addEventListener("resize", programar);

        mostrar(0, 1);
    }

    function alPulsarGlobo(e) {
        var b = e.target.closest("[data-amt]");
        if (!b) return;
        var accion = b.getAttribute("data-amt");
        if (accion === "siguiente") avanzar(1);
        else if (accion === "anterior") avanzar(-1);
        else if (accion === "saltar") cerrar(true);
        else if (accion === "hacer") hacerPorMi();
    }

    function enMenuAyuda(el) { return !!(menu && el && menu.contains(el)); }

    function alTeclear(e) {
        if (!st) return;
        // El menú de ayuda abierto en una práctica gestiona sus propias teclas.
        if (enMenuAyuda(document.activeElement) && e.key !== "Tab") return;
        if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); cerrar(true); return; }
        var pr = st.practica;
        // Durante la práctica, Enter no envía el formulario del campo.
        if (e.key === "Enter" && pr && pr.el.contains(e.target) && /^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName)) {
            e.preventDefault(); e.stopImmediatePropagation();
            if (pr.def.esperar === "input" && (e.target.value || "").trim()) lograr();
            return;
        }
        var enGlobo = st.globo.contains(document.activeElement);
        if ((e.key === "ArrowRight" || e.key === "ArrowLeft") && enGlobo) {
            e.preventDefault();
            avanzar(e.key === "ArrowRight" ? 1 : -1);
            return;
        }
        if (e.key === "Tab") {
            // Foco atrapado en el globo (y en el elemento de práctica, si lo hay).
            var f = enfocables(st.globo);
            if (pr && !pr.hecho) f.unshift(pr.foco);
            if (!f.length) return;
            e.preventDefault();
            var i = f.indexOf(document.activeElement);
            var j = i < 0 ? (e.shiftKey ? f.length - 1 : 0) : (i + (e.shiftKey ? -1 : 1) + f.length) % f.length;
            f[j].focus();
        }
    }

    function alEnfocar(e) {
        if (!st || st.globo.contains(e.target) || enMenuAyuda(e.target)) return;
        if (st.practica && st.practica.el.contains(e.target)) return;
        var t = st.globo.querySelector("[data-amt='siguiente']");
        if (t) t.focus({ preventScroll: true });
    }

    // ---------- Práctica ("aprender haciendo") ----------
    function alPracticarClic(e) {
        var pr = st && st.practica;
        if (!pr || pr.hecho || pr.def.esperar !== "click" || !pr.el.contains(e.target)) return;
        // Tras el clic de la página (abrir la pestaña, el menú...).
        setTimeout(lograr, 120);
    }

    function alPracticarEscribir(e) {
        var pr = st && st.practica;
        if (!pr || pr.hecho || pr.def.esperar !== "input" || !pr.el.contains(e.target)) return;
        clearTimeout(pr.espera);
        // Se espera a que deje de escribir para no cortarle.
        if ((e.target.value || "").trim()) pr.espera = setTimeout(lograr, 900);
    }

    function alPracticarCambio(e) {
        var pr = st && st.practica;
        if (!pr || !pr.el.contains(e.target)) return;
        if (e.target.tagName === "SELECT") {
            // En el recorrido un selector no aplica el filtro (algunos envían
            // el formulario al cambiar): se detiene el evento y se restaura.
            e.stopImmediatePropagation();
            if (pr.valores.has(e.target)) e.target.value = pr.valores.get(e.target);
        }
        if (!pr.hecho && pr.def.esperar === "change") lograr();
    }

    function lograr() {
        var pr = st && st.practica;
        if (!pr || pr.hecho) return;
        pr.hecho = true;
        clearTimeout(pr.espera);
        var g = st.globo;
        g.classList.add("amt-hecho");
        g.querySelector("[data-amt='hacer']").hidden = true;
        g.querySelector(".amt-logro").innerHTML =
            '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><use href="/static/vendor/lucide/icons.svg#lucide-check"></use></svg>' +
            "<span><b>¡Bien hecho!</b>" + (pr.def.logro ? " " + pr.def.logro : "") + "</span>";
        posicionar();
        if (st.i < st.pasos.length - 1) {
            var i = st.i;
            pr.avance = setTimeout(function () { if (st && st.i === i) avanzar(1); }, pr.def.pausa || 1400);
        }
    }

    function hacerPorMi() {
        var pr = st && st.practica;
        if (!pr || pr.hecho) return;
        var el = pr.el;
        if (pr.def.esperar === "input" && /^(INPUT|TEXTAREA)$/.test(el.tagName)) {
            el.value = pr.def.ejemplo || "contrato";
            lograr();
        } else if (el.tagName === "SELECT" || pr.def.esperar === "change") {
            try { el.focus({ preventScroll: true }); } catch (e) { el.focus(); }
            lograr();
        } else {
            // Fuera del clic en curso (si no, ese mismo clic cerraría p. ej. el
            // menú de ayuda recién abierto). alPracticarClic registra el logro.
            setTimeout(function () { if (st && st.practica === pr) el.click(); }, 0);
        }
    }

    function limpiarPractica() {
        var pr = st && st.practica;
        if (!pr) return;
        clearTimeout(pr.espera);
        clearTimeout(pr.avance);
        // Lo escrito en la práctica no se queda en el campo.
        pr.valores.forEach(function (v, campo) {
            if (/^(INPUT|TEXTAREA)$/.test(campo.tagName)) campo.value = v;
        });
        st.practica = null;
        st.capa.style.clipPath = "";
        st.spot.classList.remove("amt-spot-practica");
        st.globo.classList.remove("amt-con-practica", "amt-hecho");
    }

    function avanzar(dir) {
        if (!st) return;
        var j = st.i + dir;
        if (j < 0) return;
        if (j >= st.pasos.length) { cerrar(true); return; }
        mostrar(j, dir);
    }

    function mostrar(i, dir) {
        if (!st) return;
        limpiarPractica();
        cerrarMenu(false); // el que haya abierto una práctica
        st.i = i;
        var paso = st.pasos[i];
        var sel = selDe(paso);
        var objetivo = sel ? buscar(sel) : null;
        if (sel && !objetivo && paso.abrir) {
            var boton = buscar(paso.abrir);
            if (boton) boton.click();
            setTimeout(function () {
                if (!st || st.i !== i) return;
                pintar(paso, buscar(sel) || boton);
            }, 90);
            return;
        }
        if (sel && !objetivo) {
            // El elemento desapareció desde que empezó el recorrido: se omite.
            st.pasos.splice(i, 1);
            if (!st.pasos.length) { cerrar(true); return; }
            var k = dir < 0 ? i - 1 : i;
            if (k < 0) k = 0;
            if (k >= st.pasos.length) { cerrar(true); return; }
            mostrar(k, dir);
            return;
        }
        pintar(paso, objetivo);
    }

    function pintar(paso, objetivo) {
        var g = st.globo;
        st.objetivo = objetivo;
        g.querySelector(".amt-titulo").textContent = valorDe(paso.titulo, objetivo);
        g.querySelector(".amt-texto").innerHTML = valorDe(paso.texto, objetivo);
        g.querySelector(".amt-contador").textContent = "Paso " + (st.i + 1) + " de " + st.pasos.length;
        var ant = g.querySelector("[data-amt='anterior']");
        var sig = g.querySelector("[data-amt='siguiente']");
        ant.disabled = st.i === 0;
        ant.hidden = st.pasos.length === 1;
        var ultimo = st.i === st.pasos.length - 1;
        sig.textContent = ultimo ? "Terminar" : "Siguiente";
        g.querySelector("[data-amt='saltar'].amt-btn").hidden = ultimo;

        g.classList.toggle("amt-centro", !objetivo);
        st.capa.classList.toggle("amt-oscura", !objetivo);
        st.spot.hidden = !objetivo;

        // Práctica: solo si el elemento existe y pasa la salvaguarda; si no,
        // el paso queda como explicación normal.
        var caja = g.querySelector(".amt-practica");
        var hacer = g.querySelector("[data-amt='hacer']");
        g.querySelector(".amt-logro").textContent = "";
        caja.hidden = true;
        hacer.hidden = true;
        g.setAttribute("aria-describedby", "amt-texto");
        if (paso.practica && objetivo) {
            var elP = paso.practica.el ? buscar(paso.practica.el) : objetivo;
            if (elP && !esAccionPeligrosa(elP)) {
                var valores = new Map();
                [elP].concat(Array.prototype.slice.call(elP.querySelectorAll("input, select, textarea"))).forEach(function (c) {
                    if (/^(INPUT|SELECT|TEXTAREA)$/.test(c.tagName)) valores.set(c, c.value);
                });
                var foco = elP.matches("a[href], button, input, select, textarea, [tabindex]") ? elP :
                    (elP.querySelector("a[href], button, input, select, textarea, [tabindex]") || elP);
                st.practica = { def: paso.practica, el: elP, foco: foco, hecho: false, valores: valores, espera: 0, avance: 0 };
                g.querySelector(".amt-practica-texto").innerHTML = paso.practica.texto || "";
                caja.hidden = false;
                hacer.hidden = false;
                g.classList.add("amt-con-practica");
                st.spot.classList.add("amt-spot-practica");
                g.setAttribute("aria-describedby", "amt-texto amt-practica-texto");
            } else if (window.console && console.warn) {
                console.warn("Recorrido: práctica degradada a explicación (acción no segura o elemento ausente):", valorDe(paso.titulo, objetivo));
            }
        }

        if (objetivo) llevarAVista(objetivo);
        posicionar();
        // El foco va al título para que el lector de pantalla lea el paso.
        var titulo = g.querySelector(".amt-titulo");
        try { titulo.focus({ preventScroll: true }); } catch (e) { titulo.focus(); }
    }

    function llevarAVista(el) {
        // El menú lateral es fijo: siempre está a la vista (solo se desplaza
        // su lista si hace falta).
        if (el.closest && el.closest(".riel")) {
            try { el.scrollIntoView({ block: "nearest", inline: "nearest" }); } catch (e) { /* sin soporte */ }
            return;
        }
        var r = el.getBoundingClientRect();
        var alto = window.innerHeight;
        // La franja superior (buscador, avisos, ayuda) es fija en móvil, pero
        // en escritorio va al inicio de la página y se desplaza con ella: si
        // quedó fuera de la vista, se vuelve arriba.
        if (el.closest && el.closest(".franja")) {
            if (r.top < 0 || r.bottom > alto) {
                try { window.scrollTo({ top: 0, behavior: reducido ? "auto" : "smooth" }); } catch (e) { window.scrollTo(0, 0); }
            }
            return;
        }
        var reservaAbajo = esMovil() ? Math.min(alto * 0.45, 300) : 0;
        var dentro = r.top >= 64 && r.bottom <= alto - reservaAbajo - 16;
        // En horizontal: una pestaña fuera de la vista en una barra desplazable.
        var dentroH = r.left >= 0 && r.right <= window.innerWidth;
        if (dentro && dentroH) return;
        var grande = r.height > (alto - reservaAbajo) * 0.7;
        var margen = el.style.scrollMarginTop;
        el.style.scrollMarginTop = "80px";
        try {
            el.scrollIntoView({
                block: dentro ? "nearest" : ((esMovil() || grande) ? "start" : "center"),
                inline: "nearest",
                behavior: reducido ? "auto" : "smooth"
            });
        } catch (e) { el.scrollIntoView(); }
        el.style.scrollMarginTop = margen;
    }

    function programar() {
        if (!st || st.raf) return;
        st.raf = window.requestAnimationFrame(function () {
            if (!st) return;
            st.raf = 0;
            posicionar();
        });
    }

    function posicionar() {
        if (!st) return;
        var g = st.globo, spot = st.spot, obj = st.objetivo;
        var vw = window.innerWidth, vh = window.innerHeight, pad = 6, m = 12;
        var movil = esMovil();
        g.classList.toggle("amt-movil", movil);

        if (!obj || !obj.isConnected) {
            g.style.top = g.style.left = "";
            return;
        }
        var r = obj.getBoundingClientRect();
        // Resalte recortado a la ventana visible.
        var top = Math.max(r.top - pad, 4), left = Math.max(r.left - pad, 4);
        var bottom = Math.min(r.bottom + pad, vh - 4), right = Math.min(r.right + pad, vw - 4);
        var fuera = bottom <= top || right <= left;
        spot.style.opacity = fuera ? "0" : "1";
        spot.style.top = top + "px";
        spot.style.left = left + "px";
        spot.style.width = Math.max(right - left, 0) + "px";
        spot.style.height = Math.max(bottom - top, 0) + "px";

        // En una práctica la capa tiene un hueco sobre el elemento: solo él
        // recibe clics; el resto de la página sigue bloqueado.
        if (st.practica && !st.practica.hecho && !fuera) {
            st.capa.style.clipPath = "polygon(evenodd, 0 0, " + vw + "px 0, " + vw + "px " + vh + "px, 0 " + vh + "px, 0 0, " +
                left + "px " + top + "px, " + right + "px " + top + "px, " + right + "px " + bottom + "px, " +
                left + "px " + bottom + "px, " + left + "px " + top + "px)";
        } else {
            st.capa.style.clipPath = "";
        }

        if (movil) { g.style.top = g.style.left = ""; return; }

        var w = g.offsetWidth, h = g.offsetHeight;
        var cx = Math.min(Math.max(r.left + r.width / 2 - w / 2, 8), vw - w - 8);
        var cy = Math.min(Math.max(r.top + r.height / 2 - h / 2, 8), vh - h - 8);
        var opciones = [
            { lado: "abajo", t: bottom + m, l: cx, ok: bottom + m + h <= vh - 8 },
            { lado: "arriba", t: top - m - h, l: cx, ok: top - m - h >= 8 },
            { lado: "derecha", t: cy, l: right + m, ok: right + m + w <= vw - 8 },
            { lado: "izquierda", t: cy, l: left - m - w, ok: left - m - w >= 8 }
        ];
        var elegida = null;
        for (var i = 0; i < opciones.length; i++) if (opciones[i].ok) { elegida = opciones[i]; break; }
        if (!elegida) elegida = { lado: "esquina", t: vh - h - 16, l: vw - w - 16 };
        g.setAttribute("data-lado", elegida.lado);
        g.style.top = Math.round(elegida.t) + "px";
        g.style.left = Math.round(elegida.l) + "px";
        // Si una práctica abrió el menú de ayuda, el globo se aparta de él.
        if (menu) {
            var mr = menu.getBoundingClientRect(), gt = elegida.t, gl = elegida.l;
            if (gl < mr.right && gl + w > mr.left && gt < mr.bottom && gt + h > mr.top) {
                g.style.top = Math.round(Math.max(Math.min(mr.bottom + 12, vh - h - 8), 8)) + "px";
            }
        }
    }

    function cerrar(marcarVisto) {
        if (!st) return;
        limpiarPractica();
        cerrarMenu(false);
        var s = st;
        st = null;
        if (s.raf) window.cancelAnimationFrame(s.raf);
        document.removeEventListener("keydown", alTeclear, true);
        document.removeEventListener("focusin", alEnfocar, true);
        document.removeEventListener("click", alPracticarClic, true);
        document.removeEventListener("input", alPracticarEscribir, true);
        document.removeEventListener("change", alPracticarCambio, true);
        window.removeEventListener("scroll", programar, true);
        window.removeEventListener("resize", programar);
        [s.capa, s.spot, s.globo].forEach(function (el) { if (el.parentNode) el.parentNode.removeChild(el); });
        document.documentElement.classList.remove("amt-activo");
        if (marcarVisto !== false) {
            guardar("visto:" + s.nombre, "1");
            if (s.nombre === "primeros") guardar("aviso", "1");
        }
        if (s.foco && s.foco.focus && document.contains(s.foco)) {
            try { s.foco.focus({ preventScroll: true }); } catch (e) { /* nada */ }
        }
    }

    // =================================================================
    // MENÚ DE AYUDA ([data-tutorial-abrir])
    // =================================================================
    var menu = null, menuOrigen = null;

    function abrirMenu(origen) {
        cerrarMenu();
        menuOrigen = origen;
        var pantalla = pantallaActual();
        menu = crear("div", "amt-menu");
        menu.setAttribute("role", "menu");
        menu.setAttribute("aria-label", "Ayuda");
        var html = "";
        if (pantalla && pantalla !== "primeros") {
            html += '<button type="button" role="menuitem" class="amt-menu-item" data-tutorial-iniciar="' + pantalla + '">' +
                '<b>Recorrido de esta pantalla</b><span>' + R[pantalla].titulo + '</span></button>';
        }
        html += '<button type="button" role="menuitem" class="amt-menu-item" data-tutorial-iniciar="primeros">' +
            '<b>Primeros pasos</b><span>Menú, Mi trabajo, avisos, ayuda y su siguiente paso</span></button>';
        html += '<a role="menuitem" class="amt-menu-item" href="/ayuda">' +
            '<b>Ayuda completa</b><span>Proceso, guías por rol, glosario y preguntas frecuentes</span></a>';
        menu.innerHTML = html;
        document.body.appendChild(menu);
        origen.setAttribute("aria-expanded", "true");
        colocarMenu();
        var primero = menu.querySelector("[role='menuitem']");
        if (primero) primero.focus();
        menu.addEventListener("keydown", alTeclearMenu);
    }

    function colocarMenu() {
        var r = menuOrigen.getBoundingClientRect();
        var w = menu.offsetWidth, h = menu.offsetHeight;
        var t = r.bottom + 6;
        if (t + h > window.innerHeight - 8) t = Math.max(r.top - h - 6, 8);
        var l = Math.min(Math.max(r.right - w, 8), window.innerWidth - w - 8);
        menu.style.top = t + "px";
        menu.style.left = l + "px";
    }

    function cerrarMenu(devolverFoco) {
        if (!menu) return;
        if (menu.parentNode) menu.parentNode.removeChild(menu);
        menu = null;
        if (menuOrigen) {
            menuOrigen.setAttribute("aria-expanded", "false");
            if (devolverFoco) menuOrigen.focus();
        }
        menuOrigen = null;
    }

    function alTeclearMenu(e) {
        var items = Array.prototype.slice.call(menu.querySelectorAll("[role='menuitem']"));
        var i = items.indexOf(document.activeElement);
        if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); cerrarMenu(true); }
        else if (e.key === "ArrowDown") { e.preventDefault(); items[(i + 1) % items.length].focus(); }
        else if (e.key === "ArrowUp") { e.preventDefault(); items[(i - 1 + items.length) % items.length].focus(); }
        else if (e.key === "Home") { e.preventDefault(); items[0].focus(); }
        else if (e.key === "End") { e.preventDefault(); items[items.length - 1].focus(); }
        else if (e.key === "Tab") { cerrarMenu(false); }
    }

    document.addEventListener("click", function (e) {
        var abrir = e.target.closest("[data-tutorial-abrir]");
        if (abrir) {
            e.preventDefault();
            if (menu && menuOrigen === abrir) cerrarMenu(true); else abrirMenu(abrir);
            return;
        }
        var ini = e.target.closest("[data-tutorial-iniciar]");
        if (ini) {
            e.preventDefault();
            iniciar(ini.getAttribute("data-tutorial-iniciar") || null);
            return;
        }
        if (menu && !menu.contains(e.target)) cerrarMenu(false);
    });

    // Al cambiar el tamaño de la ventana, el menú se recoloca junto a su botón
    // (o se cierra si el botón dejó de verse).
    window.addEventListener("resize", function () {
        if (!menu || !menuOrigen) return;
        if (!visible(menuOrigen)) { cerrarMenu(false); return; }
        colocarMenu();
    });

    // =================================================================
    // AVISO DE PRIMERA VISITA (no bloqueante, nunca abre solo el recorrido)
    // =================================================================
    var aviso = null;

    function quitarAviso() {
        if (aviso && aviso.parentNode) aviso.parentNode.removeChild(aviso);
        aviso = null;
    }

    // Solo en Mi trabajo ("/"), como franja bajo el título (en el flujo de la
    // página: nunca flota sobre botones, mensajes ni sobre el menú abierto).
    // La X la cierra y se recuerda (localStorage); también desaparece cuando
    // el usuario ya hizo "Primeros pasos".
    function mostrarAviso() {
        var conSesion = document.querySelector("[data-tour='usuario']") ||
            (document.body && document.body.hasAttribute("data-usuario"));
        if (!conSesion || st || aviso) return;
        if (!enInicio()) return;
        if (leer("aviso") || leer("visto:primeros")) return;
        var main = document.getElementById("contenido") || document.querySelector("main");
        if (!main) return;
        var cabecera = null;
        for (var i = 0; i < main.children.length; i++) {
            if (main.children[i].tagName === "HEADER") { cabecera = main.children[i]; break; }
        }
        aviso = crear("div", "amt-aviso");
        aviso.setAttribute("role", "region");
        aviso.setAttribute("aria-label", "Recorrido de bienvenida");
        aviso.innerHTML =
            '<div class="amt-aviso-texto"><b>¿Es su primera vez?</b>' +
                '<span class="amt-aviso-largo">Haga un recorrido de 1 minuto por el sistema.</span>' +
                '<span class="amt-aviso-corto">Recorrido de 1 min</span></div>' +
            '<div class="amt-aviso-botones">' +
                '<button type="button" class="amt-btn amt-btn-pri" data-amt-aviso="si">Empezar</button>' +
                '<button type="button" class="amt-aviso-cerrar" data-amt-aviso="no" aria-label="Cerrar este aviso; no se volverá a mostrar" title="Cerrar">' +
                    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><use href="/static/vendor/lucide/icons.svg#lucide-x"></use></svg>' +
                '</button>' +
            '</div>';
        aviso.addEventListener("click", function (e) {
            var b = e.target.closest("[data-amt-aviso]");
            if (!b) return;
            guardar("aviso", "1");
            quitarAviso();
            if (b.getAttribute("data-amt-aviso") === "si") iniciar("primeros");
        });
        if (cabecera) cabecera.insertAdjacentElement("afterend", aviso);
        else main.insertAdjacentElement("afterbegin", aviso);
    }

    // =================================================================
    // ARRANQUE
    // =================================================================
    function arrancar() {
        Array.prototype.forEach.call(document.querySelectorAll("[data-tutorial-abrir]"), function (b) {
            b.setAttribute("aria-haspopup", "menu");
            b.setAttribute("aria-expanded", "false");
        });
        var tour = null;
        try {
            var params = new URLSearchParams(location.search);
            tour = params.get("tour");
            if (tour) {
                params.delete("tour");
                var qs = params.toString();
                history.replaceState(history.state, "", location.pathname + (qs ? "?" + qs : "") + location.hash);
            }
        } catch (e) { tour = null; }
        if (tour) {
            setTimeout(function () { iniciar(tour === "1" ? null : tour); }, 350);
        } else {
            setTimeout(mostrarAviso, 800);
        }
    }

    window.AmsacTutorial = {
        iniciar: iniciar,
        cerrar: function () { cerrar(true); },
        hayRecorrido: function () { return !!pantallaActual(); },
        recorridos: R,
        _raiz: document.documentElement
    };

    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", arrancar);
    else arrancar();
})();

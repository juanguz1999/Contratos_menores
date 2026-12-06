(function () {
    "use strict";
    var form = document.getElementById("proveedor-editor");
    if (!form) return;

    var documento = document.getElementById("numero_documento");
    var boton = document.getElementById("pe-consultar-ruc");
    var estado = document.getElementById("pe-ruc-estado");
    var rnpEstado = document.getElementById("pe-rnp-estado");
    var ultimaConsulta = "";
    var consulta = null;

    function mostrarEstado(texto, clase) {
        estado.textContent = texto || "";
        estado.className = "pe-ruc-estado" + (clase ? " " + clase : "");
        estado.hidden = !texto;
    }

    function poner(campo, valor, forzar) {
        var input = document.getElementById(campo);
        valor = String(valor || "").trim();
        if (!input || !valor) return;
        var anterior = input.dataset.autoValue || "";
        if (!forzar && input.value.trim() && input.value.trim() !== anterior) return;
        input.value = valor;
        input.dataset.autoValue = valor;
        input.classList.add("pe-auto");
        input.dispatchEvent(new Event("change", { bubbles: true }));
    }

    function limpiarRnp() {
        rnpEstado.hidden = true;
        rnpEstado.textContent = "";
        rnpEstado.className = "rnp-status";
    }

    function mostrarRnp(rnp) {
        limpiarRnp();
        if (!rnp) return;
        var apto = !!rnp.apto_contratar;
        var titulo = document.createElement("b");
        titulo.textContent = apto ? "RNP: apto para contratar con el Estado" : "RNP: requiere revisión";
        var detalle = document.createElement("small");
        var partes = [];
        if (!rnp.registrado_rnp) partes.push("No figura inscrito en el RNP");
        if (rnp.cantidad_sanciones) partes.push(rnp.cantidad_sanciones + " sanción(es) vigente(s)");
        if (rnp.cantidad_inhabilitaciones_judicial) partes.push(rnp.cantidad_inhabilitaciones_judicial + " inhabilitación(es) judicial(es)");
        if (rnp.cantidad_inhabilitaciones_administrativa) partes.push(rnp.cantidad_inhabilitaciones_administrativa + " inhabilitación(es) administrativa(s)");
        if (rnp.cantidad_penalidades) partes.push(rnp.cantidad_penalidades + " penalidad(es) vigente(s)");
        detalle.textContent = partes.length ? partes.join(" · ") : "Consulta realizada con la información disponible del OECE.";
        var contenido = document.createElement("div");
        contenido.appendChild(titulo);
        contenido.appendChild(detalle);
        rnpEstado.appendChild(contenido);
        rnpEstado.classList.add(apto ? "ok" : "fail");
        rnpEstado.hidden = false;
    }

    function habilitarBoton() {
        var ruc = documento.value.replace(/\D/g, "");
        boton.disabled = ruc.length !== 11;
        boton.title = boton.disabled ? "Ingrese un RUC de 11 dígitos" : "Consultar datos en SUNAT y RNP";
    }

    function consultar(forzar) {
        var ruc = documento.value.trim();
        if (!/^\d{11}$/.test(ruc) || (!forzar && ruc === ultimaConsulta)) return;
        if (consulta) consulta.abort();
        consulta = new AbortController();
        ultimaConsulta = ruc;
        boton.disabled = true;
        boton.textContent = "Consultando…";
        mostrarEstado("Consultando información en SUNAT y RNP…", "");
        limpiarRnp();

        fetch("/api/proveedores/ruc/" + encodeURIComponent(ruc), {
            credentials: "same-origin",
            headers: { "Accept": "application/json" },
            signal: consulta.signal
        }).then(function (respuesta) {
            return respuesta.json().catch(function () { return {}; }).then(function (datos) {
                if (!respuesta.ok) throw new Error(datos.detail || "No se encontró información para este RUC.");
                return datos;
            });
        }).then(function (datos) {
            if (documento.value.trim() !== ruc) return;
            poner("razon_social", datos.razon_social, true);
            poner("domicilio_legal", datos.direccion, false);
            var rnp = datos.rnp || {};
            poner("departamento", rnp.departamento, false);
            poner("provincia", rnp.provincia, false);
            poner("distrito", rnp.distrito, false);
            var detalle = [datos.estado, datos.condicion].filter(Boolean).join(" · ");
            mostrarEstado("Datos encontrados" + (detalle ? ": " + detalle : ".") + " Revise la información antes de guardar.", "is-ok");
            mostrarRnp(datos.rnp);
        }).catch(function (error) {
            if (error.name === "AbortError") return;
            ultimaConsulta = "";
            mostrarEstado(error.message || "No se pudo consultar el RUC en este momento.", "is-error");
            limpiarRnp();
        }).finally(function () {
            consulta = null;
            boton.textContent = "Consultar RUC";
            habilitarBoton();
        });
    }

    documento.addEventListener("input", function () {
        documento.value = documento.value.replace(/\D/g, "").slice(0, 11);
        if (documento.value !== ultimaConsulta) {
            ultimaConsulta = "";
            mostrarEstado("", "");
            limpiarRnp();
        }
        habilitarBoton();
        if (documento.value.length === 11) consultar(false);
    });
    documento.addEventListener("blur", function () { consultar(false); });
    boton.addEventListener("click", function () { consultar(true); });
    habilitarBoton();
}());

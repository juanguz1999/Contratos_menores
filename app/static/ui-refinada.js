/* Ajustes progresivos: sin interceptar navegación ni envíos del sistema. */
(function () {
    "use strict";
    function ajustar(campo) {
        if (!campo || campo.tagName !== "TEXTAREA" || !campo.getClientRects().length) return;
        campo.style.height = "auto";
        campo.style.height = Math.min(420, Math.max(campo.scrollHeight + 2, campo.closest("table") ? 70 : 94)) + "px";
    }
    document.addEventListener("input", function (e) { ajustar(e.target); });
    document.addEventListener("focusin", function (e) { ajustar(e.target); });
    document.querySelectorAll("form[data-revision-documento]").forEach(function (form) {
        form.addEventListener("click", function (e) {
            var boton = e.target.closest("button");
            if (boton && boton.value === "CONFORME") form.querySelector("[name=observacion]").setCustomValidity("");
        });
        form.addEventListener("submit", function (e) {
            if (!e.submitter || e.submitter.value !== "OBSERVADO") return;
            var observacion = form.querySelector("[name=observacion]");
            if (!observacion.value.trim()) {
                e.preventDefault();
                observacion.setCustomValidity("Describa la observación para que el elaborador pueda corregirla.");
                observacion.reportValidity(); observacion.focus();
            }
        });
        form.querySelector("[name=observacion]").addEventListener("input", function () { this.setCustomValidity(""); });
    });
})();

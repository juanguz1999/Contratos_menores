(function () {
    "use strict";

    var instalacionPendiente = null;
    var ios = /iPhone|iPad|iPod/.test(navigator.userAgent) ||
        (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
    var boton = document.querySelector("[data-pwa-install]");
    var instalada = window.matchMedia("(display-mode: standalone)").matches ||
        window.navigator.standalone === true;

    if ("serviceWorker" in navigator && window.isSecureContext) {
        navigator.serviceWorker.register("/service-worker.js", { scope: "/" })
            .catch(function (error) {
                console.error("[pwa] No se pudo registrar el service worker:", error);
            });
    }

    if (!boton || instalada) {
        if (boton && instalada) boton.hidden = true;
        return;
    }

    window.addEventListener("beforeinstallprompt", function (event) {
        event.preventDefault();
        instalacionPendiente = event;
    });
    window.addEventListener("appinstalled", function () {
        instalacionPendiente = null;
        boton.hidden = true;
    });

    var dialogo = document.createElement("dialog");
    dialogo.className = "pwa-dialogo";
    dialogo.setAttribute("aria-labelledby", "pwa-dialogo-titulo");
    dialogo.innerHTML =
        '<div class="pwa-dialogo-cuerpo">' +
        '<h2 id="pwa-dialogo-titulo">Usar Contratos Menores como aplicación</h2>' +
        '<div class="pwa-dialogo-instrucciones"></div>' +
        '<p class="pwa-dialogo-nota">Necesita conexión a la red de AMSAC o a la VPN. ' +
        'Los avisos push cuando la aplicación está cerrada aún no están habilitados.</p>' +
        '<button type="button" class="btn" data-pwa-cerrar>Cerrar</button>' +
        '</div>';
    document.body.appendChild(dialogo);

    function agregarParrafo(contenedor, texto) {
        var parrafo = document.createElement("p");
        parrafo.textContent = texto;
        contenedor.appendChild(parrafo);
    }

    function mostrarAyuda() {
        var instrucciones = dialogo.querySelector(".pwa-dialogo-instrucciones");
        instrucciones.textContent = "";
        if (ios) {
            agregarParrafo(instrucciones, "En Safari, toca el botón Compartir (el cuadrado con la flecha hacia arriba).");
            agregarParrafo(instrucciones, "Desplázate por las opciones y toca «Añadir a pantalla de inicio»; luego confirma con «Añadir».");
        } else if (instalacionPendiente) {
            agregarParrafo(instrucciones, "Sigue la indicación del navegador para añadir la aplicación a tu dispositivo.");
        } else {
            agregarParrafo(instrucciones, "Abre esta página con Safari en iPhone o con Chrome en Android. En el menú del navegador, elige «Añadir a pantalla de inicio» o «Instalar aplicación».");
            agregarParrafo(instrucciones, "La instalación requiere HTTPS y que el dispositivo pueda acceder a la red de AMSAC.");
        }
        if (typeof dialogo.showModal === "function") dialogo.showModal();
        else window.alert(instrucciones.textContent);
    }

    boton.addEventListener("click", function () {
        if (!instalacionPendiente) {
            mostrarAyuda();
            return;
        }
        instalacionPendiente.prompt();
        instalacionPendiente.userChoice.then(function (resultado) {
            instalacionPendiente = null;
            if (resultado.outcome === "accepted") boton.hidden = true;
        }).catch(function (error) {
            console.error("[pwa] No se pudo completar la instalación:", error);
            mostrarAyuda();
        });
    });

    dialogo.querySelector("[data-pwa-cerrar]").addEventListener("click", function () {
        dialogo.close();
    });
    dialogo.addEventListener("click", function (event) {
        if (event.target === dialogo) dialogo.close();
    });
})();

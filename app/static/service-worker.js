"use strict";

self.addEventListener("install", function (event) {
    event.waitUntil(self.skipWaiting());
});

self.addEventListener("activate", function (event) {
    event.waitUntil(self.clients.claim());
});

self.addEventListener("push", function (event) {
    var datos = {};
    if (event.data) {
        try {
            datos = event.data.json();
        } catch (error) {
            datos = { body: event.data.text() };
        }
    }

    var titulo = typeof datos.title === "string" && datos.title.trim()
        ? datos.title.trim()
        : "Contratos Menores AMSAC";
    var opciones = {
        body: typeof datos.body === "string" ? datos.body : "",
        icon: "/static/img/icon-192.png?v=logo-cm-1",
        badge: "/static/img/icon-192.png?v=logo-cm-1",
        data: { path: typeof datos.path === "string" ? datos.path : "/" }
    };

    event.waitUntil(self.registration.showNotification(titulo, opciones));
});

self.addEventListener("notificationclick", function (event) {
    event.notification.close();
    var path = event.notification.data && event.notification.data.path;
    if (typeof path !== "string" || path.charAt(0) !== "/" || path.slice(0, 2) === "//" || path.indexOf("\\") !== -1) {
        path = "/";
    }
    var destino = new URL(path, self.location.origin);
    if (destino.origin !== self.location.origin) path = "/";
    else path = destino.pathname + destino.search + destino.hash;

    event.waitUntil(self.clients.matchAll({ type: "window", includeUncontrolled: true }).then(function (ventanas) {
        for (var i = 0; i < ventanas.length; i++) {
            var cliente = ventanas[i];
            if (new URL(cliente.url).origin === self.location.origin) {
                return cliente.navigate(path).then(function (navegado) {
                    return navegado ? navegado.focus() : cliente.focus();
                });
            }
        }
        return self.clients.openWindow(path);
    }));
});

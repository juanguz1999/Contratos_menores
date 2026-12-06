(function () {
    "use strict";

    const root = document.getElementById("documentos-tdr");

    if (!root || root.dataset.initialized === "true") {
        return;
    }

    root.dataset.initialized = "true";

    /*
     * Los datos de Jinja se leen desde atributos HTML.
     * Este script contiene solamente JavaScript.
     */

    const initialPanel = root.dataset.initialPanel || "";
    const hasPreviousData = root.dataset.hasPrevious === "true";
    const errorFieldId = root.dataset.errorField || "tdrf-archivo";

    const panels = Array.from(
        root.querySelectorAll("[data-doc-panel]")
    );

    const navigationLinks = Array.from(
        root.querySelectorAll(".dt-tab[data-doc-open]")
    );

    function getLocalElement(id) {
        const element = document.getElementById(id);
        return element && root.contains(element) ? element : null;
    }

    function getPanelFromHash() {
        try {
            return decodeURIComponent(window.location.hash.slice(1));
        } catch (error) {
            return "";
        }
    }

    function activatePanel(key, options) {
        const settings = options || {};

        const target = panels.find(function (panel) {
            return panel.dataset.docPanel === key;
        });

        if (!target) {
            return false;
        }

        panels.forEach(function (panel) {
            panel.hidden = panel !== target;
        });

        navigationLinks.forEach(function (link) {
            if (link.dataset.docOpen === key) {
                link.setAttribute("aria-current", "page");
            } else {
                link.removeAttribute("aria-current");
            }
        });

        if (settings.updateHash) {
            const url = new URL(window.location.href);
            url.hash = key;
            window.history.replaceState(null, "", url.href);
        }

        if (settings.focus) {
            const focusTarget = key === "subir"
                ? getLocalElement(
                    hasPreviousData ? errorFieldId : "tdrf-denominacion"
                )
                : target.querySelector("h3");

            if (focusTarget) {
                if (!focusTarget.matches(
                    "input, select, textarea, button, a"
                )) {
                    focusTarget.setAttribute("tabindex", "-1");
                }

                focusTarget.focus({ preventScroll: true });
            }

            target.scrollIntoView({
                block: "start",
                behavior: "auto"
            });
        }

        return true;
    }

    const requestedPanel = hasPreviousData
        ? initialPanel
        : getPanelFromHash();

    if (!activatePanel(requestedPanel)) {
        if (!activatePanel(initialPanel) && panels.length > 0) {
            activatePanel(panels[0].dataset.docPanel);
        }
    }

    root.addEventListener("click", function (event) {
        if (!(event.target instanceof Element)) {
            return;
        }

        const link = event.target.closest("a[data-doc-open]");

        if (!link || !root.contains(link)) {
            return;
        }

        if (
            event.button !== 0 ||
            event.ctrlKey ||
            event.metaKey ||
            event.shiftKey ||
            event.altKey
        ) {
            return;
        }

        const key = link.dataset.docOpen;

        const exists = panels.some(function (panel) {
            return panel.dataset.docPanel === key;
        });

        if (!exists) {
            return;
        }

        event.preventDefault();

        activatePanel(key, {
            updateHash: true,
            focus: true
        });
    });

    window.addEventListener("hashchange", function () {
        activatePanel(getPanelFromHash());
    });

    if (hasPreviousData) {
        const errorField = getLocalElement(errorFieldId);

        if (errorField) {
            errorField.setAttribute("aria-invalid", "true");

            window.requestAnimationFrame(function () {
                errorField.focus({ preventScroll: true });

                errorField.scrollIntoView({
                    block: "center",
                    behavior: "auto"
                });
            });

            function clearPreviousError() {
                errorField.removeAttribute("aria-invalid");
            }

            errorField.addEventListener(
                "input",
                clearPreviousError,
                { once: true }
            );

            errorField.addEventListener(
                "change",
                clearPreviousError,
                { once: true }
            );
        }
    }

    /* ========================================================
       VALIDACIÃ“N DE ARCHIVOS
       ======================================================== */

    const form = getLocalElement("tdrf-form");

    if (!form) {
        return;
    }

    const submitButton = getLocalElement("tdrf-enviar");
    const blockingMessage = getLocalElement("tdrf-bloqueo");

    if (!submitButton || !blockingMessage) {
        return;
    }

    const fileInputs = Array.from(
        form.querySelectorAll('input[type="file"][data-validar]')
    );

    const states = new Map();
    const requests = new Map();
    const versions = new Map();

    let submitting = false;

    function updateSubmitButton() {
        const values = Array.from(states.values());
        const invalid = values.includes("bad");
        const pending = values.includes("wait");

        submitButton.disabled = submitting || invalid || pending;

        blockingMessage.hidden = !invalid;
        blockingMessage.textContent = invalid
            ? "Revise los archivos seÃ±alados antes de continuar."
            : "";

        if (submitting) {
            submitButton.textContent = "Enviando documentaciÃ³nâ€¦";
        } else if (pending) {
            submitButton.textContent = "Validando archivosâ€¦";
        } else {
            submitButton.textContent = "Enviar a validaciÃ³n";
        }
    }

    function showFileState(input, state, message) {
        const field = input.dataset.validar;
        const output = getLocalElement(input.id + "-estado");
        const container = input.closest(".dt-upload");

        if (state) {
            states.set(field, state);
        } else {
            states.delete(field);
        }

        if (output) {
            output.textContent = message || "";
            output.dataset.state = state || "";
        }

        if (container) {
            container.classList.toggle(
                "is-invalid",
                state === "bad"
            );
        }

        input.setCustomValidity(
            state === "bad"
                ? (message || "Revise el archivo seleccionado.")
                : ""
        );

        if (state === "bad") {
            input.setAttribute("aria-invalid", "true");
        } else {
            input.removeAttribute("aria-invalid");
        }

        updateSubmitButton();
    }

    function cancelPreviousRequest(field) {
        const previous = requests.get(field);

        if (previous) {
            previous.abort();
            requests.delete(field);
        }
    }

    function validateLocalFile(input) {
        const file = input.files && input.files[0];

        if (!file) {
            return {
                file: null,
                error: ""
            };
        }

        const configuredLimit = Number(input.dataset.maxMb);

        const maxMb = Number.isFinite(configuredLimit) &&
            configuredLimit > 0
            ? configuredLimit
            : 25;

        if (!/\.pdf$/i.test(file.name)) {
            return {
                file: file,
                error: "Seleccione un archivo con extensiÃ³n .pdf."
            };
        }

        if (file.size === 0) {
            return {
                file: file,
                error: "El archivo estÃ¡ vacÃ­o. Seleccione un PDF vÃ¡lido."
            };
        }

        if (file.size > maxMb * 1024 * 1024) {
            return {
                file: file,
                error: "El archivo supera el lÃ­mite de " + maxMb + " MB."
            };
        }

        return {
            file: file,
            error: ""
        };
    }

    async function validateFile(input) {
        const field = input.dataset.validar;
        const version = (versions.get(field) || 0) + 1;

        versions.set(field, version);
        cancelPreviousRequest(field);

        const localResult = validateLocalFile(input);
        const file = localResult.file;

        if (!file) {
            showFileState(input, null, "");
            return;
        }

        if (localResult.error) {
            showFileState(input, "bad", localResult.error);
            return;
        }

        if (!window.fetch || !window.FormData) {
            showFileState(
                input,
                null,
                "El servidor verificarÃ¡ el archivo al enviar."
            );
            return;
        }

        showFileState(
            input,
            "wait",
            "Verificando el documento PDFâ€¦"
        );

        const data = new FormData();
        data.append("campo", field);
        data.append("file", file);

        const headers = {
            "Accept": "application/json"
        };

        const csrfInput = form.querySelector(
            'input[name="csrf_token"]'
        );

        const csrfMeta = document.querySelector(
            'meta[name="csrf-token"]'
        );

        const csrf = csrfInput
            ? csrfInput.value
            : (csrfMeta ? csrfMeta.content : "");

        if (csrf) {
            headers["X-CSRFToken"] = csrf;
            data.append("csrf_token", csrf);
        }

        const controller = window.AbortController
            ? new AbortController()
            : null;

        let timeoutId = null;

        if (controller) {
            requests.set(field, controller);

            timeoutId = window.setTimeout(function () {
                controller.abort();
            }, 45000);
        }

        try {
            const options = {
                method: "POST",
                body: data,
                credentials: "same-origin",
                headers: headers
            };

            if (controller) {
                options.signal = controller.signal;
            }

            const response = await fetch(
                "/tdr-eett/validar-firma",
                options
            );

            let result = null;

            try {
                result = await response.json();
            } catch (error) {
                result = null;
            }

            if (versions.get(field) !== version) {
                return;
            }

            if (response.status === 401 || response.redirected) {
                showFileState(
                    input,
                    "bad",
                    "No se pudo confirmar la sesiÃ³n. Recargue la pÃ¡gina e inicie sesiÃ³n si se solicita."
                );
                return;
            }

            if (response.status === 403) {
                showFileState(
                    input,
                    "bad",
                    "No se autorizÃ³ la validaciÃ³n. Recargue la pÃ¡gina; si persiste, consulte al administrador."
                );
                return;
            }

            if (response.status === 413) {
                showFileState(
                    input,
                    "bad",
                    "El servidor rechazÃ³ el tamaÃ±o del archivo."
                );
                return;
            }

            if (response.ok && result && result.ok === true) {
                showFileState(
                    input,
                    "ok",
                    typeof result.mensaje === "string"
                        ? result.mensaje
                        : "Documento verificado correctamente."
                );
                return;
            }

            if (
                result &&
                result.ok === false &&
                (
                    response.ok ||
                    response.status === 400 ||
                    response.status === 422
                )
            ) {
                showFileState(
                    input,
                    "bad",
                    typeof result.mensaje === "string"
                        ? result.mensaje
                        : "El documento no cumple los requisitos."
                );
                return;
            }

            showFileState(
                input,
                null,
                "La verificaciÃ³n previa no estÃ¡ disponible. El servidor validarÃ¡ el archivo al enviar."
            );

        } catch (error) {
            if (versions.get(field) !== version) {
                return;
            }

            showFileState(
                input,
                null,
                "No se pudo completar la verificaciÃ³n previa. El servidor validarÃ¡ el archivo al enviar."
            );

        } finally {
            if (timeoutId !== null) {
                window.clearTimeout(timeoutId);
            }

            if (versions.get(field) === version) {
                requests.delete(field);
            }
        }
    }

    fileInputs.forEach(function (input) {
        input.addEventListener("change", function () {
            validateFile(input);
        });
    });

    form.addEventListener("submit", function (event) {
        /*
         * Volver a comprobar extensiÃ³n y tamaÃ±o por si otro
         * script modificÃ³ la selecciÃ³n del archivo.
         */
        fileInputs.forEach(function (input) {
            const localResult = validateLocalFile(input);

            if (localResult.error) {
                showFileState(input, "bad", localResult.error);
            } else if (!localResult.file) {
                const field = input.dataset.validar;

                versions.set(
                    field,
                    (versions.get(field) || 0) + 1
                );

                cancelPreviousRequest(field);
                showFileState(input, null, "");
            }
        });

        const values = Array.from(states.values());

        const blocked = values.includes("bad") ||
            values.includes("wait");

        if (submitting || blocked) {
            event.preventDefault();
            event.stopImmediatePropagation();

            const firstInvalid = fileInputs.find(function (input) {
                return states.get(input.dataset.validar) === "bad";
            });

            if (firstInvalid) {
                firstInvalid.focus();
                firstInvalid.reportValidity();
            }

            return;
        }

        if (!form.checkValidity()) {
            event.preventDefault();
            event.stopImmediatePropagation();
            form.reportValidity();
            return;
        }

        submitting = true;
        updateSubmitButton();

        /*
         * Si otro controlador cancela el envÃ­o,
         * recuperar el botÃ³n.
         */
        window.setTimeout(function () {
            if (event.defaultPrevented) {
                submitting = false;
                updateSubmitButton();
            }
        }, 0);
    }, true);

    /*
     * Restablecer el botÃ³n al regresar desde otra pÃ¡gina.
     */
    window.addEventListener("pageshow", function () {
        submitting = false;
        updateSubmitButton();
    });

    updateSubmitButton();
})();

(function () {
    "use strict";
    const visor = document.querySelector('[data-pdf-visor]');
    if (!visor) return;
    const frame = visor.querySelector('iframe');
    const heading = visor.querySelector('[data-pdf-heading]');
    const open = visor.querySelector('[data-pdf-open]');
    const fullscreen = visor.querySelector('[data-pdf-fullscreen]');
    const tabs = [...visor.closest('section').querySelectorAll('[data-pdf-tab]')];
    tabs.forEach(tab => tab.addEventListener('click', () => {
        tabs.forEach(item => {
            item.setAttribute('aria-pressed', String(item === tab));
            if (item.hasAttribute('aria-selected')) item.setAttribute('aria-selected', String(item === tab));
        });
        frame.src = tab.dataset.pdfUrl + '#toolbar=1&navpanes=0';
        frame.title = 'PDF ' + tab.dataset.pdfTitle;
        heading.textContent = tab.dataset.pdfTitle;
        open.href = tab.dataset.pdfUrl;
    }));
    let previousFocus = null;
    function closeExpanded() {
        visor.classList.remove('dv-pdf-expanded');
        document.body.classList.remove('dv-pdf-open');
        fullscreen.textContent = 'Ampliar visor';
        fullscreen.setAttribute('aria-expanded', 'false');
        if (previousFocus) previousFocus.focus();
        window.dispatchEvent(new Event('pdfviewerresize'));
    }
    fullscreen.setAttribute('aria-expanded', 'false');
    fullscreen.addEventListener('click', () => {
        if (visor.classList.contains('dv-pdf-expanded')) { closeExpanded(); return; }
        previousFocus = document.activeElement;
        visor.classList.add('dv-pdf-expanded');
        document.body.classList.add('dv-pdf-open');
        fullscreen.textContent = 'Cerrar visor ampliado';
        fullscreen.setAttribute('aria-expanded', 'true');
        fullscreen.focus();
        window.dispatchEvent(new Event('pdfviewerresize'));
    });
    document.addEventListener('keydown', event => {
        if (event.key === 'Escape' && visor.classList.contains('dv-pdf-expanded')) closeExpanded();
    });
})();

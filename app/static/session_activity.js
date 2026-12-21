/* El servidor determina permanencia o plazos; se sigue verificando la revocación. */
globalThis.CMSesionActividad = class {
    constructor({ render, clear, fetcher = (...args) => globalThis.fetch(...args), clock = Date.now, tab = globalThis.document }) {
        this.render = render;
        this.clear = clear;
        this.fetcher = fetcher;
        this.clock = clock;
        this.tab = tab;
        this.deadlines = null;
        this.offset = 0;
        this.activity = clock();
        this.attempt = -Infinity;
        this.busy = false;
        this.expired = false;
        this.user = null;
        this.listeners = [];
    }

    start(win = globalThis.window) {
        const bind = (target, event, callback) => {
            target.addEventListener(event, callback, { passive: true });
            this.listeners.push(() => target.removeEventListener(event, callback));
        };
        ['pointerdown', 'keydown', 'input', 'scroll'].forEach(event => bind(this.tab, event, () => this.activate()));
        bind(this.tab, 'visibilitychange', () => { if (!this.tab.hidden) this.renew(); });
        bind(win, 'focus', () => this.renew());
        bind(win, 'storage', event => { if (event.key === 'amsac-sesion-evento') this.renew(); });
        this.timer = win.setInterval(() => this.check(), 15000);
        this.win = win;
        this.renew();
        return this;
    }

    stop() {
        this.listeners.forEach(remove => remove());
        this.listeners = [];
        this.win?.clearInterval(this.timer);
        this.stopped = true;
    }

    activate() {
        if (this.tab.hidden) return;
        this.activity = this.clock();
        this.check();
    }

    accept(data) {
        const keys = data?.persistente === true ? ['inicio', 'ahora', 'usuario'] : ['inicio', 'ahora', 'absoluta', 'inactividad', 'usuario'];
        for (const key of keys) {
            if (!Number.isFinite(data?.[key]) || data[key] <= 0) throw new Error('Plazo de sesión inválido');
        }
        if (this.user !== null && this.user !== data.usuario) {
            this.expired = true;
            this.render({ expired: true, error: 'Se inició otra cuenta. Vuelva a entrar con la cuenta que abrió esta página.' });
            return false;
        }
        this.user = data.usuario;
        this.offset = data.ahora * 1000 - this.clock();
        this.deadlines = data;
        this.expired = false;
        return true;
    }

    paint() {
        if (!this.deadlines || this.expired) return;
        if (this.deadlines.persistente === true) { this.clear(); return; }
        const now = this.clock() + this.offset;
        const absolute = this.deadlines.absoluta * 1000 - now;
        const idle = this.deadlines.inactividad * 1000 - now;
        const remaining = Math.min(absolute, idle);
        if (remaining > 5 * 60000) { this.clear(); return; }
        if (remaining <= 0) this.expired = true;
        this.render({ expired: this.expired, reauth: absolute <= idle,
            minutes: Math.max(1, Math.ceil(remaining / 60000)) });
    }

    check() {
        if (this.stopped) return;
        const now = this.clock();
        const active = !this.tab.hidden && now - this.activity < 2 * 60000;
        if (active && !this.expired && now - this.attempt >= 5 * 60000) this.renew();
        this.paint();
    }

    async renew() {
        if (this.stopped || this.busy || this.clock() - this.attempt < 30000) return;
        this.busy = true;
        this.attempt = this.clock();
        const timeout = new AbortController();
        const timer = setTimeout(() => timeout.abort(), 10000);
        try {
            const response = await this.fetcher('/sesion/renovar', { credentials: 'same-origin',
                cache: 'no-store', headers: { Accept: 'application/json' }, signal: timeout.signal });
            if (this.stopped) return;
            if (response.status === 401 || response.status === 403) {
                this.expired = true;
                this.render({ expired: true });
                return;
            }
            if (!response.ok) throw new Error('No se pudo verificar la sesión');
            if (!this.accept(await response.json()) || this.stopped) return;
            this.clear();
            this.paint();
            try { this.win?.localStorage.setItem('amsac-sesion-evento', String(this.clock())); } catch { /* almacenamiento restringido */ }
        } catch {
            if (!this.stopped) this.render({ expired: false,
                error: 'No se pudo verificar la sesión. Conserve esta página abierta y revise su conexión.' });
        } finally {
            clearTimeout(timer);
            this.busy = false;
        }
    }
};

globalThis.CMSesionAviso = class {
    constructor(doc = globalThis.document) { this.doc = doc; this.element = null; }
    clear() { this.element?.remove(); this.element = null; }

    render(state) {
        if (!this.element || !this.doc.body.contains(this.element)) {
            this.element = this.doc.createElement('div');
            this.element.className = 'amsac-sesion';
            this.element.setAttribute('role', 'alert');
            this.element.innerHTML = '<div class="amsac-sesion-texto"><b class="amsac-sesion-titulo"></b>' +
                '<p class="amsac-sesion-detalle"></p><div class="amsac-sesion-acciones"></div></div>' +
                '<button type="button" class="amsac-sesion-cerrar" aria-label="Cerrar aviso">&times;</button>';
            this.element.querySelector('button').addEventListener('click', () => this.clear());
            this.doc.body.appendChild(this.element);
        }
        const key = JSON.stringify(state);
        if (this.element.dataset.estado === key) return;
        this.element.dataset.estado = key;
        this.element.classList.toggle('vencida', !!state.expired);
        const minutes = state.minutes || 1;
        this.element.querySelector('b').textContent = state.expired
            ? 'Su sesión venció. Conserve esta página abierta.'
            : state.error ? 'Compruebe su conexión.'
            : `Su sesión vencerá en ${minutes} ${minutes === 1 ? 'minuto' : 'minutos'}.`;
        this.element.querySelector('p').textContent = state.error || (state.reauth || state.expired
            ? 'Inicie sesión en otra pestaña con la misma cuenta y continúe aquí, sin recargar.'
            : 'Puede seguir conectado para continuar trabajando.');
        const actions = this.element.querySelector('.amsac-sesion-acciones');
        actions.replaceChildren();
        if (!state.expired && !state.reauth) {
            const button = this.doc.createElement('button');
            button.type = 'button'; button.className = 'btn sm'; button.textContent = 'Seguir conectado';
            button.addEventListener('click', () => this.renew()); actions.appendChild(button);
        }
        const login = this.doc.createElement('a');
        login.href = '/login'; login.target = '_blank'; login.rel = 'noopener'; login.className = 'btn link sm';
        login.textContent = 'Iniciar sesión en otra pestaña'; actions.appendChild(login);
    }
};

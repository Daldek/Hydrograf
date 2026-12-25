/**
 * The shell of the operator's page: the bar, the key prompt and the sections' navigation.
 *
 * <operator-page> holds a <section data-admin-section="id" data-label="…"> for each part of
 * the page and shows the one the URL hash names, else the first. The admin key is kept in
 * sessionStorage and sent as X-Admin-Key; `adminFetch` sends every request of the page and
 * returns to the prompt on 401. A section listens for `operator-section` (it is shown) and
 * `operator-signout` (drop what it shows). It began as the copy of Nogat's <nogat-admin>,
 * whose views of reports, statistics and status are the front's (ADR-104).
 */

const API = new URL('../api/admin/', document.baseURI);
const STORAGE = 'hydrograf/admin-key/1';

const REASONS = {
    admin_key_not_configured: 'Serwer nie ma ustawionego klucza administratora.',
    admin_key_missing: 'Podaj klucz administratora.',
    admin_key_invalid: 'Nieprawidłowy klucz. Spróbuj ponownie.',
};

/** What the prompt says of a 401: the admin key's reason, else no access. */
async function refusal(response) {
    let reason = null;
    try {
        reason = (await response.json())?.details?.reason;
    } catch {
        // no problem document: the general words
    }
    return REASONS[reason] ?? 'Brak dostępu.';
}

function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
}

class OperatorPage extends HTMLElement {
    #key = sessionStorage.getItem(STORAGE) ?? '';
    #open = false;
    #sections = [];
    #parts = null;

    connectedCallback() {
        if (this.#parts) return;
        this.#build();
        window.addEventListener('hashchange', () => this.#route());
        // After the sections' own deferred scripts, which listen for what is shown
        const start = () => (this.#key ? this.#enter() : this.#prompt(''));
        if (document.readyState === 'complete') start();
        else window.addEventListener('load', start, { once: true });
    }

    /**
     * `fetch` below /api/admin/ with the admin key.
     *
     * @param {string} path - the route, such as "resources"
     * @param {RequestInit} [init] - what `fetch` takes
     * @returns {Promise<Response>} the answer; after a 401 the prompt is shown
     */
    async adminFetch(path, init = {}) {
        const key = this.#key;
        const response = await this.#ask(path, key, init);
        // Only the key that was refused is forgotten, not one entered since
        if (response.status === 401 && this.#open && key === this.#key) {
            this.#leave(await refusal(response.clone()));
        }
        return response;
    }

    #ask(path, key, init = {}) {
        const headers = new Headers(init.headers ?? {});
        headers.set('X-Admin-Key', key);
        return fetch(new URL(path, API), { cache: 'no-store', ...init, headers });
    }

    #build() {
        const bar = el('header', 'operator-bar');
        const mark = el('img', 'operator-mark');
        mark.src = 'hydrograf.svg';
        mark.alt = '';
        const title = el('h1', 'operator-title');
        title.append(el('span', 'operator-app', 'Hydrograf'), ' · Administracja');
        const signOut = el('button', 'operator-button', 'Wyloguj');
        signOut.type = 'button';
        signOut.addEventListener('click', () => this.#leave(''));
        bar.append(mark, title, signOut);

        const nav = el('nav', 'operator-nav');
        nav.setAttribute('aria-label', 'Sekcje panelu');
        const list = el('ul');
        nav.append(list);
        const main = el('main', 'operator-main');
        const form = this.#form();
        main.append(form);
        for (const section of this.querySelectorAll('section[data-admin-section]')) {
            const link = el('a', '', section.dataset.label);
            link.href = `#${section.dataset.adminSection}`;
            const item = el('li');
            item.append(link);
            list.append(item);
            main.append(section);
            this.#sections.push({ id: section.dataset.adminSection, section, link });
        }
        const layout = el('div', 'operator-layout');
        layout.append(nav, main);
        this.replaceChildren(bar, layout);
        this.#parts = { signOut, nav, layout, form };
    }

    #form() {
        const form = el('form', 'operator-prompt');
        form.noValidate = true;
        const label = el('label', '', 'Klucz administratora');
        label.htmlFor = 'admin-key';
        const input = el('input', 'operator-input');
        input.id = 'admin-key';
        input.type = 'password';
        input.autocomplete = 'off';
        const submit = el('button', 'operator-button operator-primary', 'Zaloguj');
        const error = el('p', 'operator-error');
        error.setAttribute('role', 'alert');
        form.append(
            el('h2', '', 'Zaloguj się'),
            el('p', 'operator-note', 'Podaj klucz administratora, aby kontynuować.'),
            label, input, submit, error,
        );
        form.addEventListener('submit', async (event) => {
            event.preventDefault();
            submit.disabled = true;
            const message = await this.#check(input.value.trim());
            submit.disabled = false;
            if (message) this.#prompt(message);
            else this.#enter();
        });
        return form;
    }

    /** Try a key and keep it when the API takes it; what the prompt says when not. */
    async #check(key) {
        if (!key) return REASONS.admin_key_missing;
        let response;
        try {
            response = await this.#ask('bootstrap/status', key);
        } catch {
            return 'Brak połączenia z serwerem.';
        }
        if (response.status === 401) return refusal(response);
        if (!response.ok) return `Serwer odpowiedział błędem ${response.status}.`;
        this.#key = key;
        sessionStorage.setItem(STORAGE, key);
        return '';
    }

    #show(open) {
        const { signOut, nav, layout, form } = this.#parts;
        this.#open = open;
        signOut.hidden = !open;
        nav.hidden = !open;
        form.hidden = open;
        layout.classList.toggle('operator-signed-out', !open);
    }

    #enter() {
        this.#show(true);
        this.#route();
    }

    #prompt(message) {
        this.#show(false);
        for (const { section } of this.#sections) section.hidden = true;
        const input = this.#parts.form.querySelector('input');
        const error = this.#parts.form.querySelector('.operator-error');
        error.textContent = message;
        error.hidden = !message;
        input.value = '';
        input.focus();
    }

    #leave(message) {
        this.#key = '';
        sessionStorage.removeItem(STORAGE);
        this.#prompt(message);
        this.dispatchEvent(new CustomEvent('operator-signout'));
    }

    #route() {
        if (!this.#open) return;
        const id = window.location.hash.slice(1);
        const shown = this.#sections.find((one) => one.id === id) ?? this.#sections[0];
        for (const { section, link } of this.#sections) {
            section.hidden = section !== shown.section;
            if (section === shown.section) link.setAttribute('aria-current', 'page');
            else link.removeAttribute('aria-current');
        }
        this.dispatchEvent(new CustomEvent('operator-section', { detail: { id: shown.id } }));
    }
}

customElements.define('operator-page', OperatorPage);

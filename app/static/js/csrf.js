/*
 * Protección CSRF en el navegador.
 *
 * Lee el token de <meta name="csrf-token"> y lo añade automáticamente a:
 *   - fetch() y XMLHttpRequest con método POST/PUT/PATCH/DELETE al mismo origen
 *     (cabecera X-CSRFToken, que Flask-WTF acepta).
 *   - formularios POST al mismo origen que no lleven ya el campo csrf_token
 *     (red de seguridad para formularios creados por JS; los de las plantillas
 *     ya lo incluyen en el servidor).
 *
 * Debe cargarse en <head>, antes que cualquier otro script que haga peticiones.
 */
(function () {
    'use strict';

    var meta = document.querySelector('meta[name="csrf-token"]');
    if (!meta) return;
    var token = meta.getAttribute('content') || '';
    if (!token) return;

    var SAFE_METHODS = /^(GET|HEAD|OPTIONS|TRACE)$/i;

    function sameOrigin(url) {
        try {
            return new URL(url, window.location.href).origin === window.location.origin;
        } catch (e) {
            return false;
        }
    }

    window.getCsrfToken = function () { return token; };

    // ---- fetch ----
    if (window.fetch) {
        var originalFetch = window.fetch;
        window.fetch = function (input, init) {
            var isRequest = (typeof Request !== 'undefined') && (input instanceof Request);
            var method = (init && init.method) || (isRequest ? input.method : 'GET');
            var url = isRequest ? input.url : String(input);
            if (!SAFE_METHODS.test(method) && sameOrigin(url)) {
                var headers = new Headers((init && init.headers) || (isRequest ? input.headers : undefined));
                if (!headers.has('X-CSRFToken')) headers.set('X-CSRFToken', token);
                init = Object.assign({}, init || {}, { headers: headers });
            }
            return originalFetch.call(this, input, init);
        };
    }

    // ---- XMLHttpRequest ----
    var originalOpen = XMLHttpRequest.prototype.open;
    var originalSend = XMLHttpRequest.prototype.send;
    XMLHttpRequest.prototype.open = function (method, url) {
        this._csrfNeeded = !SAFE_METHODS.test(method) && sameOrigin(url);
        return originalOpen.apply(this, arguments);
    };
    XMLHttpRequest.prototype.send = function () {
        if (this._csrfNeeded) {
            try { this.setRequestHeader('X-CSRFToken', token); } catch (e) { /* ya enviado */ }
        }
        return originalSend.apply(this, arguments);
    };

    // ---- Formularios ----
    function ensureFormToken(form) {
        if (!form || form.tagName !== 'FORM') return;
        if ((form.getAttribute('method') || 'get').toLowerCase() !== 'post') return;
        if (!sameOrigin(form.getAttribute('action') || window.location.href)) return;
        if (form.querySelector('input[name="csrf_token"]')) return;
        var input = document.createElement('input');
        input.type = 'hidden';
        input.name = 'csrf_token';
        input.value = token;
        form.appendChild(input);
    }

    document.addEventListener('submit', function (e) { ensureFormToken(e.target); }, true);

    var originalSubmit = HTMLFormElement.prototype.submit;
    HTMLFormElement.prototype.submit = function () {
        ensureFormToken(this);
        return originalSubmit.apply(this, arguments);
    };
})();

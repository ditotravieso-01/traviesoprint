/* ============================================================
   ADMIN · CONFIGURACIÓN
   - Sincronización de colores y vista previa de apariencia
   - Interacciones de roles y matriz de permisos
   - Modales de crear / editar rol
   ============================================================ */
(function () {
    'use strict';

    var root = document.querySelector('.cfg-wrapper');
    if (!root) return;

    /* ---------- Utilidades ---------- */
    function isValidHex(value) {
        return /^#[0-9a-fA-F]{6}$/.test(value);
    }

    function setPreviewVar(name, value) {
        var mock = root.querySelector('[data-preview-mock]');
        if (mock) mock.style.setProperty(name, value);
    }

    /* ============================================================
       APARIENCIA
       ============================================================ */
    var colorPairs = [
        {
            input: root.querySelector('[data-color-primary]'),
            text: root.querySelector('[data-color-primary-text]'),
            cssVar: '--cfg-dark',
            previewEls: ['[data-preview-btn-primary]', '[data-preview-swatch-primary]'],
            swatch: '#1c71d8'
        },
        {
            input: root.querySelector('[data-color-secondary]'),
            text: root.querySelector('[data-color-secondary-text]'),
            cssVar: '--cfg-gold',
            previewEls: ['[data-preview-btn-secondary]', '[data-preview-swatch-secondary]'],
            swatch: '#62a0ea'
        }
    ];

    colorPairs.forEach(function (pair) {
        if (!pair.input || !pair.text) return;

        function applyPreview(value) {
            setPreviewVar(pair.cssVar, value);
            pair.previewEls.forEach(function (sel) {
                var el = root.querySelector(sel);
                if (el) el.style.background = value;
            });
            var sel = pair.cssVar === '--cfg-dark' ? '[data-preview-swatch-primary]' : '[data-preview-swatch-secondary]';
            var swatch = root.querySelector(sel);
            if (swatch) swatch.style.background = value;
        }

        function applyColor(value, from) {
            value = (value || '').trim();
            if (!isValidHex(value)) return;
            if (from !== 'input') pair.input.value = value.toLowerCase();
            if (from !== 'text') pair.text.value = value.toLowerCase();
            applyPreview(value);
        }

        pair.input.addEventListener('input', function () { applyColor(this.value, 'input'); });
        pair.text.addEventListener('input', function () {
            var v = this.value.trim();
            if (v.length === 7) applyColor(v, 'text');
        });
        pair.text.addEventListener('blur', function () {
            if (!isValidHex(this.value.trim())) {
                this.value = pair.input.value;
            }
        });

        // Si el servidor reenvía un valor inválido, se conserva en el texto
        // para que el usuario lo corrija y la vista previa usa el color actual.
        var initialText = (pair.text.value || '').trim();
        if (isValidHex(initialText)) {
            applyColor(initialText, 'text');
        } else {
            applyPreview(pair.input.value);
        }
    });

    // Nombre y subtítulo en vivo
    var nameInput = root.querySelector('[data-preview-name]');
    var subtitleInput = root.querySelector('[data-preview-subtitle]');
    function updateTextPreviews() {
        if (nameInput) {
            var n = nameInput.value.trim() || 'TraviesoPrint';
            root.querySelectorAll('[data-preview-name-mini], [data-preview-name-main]').forEach(function (el) {
                el.textContent = n;
            });
        }
        if (subtitleInput) {
            var sub = subtitleInput.value.trim() || 'Gestión para talleres de impresión';
            var el = root.querySelector('[data-preview-subtitle-main]');
            if (el) el.textContent = sub;
        }
    }
    if (nameInput) nameInput.addEventListener('input', updateTextPreviews);
    if (subtitleInput) subtitleInput.addEventListener('input', updateTextPreviews);

    // Estilo del fondo de login: se ve al momento y se guarda con "Guardar", sin subir otra imagen.
    var bgEstilo = root.querySelector('[data-bg-estilo]');
    if (bgEstilo) {
        bgEstilo.addEventListener('change', function () {
            var bg = root.querySelector('[data-preview-bg]');
            if (!bg) return;
            bg.classList.remove('login-bg-normal', 'login-bg-degradado', 'login-bg-borroso');
            bg.classList.add('login-bg-' + bgEstilo.value);
        });
    }

    // Previsualización local de archivos de imagen
    root.querySelectorAll('[data-file-preview]').forEach(function (input) {
        input.addEventListener('change', function () {
            var file = this.files && this.files[0];
            var kind = this.getAttribute('data-file-preview');
            var statusEl = root.querySelector('[data-file-name="' + kind + '"]');
            if (statusEl) {
                statusEl.textContent = file ? 'Seleccionado: ' + file.name : '';
            }
            if (!file || !file.type.startsWith('image/')) return;
            var reader = new FileReader();
            reader.onload = function (ev) {
                var dataUrl = ev.target.result;
                if (kind === 'logo') {
                    var logo = root.querySelector('[data-preview-logo]');
                    var logoMini = root.querySelector('[data-preview-logo-mini]');
                    if (logo) logo.src = dataUrl;
                    if (logoMini) logoMini.src = dataUrl;
                } else if (kind === 'favicon') {
                    var fav = root.querySelector('[data-preview-favicon]');
                    if (fav) fav.src = dataUrl;
                } else if (kind === 'login_bg') {
                    var bg = root.querySelector('[data-preview-bg]');
                    if (bg) bg.style.backgroundImage = 'url("' + dataUrl + '")';
                }
            };
            reader.readAsDataURL(file);
        });
    });

    /* ============================================================
       ROLES · MODALES
       ============================================================ */
    function openDialog(dialog) {
        if (!dialog) return;
        if (typeof dialog.showModal === 'function') {
            if (!dialog.open) dialog.showModal();
        } else {
            dialog.setAttribute('open', '');
        }
        var focusEl = dialog.querySelector(
            'input:not([type="hidden"]):not([disabled]), select:not([disabled]), textarea:not([disabled])'
        );
        if (focusEl) focusEl.focus();
    }

    function closeDialog(dialog) {
        if (!dialog) return;
        if (typeof dialog.close === 'function') {
            if (dialog.open) dialog.close();
        } else {
            dialog.removeAttribute('open');
        }
    }

    document.querySelectorAll('[data-open-dialog]').forEach(function (btn) {
        btn.addEventListener('click', function () {
            var id = btn.getAttribute('data-open-dialog');
            openDialog(document.getElementById(id));
        });
    });

    document.querySelectorAll('dialog.cfg-modal [data-close-dialog]').forEach(function (btn) {
        btn.addEventListener('click', function (event) {
            event.preventDefault();
            closeDialog(btn.closest('dialog'));
        });
    });

    document.querySelectorAll('dialog.cfg-modal').forEach(function (dialog) {
        // Cerrar al hacer click en el backdrop
        dialog.addEventListener('click', function (event) {
            if (event.target === dialog) closeDialog(dialog);
        });
        // Resetear el formulario de creación al cerrarse
        dialog.addEventListener('close', function () {
            if (dialog.id === 'modalCrearRol') {
                var form = dialog.querySelector('form');
                if (form) form.reset();
            }
        });
        // Reabrir automáticamente si el servidor devolvió errores de validación
        if (dialog.hasAttribute('data-auto-open')) {
            openDialog(dialog);
        }
    });

    /* ---------- Editar rol ---------- */
    var editBtn = root.querySelector('[data-edit-role]');
    if (editBtn) {
        editBtn.addEventListener('click', function () {
            var dialog = document.getElementById('modalEditarRol');
            var form = document.getElementById('editarRolForm');
            if (!dialog || !form) return;
            var id = editBtn.getAttribute('data-id');
            var nombreInput = document.getElementById('editar_rol_nombre');
            var etiquetaInput = document.getElementById('editar_rol_etiqueta');
            var descInput = document.getElementById('editar_rol_descripcion');
            var hint = document.getElementById('editar_rol_nombre_hint');
            var esSistema = editBtn.getAttribute('data-sistema') === '1';

            var template = form.getAttribute('data-action-template') || '';
            form.action = template.replace('/0/', '/' + id + '/');

            nombreInput.value = editBtn.getAttribute('data-nombre') || '';
            nombreInput.disabled = esSistema;
            nombreInput.required = !esSistema;
            if (hint) {
                hint.textContent = esSistema
                    ? 'En roles de sistema el nombre interno está bloqueado.'
                    : 'Minúsculas, números, guion o guion bajo. Cambiarlo actualiza usuarios y permisos.';
            }
            etiquetaInput.value = editBtn.getAttribute('data-etiqueta') || '';
            descInput.value = editBtn.getAttribute('data-descripcion') || '';
            openDialog(dialog);
        });
    }

    /* ============================================================
       CONFIRMACIONES
       ============================================================ */
    document.querySelectorAll('form[data-confirm]').forEach(function (form) {
        form.addEventListener('submit', function (event) {
            if (!window.confirm(form.getAttribute('data-confirm'))) {
                event.preventDefault();
            }
        });
    });

    document.querySelectorAll('button[data-confirm]').forEach(function (btn) {
        btn.addEventListener('click', function (event) {
            if (!window.confirm(btn.getAttribute('data-confirm'))) {
                event.preventDefault();
            }
        });
    });

    /* ============================================================
       MATRIZ DE PERMISOS
       ============================================================ */
    var permisosForm = document.getElementById('permisosForm');
    if (!permisosForm) return;

    var checkboxes = Array.prototype.slice.call(
        permisosForm.querySelectorAll('input[name="permisos"]')
    );
    var countEl = permisosForm.querySelector('[data-perms-count]');

    function updateCount() {
        if (!countEl) return;
        var n = checkboxes.filter(function (cb) { return cb.checked; }).length;
        countEl.textContent = String(n);
    }

    function findCheckbox(module, action) {
        return checkboxes.find(function (cb) {
            return cb.getAttribute('data-module') === module && cb.getAttribute('data-action') === action;
        });
    }

    checkboxes.forEach(function (cb) {
        cb.addEventListener('change', function () {
            if (cb.disabled) return;
            var module = cb.getAttribute('data-module');
            var action = cb.getAttribute('data-action');
            var viewCb = findCheckbox(module, 'view');
            var editCb = findCheckbox(module, 'edit');

            if (action === 'edit' && cb.checked && viewCb && !viewCb.disabled) {
                viewCb.checked = true;
            }
            if (action === 'view' && !cb.checked && editCb && !editCb.disabled) {
                editCb.checked = false;
            }
            updateCount();
        });
    });

    var allBtn = permisosForm.querySelector('[data-perms-all]');
    if (allBtn) {
        allBtn.addEventListener('click', function () {
            checkboxes.forEach(function (cb) { if (!cb.disabled) cb.checked = true; });
            updateCount();
        });
    }
    var noneBtn = permisosForm.querySelector('[data-perms-none]');
    if (noneBtn) {
        noneBtn.addEventListener('click', function () {
            checkboxes.forEach(function (cb) { if (!cb.disabled) cb.checked = false; });
            updateCount();
        });
    }
})();

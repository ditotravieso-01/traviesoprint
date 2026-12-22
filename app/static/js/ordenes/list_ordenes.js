    // ================================================================
    //  FILTROS EN TIEMPO REAL
    // ================================================================
    (function() {
        const filterForm = document.getElementById('filterForm');
        const searchInput = document.getElementById('searchInput');
        const estadoSelect = document.getElementById('estadoSelect');
        let timeoutId = null;

        function submitForm() {
            if (timeoutId) clearTimeout(timeoutId);
            timeoutId = setTimeout(function() {
                filterForm.submit();
            }, 300);
        }

        searchInput.addEventListener('input', submitForm);
        estadoSelect.addEventListener('change', submitForm);
        searchInput.addEventListener('keydown', function(e) {
            if (e.key === 'Enter') { e.preventDefault(); submitForm(); }
        });
    })();

    // ================================================================
    //  ORDENACIÓN DE TABLA
    // ================================================================
    (function() {
        const table = document.getElementById('ordersTable');
        if (!table) return;
        const headers = table.querySelectorAll('thead th');
        const tbody = table.querySelector('tbody');
        let currentSort = { column: null, asc: true };

        headers.forEach((header, index) => {
            header.addEventListener('click', function() {
                const sortKey = this.dataset.sort;
                if (!sortKey) return;
                if (currentSort.column === sortKey) {
                    currentSort.asc = !currentSort.asc;
                } else {
                    currentSort.column = sortKey;
                    currentSort.asc = true;
                }
                headers.forEach(th => th.classList.remove('sorted-asc', 'sorted-desc'));
                this.classList.add(currentSort.asc ? 'sorted-asc' : 'sorted-desc');

                const rows = Array.from(tbody.querySelectorAll('tr'));
                rows.sort((rowA, rowB) => {
                    let valA = getCellValue(rowA, index);
                    let valB = getCellValue(rowB, index);
                    if (valA === valB) return 0;
                    if (currentSort.asc) return valA > valB ? 1 : -1;
                    else return valA < valB ? 1 : -1;
                });
                rows.forEach(row => tbody.appendChild(row));
            });
        });

        function getCellValue(row, colIndex) {
            const cell = row.cells[colIndex];
            if (!cell) return '';
            let text = cell.innerText.trim();
            const num = parseFloat(text.replace(/[^0-9.-]/g, ''));
            if (!isNaN(num)) return num;
            return text.toLowerCase();
        }
    })();

    // ================================================================
    //  MODAL DE ENTRADA
    // ================================================================
    function abrirModalEntrada(orderId) {
        const modal = document.getElementById('modalEntrada');
        const form = document.getElementById('formEntrada');
        if (!modal || !form) {
            console.error('Modal o formulario no encontrados');
            return;
        }
        form.action = '/ordenes/marcar-entrada/' + orderId;
        document.getElementById('odoo_order_num').value = '';
        modal.classList.add('active');
        modal.style.display = 'flex';
    }

    function cerrarModalEntrada() {
        const modal = document.getElementById('modalEntrada');
        if (modal) {
            modal.classList.remove('active');
            modal.style.display = 'none';
        }
    }

    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') cerrarModalEntrada();
    });
    document.getElementById('modalEntrada').addEventListener('click', function(e) {
        if (e.target === this) cerrarModalEntrada();
    });

    // ================================================================
    //  CAMBIO DE VISTA
    // ================================================================
    function cambiarVista(vista) {
        document.querySelectorAll('.view-btn').forEach(b => b.classList.remove('active'));
        document.querySelector(`.view-btn[data-view="${vista}"]`).classList.add('active');
        document.querySelectorAll('.view-section').forEach(el => el.classList.remove('active'));
        document.getElementById(vista === 'lista' ? 'vistaLista' : 'vistaKanban').classList.add('active');
        localStorage.setItem('ordenes_view_preference', vista);
    }

    // ================================================================
    //  INICIALIZACIÓN
    // ================================================================
    document.addEventListener('DOMContentLoaded', function() {
        const pref = localStorage.getItem('ordenes_view_preference') || 'kanban';
        cambiarVista(pref);

        // Custom select de "estado"
        initCustomSelect(document.getElementById('estadoSelect'));
    });
    // ================================================================
    //  MODAL DE CONFIRMACIÓN
    // ================================================================
    let csConfirmCallback = null;

    function csConfirm(opts) {
        const overlay = document.getElementById('csConfirmOverlay');
        const titleEl = document.getElementById('csConfirmTitle');
        const messageEl = document.getElementById('csConfirmMessage');
        const okBtn = document.getElementById('csConfirmOk');
        titleEl.textContent = opts.title || 'Confirmar acción';
        messageEl.textContent = opts.message || '¿Estás seguro?';
        okBtn.textContent = opts.okText || 'Eliminar';
        csConfirmCallback = opts.onConfirm || null;
        overlay.classList.add('active');
        document.body.style.overflow = 'hidden';
    }
    function csConfirmClose() {
        const overlay = document.getElementById('csConfirmOverlay');
        if (overlay) overlay.classList.remove('active');
        document.body.style.overflow = '';
        csConfirmCallback = null;
    }

    document.addEventListener('DOMContentLoaded', function() {
        const okBtn = document.getElementById('csConfirmOk');
        const cancelBtn = document.getElementById('csConfirmCancel');
        const overlay = document.getElementById('csConfirmOverlay');

        if (okBtn) okBtn.addEventListener('click', function() {
            const cb = csConfirmCallback;
            csConfirmClose();
            if (typeof cb === 'function') cb();
        });
        if (cancelBtn) cancelBtn.addEventListener('click', csConfirmClose);
        if (overlay) overlay.addEventListener('click', function(e) {
            if (e.target === this) csConfirmClose();
        });

        document.querySelectorAll('form.form-cs-confirm').forEach(function(form) {
            form.addEventListener('submit', function(e) {
                e.preventDefault();
                const self = this;
                csConfirm({
                    title: self.dataset.confirmTitle || 'Confirmar acción',
                    message: self.dataset.confirmMessage || '¿Estás seguro?',
                    okText: self.dataset.confirmOk || 'Eliminar',
                    onConfirm: () => self.submit()
                });
            });
        });
    });

    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') csConfirmClose();
    });
    // ================================================================
    //  CUSTOM SELECT
    // ================================================================
    function initCustomSelect(selectEl) {
        if (!selectEl || selectEl.dataset.csInit === '1') return;
        if (selectEl.closest('.cs-select-wrap')) return;
        if (selectEl.multiple) return;
        selectEl.dataset.csInit = '1';

        const wrap = document.createElement('div');
        wrap.className = 'cs-select-wrap';
        selectEl.parentNode.insertBefore(wrap, selectEl);
        wrap.appendChild(selectEl);
        selectEl.classList.add('cs-select-native');

        const trigger = document.createElement('button');
        trigger.type = 'button';
        trigger.className = 'cs-select-trigger';
        trigger.innerHTML = `
            <span class="cs-value"></span>
            <svg class="cs-arrow" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                <polyline points="6 9 12 15 18 9"></polyline>
            </svg>
        `;
        wrap.appendChild(trigger);

        const menu = document.createElement('div');
        menu.className = 'cs-select-menu';
        document.body.appendChild(menu);
        const optionsContainer = document.createElement('div');
        optionsContainer.className = 'cs-select-options';
        menu.appendChild(optionsContainer);

        let highlightedIndex = -1;
        let filteredIndexes = [];

        function updateValue() {
            const opt = selectEl.options[selectEl.selectedIndex];
            const valueEl = wrap.querySelector('.cs-value');
            valueEl.textContent = opt ? opt.textContent : '—';
        }

        function renderOptions() {
            optionsContainer.innerHTML = '';
            filteredIndexes = [];
            highlightedIndex = -1;
            Array.from(selectEl.options).forEach((opt, idx) => {
                filteredIndexes.push(idx);
                const item = document.createElement('div');
                item.className = 'cs-select-option';
                if (opt.value === selectEl.value) item.classList.add('selected');
                item.textContent = opt.textContent;
                item.addEventListener('click', (e) => {
                    e.stopPropagation();
                    selectEl.value = opt.value;
                    selectEl.dispatchEvent(new Event('change', { bubbles: true }));
                    updateValue();
                    close();
                });
                item.addEventListener('mouseenter', () => {
                    highlightedIndex = filteredIndexes.length - 1;
                    updateHighlight();
                });
                optionsContainer.appendChild(item);
            });
        }

        function updateHighlight() {
            optionsContainer.querySelectorAll('.cs-select-option').forEach((el, i) => {
                el.classList.toggle('highlighted', i === highlightedIndex);
            });
        }

        function moveHighlight(delta) {
            if (filteredIndexes.length === 0) return;
            const n = filteredIndexes.length;
            if (highlightedIndex === -1) highlightedIndex = delta > 0 ? 0 : n - 1;
            else highlightedIndex = (highlightedIndex + delta + n) % n;
            updateHighlight();
        }

        function selectHighlighted() {
            if (highlightedIndex < 0 || highlightedIndex >= filteredIndexes.length) return;
            const opt = selectEl.options[filteredIndexes[highlightedIndex]];
            if (!opt) return;
            selectEl.value = opt.value;
            selectEl.dispatchEvent(new Event('change', { bubbles: true }));
            updateValue();
            close();
        }

        function positionMenu() {
            const rect = trigger.getBoundingClientRect();
            const menuH = Math.min(320, menu.scrollHeight || 200);
            const spaceBelow = window.innerHeight - rect.bottom;
            menu.style.left = rect.left + 'px';
            menu.style.width = Math.max(rect.width, 180) + 'px';
            if (spaceBelow < menuH + 20 && rect.top > menuH + 20) {
                menu.style.top = (rect.top - menuH - 6) + 'px';
            } else {
                menu.style.top = (rect.bottom + 6) + 'px';
            }
        }

        function open() {
            document.querySelectorAll('.cs-select-wrap.open').forEach(w => {
                if (w !== wrap) {
                    w.classList.remove('open');
                    const m = w._csMenu;
                    if (m) m.classList.remove('open');
                }
            });
            renderOptions();
            updateValue();
            wrap.classList.add('open');
            menu.classList.add('open');
            positionMenu();
        }
        function close() {
            wrap.classList.remove('open');
            menu.classList.remove('open');
            highlightedIndex = -1;
        }
        wrap._csMenu = menu;

        trigger.addEventListener('click', (e) => {
            e.stopPropagation();
            if (wrap.classList.contains('open')) close();
            else open();
        });

        trigger.addEventListener('keydown', (e) => {
            if (e.key === 'ArrowDown') { e.preventDefault(); if (!wrap.classList.contains('open')) open(); else moveHighlight(1); }
            else if (e.key === 'ArrowUp') { e.preventDefault(); if (!wrap.classList.contains('open')) open(); else moveHighlight(-1); }
            else if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); if (wrap.classList.contains('open')) selectHighlighted(); else open(); }
            else if (e.key === 'Escape') { if (wrap.classList.contains('open')) { e.preventDefault(); close(); } }
        });

        document.addEventListener('click', (e) => {
            if (!wrap.contains(e.target) && !menu.contains(e.target)) close();
        });
        window.addEventListener('scroll', (e) => {
            if (!menu.classList.contains('open')) return;
            if (menu.contains(e.target) || wrap.contains(e.target)) return;
            close();
        }, true);
        window.addEventListener('resize', () => {
            if (menu.classList.contains('open')) close();
        });

        selectEl.addEventListener('change', updateValue);
        selectEl._csRefresh = updateValue;
        updateValue();
    }


    // ================================================================
    //  PANEL SYNC ODOO (solo admin)
    // ================================================================
    (function() {
        const panel = document.getElementById('ordSyncPanel');
        if (!panel) return;

        const elEnabled      = document.getElementById('ordSyncEnabled');
        const elEnabledHint  = document.getElementById('ordSyncEnabledHint');
        const elSince        = document.getElementById('ordSyncSince');
        const elSinceSave    = document.getElementById('ordSyncSinceSave');
        const elRunNow       = document.getElementById('ordSyncRunNow');
        const elResult       = document.getElementById('ordSyncResult');
        const elStatusText   = document.getElementById('ordSyncStatusText');
        const elStatRevision = document.getElementById('ordSyncStatRevision');

        function setResult(txt, cls) {
            elResult.textContent = txt || '';
            elResult.className = 'ord-sync-result' + (cls ? ' ' + cls : '');
        }

        function setStatusText(enabled) {
            if (enabled) {
                elStatusText.textContent = 'Activo';
                elStatusText.className = 'ord-sync-sum-status on';
                elEnabledHint.textContent = 'El cron importará ventas nuevas cada minuto.';
                elEnabledHint.className = 'ord-sync-hint on';
            } else {
                elStatusText.textContent = 'Desactivado';
                elStatusText.className = 'ord-sync-sum-status off';
                elEnabledHint.textContent = 'El cron corre pero no importa nada.';
                elEnabledHint.className = 'ord-sync-hint off';
            }
        }

        function isoUtcToLocalInput(iso) {
            if (!iso) return '';
            const d = new Date(iso + 'Z');
            if (isNaN(d)) return '';
            const pad = n => String(n).padStart(2, '0');
            return d.getFullYear() + '-' + pad(d.getMonth()+1) + '-' + pad(d.getDate())
                 + 'T' + pad(d.getHours()) + ':' + pad(d.getMinutes());
        }

        function localInputToIsoUtc(val) {
            if (!val) return null;
            const d = new Date(val);
            if (isNaN(d)) return null;
            const pad = n => String(n).padStart(2, '0');
            return d.getUTCFullYear() + '-' + pad(d.getUTCMonth()+1) + '-' + pad(d.getUTCDate())
                 + 'T' + pad(d.getUTCHours()) + ':' + pad(d.getUTCMinutes()) + ':' + pad(d.getUTCSeconds());
        }

        async function cargarEstado() {
            try {
                const r = await fetch(URL_ODOO_SYNC.estado, {
                    headers: { 'Accept': 'application/json' }
                });
                if (!r.ok) throw new Error('HTTP ' + r.status);
                const data = await r.json();
                if (!data.ok) throw new Error(data.error || 'Error');
                elEnabled.checked = !!data.enabled;
                setStatusText(!!data.enabled);
                if (data.since) elSince.value = isoUtcToLocalInput(data.since);
                elStatRevision.textContent = (data.por_revisar != null) ? data.por_revisar : '—';
            } catch (e) {
                console.error('[ord-sync] error cargando estado:', e);
                elStatusText.textContent = 'error al cargar';
                elStatusText.className = 'ord-sync-sum-status off';
            }
        }

        elEnabled.addEventListener('change', async function() {
            const nuevo = this.checked;
            this.disabled = true;
            try {
                const r = await fetch(URL_ODOO_SYNC.toggle, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ enabled: nuevo })
                });
                const data = await r.json();
                if (!r.ok || !data.ok) throw new Error(data.error || 'Error');
                setStatusText(!!data.enabled);
                setResult(nuevo ? 'Activado.' : 'Desactivado.', 'ok');
            } catch (e) {
                this.checked = !nuevo;
                setResult('Error: ' + e.message, 'err');
            } finally {
                this.disabled = false;
            }
        });

        elSinceSave.addEventListener('click', async function() {
            const raw = elSince.value;
            if (!raw) { setResult('Elige una fecha.', 'err'); return; }
            const isoUtc = localInputToIsoUtc(raw);
            if (!isoUtc) { setResult('Fecha inválida.', 'err'); return; }
            this.disabled = true;
            setResult('Guardando...', 'working');
            try {
                const r = await fetch(URL_ODOO_SYNC.setSince, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ since: isoUtc })
                });
                const data = await r.json();
                if (!r.ok || !data.ok) throw new Error(data.error || 'Error');
                setResult('Guardado: desde ' + data.since + ' UTC', 'ok');
            } catch (e) {
                setResult('Error: ' + e.message, 'err');
            } finally {
                this.disabled = false;
            }
        });

        elRunNow.addEventListener('click', async function() {
            this.disabled = true;
            setResult('Ejecutando... (puede tardar si hay muchas ventas)', 'working');
            try {
                const r = await fetch(URL_ODOO_SYNC.run, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' }
                });
                const data = await r.json();
                if (!r.ok) throw new Error(data.error || 'Error HTTP ' + r.status);
                if (!data.ok) {
                    const motivos = {
                        'sync_disabled': 'El sync está desactivado.',
                        'inicializado_since': 'Marca inicializada. Pulsa de nuevo para importar.',
                        'odoo_error': 'Error de conexión con Odoo.'
                    };
                    setResult(motivos[data.motivo] || ('No se pudo: ' + (data.motivo || 'desconocido')), 'err');
                } else {
                    setResult(
                        'OK · ' + data.nuevas + ' nueva(s), ' + data.enlazadas + ' enlazada(s), ' +
                        data.saltadas + ' saltada(s), ' + data.errores + ' error(es).',
                        'ok'
                    );
                }
                setTimeout(cargarEstado, 400);
            } catch (e) {
                setResult('Error: ' + e.message, 'err');
            } finally {
                this.disabled = false;
            }
        });

        // Carga inicial (para el resumen colapsado)
        cargarEstado();
    })();

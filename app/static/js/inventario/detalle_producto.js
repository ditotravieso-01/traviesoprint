/* ============================================================
   INVENTARIO · DETALLE PRODUCTO
   Funcionamiento de: ficha de un producto de inventario (stock, movimientos, gráfico de stock, modales de compra y ajuste)
   Plantilla: modulos/inventario/templates/detalle_producto.html
   ============================================================ */
// ============================================================
// CUSTOM SELECT
// ============================================================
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
        <svg class="cs-arrow" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
            <polyline points="6 9 12 15 18 9"></polyline>
        </svg>
    `;
    wrap.appendChild(trigger);

    const menu = document.createElement('div');
    menu.className = 'cs-select-menu';
    document.body.appendChild(menu);

    const searchable = selectEl.dataset.searchable === '1' || selectEl.options.length > 8;
    let searchInput = null;
    if (searchable) {
        const searchWrap = document.createElement('div');
        searchWrap.className = 'cs-select-search-wrap';
        searchWrap.innerHTML = `
            <svg class="cs-search-icon" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="11" cy="11" r="8"></circle>
                <line x1="21" y1="21" x2="16.65" y2="16.65"></line>
            </svg>
        `;
        searchInput = document.createElement('input');
        searchInput.type = 'text';
        searchInput.className = 'cs-select-search';
        searchInput.placeholder = 'Buscar...';
        searchInput.autocomplete = 'off';
        searchInput.spellcheck = false;
        searchWrap.appendChild(searchInput);
        menu.appendChild(searchWrap);
        searchWrap.addEventListener('click', (e) => e.stopPropagation());
    }

    const optionsContainer = document.createElement('div');
    optionsContainer.className = 'cs-select-options';
    menu.appendChild(optionsContainer);

    let highlightedIndex = -1;
    let filteredIndexes = [];

    function updateValue() {
        const opt = selectEl.options[selectEl.selectedIndex];
        const valueEl = wrap.querySelector('.cs-value');
        if (!opt || !opt.value) {
            valueEl.textContent = opt ? opt.textContent : '';
            valueEl.classList.add('placeholder');
        } else {
            valueEl.textContent = opt.textContent;
            valueEl.classList.remove('placeholder');
        }
    }

    function renderOptions(filter = '') {
        optionsContainer.innerHTML = '';
        filteredIndexes = [];
        highlightedIndex = -1;
        const q = (filter || '').trim().toLowerCase();
        Array.from(selectEl.options).forEach((opt, idx) => {
            if (q && !opt.textContent.toLowerCase().includes(q)) return;
            filteredIndexes.push(idx);
            const item = document.createElement('div');
            item.className = 'cs-select-option';
            if (opt.disabled) item.classList.add('disabled');
            if (opt.value === selectEl.value && opt.value !== '') item.classList.add('selected');
            item.textContent = opt.textContent;
            item.dataset.idx = idx;
            item.addEventListener('click', (e) => {
                e.stopPropagation();
                if (opt.disabled) return;
                selectEl.value = opt.value;
                selectEl.dispatchEvent(new Event('change', { bubbles: true }));
                updateValue();
                close();
            });
            optionsContainer.appendChild(item);
        });
        if (filteredIndexes.length === 0) {
            const empty = document.createElement('div');
            empty.className = 'cs-select-empty';
            empty.textContent = 'Sin coincidencias';
            optionsContainer.appendChild(empty);
        }
    }

    function updateHighlight() {
        const items = optionsContainer.querySelectorAll('.cs-select-option');
        items.forEach((el, i) => {
            el.classList.toggle('highlighted', i === highlightedIndex);
        });
    }

    function moveHighlight(delta) {
        if (filteredIndexes.length === 0) return;
        const n = filteredIndexes.length;
        if (highlightedIndex === -1) {
            highlightedIndex = delta > 0 ? 0 : n - 1;
        } else {
            highlightedIndex = (highlightedIndex + delta + n) % n;
        }
        updateHighlight();
        const items = optionsContainer.querySelectorAll('.cs-select-option');
        if (items[highlightedIndex]) {
            items[highlightedIndex].scrollIntoView({ block: 'nearest' });
        }
    }

    function selectHighlighted() {
        if (highlightedIndex < 0 || highlightedIndex >= filteredIndexes.length) return;
        const opt = selectEl.options[filteredIndexes[highlightedIndex]];
        if (!opt || opt.disabled) return;
        selectEl.value = opt.value;
        selectEl.dispatchEvent(new Event('change', { bubbles: true }));
        updateValue();
        close();
    }

    function positionMenu() {
        const rect = trigger.getBoundingClientRect();
        const menuH = Math.min(300, menu.scrollHeight || 200);
        const spaceBelow = window.innerHeight - rect.bottom;
        menu.style.left = rect.left + 'px';
        menu.style.width = Math.max(rect.width, 240) + 'px';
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
        if (searchInput) searchInput.value = '';
        renderOptions('');
        updateValue();
        wrap.classList.add('open');
        menu.classList.add('open');
        positionMenu();
        if (searchInput) setTimeout(() => searchInput.focus(), 40);
    }
    function close() {
        wrap.classList.remove('open');
        menu.classList.remove('open');
        if (searchInput) searchInput.value = '';
        highlightedIndex = -1;
    }
    wrap._csMenu = menu;

    trigger.addEventListener('click', (e) => {
        e.stopPropagation();
        if (wrap.classList.contains('open')) close();
        else open();
    });

    if (searchInput) {
        searchInput.addEventListener('input', () => {
            renderOptions(searchInput.value);
            positionMenu();
        });
        searchInput.addEventListener('keydown', (e) => {
            if (e.key === 'ArrowDown') { e.preventDefault(); moveHighlight(1); }
            else if (e.key === 'ArrowUp') { e.preventDefault(); moveHighlight(-1); }
            else if (e.key === 'Enter') { e.preventDefault(); selectHighlighted(); }
            else if (e.key === 'Escape') { e.preventDefault(); close(); }
        });
    }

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
    updateValue();
}

function initAllCustomSelects(root) {
    const scope = root || document;
    scope.querySelectorAll('select:not([data-cs-init]):not([multiple])').forEach(initCustomSelect);
}

// ============================================================
// MODALES
// ============================================================
function abrirModalCompra() {
    document.getElementById('modalCompra').classList.add('active');
    document.body.style.overflow = 'hidden';
}
function abrirModalAjuste() {
    document.getElementById('modalAjuste').classList.add('active');
    document.body.style.overflow = 'hidden';
}
function cerrarModal(id) {
    document.getElementById(id).classList.remove('active');
    document.body.style.overflow = '';
}
document.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') {
        document.querySelectorAll('.modal-overlay').forEach(m => m.classList.remove('active'));
        document.body.style.overflow = '';
    }
});
document.querySelectorAll('.modal-overlay').forEach(overlay => {
    overlay.addEventListener('click', function(e) {
        if (e.target === this) {
            this.classList.remove('active');
            document.body.style.overflow = '';
        }
    });
});

// ============================================================
// CHART
// ============================================================
document.addEventListener('DOMContentLoaded', function() {
    // Custom selects (proveedor en modal de compra)
    initAllCustomSelects();

    // Chart
    const datosStock = JSON.parse(document.getElementById('datos-stock-producto').textContent);
    const fechas = datosStock.fechas;

    const saldos = datosStock.saldos;
    const saldosMetros = datosStock.saldos_metros;

    const ctx = document.getElementById('stockChart').getContext('2d');
    const color = saldos[saldos.length-1] >= 0 ? '#10b981' : '#dc2626';
    const gradient = ctx.createLinearGradient(0,0,0,260);
    gradient.addColorStop(0, color + '40');
    gradient.addColorStop(1, color + '05');

    const fontFamily = "'Inter', sans-serif";

    const datasets = [{
        label: 'Stock (unidades)',
        data: saldos,
        borderColor: color,
        backgroundColor: gradient,
        borderWidth: 2,
        pointRadius: 3,
        pointBackgroundColor: color,
        tension: 0.3,
        fill: true,
    }];
    if (saldosMetros && saldosMetros.length > 0) {
        datasets.push({
            label: 'Stock (metros lineales)',
            data: saldosMetros,
            borderColor: '#3b82f6',
            backgroundColor: '#3b82f620',
            borderWidth: 2,
            borderDash: [5,5],
            pointRadius: 2,
            pointBackgroundColor: '#3b82f6',
            tension: 0.3,
            fill: false,
        });
    }

    new Chart(ctx, {
        type: 'line',
        data: { labels: fechas, datasets: datasets },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    display: true,
                    labels: {
                        font: { family: fontFamily, size: 12 },
                        color: '#1c1c1e',
                        boxWidth: 12,
                        padding: 10,
                    }
                },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            return context.dataset.label + ': ' + context.parsed.y;
                        }
                    }
                }
            },
            scales: {
                x: {
                    grid: { display: false },
                    ticks: {
                        maxTicksLimit: 15,
                        font: { size: 10, family: fontFamily },
                        color: '#8e8e93',
                    }
                },
                y: {
                    grid: { color: 'rgba(0,0,0,0.03)' },
                    ticks: {
                        font: { size: 11, family: fontFamily },
                        color: '#1c1c1e',
                    }
                }
            }
        }
    });
});

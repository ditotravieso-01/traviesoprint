/* ============================================================
   INVENTARIO · MOVIMIENTOS
   Funcionamiento de la pantalla de movimientos de inventario
   (plantilla: modulos/inventario/templates/movimientos.html).
   - Selector con buscador para los filtros (initCustomSelect).
   - Vista detallada / compacta y unidad de la vista compacta
     (se recuerdan en localStorage).
   - Gráficos con Chart.js: evolución diaria, distribución por tipo
     y top 10 de productos. Los datos llegan en el JSON
     #datos-movimientos que escribe la plantilla.
   Las funciones que usan los onclick/onchange de la plantilla son
   globales a propósito.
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
            valueEl.textContent = opt ? opt.textContent : 'Todos';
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
        const menuH = Math.min(340, menu.scrollHeight || 220);
        const spaceBelow = window.innerHeight - rect.bottom;
        menu.style.left = rect.left + 'px';
        menu.style.width = Math.max(rect.width, 220) + 'px';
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
// VIEW TOGGLE (Detallada / Compacta)
// ============================================================
function cambiarVistaMovimientos(vista) {
    // Actualizar botones
    document.querySelectorAll('.view-btn').forEach(b => {
        b.classList.toggle('active', b.dataset.view === vista);
    });
    // Actualizar clases del wrapper
    const wrap = document.getElementById('movimientosTableWrap');
    if (!wrap) return;
    wrap.classList.remove('view-detallada', 'view-compacta');
    wrap.classList.add('view-' + vista);
    // Persistir
    localStorage.setItem('movimientos_view_preference', vista);
    // Mostrar/ocultar unit toggle (solo en compacta)
    const unitToggle = document.getElementById('unitToggle');
    if (unitToggle) {
        unitToggle.style.display = (vista === 'compacta') ? 'inline-flex' : 'none';
    }
}

// ============================================================
// UNIT TOGGLE (solo aplica en vista compacta)
// ============================================================
function cambiarUnidadMovimientos(unidad) {
    // Actualizar botones
    document.querySelectorAll('#unitToggle .unit-btn').forEach(b => {
        b.classList.toggle('active', b.dataset.unit === unidad);
    });
    // Actualizar clases del wrapper
    const wrap = document.getElementById('movimientosTableWrap');
    if (!wrap) return;
    wrap.classList.remove('show-u', 'show-m', 'show-m2');
    wrap.classList.add('show-' + unidad);
    // Persistir
    localStorage.setItem('movimientos_unit_preference', unidad);
}

// ============================================================
// CHARTS
// ============================================================
const chartData = JSON.parse(document.getElementById('datos-movimientos').textContent);
let chartEvolucion, chartDistribucion, chartTop;

const TIPO_COLORS = {
    'entrada':          '#10b981',
    'consumo':          '#f59e0b',
    'reserva':          '#3b82f6',
    'merma':            '#dc2626',
    'sobrante':         '#0ea5e9',
    'correccion_baja':  '#92400e',
    'correccion_alta':  '#3730a3'
};

function isMobile() { return window.innerWidth < 768; }

function crearGraficoEvolucion(tipo) {
    const ctx = document.getElementById('chartEvolucion').getContext('2d');
    if (chartEvolucion) chartEvolucion.destroy();
    const fontFamily = "'Inter', sans-serif";
    const config = {
        type: tipo === 'area' ? 'line' : tipo,
        data: {
            labels: chartData.fechas || [],
            datasets: (chartData.datasets || []).map(ds => ({
                ...ds,
                fill: tipo === 'area',
                tension: 0.3,
                pointRadius: 2,
                borderWidth: 2,
                backgroundColor: tipo === 'area' ? ds.backgroundColor || ds.borderColor + '40' : undefined
            }))
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'top',
                    labels: {
                        font: { size: 10, family: fontFamily },
                        boxWidth: 12,
                        padding: 8
                    }
                }
            },
            scales: {
                x: {
                    grid: { display: false },
                    ticks: {
                        maxTicksLimit: 15,
                        font: { size: 9, family: fontFamily }
                    }
                },
                y: {
                    grid: { color: 'rgba(0,0,0,0.03)' },
                    ticks: { font: { size: 9, family: fontFamily } }
                }
            }
        }
    };
    chartEvolucion = new Chart(ctx, config);
}

function crearGraficoDistribucion(tipo) {
    const ctx = document.getElementById('chartDistribucion').getContext('2d');
    if (chartDistribucion) chartDistribucion.destroy();
    const fontFamily = "'Inter', sans-serif";
    const labels = chartData.pie_labels || [];
    const values = chartData.pie_values || [];
    if (labels.length === 0) {
        chartDistribucion = new Chart(ctx, {
            type: 'doughnut',
            data: { labels: ['Sin datos'], datasets: [{ data: [1], backgroundColor: ['#e5e7eb'] }] },
            options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } } }
        });
        return;
    }
    const colors = labels.map(label => {
        const clean = label.toLowerCase().replace(' ', '_');
        return TIPO_COLORS[clean] || '#a8854f';
    });
    const legendPos = isMobile() ? 'bottom' : 'right';
    const config = {
        type: tipo,
        data: {
            labels: labels,
            datasets: [{
                data: values,
                backgroundColor: colors,
                borderColor: '#ffffff',
                borderWidth: 2,
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: legendPos,
                    labels: {
                        font: { size: 10, family: fontFamily },
                        boxWidth: 12,
                        padding: 6
                    }
                },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            const total = context.dataset.data.reduce((a,b) => a+b, 0);
                            const pct = total > 0 ? (context.parsed / total * 100).toFixed(1) : 0;
                            return context.label + ': ' + context.parsed + ' (' + pct + '%)';
                        }
                    }
                }
            }
        }
    };
    chartDistribucion = new Chart(ctx, config);
}

function crearGraficoTop(tipoSeleccionado) {
    const ctx = document.getElementById('chartTop').getContext('2d');
    if (chartTop) chartTop.destroy();
    const fontFamily = "'Inter', sans-serif";
    const labels = chartData.top_labels || [];
    const values = chartData.top_values || [];
    if (labels.length === 0) {
        chartTop = new Chart(ctx, {
            type: 'bar',
            data: { labels: ['Sin datos'], datasets: [{ data: [0], backgroundColor: ['#e5e7eb'] }] },
            options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } } }
        });
        return;
    }

    const useHorizontal = !isMobile() && tipoSeleccionado === 'horizontalBar';
    const indexAxis = useHorizontal ? 'y' : 'x';

    const tickCallback = function(value, index, ticks) {
        const label = this.getLabelForValue(value);
        if (label.length > 30) {
            const mitad = Math.ceil(label.length / 2);
            const espacio = label.indexOf(' ', mitad);
            if (espacio > 0 && espacio < label.length - 1) {
                return label.substring(0, espacio) + '\n' + label.substring(espacio + 1);
            }
            return label.substring(0, mitad) + '\n' + label.substring(mitad);
        }
        return label;
    };

    const config = {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [{
                label: 'Cantidad',
                data: values,
                backgroundColor: ['#10b981','#f59e0b','#dc2626','#3b82f6','#8b5cf6','#ec4899','#14b8a6','#f97316','#6366f1','#84cc16'],
                borderColor: '#ffffff',
                borderWidth: 1,
            }]
        },
        options: {
            indexAxis: indexAxis,
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            return context.parsed.x + ' unidades';
                        }
                    }
                }
            },
            scales: {
                x: indexAxis === 'y' ? {
                    grid: { display: false },
                    ticks: { font: { size: 10, family: fontFamily }, callback: tickCallback }
                } : {
                    grid: { display: false },
                    ticks: {
                        font: { size: isMobile() ? 8 : 9, family: fontFamily },
                        maxRotation: isMobile() ? 90 : 45,
                        minRotation: isMobile() ? 90 : 30,
                        autoSkip: false,
                        callback: tickCallback
                    }
                },
                y: indexAxis === 'y' ? {
                    grid: { color: 'rgba(0,0,0,0.03)' },
                    ticks: { font: { size: 9, family: fontFamily } }
                } : {
                    grid: { color: 'rgba(0,0,0,0.03)' },
                    ticks: { font: { size: isMobile() ? 8 : 9, family: fontFamily } }
                }
            }
        }
    };
    chartTop = new Chart(ctx, config);
}

function cambiarTipoEvolucion() {
    crearGraficoEvolucion(document.getElementById('tipoEvolucion').value);
}
function cambiarTipoDistribucion() {
    crearGraficoDistribucion(document.getElementById('tipoDistribucion').value);
}
function cambiarTipoTop() {
    crearGraficoTop(document.getElementById('tipoTop').value);
}

// ============================================================
// INIT
// ============================================================
document.addEventListener('DOMContentLoaded', function() {
    // Custom selects (filtros)
    initAllCustomSelects();

    // Vista y unidad (recordadas)
    const vistaGuardada = localStorage.getItem('movimientos_view_preference') || 'detallada';
    const unidadGuardada = localStorage.getItem('movimientos_unit_preference') || 'm';
    cambiarVistaMovimientos(vistaGuardada);
    cambiarUnidadMovimientos(unidadGuardada);

    // Charts
    crearGraficoEvolucion(document.getElementById('tipoEvolucion').value);
    crearGraficoDistribucion(document.getElementById('tipoDistribucion').value);
    const tipoTopDefecto = isMobile() ? 'bar' : 'horizontalBar';
    document.getElementById('tipoTop').value = tipoTopDefecto;
    crearGraficoTop(tipoTopDefecto);

    let resizeTimer;
    window.addEventListener('resize', function() {
        clearTimeout(resizeTimer);
        resizeTimer = setTimeout(() => {
            const tipoTop = document.getElementById('tipoTop').value;
            if (isMobile() && tipoTop === 'horizontalBar') {
                document.getElementById('tipoTop').value = 'bar';
                crearGraficoTop('bar');
            } else {
                crearGraficoTop(tipoTop);
            }
            crearGraficoDistribucion(document.getElementById('tipoDistribucion').value);
        }, 300);
    });

    // Ordenación de tabla
    const table = document.querySelector('.movimientos-table-wrap table');
    if (!table) return;
    const headers = table.querySelectorAll('th');
    const tbody = table.querySelector('tbody');
    headers.forEach(function(th, index) {
        th.style.cursor = 'pointer';
        th.addEventListener('click', function() {
            const colIndex = index;
            const isAsc = th.dataset.order === 'asc' ? false : true;
            headers.forEach(h => { if (h !== th) h.dataset.order = ''; });
            th.dataset.order = isAsc ? 'asc' : 'desc';
            const rows = Array.from(tbody.querySelectorAll('tr'));
            if (rows.length === 0) return;
            const firstRow = rows[0];
            const cell = firstRow.children[colIndex];
            const cellText = cell ? cell.innerText.trim() : '';
            const numericValue = parseFloat(cellText.replace(/[^0-9.-]/g, ''));
            const isNumeric = !isNaN(numericValue) && isFinite(numericValue) && cellText.trim() !== '';
            rows.sort(function(a, b) {
                let aVal = a.children[colIndex] ? a.children[colIndex].innerText.trim() : '';
                let bVal = b.children[colIndex] ? b.children[colIndex].innerText.trim() : '';
                if (isNumeric) {
                    aVal = parseFloat(aVal.replace(/[^0-9.-]/g, '')) || 0;
                    bVal = parseFloat(bVal.replace(/[^0-9.-]/g, '')) || 0;
                } else {
                    aVal = aVal.toLowerCase();
                    bVal = bVal.toLowerCase();
                }
                if (aVal < bVal) return isAsc ? -1 : 1;
                if (aVal > bVal) return isAsc ? 1 : -1;
                return 0;
            });
            rows.forEach(function(row) { tbody.appendChild(row); });
        });
    });
});

// ============================================================
// EVENTOS DE LOS CONTROLES (antes onclick/onchange en la plantilla)
// ============================================================
document.querySelectorAll('#unitToggle .unit-btn').forEach(b =>
    b.addEventListener('click', () => cambiarUnidadMovimientos(b.dataset.unit)));
document.querySelectorAll('.view-toggle .view-btn').forEach(b =>
    b.addEventListener('click', () => cambiarVistaMovimientos(b.dataset.view)));
document.getElementById('tipoEvolucion')?.addEventListener('change', () => cambiarTipoEvolucion());
document.getElementById('tipoDistribucion')?.addEventListener('change', () => cambiarTipoDistribucion());
document.getElementById('tipoTop')?.addEventListener('change', () => cambiarTipoTop());

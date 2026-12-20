/* ============================================================
   INVENTARIO · MERMA
   Funcionamiento de: reporte de merma de inventario (merma real por conteo y operativa por órdenes: filtros, gráficos y tabla ordenable)
   Plantilla: modulos/inventario/templates/merma.html
   Los datos de los gráficos llegan en el JSON #datos-merma que escribe
   la plantilla (este archivo no lleva Jinja).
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
        const menuH = Math.min(340, menu.scrollHeight || 180);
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
// DATOS INYECTADOS
// ============================================================
const datosMerma = JSON.parse(document.getElementById('datos-merma').textContent);
const labels = datosMerma.labels;
const mermaValues = datosMerma.merma_values;
const pieLabels = datosMerma.pie_labels;
const pieValues = datosMerma.pie_values;
let chartMerma = null, chartDistribucion = null;

function isMobile() { return window.innerWidth < 768; }

function cambiarTab(tipo) {
    const input = document.getElementById('tipoMermaInput');
    const form = document.getElementById('filtrosMermaForm');
    if (!input || !form) return;
    input.value = tipo;
    form.submit();
}

function ordenar(columna) {
    const url = new URL(window.location.href);
    const currentSort = url.searchParams.get('sort');
    const currentOrder = url.searchParams.get('order');
    let newOrder = 'asc';
    if (currentSort === columna && currentOrder === 'asc') newOrder = 'desc';
    url.searchParams.set('sort', columna);
    url.searchParams.set('order', newOrder);
    url.searchParams.delete('page');
    window.location.href = url.toString();
}

// ============================================================
// GRÁFICO DE BARRAS
// ============================================================
function crearGraficoMerma(tipo) {
    const canvas = document.getElementById('mermaBarChart');
    const emptyMsg = document.getElementById('mermaBarEmpty');
    if (!canvas) return;

    const hayLabels = Array.isArray(labels) && labels.length > 0;
    if (!hayLabels) {
        if (chartMerma) { chartMerma.destroy(); chartMerma = null; }
        canvas.style.display = 'none';
        if (emptyMsg) emptyMsg.style.display = 'block';
        return;
    }
    canvas.style.display = 'block';
    if (emptyMsg) emptyMsg.style.display = 'none';

    const ctx = canvas.getContext('2d');
    if (chartMerma) { chartMerma.destroy(); chartMerma = null; }

    const colorPos = '#dc262680';
    const colorNeg = '#10b98180';
    const colorPosLine = '#dc2626';
    const colorNegLine = '#10b981';
    const fontFamily = "'Inter', sans-serif";

    if (isMobile() && tipo === 'horizontalBar') tipo = 'bar';

    const config = {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [{
                label: 'Merma',
                data: mermaValues,
                backgroundColor: mermaValues.map(v => v >= 0 ? colorPos : colorNeg),
                borderColor: mermaValues.map(v => v >= 0 ? colorPosLine : colorNegLine),
                borderWidth: 2,
                fill: false,
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: { duration: 350 },
            layout: { padding: { top: 4, right: 8, bottom: 4, left: 4 } },
            plugins: {
                legend: { display: false },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            const v = tipo === 'horizontalBar' ? context.parsed.x : context.parsed.y;
                            return (v >= 0 ? '+' : '') + v + ' m²';
                        }
                    }
                }
            },
            scales: {
                x: {
                    grid: { color: 'rgba(0,0,0,0.03)' },
                    ticks: { font: { size: 10, family: fontFamily } }
                },
                y: {
                    grid: { color: 'rgba(0,0,0,0.03)' },
                    ticks: { font: { size: 10, family: fontFamily } }
                }
            }
        }
    };

    if (tipo === 'horizontalBar') {
        config.options.indexAxis = 'y';
        config.options.scales = {
            x: {
                grid: { color: 'rgba(0,0,0,0.03)' },
                ticks: { font: { size: 10, family: fontFamily } }
            },
            y: {
                grid: { display: false },
                ticks: { font: { size: 10, family: fontFamily } }
            }
        };
    } else if (tipo === 'line' || tipo === 'area') {
        config.type = 'line';
        config.data.datasets[0].fill = (tipo === 'area');
        config.data.datasets[0].tension = 0.3;
        config.data.datasets[0].pointRadius = 4;
        config.data.datasets[0].pointBackgroundColor = mermaValues.map(v => v >= 0 ? colorPosLine : colorNegLine);
        delete config.options.indexAxis;
    }

    chartMerma = new Chart(ctx, config);
}

// ============================================================
// GRÁFICO DE DISTRIBUCIÓN
// ============================================================
function crearGraficoDistribucion(tipo) {
    const canvas = document.getElementById('mermaPieChart');
    const emptyMsg = document.getElementById('mermaPieEmpty');
    if (!canvas) return;

    const total = (pieValues || []).reduce((a, b) => a + Math.abs(b), 0);
    if (!pieLabels || pieLabels.length === 0 || total === 0) {
        if (chartDistribucion) { chartDistribucion.destroy(); chartDistribucion = null; }
        canvas.style.display = 'none';
        if (emptyMsg) emptyMsg.style.display = 'block';
        return;
    }
    canvas.style.display = 'block';
    if (emptyMsg) emptyMsg.style.display = 'none';

    const ctx = canvas.getContext('2d');
    if (chartDistribucion) { chartDistribucion.destroy(); chartDistribucion = null; }

    const colors = ['#10b981','#f59e0b','#dc2626','#3b82f6','#8b5cf6','#ec4899','#14b8a6','#f97316','#6366f1','#84cc16'];
    const legendPos = isMobile() ? 'bottom' : 'right';
    const fontFamily = "'Inter', sans-serif";

    chartDistribucion = new Chart(ctx, {
        type: tipo,
        data: {
            labels: pieLabels,
            datasets: [{
                data: pieValues,
                backgroundColor: colors.slice(0, pieLabels.length),
                borderColor: '#ffffff',
                borderWidth: 2,
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: { duration: 350 },
            plugins: {
                legend: {
                    position: legendPos,
                    labels: {
                        font: { size: 10, family: fontFamily },
                        boxWidth: 12,
                        padding: 8
                    }
                },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            const t = context.dataset.data.reduce((a, b) => a + b, 0);
                            const pct = t > 0 ? (context.parsed / t * 100).toFixed(1) : 0;
                            return context.label + ': ' + context.parsed + ' (' + pct + '%)';
                        }
                    }
                }
            }
        }
    });
}

function cambiarTipoMerma() {
    const sel = document.getElementById('tipoMerma');
    if (sel) crearGraficoMerma(sel.value);
}
function cambiarTipoDistribucion() {
    const sel = document.getElementById('tipoDistribucion');
    if (sel) crearGraficoDistribucion(sel.value);
}

// ============================================================
// MODAL DE AYUDA
// ============================================================
function abrirAyuda() {
    const modal = document.getElementById('modalAyuda');
    if (!modal) return;
    modal.classList.add('active');
    document.body.style.overflow = 'hidden';
}
function cerrarAyuda() {
    const modal = document.getElementById('modalAyuda');
    if (!modal) return;
    modal.classList.remove('active');
    document.body.style.overflow = '';
}
document.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') cerrarAyuda();
});

// ============================================================
// INIT
// ============================================================
document.addEventListener('DOMContentLoaded', function() {
    // Custom selects (Periodo + Agrupar por)
    initAllCustomSelects();

    // Charts
    const tipoSelect = document.getElementById('tipoMerma');
    if (tipoSelect && isMobile() && tipoSelect.value === 'horizontalBar') {
        tipoSelect.value = 'bar';
    }
    crearGraficoMerma(tipoSelect ? tipoSelect.value : 'bar');
    crearGraficoDistribucion((document.getElementById('tipoDistribucion') || {}).value || 'pie');

    // Modal ayuda: cerrar al click fuera
    const overlay = document.getElementById('modalAyuda');
    if (overlay) {
        overlay.addEventListener('click', function(e) {
            if (e.target === overlay) cerrarAyuda();
        });
    }

    // Diagnóstico visible si algo falla
    setTimeout(function() {
        const canvas = document.getElementById('mermaBarChart');
        const diag = document.getElementById('chartDiag');
        if (!canvas || !diag) return;
        if (canvas.offsetWidth < 10 || canvas.offsetHeight < 10) {
            diag.textContent = `⚠️ Canvas sin tamaño · Chart:${typeof Chart} · ${canvas.offsetWidth}x${canvas.offsetHeight}`;
            diag.classList.add('visible');
        }
    }, 1500);

    // Acordeón en móvil
    document.querySelectorAll('tr.merma-row').forEach(row => {
        row.addEventListener('click', function(e) {
            if (window.innerWidth >= 768) return;
            if (e.target.tagName === 'A') return;
            this.classList.toggle('expanded');
        });
    });

    // Resize: re-crear gráficos
    let resizeTimer;
    window.addEventListener('resize', function() {
        clearTimeout(resizeTimer);
        resizeTimer = setTimeout(function() {
            const tipoSelect = document.getElementById('tipoMerma');
            const tipoActual = tipoSelect ? tipoSelect.value : 'bar';
            if (isMobile() && tipoActual === 'horizontalBar' && tipoSelect) {
                tipoSelect.value = 'bar';
                crearGraficoMerma('bar');
            } else {
                crearGraficoMerma(tipoActual);
            }
            const distSelect = document.getElementById('tipoDistribucion');
            if (distSelect) crearGraficoDistribucion(distSelect.value);
        }, 250);
    });
});

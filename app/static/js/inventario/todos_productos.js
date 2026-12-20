/* ============================================================
   INVENTARIO · TODOS PRODUCTOS
   Funcionamiento de: todos los productos
   Plantilla: modulos/inventario/templates/todos_productos.html
   ============================================================ */
// ============================================================
// CUSTOM SELECT (portado de form_orden.html)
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
            valueEl.textContent = opt ? opt.textContent : 'Todas';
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
        if (searchInput) {
            setTimeout(() => searchInput.focus(), 40);
        }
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
// VIEW TOGGLE
// ============================================================
function cambiarVista(vista) {
    document.querySelectorAll('.view-btn').forEach(b => {
        b.classList.toggle('active', b.dataset.view === vista);
    });
    document.querySelectorAll('.view-section').forEach(el => el.classList.remove('active'));
    const target = document.getElementById(vista === 'kanban' ? 'vistaKanban' : 'vistaLista');
    if (target) target.classList.add('active');
    localStorage.setItem('inventario_view_preference', vista);

    // Toggle de unidades: SOLO visible en Lista
    const unitWrapper = document.getElementById('unitToggleWrapper');
    if (unitWrapper) {
        unitWrapper.style.display = (vista === 'lista') ? 'flex' : 'none';
    }

    const viewInput = document.getElementById('viewInput');
    if (viewInput) viewInput.value = vista;
    const perPageInput = document.getElementById('perPageInput');
    if (perPageInput) perPageInput.value = (vista === 'kanban') ? '200' : '20';
}

// ============================================================
// UNIT TOGGLE
// ============================================================
function cambiarUnidad(unidad) {
    document.querySelectorAll('.unit-btn').forEach(b => {
        b.classList.toggle('active', b.dataset.unit === unidad);
    });
    const labelMap = {
        'unidades': '(mostrando en unidades)',
        'metros-lineales': '(mostrando en metros lineales)',
        'metros-cuadrados': '(mostrando en m²)'
    };
    document.getElementById('unitLabel').textContent = labelMap[unidad] || '';

    const table = document.getElementById('tablaProductos');
    if (!table) return;

    let columnasMostrar = [];
    if (unidad === 'unidades') columnasMostrar = ['.col-stock-u', '.col-comp-u', '.col-disponible-u'];
    else if (unidad === 'metros-lineales') columnasMostrar = ['.col-stock-m', '.col-comp-m', '.col-disponible-m'];
    else if (unidad === 'metros-cuadrados') columnasMostrar = ['.col-stock-m2', '.col-comp-m2', '.col-disponible-m2'];

    const unidadHeaders = table.querySelectorAll('thead .col-unidad');
    const unidadCells = table.querySelectorAll('tbody .col-unidad');
    if (unidad === 'unidades') {
        unidadHeaders.forEach(el => el.style.display = '');
        unidadCells.forEach(el => el.style.display = '');
    } else {
        unidadHeaders.forEach(el => el.style.display = 'none');
        unidadCells.forEach(el => el.style.display = 'none');
    }

    const todas = ['.col-stock-u','.col-stock-m','.col-stock-m2','.col-comp-u','.col-comp-m','.col-comp-m2','.col-disponible-u','.col-disponible-m','.col-disponible-m2'];
    todas.forEach(sel => {
        table.querySelectorAll('thead ' + sel).forEach(el => el.style.display = 'none');
        table.querySelectorAll('tbody ' + sel).forEach(el => el.style.display = 'none');
    });
    columnasMostrar.forEach(sel => {
        table.querySelectorAll('thead ' + sel).forEach(el => el.style.display = '');
        table.querySelectorAll('tbody ' + sel).forEach(el => el.style.display = '');
    });

    localStorage.setItem('unit_preference', unidad);
}

// ============================================================
// ORDENACIÓN
// ============================================================
function ordenar(columna) {
    const url = new URL(window.location.href);
    const currentSort = url.searchParams.get('sort');
    const currentOrder = url.searchParams.get('order');
    let newOrder = 'asc';
    if (currentSort === columna && currentOrder === 'asc') newOrder = 'desc';
    url.searchParams.set('sort', columna);
    url.searchParams.set('order', newOrder);
    window.location.href = url.toString();
}

// ============================================================
// MODAL COMPRA
// ============================================================
function abrirModalCompra(id) {
    document.getElementById('compraProductoSelect').value = id;
    document.getElementById('modalCompra').classList.add('active');
    document.body.style.overflow = 'hidden';
}
function cerrarModal(id) {
    document.getElementById(id).classList.remove('active');
    document.body.style.overflow = '';
}
document.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
        document.querySelectorAll('.modal-overlay').forEach(m => m.classList.remove('active'));
        document.body.style.overflow = '';
    }
});
document.querySelectorAll('.modal-overlay').forEach(el => {
    el.addEventListener('click', function(e) {
        if (e.target === this) {
            this.classList.remove('active');
            document.body.style.overflow = '';
        }
    });
});

// ============================================================
// INIT
// ============================================================
document.addEventListener('DOMContentLoaded', function() {
    // Custom selects (Categoría, etc.)
    initAllCustomSelects();

    // Vista
    const urlParams = new URLSearchParams(window.location.search);
    const vistaUrl = urlParams.get('view');
    const vistaGuardada = localStorage.getItem('inventario_view_preference') || 'kanban';
    const vistaFinal = vistaUrl || vistaGuardada;
    cambiarVista(vistaFinal);

    // Unidad
    const prefUnidad = localStorage.getItem('unit_preference') || 'unidades';
    setTimeout(() => cambiarUnidad(prefUnidad), 50);
});

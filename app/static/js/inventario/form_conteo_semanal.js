/* ============================================================
   INVENTARIO · FORM CONTEO SEMANAL
   Funcionamiento de: formulario de conteo semanal
   Plantilla: modulos/inventario/templates/form_conteo_semanal.html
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
        searchInput.placeholder = 'Buscar producto...';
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
            valueEl.textContent = opt ? opt.textContent : '—';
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
        const items = optionsContainer.querySelectorAll('.cs-select-option');
        if (items[highlightedIndex]) items[highlightedIndex].scrollIntoView({ block: 'nearest' });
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
        menu.style.width = Math.max(rect.width, 260) + 'px';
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
// PREVIEW DINÁMICO — rollo vs unidad
// ============================================================
const productoSelect = document.getElementById('productoSelect');
const stockFisico = document.getElementById('stockFisico');
const previewBox = document.getElementById('previewBox');

function fmt(n, dec = 2) {
    return (Math.round(n * 100) / 100).toFixed(dec);
}

function setColor(elId, val, suffix) {
    const el = document.getElementById(elId);
    if (!el) return;
    el.textContent = (val >= 0 ? '+' : '') + fmt(val) + ' ' + suffix;
    el.className = 'val ' + (val > 0.001 ? 'rojo' : (val < -0.001 ? 'verde' : ''));
}

function actualizarPreview() {
    if (!productoSelect || !stockFisico || !previewBox) return;
    const opt = productoSelect.options[productoSelect.selectedIndex];
    if (!opt || !opt.value) { previewBox.style.display = 'none'; return; }

    const esRollo = opt.dataset.esRollo === '1';
    const largo = parseFloat(opt.dataset.largo) || 0;
    const ancho = parseFloat(opt.dataset.ancho) || 1.34;
    const sisU = parseFloat(opt.dataset.stockUnidades) || 0;
    const sisM = parseFloat(opt.dataset.stockMetros) || 0;
    const fisU = parseFloat(stockFisico.value) || 0;

    // Label + hint dinámico
    const unidadLabel = document.getElementById('unidadLabel');
    const unidadHint = document.getElementById('unidadHint');
    if (unidadLabel) unidadLabel.textContent = esRollo ? 'unidades / rollos' : 'unidades';
    if (unidadHint) unidadHint.textContent = esRollo
        ? 'Suma total de todos los rollos (abiertos + completos) de este producto.'
        : 'Total de unidades contadas físicamente (botellas, latas, etc.).';

    const difU = sisU - fisU;
    const rowsMetros = document.querySelectorAll('.preview-row-metros');

    if (esRollo) {
        // ---- ROLLO ----
        const fisM = fisU * largo;
        const fisM2 = fisM * ancho;
        const sisM2 = sisM * ancho;
        const difM = sisM - fisM;
        const difM2 = sisM2 - fisM2;

        document.getElementById('prevSisU').textContent = fmt(sisU) + ' u';
        document.getElementById('prevSisM').textContent = fmt(sisM) + ' m';
        document.getElementById('prevSisM2').textContent = fmt(sisM2) + ' m²';

        document.getElementById('prevFisU').textContent = fmt(fisU) + ' u';
        document.getElementById('prevFisM').textContent = fmt(fisM) + ' m';
        document.getElementById('prevFisM2').textContent = fmt(fisM2) + ' m²';

        setColor('prevDifU', difU, 'u');
        setColor('prevDifM', difM, 'm');
        setColor('prevDifM2', difM2, 'm²');

        rowsMetros.forEach(el => el.style.display = '');
    } else {
        // ---- UNIDAD (tintas, solventes) ----
        document.getElementById('prevSisU').textContent = fmt(sisU) + ' u';
        document.getElementById('prevFisU').textContent = fmt(fisU) + ' u';
        setColor('prevDifU', difU, 'u');

        // Ocultar filas de metros/m² (no aplican)
        rowsMetros.forEach(el => el.style.display = 'none');
    }

    previewBox.style.display = 'block';
}

document.addEventListener('DOMContentLoaded', function() {
    initAllCustomSelects();

    const productoSelectEl = document.getElementById('productoSelect');
    if (productoSelectEl) {
        productoSelectEl.addEventListener('change', actualizarPreview);
        if (productoSelectEl.value) actualizarPreview();
    }
    if (stockFisico) {
        stockFisico.addEventListener('input', actualizarPreview);
    }
});

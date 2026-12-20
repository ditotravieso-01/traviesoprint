/* ============================================================
   INVENTARIO · FORM ATRIBUTO
   Funcionamiento de: formulario de atributo
   Plantilla: modulos/inventario/templates/form_atributo.html
   ============================================================ */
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
    trigger.innerHTML = `<span class="cs-value"></span><svg class="cs-arrow" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"></polyline></svg>`;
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
        if (!opt || !opt.value) {
            valueEl.textContent = opt ? opt.textContent : '—';
            valueEl.classList.add('placeholder');
        } else {
            valueEl.textContent = opt.textContent;
            valueEl.classList.remove('placeholder');
        }
    }

    function renderOptions() {
        optionsContainer.innerHTML = '';
        filteredIndexes = [];
        highlightedIndex = -1;
        Array.from(selectEl.options).forEach((opt, idx) => {
            filteredIndexes.push(idx);
            const item = document.createElement('div');
            item.className = 'cs-select-option';
            if (opt.value === selectEl.value && opt.value !== '') item.classList.add('selected');
            item.textContent = opt.textContent;
            item.addEventListener('click', (e) => {
                e.stopPropagation();
                selectEl.value = opt.value;
                selectEl.dispatchEvent(new Event('change', { bubbles: true }));
                updateValue();
                close();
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
    updateValue();
}

function initAllCustomSelects(root) {
    const scope = root || document;
    scope.querySelectorAll('select:not([data-cs-init]):not([multiple])').forEach(initCustomSelect);
}

document.addEventListener('DOMContentLoaded', function() {
    initAllCustomSelects();

    const tipoSelect = document.getElementById('tipo');
    const opcionesInput = document.getElementById('opciones');
    const opcionesRequerido = document.getElementById('opciones-requerido');
    const helperText = document.getElementById('opciones-helper-text');

    function toggleOpciones() {
        const isSeleccion = tipoSelect.value === 'seleccion';
        if (isSeleccion) {
            opcionesInput.placeholder = 'Ej. Solvente, Eco-solvente, UV';
            opcionesInput.style.borderColor = '#a8854f';
            opcionesInput.style.background = '#fff';
            opcionesRequerido.style.display = 'inline';
            helperText.innerHTML = 'Opciones separadas por coma. <strong style="color:#10b981;">Requerido para tipo "Selección".</strong>';
        } else {
            opcionesInput.placeholder = 'Opciones (solo para tipo Selección)';
            opcionesInput.style.borderColor = '#e0dcd8';
            opcionesInput.style.background = '#fafaf9';
            opcionesRequerido.style.display = 'none';
            helperText.innerHTML = 'Opciones separadas por coma. <strong>Solo para tipo "Selección".</strong>';
        }
    }
    if (tipoSelect) {
        tipoSelect.addEventListener('change', toggleOpciones);
        toggleOpciones();
    }

    document.querySelector('form').addEventListener('submit', function(e) {
        if (tipoSelect.value === 'seleccion' && !opcionesInput.value.trim()) {
            e.preventDefault();
            alert('Para el tipo "Selección" debes especificar opciones separadas por coma.');
            opcionesInput.focus();
            opcionesInput.style.borderColor = '#dc2626';
            opcionesInput.style.background = '#fde8e5';
        }
    });
});

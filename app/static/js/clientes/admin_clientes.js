// ============================================================
// TOAST (con iconos SVG)
// ============================================================
function showToast(title, message, type = 'info') {
    const container = document.getElementById('toastContainer');
    const toast = document.createElement('div');
    toast.className = `cli-admin-toast ${type}`;

    const icons = {
        success: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path><polyline points="22 4 12 14.01 9 11.01"></polyline></svg>',
        error:   '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg>',
        info:    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="16" x2="12" y2="12"></line><line x1="12" y1="8" x2="12.01" y2="8"></line></svg>'
    };

    toast.innerHTML = `
        <div class="toast-icon">${icons[type] || icons.info}</div>
        <div class="toast-content">
            <div class="toast-title">${title}</div>
            <div class="toast-message">${message}</div>
        </div>
        <button class="toast-close" onclick="this.closest('.cli-admin-toast').remove()">&times;</button>
    `;
    container.appendChild(toast);
    setTimeout(() => {
        toast.classList.add('out');
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

// ============================================================
// MODAL
// ============================================================
function cerrarModal(id) {
    document.getElementById(id).classList.remove('active');
}

// ============================================================
// NIVELES
// ============================================================
function abrirModalNiveles() {
    fetch('/clientes/configuracion')
        .then(r => r.json())
        .then(data => {
            document.getElementById('configTopBlack').value = data.top_black_pct;
            document.getElementById('configTopGolden').value = data.top_golden_pct;
            document.getElementById('modalNiveles').classList.add('active');
        })
        .catch(() => showToast('Error', 'No se pudo cargar la configuración', 'error'));
}

function guardarNiveles() {
    const topBlack = parseFloat(document.getElementById('configTopBlack').value);
    const topGolden = parseFloat(document.getElementById('configTopGolden').value);
    if (isNaN(topBlack) || isNaN(topGolden) || topBlack <= 0 || topGolden <= 0 || topBlack >= topGolden) {
        showToast('Error', 'Los valores deben ser positivos y Black < Golden', 'error');
        return;
    }
    fetch('/clientes/configuracion', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ top_black_pct: topBlack, top_golden_pct: topGolden })
    })
    .then(r => r.json())
    .then(data => {
        if (data.success) {
            showToast('Guardado', 'Porcentajes actualizados. Recargando...', 'success');
            setTimeout(() => window.location.reload(), 800);
        } else {
            showToast('Error', data.error || 'Error al guardar', 'error');
        }
    })
    .catch(() => showToast('Error', 'Error de conexión', 'error'));
}

// ============================================================
// COLUMNAS
// ============================================================
function guardarColumnas() {
    const checkboxes = document.querySelectorAll('#columnasGrid input[type="checkbox"]');
    const columnas = [];
    checkboxes.forEach(cb => { if (cb.checked) columnas.push(cb.value); });
    fetch('/clientes/configuracion', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ columnas_visibles: columnas })
    })
    .then(r => r.json())
    .then(data => {
        if (data.success) {
            showToast('Columnas guardadas', 'La tabla se actualizará al recargar', 'success');
            setTimeout(() => window.location.reload(), 800);
        } else {
            showToast('Error', data.error || 'Error al guardar columnas', 'error');
        }
    })
    .catch(() => showToast('Error', 'Error de conexión', 'error'));
}

// ============================================================
// COLORES Y NOMBRES
// ============================================================
function guardarColoresNombres() {
    const colores = {
        black:    document.getElementById('colorBlack').value,
        golden:   document.getElementById('colorGolden').value,
        standard: document.getElementById('colorStandard').value
    };
    const nombres = {
        black:    document.getElementById('nombreBlack').value.trim() || 'Black',
        golden:   document.getElementById('nombreGolden').value.trim() || 'Golden',
        standard: document.getElementById('nombreStandard').value.trim() || 'Standard'
    };
    fetch('/clientes/configuracion', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ colores: colores, nombres: nombres })
    })
    .then(r => r.json())
    .then(data => {
        if (data.success) {
            showToast('Colores guardados', 'Los cambios se aplicarán al recargar', 'success');
            setTimeout(() => window.location.reload(), 800);
        } else {
            showToast('Error', data.error || 'Error al guardar colores', 'error');
        }
    })
    .catch(() => showToast('Error', 'Error de conexión', 'error'));
}

// ============================================================
// DASHBOARD CONFIG
// ============================================================
function guardarDashboardConfig() {
    const config = {
        graficos: {
            nuevos_clientes: document.getElementById('toggleGraficoNuevos').checked,
            niveles: document.getElementById('toggleGraficoNiveles').checked,
            tipo_nuevos: document.getElementById('tipoGraficoNuevos').value,
            tipo_niveles: document.getElementById('tipoGraficoNiveles').value
        },
        widgets: {
            nuevos_mes: document.getElementById('toggleWidgetNuevosMes').checked,
            retencion: document.getElementById('toggleWidgetRetencion').checked,
            top_clientes: document.getElementById('toggleWidgetTopClientes').checked,
            recientes: document.getElementById('toggleWidgetRecientes').checked
        },
        colores: {
            grafico_nuevos: document.getElementById('colorGraficoNuevos').value,
            grafico_niveles: [
                document.getElementById('colorBlack').value,
                document.getElementById('colorGolden').value,
                document.getElementById('colorStandard').value
            ]
        },
        estilo: {
            altura_graficos: parseInt(document.getElementById('alturaGraficos').value) || 80,
            mostrar_leyenda_niveles: true,
            mostrar_etiquetas: true
        }
    };
    fetch('/clientes/configuracion', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ dashboard_config: config })
    })
    .then(r => r.json())
    .then(data => {
        if (data.success) {
            showToast('Dashboard guardado', 'Los cambios se aplicarán al recargar', 'success');
            setTimeout(() => window.location.reload(), 800);
        } else {
            showToast('Error', data.error || 'Error al guardar dashboard', 'error');
        }
    })
    .catch(() => showToast('Error', 'Error de conexión', 'error'));
}

// ============================================================
// MODALES
// ============================================================
document.addEventListener('DOMContentLoaded', function() {
    const modal = document.getElementById('modalNiveles');
    if (modal) {
        modal.addEventListener('click', function(e) {
            if (e.target === this) modal.classList.remove('active');
        });
    }

    // Custom selects del dashboard
    initCustomSelect(document.getElementById('tipoGraficoNuevos'));
    initCustomSelect(document.getElementById('tipoGraficoNiveles'));
});

document.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') {
        document.querySelectorAll('.cli-admin-modal-overlay.active').forEach(el => el.classList.remove('active'));
    }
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

/* ============================================================
   INVENTARIO · FORM PRODUCTO
   Funcionamiento de: formulario de crear y editar producto de inventario (categoría, atributos personalizados, formato rollo/hoja y selectores con buscador)
   Plantilla: modulos/inventario/templates/form_producto.html
   ============================================================ */
const datosFormProducto = JSON.parse(document.getElementById('datos-form-producto').textContent);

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
// BREADCRUMB DE CATEGORÍA
// ============================================================
function actualizarBreadcrumb() {
    const select = document.getElementById('categoria_id');
    const breadcrumb = document.getElementById('categoriaBreadcrumb');
    if (!select || !breadcrumb) return;
    const opt = select.options[select.selectedIndex];
    if (!opt || !opt.value) { breadcrumb.innerHTML = ''; return; }
    const level = parseInt(opt.dataset.level || '0');
    const nombre = opt.dataset.nombrePuro || opt.text;
    breadcrumb.innerHTML = `<span class="crumb ${level === 0 ? 'crumb-root' : ''}">${nombre}</span>`;
}

// ============================================================
// ===== FASE 2: aplicarFormato (GLOBAL) =====
// Decide qué campos mostrar según formato (rollo/hoja) + si la
// categoría es material de impresión. La llaman cargarAtributos()
// y el listener del selector #formato.
// ============================================================
function aplicarFormato() {
    const formatoSelect = document.getElementById('formato');
    if (!formatoSelect) return;
    const esHoja  = formatoSelect.value === 'hoja';
    const esMatImp = !!window.__esMaterialImpresion;

    const camposHoja  = document.getElementById('campos-hoja');
    const camposRollo = document.getElementById('campos_rollo');
    const stockMetros = document.getElementById('stock_metros_group');
    const largoInput  = document.getElementById('largo_rollo');

    if (camposHoja)  camposHoja.style.display  = esHoja ? 'block' : 'none';
    const mostrarRollo = !esHoja && esMatImp;
    if (camposRollo) camposRollo.style.display = mostrarRollo ? 'block' : 'none';
    if (stockMetros) stockMetros.style.display = mostrarRollo ? 'block' : 'none';
    if (largoInput)  largoInput.required = mostrarRollo;
}
// ===== FIN FASE 2 =====

// ============================================================
// CARGAR ATRIBUTOS DINÁMICOS
// ============================================================
function cargarAtributos() {
    const catId = document.getElementById('categoria_id').value;
    const container = document.getElementById('atributos_dinamicos');
    const materialGroup = document.getElementById('material_impresion_group');
    const grupoInfo = document.getElementById('grupoInfo');
    const grupoInfoText = document.getElementById('grupoInfoText');

    container.innerHTML = '';
    materialGroup.classList.remove('visible');
    grupoInfo.classList.remove('visible');
    grupoInfoText.innerHTML = '';
    // Mientras carga, ocultar campos de rollo/hoja
    window.__esMaterialImpresion = false;
    aplicarFormato();

    if (!catId) return;

    fetch(`/inventario/api/atributos-por-categoria/${catId}`)
        .then(response => response.json())
        .then(data => {
            const atributos = data.atributos || [];
            const esMaterialImpresion = data.es_material_impresion || false;
            const grupoOrigen = data.grupo_origen;
            const grupoCategoria = data.grupo_categoria;

            if (grupoOrigen && grupoCategoria) {
                grupoInfoText.innerHTML = `Los atributos provienen del grupo <strong>"${grupoOrigen}"</strong> heredado de la categoría <strong>${grupoCategoria}</strong>.`;
                grupoInfo.classList.add('visible');
            }

            // El checkbox "es material de impresión" se muestra según la categoría
            if (esMaterialImpresion) {
                materialGroup.classList.add('visible');
            } else {
                materialGroup.classList.remove('visible');
            }

            // Guardar el flag y dejar que aplicarFormato() decida qué campos mostrar
            window.__esMaterialImpresion = esMaterialImpresion;
            aplicarFormato();

            // Consumible hereda de la categoría si el usuario no lo tocó
            const consumibleCheckbox = document.getElementById('es_consumible');
            if (consumibleCheckbox && data.es_consumible && !consumibleCheckbox.dataset.userTouched) {
                consumibleCheckbox.checked = true;
            }

            const atributosFiltrados = atributos.filter(a => a.nombre !== 'ancho' && a.nombre !== 'largo');

            if (atributosFiltrados.length === 0) {
                container.innerHTML = '';
            } else {
                let html = '<h5 style="font-family:Inter,sans-serif;font-size:14px;font-weight:700;margin:0 0 12px 0;color:#1c1c1e;">Atributos personalizados</h5>';
                atributosFiltrados.forEach(attr => {
                    let value = '';
                    // atributos_extra es null cuando el producto es nuevo
                    const extra = datosFormProducto.atributos_extra;
                    if (extra && extra[attr.nombre] !== undefined) {
                        value = extra[attr.nombre];
                    }

                    let input = '';
                    if (attr.tipo === 'texto') {
                        input = `<input type="text" name="attr_${attr.nombre}" value="${value}" ${attr.requerido ? 'required' : ''}>`;
                    } else if (attr.tipo === 'numero') {
                        input = `<input type="number" step="any" name="attr_${attr.nombre}" value="${value}" ${attr.requerido ? 'required' : ''}>`;
                    } else if (attr.tipo === 'fecha') {
                        input = `<input type="date" name="attr_${attr.nombre}" value="${value}" ${attr.requerido ? 'required' : ''}>`;
                    } else if (attr.tipo === 'seleccion') {
                        const opts = attr.opciones ? attr.opciones : [];
                        let optHtml = opts.map(o => `<option value="${o.trim()}" ${value === o.trim() ? 'selected' : ''}>${o.trim()}</option>`).join('');
                        input = `<select name="attr_${attr.nombre}" ${attr.requerido ? 'required' : ''}>
                            <option value="">Seleccionar...</option>
                            ${optHtml}
                        </select>`;
                    } else if (attr.tipo === 'booleano') {
                        const checked = (value === '1' || value === true) ? 'checked' : '';
                        input = `<div class="inv-checkbox-grid">
                            <label><input type="checkbox" name="attr_${attr.nombre}" value="1" ${checked}> Sí</label>
                        </div>`;
                    }
                    html += `<div class="inv-form-group">
                        <label>${attr.etiqueta} ${attr.requerido ? '*' : ''}</label>
                        ${input}
                    </div>`;
                });
                container.innerHTML = html;
                setTimeout(() => initAllCustomSelects(container), 50);
            }

            calcularMetros();
        })
        .catch(error => {
            console.error('Error al cargar atributos:', error);
            container.innerHTML = '<p style="color:#dc2626;font-size:13px;">Error al cargar atributos.</p>';
        });
}

function calcularMetros() {
    const stock = parseFloat(document.getElementById('stock_unidades').value) || 0;
    const largo = parseFloat(document.getElementById('largo_rollo').value) || 0;
    const metros = stock * largo;
    const campoMetros = document.getElementById('stock_metros');
    if (campoMetros) campoMetros.value = metros.toFixed(2);
    const stockMostrar = document.getElementById('stock_mostrar');
    const largoMostrar = document.getElementById('largo_mostrar');
    const calculoMetros = document.getElementById('calculo_metros');
    if (stockMostrar) stockMostrar.textContent = stock;
    if (largoMostrar) largoMostrar.textContent = largo;
    if (calculoMetros) calculoMetros.textContent = metros.toFixed(2);
}

// ============================================================
// INIT
// ============================================================
document.addEventListener('DOMContentLoaded', function() {
    initAllCustomSelects();

    const catSelect = document.getElementById('categoria_id');
    if (catSelect) {
        catSelect.addEventListener('change', function() {
            actualizarBreadcrumb();
            cargarAtributos();
        });
    }

    actualizarBreadcrumb();
    if (catSelect && catSelect.value) {
        cargarAtributos();
    }

    const stockInput = document.getElementById('stock_unidades');
    const largoInput = document.getElementById('largo_rollo');
    if (stockInput) {
        stockInput.addEventListener('input', calcularMetros);
        stockInput.addEventListener('change', calcularMetros);
    }
    if (largoInput) {
        largoInput.addEventListener('input', calcularMetros);
        largoInput.addEventListener('change', calcularMetros);
    }

    // ===== FASE 2: listener del selector de formato =====
    const formatoSelect = document.getElementById('formato');
    if (formatoSelect) {
        formatoSelect.addEventListener('change', aplicarFormato);
    }

    calcularMetros();
    aplicarFormato();
});

// Marcar el checkbox como "tocado por el usuario" si lo cambia a mano
const consumibleEl = document.getElementById('es_consumible');
if (consumibleEl) {
    consumibleEl.addEventListener('change', function() {
        this.dataset.userTouched = '1';
    });
}

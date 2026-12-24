    // ============================================================
    // CUSTOM SELECT — versión workflow (sin búsqueda por defecto)
    // Reutiliza el patrón de inventario pero sin search input.
    // Los selects del workflow tienen ≤4 opciones.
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
            if (!opt || !opt.value) {
                valueEl.textContent = opt ? opt.textContent : '';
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
            const menuH = Math.min(300, menu.scrollHeight || 150);
            const spaceBelow = window.innerHeight - rect.bottom;
            menu.style.left = rect.left + 'px';
            menu.style.width = Math.max(rect.width, 160) + 'px';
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

        // Navegación con teclado desde el trigger
        trigger.addEventListener('keydown', (e) => {
            if (e.key === 'ArrowDown') {
                e.preventDefault();
                if (!wrap.classList.contains('open')) open();
                else moveHighlight(1);
            } else if (e.key === 'ArrowUp') {
                e.preventDefault();
                if (!wrap.classList.contains('open')) open();
                else moveHighlight(-1);
            } else if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                if (wrap.classList.contains('open')) selectHighlighted();
                else open();
            } else if (e.key === 'Escape') {
                if (wrap.classList.contains('open')) { e.preventDefault(); close(); }
            }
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

    // ============================================================
    // CONFIGURACIÓN
    // ============================================================
    const POLLING_INTERVAL = 10000;
    const ZOOM_STORAGE_KEY = 'workflow_mapa_zoom';


    // ============================================================
    // COLORES Y MAPEO DE ICONOS
    // ============================================================
    const COLORES = {
        'pendiente': '#f59e0b',
        'por-preparar': '#f97316',
        'preparados': '#3b82f6',
        'imprimir-hoy': '#dc2626',
        'impreso-corte': '#8b5cf6',
        'produccion': '#f472b6',
        'listo': '#10b981',
        'entregados': '#f59e0b'
    };

    // Iconos del mapa: SVG Feather inline via data URI.
    // Los nombres fa-* vienen de la config del admin (workflow_admin).
    const ICON_PATHS = {
        'fa-clock': [
            { type: 'circle',   attrs: { cx: 12, cy: 12, r: 10 } },
            { type: 'polyline', attrs: { points: '12 6 12 12 16 14' } }
        ],
        'fa-tools': [
            { type: 'path', attrs: { d: 'M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z' } }
        ],
        'fa-check-circle': [
            { type: 'path',     attrs: { d: 'M22 11.08V12a10 10 0 1 1-5.93-9.14' } },
            { type: 'polyline', attrs: { points: '22 4 12 14.01 9 11.01' } }
        ],
        'fa-print': [
            { type: 'polyline', attrs: { points: '6 9 6 2 18 2 18 9' } },
            { type: 'path',     attrs: { d: 'M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2' } },
            { type: 'rect',     attrs: { x: 6, y: 14, width: 12, height: 8 } }
        ],
        'fa-cut': [
            { type: 'circle', attrs: { cx: 6, cy: 6, r: 3 } },
            { type: 'circle', attrs: { cx: 6, cy: 18, r: 3 } },
            { type: 'line',   attrs: { x1: 20, y1: 4, x2: 8.12, y2: 15.88 } },
            { type: 'line',   attrs: { x1: 14.47, y1: 14.48, x2: 20, y2: 20 } },
            { type: 'line',   attrs: { x1: 8.12, y1: 8.12, x2: 12, y2: 12 } }
        ],
        'fa-industry': [
            { type: 'rect', attrs: { x: 2, y: 7, width: 20, height: 14, rx: 2, ry: 2 } },
            { type: 'path', attrs: { d: 'M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16' } }
        ],
        'fa-box': [
            { type: 'line',     attrs: { x1: 16.5, y1: 9.4, x2: 7.5, y2: 4.21 } },
            { type: 'path',     attrs: { d: 'M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z' } },
            { type: 'polyline', attrs: { points: '3.27 6.96 12 12.01 20.73 6.96' } },
            { type: 'line',     attrs: { x1: 12, y1: 22.08, x2: 12, y2: 12 } }
        ],
        'fa-truck': [
            { type: 'rect',    attrs: { x: 1, y: 3, width: 15, height: 13 } },
            { type: 'polygon', attrs: { points: '16 8 20 8 23 11 23 16 16 16 16 8' } },
            { type: 'circle',  attrs: { cx: 5.5, cy: 18.5, r: 2.5 } },
            { type: 'circle',  attrs: { cx: 18.5, cy: 18.5, r: 2.5 } }
        ]
    };
    const ICON_FALLBACK = [
        { type: 'circle', attrs: { cx: 12, cy: 12, r: 10 } },
        { type: 'path',   attrs: { d: 'M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3' } },
        { type: 'line',   attrs: { x1: 12, y1: 17, x2: 12.01, y2: 17 } }
    ];

    function buildFeatherDataUri(iconName, color) {
        const shapes = ICON_PATHS[iconName] || ICON_FALLBACK;
        const inner = shapes.map(s => {
            const attrs = Object.entries(s.attrs).map(([k, v]) => `${k}="${v}"`).join(' ');
            return `<${s.type} ${attrs}/>`;
        }).join('');
        const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="${color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${inner}</svg>`;
        return 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
    }

    function appendFeatherIcon(parent, iconName, size, color, centerX, centerY) {
        const uri = buildFeatherDataUri(iconName, color);
        return parent.append('image')
            .attr('x', centerX - size / 2)
            .attr('y', centerY - size / 2)
            .attr('width', size)
            .attr('height', size)
            .attr('href', uri)
            .attr('xlink:href', uri)
            .attr('preserveAspectRatio', 'xMidYMid meet')
            .style('pointer-events', 'none');
    }

    // ============================================================
    // ICONOS SVG (Feather) reutilizables
    // ============================================================
    const SVG = {
        history: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="1 4 1 10 7 10"></polyline><path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"></path></svg>',
        barChart: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="20" x2="12" y2="10"></line><line x1="18" y1="20" x2="18" y2="4"></line><line x1="6" y1="20" x2="6" y2="16"></line></svg>',
        arrowRight: '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="5" y1="12" x2="19" y2="12"></line><polyline points="12 5 19 12 12 19"></polyline></svg>',
        user: '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path><circle cx="12" cy="7" r="4"></circle></svg>',
        edit: '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"></path><path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"></path></svg>',
        eye: '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"></path><circle cx="12" cy="12" r="3"></circle></svg>',
        trash: '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path></svg>',
        whatsapp: '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"></path></svg>',
        check: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg>',
        clock: '<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><polyline points="12 6 12 12 16 14"></polyline></svg>'
    };


    // ============================================================
    // ESTADO
    // ============================================================
    let columnaFiltroActiva = null;
    let wlFiltro = 'all';

    // ---- Toggle desplegable de líneas en tarjetas del Kanban ----
    document.addEventListener('click', function(e) {
        const t = e.target.closest('.wl-toggle');
        if (!t) return;
        e.stopPropagation();
        const prog = t.closest('.wl-prog');
        const lines = prog ? prog.querySelector('.wl-lines') : null;
        if (!lines) return;
        const open = lines.classList.toggle('open');
        t.textContent = open ? 'líneas ▴' : 'líneas ▾';
    });

    // ============================================================
    // WORKFLOW POR LÍNEAS (Parte 35)
    // ============================================================
    window.wlCiclar = function(archivoId, btn, ordenId) {
        const ciclo = {'pendiente': 'en-proceso', 'en-proceso': 'listo', 'listo': 'pendiente'};
        const actual = btn.classList.contains('s-listo') ? 'listo'
                     : btn.classList.contains('s-en-proceso') ? 'en-proceso' : 'pendiente';
        const nuevo = ciclo[actual];
        fetch('/ordenes/linea/' + archivoId + '/estado', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({estado: nuevo})
        })
        .then(r => r.json())
        .then(data => {
            if (!data.ok) { mostrarToast(data.error || 'Error', 'error'); return; }
            const orden = ordenesCache.find(o => o.id === ordenId);
            if (orden) {
                const linea = (orden.lineas || []).find(l => l.id === archivoId);
                if (linea) linea.estado = nuevo;
                if (data.progreso) orden.progreso = data.progreso;
            }
            renderizarKanban();
            mostrarToast(nuevo === 'listo' ? '✓ Línea lista' : 'Estado: ' + nuevo, 'success');
        })
        .catch(() => mostrarToast('Error de conexión', 'error'));
    };
    let ordenesCache = [];
    let chartInstance = null;
    let pollingInterval = null;
    let isRendering = false;
    let columnasPermitidasIds = columnasPermitidas;

    let currentRankdir = 'LR';
    let zoomState = { k: 1, x: 0, y: 0 };
    let zoomGroupSelection = null;
    let svgSelection = null;
    let mapWidth = 0, mapHeight = 0;
    let zoomControlsInitialized = false;

    // ============================================================
    // UTILIDADES
    // ============================================================
    function timeSince(timestamp) {
        if (!timestamp) return '—';
        const diff = Date.now() - new Date(timestamp).getTime();
        const mins = Math.floor(diff / 60000);
        if (mins < 1) return '<1m';
        if (mins < 60) return mins + 'm';
        const hours = Math.floor(mins / 60);
        if (hours < 24) return hours + 'h';
        const days = Math.floor(hours / 24);
        return days + 'd';
    }

    // Función para calcular el tiempo exacto dentro de cada columna
    function calcularTiemposPorColumna(orden) {
        const res = {};
        columnasInfo.forEach(c => res[c.id] = 0);
        
        const historial = orden.historial || [];
        const hist = [...historial].sort((a,b) => {
            const fA = new Date(a.fecha || a.timestamp || 0).getTime();
            const fB = new Date(b.fecha || b.timestamp || 0).getTime();
            return fA - fB;
        });

        let tInicio = orden.created_at ? new Date(orden.created_at).getTime() : Date.now();
        let colActual = 'pendiente'; 

        for (let i = 0; i < hist.length; i++) {
            const ev = hist[i];
            const tEv = new Date(ev.fecha || ev.timestamp || Date.now()).getTime();
            
            if (tEv > tInicio) {
                if (res[colActual] === undefined) res[colActual] = 0;
                res[colActual] += (tEv - tInicio);
            }

            if (ev.columna && res[ev.columna] !== undefined) {
                colActual = ev.columna;
            }
            tInicio = tEv;
        }

        const tAhora = Date.now();
        if (tAhora > tInicio) {
            if (res[colActual] === undefined) res[colActual] = 0;
            res[colActual] += (tAhora - tInicio);
        }

        return res;
    }

    // Función auxiliar para formatear los milisegundos a texto legible (ej. "2h 15m")
    function formatearTiempo(ms) {
        if (ms <= 0) return '—';
        const totalMins = Math.floor(ms / 60000);
        if (totalMins < 1) return '<1m';
        if (totalMins < 60) return totalMins + 'm';
        const totalHours = Math.floor(totalMins / 60);
        if (totalHours < 24) return totalHours + 'h ' + (totalMins % 60) + 'm';
        const totalDays = Math.floor(totalHours / 24);
        return totalDays + 'd ' + (totalHours % 24) + 'h';
    }

    function obtenerOrden(id) {
        return ordenesCache.find(o => o.id === id);
    }

    function obtenerSiguienteColumna(orden) {
        const tipo = orden.tipo_proyecto || orden.ruta || 'grafica';
        const rutaArray = RUTAS[tipo] || RUTAS.grafica;
        const idx = rutaArray.indexOf(orden.column);
        if (idx === -1 || idx === rutaArray.length - 1) {
            return null;
        }
        return rutaArray[idx + 1];
    }

    function esSiguienteColumna(orden, columna) {
        const sig = obtenerSiguienteColumna(orden);
        return sig === columna;
    }

    function mostrarToast(mensaje, tipo = '') {
        const toast = document.getElementById('toast');
        let icono = '';
        if (tipo === 'success') icono = SVG.check;
        else if (tipo === 'error') icono = '';
        else if (tipo === 'info') icono = '';
        toast.innerHTML = icono + mensaje;
        toast.className = 'toast ' + tipo;
        toast.classList.add('show');
        clearTimeout(toast._timeout);
        toast._timeout = setTimeout(() => toast.classList.remove('show'), 6000);
    }

    // ============================================================
    // MODAL DE ERROR
    // ============================================================
    function mostrarError(mensaje) {
        document.getElementById('errorMensaje').textContent = mensaje;
        document.getElementById('modalError').classList.add('active');
    }
    function cerrarModalError() {
        document.getElementById('modalError').classList.remove('active');
    }
    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') cerrarModalError();
    });
    document.getElementById('modalError').addEventListener('click', function(e) {
        if (e.target === this) cerrarModalError();
    });

    // ============================================================
    // ACCIONES GLOBALES
    // ============================================================
    window.enviarWhatsApp = function(id) {
        fetch('/ordenes/detalle_json/' + id)
            .then(r => r.json())
            .then(data => {
                const telefono = data.telefono_cliente || '';
                const mensaje = encodeURIComponent(
                    `📄 *Orden ${data.numero}*\n` +
                    `Cliente: ${data.cliente}\n` +
                    `Prioridad: ${data.prioridad}\n` +
                    `Tipo: ${data.tipo || 'otros'}\n` +
                    `Descripción: ${data.descripcion || 'Sin descripción'}\n` +
                    `📎 Adjuntamos PDF en breve.`
                );
                let url = 'https://api.whatsapp.com/send?text=' + mensaje;
                if (telefono) {
                    const numLimpio = telefono.replace(/[\s\-\(\)\+]/g, '');
                    if (numLimpio.startsWith('53')) {
                        url = 'https://wa.me/' + numLimpio + '?text=' + mensaje;
                    } else {
                        url = 'https://wa.me/53' + numLimpio + '?text=' + mensaje;
                    }
                }
                window.open(url, '_blank');
            })
            .catch(() => mostrarToast('Error al obtener datos para WhatsApp', 'error'));
    };

    window.irCliente = function(clienteId) {
        if (!puedeVerCliente) {
            mostrarToast('No tienes permiso para ver clientes', 'error');
            return;
        }
        if (clienteId) {
            window.location.href = '/clientes/detalle/' + clienteId;
        } else {
            mostrarToast('Cliente no identificado', 'error');
        }
    };

    window.eliminarOrden = function(id) {
        if (!confirm('¿Eliminar esta orden permanentemente?')) return;
        fetch('/workflow/eliminar/' + id, { method: 'POST' })
            .then(r => r.json())
            .then(data => {
                if (data.success) {
                    mostrarToast('Orden eliminada', 'success');
                    location.reload();
                } else {
                    mostrarToast('Error: ' + (data.error || 'No autorizado'), 'error');
                }
            })
            .catch(() => mostrarToast('Error de conexión', 'error'));
    };

    // ============================================================
    // MOVER ORDEN
    // ============================================================
    function moverOrden(id, nuevaColumna) {
        const orden = obtenerOrden(id);
        if (!orden) {
            mostrarToast('Orden no encontrada', 'error');
            return;
        }

        // Validar que la columna destino esté en la ruta del tipo de proyecto
        const tipo = orden.tipo_proyecto || orden.ruta || 'grafica';
        const rutaArray = RUTAS[tipo] || RUTAS.grafica;
        if (!rutaArray.includes(nuevaColumna)) {
            mostrarError(`⚠️ La columna "${nuevaColumna}" no está en la ruta de tipo "${TIPO_LABELS[tipo] || tipo}".`);
            return;
        }
        // No permitir mover a la misma columna
        if (nuevaColumna === orden.column) {
            mostrarToast('La orden ya está en esa columna', 'info');
            return;
        }

        const btn = document.querySelector(`.btn-hecho[data-id="${id}"]`);
        if (btn) { btn.disabled = true; btn.textContent = 'Moviendo...'; }

        fetch('/workflow/mover/' + id, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ columna: nuevaColumna })
        })
        .then(async response => {
            const text = await response.text();
            let data;
            try {
                data = JSON.parse(text);
            } catch (e) {
                throw new Error('El servidor devolvió una respuesta inválida. Contacta al administrador.');
            }
            if (!response.ok) {
                throw new Error(data.error || 'Error desconocido');
            }
            return data;
        })
        .then(data => {
            if (data && data.success) {
                mostrarToast((data.mensaje || 'Movida'), 'success');

                const ordenLocal = ordenesCache.find(o => o.id === id);
                if (ordenLocal) {
                    ordenLocal.column = nuevaColumna;
                    if (nuevaColumna === 'entregados') {
                        ordenLocal.fecha_entregado = new Date().toISOString();
                    } else {
                        ordenLocal.fecha_entregado = null;
                    }
                    // ===== Parte 35: sincronizar progreso de líneas en tiempo real =====
                    if (data.progreso) {
                        ordenLocal.progreso = data.progreso;
                        if (nuevaColumna === 'listo' || nuevaColumna === 'entregados') {
                            (ordenLocal.lineas || []).forEach(l => { l.estado = 'listo'; });
                        }
                    }
                    // ====================================================================
                    ordenLocal.historial = ordenLocal.historial || [];
                    ordenLocal.historial.push({
                        columna: nuevaColumna,
                        fecha: new Date().toISOString(),
                        mensaje: `Movida a ${nuevaColumna}`
                    });
                    ordenesCache = ordenesCache.map(o => o.id === id ? ordenLocal : o);
                }

                renderizarKanban();
                renderizarHistorial();

                setTimeout(() => {
                    actualizarDashboardCompleto();
                }, 300);
            } else {
                mostrarToast((data.mensaje || 'Error inesperado'), 'error');
            }
        })
        .catch(err => {
            console.error('❌ Error al mover orden:', err);
            mostrarToast((err.message || 'Error de conexión'), 'error');
        })
        .finally(() => {
            if (btn) { btn.disabled = false; btn.textContent = 'Hecho →'; }
        });
    }

    // ============================================================
    // MAPA — configuración
    // ============================================================
    function getMapConfig() {
        const isMobile = window.innerWidth < 768;
        const isPortrait = window.innerHeight > window.innerWidth;
        let rankdir = 'LR';
        let nodeWidth = 60;
        let nodeHeight = 45;
        let margin = 15;
        let nodesep = 35;
        let ranksep = 45;

        if (isMobile) {
            if (isPortrait) {
                rankdir = 'TB';
                nodeWidth = 75;
                nodeHeight = 60;
                margin = 12;
                nodesep = 40;
                ranksep = 45;
            } else {
                rankdir = 'LR';
                nodeWidth = 70;
                nodeHeight = 55;
                margin = 12;
                nodesep = 35;
                ranksep = 45;
            }
        }

        return { rankdir, nodeWidth, nodeHeight, margin, nodesep, ranksep, isMobile, isPortrait };
    }

    function aplicarZoom() {
        if (!zoomGroupSelection) return;
        const { k, x, y } = zoomState;
        zoomGroupSelection.attr('transform', `translate(${x}, ${y}) scale(${k})`);
        try {
            const data = { rankdir: currentRankdir, k, x, y };
            localStorage.setItem(ZOOM_STORAGE_KEY + '_' + currentRankdir, JSON.stringify(data));
        } catch (e) {}
    }

    function restaurarZoom() {
        try {
            const stored = localStorage.getItem(ZOOM_STORAGE_KEY + '_' + currentRankdir);
            if (stored) {
                const data = JSON.parse(stored);
                if (data.rankdir === currentRankdir) {
                    zoomState.k = data.k || 1;
                    zoomState.x = data.x || 0;
                    zoomState.y = data.y || 0;
                    zoomState.k = Math.min(3, Math.max(0.5, zoomState.k));
                    aplicarZoom();
                    return true;
                }
            }
        } catch (e) {}
        return false;
    }

    // ============================================================
    // IR A TAREAS CON FILTRO
    // ============================================================
    function irATareasConFiltro(columnaId) {
        if (columnaFiltroActiva === columnaId) {
            columnaFiltroActiva = null;
        } else {
            columnaFiltroActiva = columnaId;
        }

        const isMobile = window.innerWidth < 768;
        if (isMobile && columnaFiltroActiva) {
            localStorage.setItem('workflow_columna_activa_mobile', columnaFiltroActiva);
        }

        const tabBtn = document.querySelector('.tab-btn[data-tab="tareas"]');
        const isActive = tabBtn && tabBtn.classList.contains('active');
        if (!isActive) {
            if (tabBtn) tabBtn.click();
        } else {
            renderizarKanban();
        }

        if (svgSelection) {
            svgSelection.selectAll('.node').classed('filtro-activo', function() {
                return d3.select(this).attr('data-id') === columnaFiltroActiva;
            });
        }

        const indicator = document.getElementById('filterIndicator');
        if (indicator) indicator.classList.remove('active');
    }

    // ============================================================
    // RENDERIZAR MAPA
    // ============================================================
    function renderizarMapa(columnCounts) {
        const svg = d3.select('#mapaSvg');
        svg.selectAll('*').remove();

        if (!columnCounts) {
            svg.append('text')
                .attr('x', '50%')
                .attr('y', '50%')
                .attr('text-anchor', 'middle')
                .style('font-family', 'Inter, sans-serif')
                .style('font-size', '16px')
                .style('fill', '#8e8e93')
                .text('No hay datos');
            return;
        }

        const config = getMapConfig();
        const { rankdir, nodeWidth, nodeHeight, margin, nodesep, ranksep, isMobile, isPortrait } = config;
        currentRankdir = rankdir;

        const nodes = columnasInfo.map(c => ({
            id: c.id,
            label: c.nombre + '\n(' + (columnCounts[c.id] || 0) + ')',
            width: nodeWidth,
            height: nodeHeight,
            color: COLORES[c.id] || '#a8854f',
            icono: c.icono
        }));

        const edgeSet = new Set();
        Object.values(RUTAS).forEach(r => {
            for (let i = 0; i < r.length - 1; i++) {
                edgeSet.add(`${r[i]}→${r[i+1]}`);
            }
        });
        edgeSet.add('preparados→imprimir-hoy');
        edgeSet.add('preparados→produccion');
        edgeSet.add('impreso-corte→listo');
        edgeSet.add('produccion→listo');

        const edges = Array.from(edgeSet).map(e => {
            const [from, to] = e.split('→');
            return { from, to };
        });

        const g = new dagre.graphlib.Graph();
        g.setGraph({ rankdir: rankdir, nodesep: nodesep, ranksep: ranksep, marginx: margin, marginy: margin });
        g.setDefaultEdgeLabel(() => ({}));

        nodes.forEach(n => {
            g.setNode(n.id, { label: n.label, width: n.width, height: n.height });
        });
        edges.forEach(e => {
            g.setEdge(e.from, e.to);
        });

        dagre.layout(g);

        const graphWidth = g.graph().width || 800;
        const graphHeight = g.graph().height || 400;
        const width = graphWidth + margin * 2;
        const height = graphHeight + margin * 2;
        mapWidth = width;
        mapHeight = height;

        svg.attr('viewBox', `0 0 ${width} ${height}`)
            .attr('width', '100%')
            .attr('height', '100%')
            .style('overflow', 'hidden')
            .attr('preserveAspectRatio', 'xMidYMid meet');

        svg.append('rect')
            .attr('width', width)
            .attr('height', height)
            .attr('fill', '#fafaf9')
            .attr('rx', 8);

        const zoomGroup = svg.append('g').attr('class', 'zoom-group');
        zoomGroupSelection = zoomGroup;

        const edgeGroup = zoomGroup.append('g').attr('class', 'edges');
        g.edges().forEach(e => {
            const edge = g.edge(e);
            const points = edge.points;
            if (points && points.length > 1) {
                const line = d3.line()
                    .x(d => d.x + margin)
                    .y(d => d.y + margin)
                    .curve(d3.curveBasis);
                edgeGroup.append('path')
                    .attr('d', line(points))
                    .attr('class', 'edgePath')
                    .style('fill', 'none')
                    .style('stroke', '#8e8e93')
                    .style('stroke-width', '2px')
                    .style('stroke-dasharray', '4 3')
                    .style('opacity', 0.6);
            }
        });

        const nodeGroup = zoomGroup.append('g').attr('class', 'nodes');
        g.nodes().forEach(id => {
            const node = g.node(id);
            if (!node) return;
            const nodeData = nodes.find(n => n.id === id);
            const color = nodeData?.color || '#a8854f';
            const iconName = nodeData?.icono || 'fa-circle';
            const count = columnCounts[id] || 0;

            const group = nodeGroup.append('g')
                .attr('transform', `translate(${node.x + margin}, ${node.y + margin})`)
                .attr('class', 'node')
                .attr('data-id', id)
                .style('cursor', 'pointer');

            const innerGroup = group.append('g').attr('class', 'node-inner');

            innerGroup.append('rect')
                .attr('x', -node.width / 2)
                .attr('y', -node.height / 2)
                .attr('width', node.width)
                .attr('height', node.height)
                .attr('rx', 18)
                .attr('ry', 18)
                .style('fill', color + '30')
                .style('stroke', color)
                .style('stroke-width', '2px');

            const countSize = isMobile ? '14px' : '11px';
            const countY = isMobile ? 14 : 10;

            // Icono SVG Feather inline (reemplaza el glifo FontAwesome anterior)
            const iconCenterY = isMobile ? -8 : -7;
            const iconSize = isMobile ? 22 : 18;
            appendFeatherIcon(innerGroup, iconName, iconSize, color, 0, iconCenterY);

            innerGroup.append('text')
                .attr('x', 0)
                .attr('y', countY)
                .attr('text-anchor', 'middle')
                .style('font-family', 'Montserrat, sans-serif')
                .style('font-weight', '700')
                .style('font-size', countSize)
                .style('fill', '#1c1c1e')
                .style('pointer-events', 'none')
                .text(count);

            group.on('mouseenter', function() {
                d3.select(this).select('.node-inner').classed('paused', true);
            });
            group.on('mouseleave', function() {
                d3.select(this).select('.node-inner').classed('paused', false);
            });

            group.on('click', function(event) {
                if (window._longPressDetected) {
                    window._longPressDetected = false;
                    return;
                }
                const id = d3.select(this).attr('data-id');
                irATareasConFiltro(id);
            });

            let longPressTimer = null;
            let isLongPress = false;

            group.on('touchstart', function(event) {
                const touch = event.touches[0];
                if (!touch) return;
                const target = this;
                isLongPress = false;
                window._longPressDetected = false;
                longPressTimer = setTimeout(() => {
                    isLongPress = true;
                    window._longPressDetected = true;
                    const id = d3.select(target).attr('data-id');
                    const col = columnasInfo.find(c => c.id === id);
                    if (col) {
                        const count = columnCounts[id] || 0;
                        const tooltip = document.getElementById('mapTooltip');
                        tooltip.innerHTML = `<strong>${col.nombre}</strong><br><span class="sub">${count} órdenes</span>`;
                        tooltip.style.display = 'block';
                        let left = touch.clientX - tooltip.offsetWidth / 2;
                        let top = touch.clientY - tooltip.offsetHeight - 20;
                        if (left < 10) left = 10;
                        if (left + tooltip.offsetWidth > window.innerWidth - 10) left = window.innerWidth - tooltip.offsetWidth - 10;
                        if (top < 10) top = touch.clientY + 20;
                        tooltip.style.left = left + 'px';
                        tooltip.style.top = top + 'px';
                    }
                }, 500);
            });

            group.on('touchmove', function() {
                if (longPressTimer) {
                    clearTimeout(longPressTimer);
                    longPressTimer = null;
                }
                document.getElementById('mapTooltip').style.display = 'none';
            });

            group.on('touchend', function(event) {
                if (longPressTimer) {
                    clearTimeout(longPressTimer);
                    longPressTimer = null;
                }
                document.getElementById('mapTooltip').style.display = 'none';
                if (isLongPress) {
                    event.preventDefault();
                    isLongPress = false;
                    window._longPressDetected = false;
                }
            });

            if (columnaFiltroActiva === id) {
                group.classed('filtro-activo', true);
            }
        });

        const leyendaDiv = document.getElementById('leyendaMapa');
        leyendaDiv.innerHTML = '';
        const leyendaSel = d3.select(leyendaDiv);

        columnasInfo.forEach(c => {
            const color = COLORES[c.id] || '#a8854f';
            const count = columnCounts[c.id] || 0;
            const item = leyendaSel.append('div')
                .attr('class', 'leyenda-item')
                .attr('data-id', c.id);

            item.append('span')
                .attr('class', 'color')
                .style('background', color);

            item.append('span')
                .attr('class', 'label')
                .text(c.nombre + ' (' + count + ')');

            item.on('mouseenter', function() {
                const id = d3.select(this).attr('data-id');
                svg.selectAll('.node')
                    .filter(function() { return d3.select(this).attr('data-id') === id; })
                    .classed('leyenda-hover', true);
            });
            item.on('mouseleave', function() {
                svg.selectAll('.node').classed('leyenda-hover', false);
            });

            item.on('click', function() {
                const id = d3.select(this).attr('data-id');
                irATareasConFiltro(id);
            });
        });

        const restored = restaurarZoom();
        if (!restored) {
            zoomState.k = 1;
            zoomState.x = 0;
            zoomState.y = 0;
            aplicarZoom();
        }

        svg.on('mousedown', function() {
            document.getElementById('mapTooltip').style.display = 'none';
        });
        svg.on('touchstart', function() {
            document.getElementById('mapTooltip').style.display = 'none';
        });

        svgSelection = svg;
    }

    // ============================================================
    // ACTUALIZAR DASHBOARD (BLINDADO CONTRA ERRORES)
    // ============================================================
    function actualizarDashboardCompleto() {
        if (isRendering) return;
        isRendering = true;

        document.getElementById('mapaLoading').classList.add('active');

        fetch('/workflow/dashboard-data')
            .then(r => {
                if (!r.ok) throw new Error('Error en la respuesta');
                return r.json();
            })
            .then(data => {
                try {
                    document.getElementById('kpiTotalActivas').textContent = data.total_activas;
                    document.getElementById('kpiPendientes').textContent = data.pendientes;
                    document.getElementById('kpiEnProceso').textContent = data.en_proceso;
                    document.getElementById('kpiListas').textContent = data.listas;
                    document.getElementById('kpiEntregadas').textContent = data.total_entregadas;
                    document.getElementById('totalActivasBadge').textContent = data.total_activas;
                    document.getElementById('totalEntregadasBadge').textContent = data.total_entregadas;

                    if (data.column_counts) {
                        renderizarMapa(data.column_counts);
                    }

                    if (chartInstance) {
                        chartInstance.data.datasets[0].data = data.chart_data;
                        chartInstance.update();
                    }

                    document.getElementById('lastUpdate').textContent = new Date().toLocaleTimeString('es-ES');
                    document.getElementById('pollingIcon').parentElement.style.color = '#10b981';
                } catch (e) {
                    console.error('Error actualizando el DOM del dashboard:', e);
                }
            })
            .catch(err => {
                console.error('❌ Error en actualizarDashboardCompleto:', err);
                document.getElementById('pollingIcon').parentElement.style.color = '#dc2626';
                document.getElementById('lastUpdate').textContent = 'error';
            })
            .finally(() => {
                document.getElementById('mapaLoading').classList.remove('active');
                setTimeout(() => { isRendering = false; }, 300);
            });
    }

    // ============================================================
    // RENDERIZAR KANBAN
    // ============================================================
    function limpiarCsSelects(contenedor) {
        if (!contenedor) return;
        contenedor.querySelectorAll('.cs-select-wrap').forEach(w => {
            if (w._csMenu) w._csMenu.remove();
        });
    }

    function renderizarKanban() {
        const board = document.getElementById('board');
        const mobileContainer = document.getElementById('kanbanMobileColumna');
        const mobileSelector = document.getElementById('kanbanMobileSelector');
        const isMobile = window.innerWidth < 768;

        limpiarCsSelects(board);
        limpiarCsSelects(mobileContainer);
        board.innerHTML = '';
        mobileContainer.innerHTML = '';
        mobileContainer.style.display = isMobile ? 'block' : 'none';
        mobileSelector.innerHTML = '';

        const filtros = obtenerFiltros();
        let filtradas = ordenesCache.filter(o => o.column !== 'entregados');

        if (filtros.search) {
            const s = filtros.search.toLowerCase();
            filtradas = filtradas.filter(o =>
                (o.order_num && o.order_num.toLowerCase().includes(s)) ||
                (o.client && o.client.nombre && o.client.nombre.toLowerCase().includes(s))
            );
        }
        if (filtros.prioridad) {
            filtradas = filtradas.filter(o => o.priority === filtros.prioridad);
        }
        if (filtros.ruta) {
            filtradas = filtradas.filter(o => o.ruta === filtros.ruta);
        }
        if (columnaFiltroActiva) {
            filtradas = filtradas.filter(o => o.column === columnaFiltroActiva);
        }
        if (wlFiltro !== 'all') {
            filtradas = filtradas.filter(o => {
                const p = (o.progreso || {pct: 0, total: 0});
                if (wlFiltro === 'pending') return p.pct === 0;
                if (wlFiltro === 'partial') return p.pct > 0 && p.pct < 100;
                if (wlFiltro === 'done') return p.total > 0 && p.pct === 100;
                return true;
            });
        }
        const entregadas = ordenesCache.filter(o => o.column === 'entregados');
        // El total ya sale en la cabecera: aquí solo se muestra si hay un filtro activo.
        const totalActivas = ordenesCache.length - entregadas.length;
        document.getElementById('resultCount').textContent = filtradas.length !== totalActivas ? `(${filtradas.length} de ${totalActivas} activas)` : '';

        const agrupadas = {};
        columnasInfo.filter(c => c.id !== 'entregados').forEach(c => agrupadas[c.id] = []);
        filtradas.forEach(o => {
            const col = o.column || 'pendiente';
            if (agrupadas[col]) agrupadas[col].push(o);
            else agrupadas['pendiente'].push(o);
        });

        if (isMobile) {
            const columnasAcceso = columnasPermitidasIds.length > 0 ? columnasPermitidasIds : columnasInfo.map(c => c.id);
            const columnasVisibles = columnasInfo.filter(c => columnasAcceso.includes(c.id) && c.id !== 'entregados');

            if (columnasVisibles.length === 0) {
                mobileContainer.innerHTML = '<p style="color:#8e8e93; text-align:center; padding:20px;">No tienes columnas disponibles.</p>';
                return;
            }

            let columnaActiva;
            if (columnaFiltroActiva && columnasVisibles.some(c => c.id === columnaFiltroActiva)) {
                columnaActiva = columnaFiltroActiva;
                localStorage.setItem('workflow_columna_activa_mobile', columnaActiva);
            } else {
                columnaActiva = localStorage.getItem('workflow_columna_activa_mobile') || columnasVisibles[0].id;
                if (!columnasVisibles.some(c => c.id === columnaActiva)) {
                    columnaActiva = columnasVisibles[0].id;
                }
            }

            columnasVisibles.forEach(colInfo => {
                const btn = document.createElement('button');
                btn.className = 'col-btn' + (colInfo.id === columnaActiva ? ' active' : '');
                btn.dataset.columna = colInfo.id;
                const count = agrupadas[colInfo.id] ? agrupadas[colInfo.id].length : 0;
                btn.innerHTML = `${colInfo.nombre} <span class="badge">${count}</span>`;
                btn.addEventListener('click', function(e) {
                    e.preventDefault();
                    const nueva = this.dataset.columna;
                    if (nueva !== columnaActiva) {
                        columnaActiva = nueva;
                        localStorage.setItem('workflow_columna_activa_mobile', nueva);
                        if (columnaFiltroActiva) {
                            columnaFiltroActiva = null;
                            if (svgSelection) {
                                svgSelection.selectAll('.node').classed('filtro-activo', false);
                            }
                        }
                        renderizarKanban();
                    }
                });
                mobileSelector.appendChild(btn);
            });

            const colInfo = columnasVisibles.find(c => c.id === columnaActiva);
            if (colInfo) {
                const div = document.createElement('div');
                div.className = `columna ${colInfo.id}`;
                div.dataset.columna = colInfo.id;
                const items = agrupadas[colInfo.id] || [];
                const ordenPrioridad = { 'critica': 0, 'urgente': 1, 'normal': 2 };
                items.sort((a, b) => (ordenPrioridad[a.priority] ?? 3) - (ordenPrioridad[b.priority] ?? 3));

                div.innerHTML = `
                    <div class="cabecera">
                        <span class="cabecera-title">${colInfo.nombre}</span>
                        <span class="contador">${items.length}</span>
                    </div>
                    <div class="card-list" data-columna="${colInfo.id}"></div>
                `;
                const list = div.querySelector('.card-list');
                items.forEach(orden => {
                    const card = crearTarjeta(orden);
                    list.appendChild(card);
                });

                mobileContainer.appendChild(div);

                new Sortable(list, {
                    group: 'kanban',
                    disabled: !puedeEditarWorkflow,
                    animation: 150,
                    easing: 'cubic-bezier(0.4, 0, 0.2, 1)',
                    delay: 300,
                    delayOnTouchOnly: true,
                    touchStartThreshold: 3,
                    filter: '.tarjeta-bloqueada',
                    onEnd: function(evt) {
                        const item = evt.item;
                        const ordenId = parseInt(item.dataset.id);
                        const nuevaColumna = evt.to.closest('.columna').dataset.columna;
                        if (ordenId && nuevaColumna) {
                            moverOrden(ordenId, nuevaColumna);
                        }
                    }
                });
            }
            initAllCustomSelects(mobileContainer);
            return;
        }

        columnasInfo.filter(c => c.id !== 'entregados').forEach(colInfo => {
            const div = document.createElement('div');
            div.className = `columna ${colInfo.id}`;
            div.dataset.columna = colInfo.id;
            const items = agrupadas[colInfo.id] || [];
            const ordenPrioridad = { 'critica': 0, 'urgente': 1, 'normal': 2 };
            items.sort((a, b) => (ordenPrioridad[a.priority] ?? 3) - (ordenPrioridad[b.priority] ?? 3));

            div.innerHTML = `
                <div class="cabecera">
                    <span class="cabecera-title">${colInfo.nombre}</span>
                    <span class="contador">${items.length}</span>
                </div>
                <div class="card-list" data-columna="${colInfo.id}"></div>
            `;
            const list = div.querySelector('.card-list');
            items.forEach(orden => {
                const card = crearTarjeta(orden);
                list.appendChild(card);
            });

            board.appendChild(div);
            new Sortable(list, {
                group: 'kanban',
                disabled: !puedeEditarWorkflow,
                animation: 150,
                easing: 'cubic-bezier(0.4, 0, 0.2, 1)',
                delay: 300,
                delayOnTouchOnly: true,
                touchStartThreshold: 3,
                filter: '.tarjeta-bloqueada',
                onEnd: function(evt) {
                    const item = evt.item;
                    const ordenId = parseInt(item.dataset.id);
                    const nuevaColumna = evt.to.closest('.columna').dataset.columna;
                    if (ordenId && nuevaColumna) {
                        moverOrden(ordenId, nuevaColumna);
                    }
                }
            });
        });
        initAllCustomSelects(board);
    }

    // ============================================================
    // CREAR TARJETA
    // ============================================================
    function crearTarjeta(orden) {
        const card = document.createElement('div');
        const bloqueada = !!orden.requiere_revision;
        card.className = 'tarjeta' + (bloqueada ? ' tarjeta-bloqueada' : '');
        card.dataset.id = orden.id;
        if (bloqueada) card.dataset.bloqueada = '1';
        card.addEventListener('click', function(e) {
            if (e.target.closest('button')) return;
            abrirPanel(orden.id);
        });

        const prioridadClass = orden.priority || 'normal';
        const cliente = orden.client ? orden.client.nombre : 'Sin cliente';
        const clienteId = orden.client ? orden.client.id : null;
        const tipo = orden.tipo_proyecto || orden.ruta || 'grafica';
        const rutaLabel = TIPO_LABELS[tipo] || tipo;
        const tiemposDict = calcularTiemposPorColumna(orden);
        const tiempo = formatearTiempo(tiemposDict[orden.column] || 0);
        const sig = obtenerSiguienteColumna(orden);  // ← ÚNICA declaración

        const candadoHTML = bloqueada
            ? `<div class="candado-ico" title="Requiere revisión antes de moverse">
                   <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                       <rect x="3" y="11" width="18" height="11" rx="2" ry="2"></rect>
                       <path d="M7 11V7a5 5 0 0 1 10 0v4"></path>
                   </svg>
               </div>`
            : '';

        const badgeRevisionHTML = bloqueada
            ? `<span class="ord-completitud-badge rev"><span class="dot"></span> Por revisar</span>`
            : '';

        // ===== Progreso por líneas (Parte 35) =====
        const prog = orden.progreso || {total: 0, done: 0, pct: 0};
        let wlHtml = '';
        if (prog.total > 0) {
            const lineasHtml = (orden.lineas || []).map(l => `
                <div class="wl-line" data-linea="${l.id}">
                    ${puedeEditarLineas
                        ? `<button type="button" class="chk s-${l.estado}" title="Ciclar: en-proceso → listo" onclick="event.stopPropagation(); wlCiclar(${l.id}, this, ${orden.id})"></button>`
                        : `<span class="chk s-${l.estado}" style="cursor:default;"></span>`}
                    <span class="nm ${l.estado === 'listo' ? 'done' : ''}">${l.nombre}</span>
                    ${l.prioridad === 'urgente' ? '<span class="tag urg">urg</span>' : ''}
                    ${l.prioridad === 'critica' ? '<span class="tag crit">crit</span>' : ''}
                    ${l.manual ? '<span class="tag man">man</span>' : ''}
                    ${l.nota ? `<span class="tag nota" title="${String(l.nota).replace(/"/g, '&quot;')}">nota</span>` : ''}
                </div>`).join('');
            wlHtml = `
            <div class="wl-prog">
                <div class="wl-bar"><i style="width:${prog.pct}%"></i></div>
                <div class="wl-txt"><b>${prog.done}</b>/${prog.total} líneas · <b>${prog.pct}%</b>
                    <button type="button" class="wl-toggle">líneas ▾</button>
                </div>
                <div class="wl-lines">${lineasHtml}</div>
            </div>`;
        }

        // ===== Botón "Hecho →" (reemplaza al selector) =====
        const btnHecho = sig && !bloqueada && puedeEditarWorkflow
            ? `<button type="button" class="btn-hecho" data-id="${orden.id}" onclick="event.stopPropagation(); moverOrden(${orden.id}, '${sig}')">Hecho →</button>`
            : '';

        card.innerHTML = `
            ${candadoHTML}
            <div class="titulo">
                <span class="order-num">${orden.order_num || 'Sin número'} <span class="tiempo-columna">${tiempo}</span></span>
                <span class="ruta-badge ${tipo}">${rutaLabel}</span>
            </div>
            <div class="sub">
                <span class="cliente"${puedeVerCliente ? ` onclick="event.stopPropagation();irCliente(${clienteId})"` : ''}>${cliente}</span>
                <span class="prioridad ${prioridadClass}">${orden.priority}</span>
            </div>
            ${badgeRevisionHTML}
            ${wlHtml}
            <div class="acciones-mini">
                ${btnHecho}
            </div>
        `;

        return card;
    }

    // ============================================================
    // RENDERIZAR HISTORIAL
    // ============================================================
    function renderizarHistorial() {
        const container = document.getElementById('historialList');
        const entregadas = ordenesCache.filter(o => o.column === 'entregados');

        if (entregadas.length === 0) {
            container.innerHTML = '<p style="color:#8e8e93; text-align:center; padding:20px; font-family:Inter,sans-serif;">No hay órdenes entregadas.</p>';
            return;
        }
        entregadas.sort((a, b) => new Date(b.fecha_entregado) - new Date(a.fecha_entregado));
        container.innerHTML = entregadas.map(o =>
            `<div class="historial-item" data-id="${o.id}">
                <div class="info">
                    <span class="num">${o.order_num}</span>
                    <span class="cliente">${o.client ? o.client.nombre : '—'} · ${TIPO_LABELS[o.tipo_proyecto || o.ruta || 'grafica'] || 'Gráfica'}</span>
                </div>
                <span class="fecha">${o.fecha_entregado ? new Date(o.fecha_entregado).toLocaleDateString() : '—'}</span>
            </div>`
        ).join('');

        container.querySelectorAll('.historial-item').forEach(item => {
            item.addEventListener('click', function() {
                const id = parseInt(this.dataset.id);
                if (id) abrirPanel(id);
            });
        });
    }

    // ============================================================
    // GRÁFICO
    // ============================================================
    function renderizarGrafico(labels, data, tipo) {
        const ctx = document.getElementById('distChart').getContext('2d');
        if (chartInstance) {
            chartInstance.destroy();
        }

        const colorMap = {
            'Pendiente': '#f59e0b',
            'Por preparar': '#f97316',
            'Preparados': '#3b82f6',
            'Imprimir hoy': '#dc2626',
            'Impreso y corte': '#8b5cf6',
            'Producción': '#f472b6',
            'Listo': '#10b981',
            'Entregados': '#f59e0b'
        };
        const colorArray = labels.map(l => colorMap[l] || '#a8854f');
        const fontFamily = "'Inter', sans-serif";

        const showLegend = (tipo === 'doughnut');
        let config = {
            type: tipo || 'bar',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Órdenes',
                    data: data,
                    backgroundColor: colorArray,
                    borderColor: colorArray,
                    borderWidth: 1.5,
                    borderRadius: 4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: true,
                plugins: {
                    legend: {
                        display: showLegend,
                        position: 'bottom',
                        labels: { boxWidth: 12, font: { size: 10, family: fontFamily } }
                    }
                },
                scales: {}
            }
        };

        if (tipo === 'bar' || tipo === 'line') {
            config.options.scales = {
                x: { grid: { display: false }, ticks: { font: { size: 9, family: fontFamily } } },
                y: { grid: { color: 'rgba(0,0,0,0.03)' }, ticks: { stepSize: 1, font: { size: 9, family: fontFamily } } }
            };
        }

        chartInstance = new Chart(ctx, config);
    }

    // ============================================================
    // PANEL LATERAL
    // ============================================================
    window.cerrarPanel = function() {
        const panel = document.getElementById('panelLateral');
        const overlay = document.getElementById('panelOverlay');
        if (panel) panel.classList.remove('open');
        if (overlay) overlay.classList.remove('active');
    };

    window.abrirPanel = function(id) {
        const panel = document.getElementById('panelLateral');
        const overlay = document.getElementById('panelOverlay');
        document.getElementById('panelTitulo').textContent = 'Cargando...';
        document.getElementById('panelBody').innerHTML = '<div style="text-align:center;padding:20px;color:#8e8e93;">Cargando...</div>';
        document.getElementById('panelActions').innerHTML = '';
        panel.classList.add('open');
        overlay.classList.add('active');

        fetch('/ordenes/detalle_json/' + id)
            .then(r => r.json())
            .then(data => {
                const color = COLORES[data.columna] || '#a8854f';
                document.getElementById('panelLateral').style.borderLeftColor = color;

                document.getElementById('panelTitulo').textContent = data.numero || 'Sin número';
                document.getElementById('panelTitulo').dataset.ordenId = data.id;
                const body = document.getElementById('panelBody');
                
                const historialHtml = (data.historial || []).slice(-10).reverse().map(h => {
                    const fecha = h.fecha ? new Date(h.fecha).toLocaleString() : (h.timestamp ? new Date(h.timestamp).toLocaleString() : '');
                    const mensaje = h.mensaje || h.columna || 'Movimiento';
                    return `<div class="historial-item"><span>${mensaje}</span><span class="fecha">${fecha}</span></div>`;
                }).join('');

                const tiemposDict = calcularTiemposPorColumna(data);
                const tiemposColumnas = columnasInfo.map(c => {
                    const tiempoStr = formatearTiempo(tiemposDict[c.id] || 0);
                    return `<div class="historial-item"><span>${c.nombre}</span><span>${tiempoStr}</span></div>`;
                }).join('');

                const tiempoTotalStr = formatearTiempo(Object.values(tiemposDict).reduce((a, b) => a + b, 0));

                const lineasHtml = (data.archivos || []).map(a => {
                    const estado = a.estado_linea || 'pendiente';
                    const chips = [];
                    const ESTADO_TXT = { 'pendiente': 'Pendiente', 'en-proceso': 'En proceso', 'listo': 'Listo', 'bloqueado': 'Bloqueado' };
                    chips.push(`<span class="wl-panel-chip ${estado}">${ESTADO_TXT[estado] || estado}</span>`);
                    if (a.es_uvj) chips.push('<span class="wl-panel-chip uvj" title="Impresión UVJ">UVJ</span>');
                    if (a.es_manual) chips.push('<span class="wl-panel-chip manual">manual</span>');
                    if (a.prioridad_linea === 'urgente') chips.push('<span class="wl-panel-chip urg">urgente</span>');
                    if (a.prioridad_linea === 'critica') chips.push('<span class="wl-panel-chip crit">crítica</span>');
                    const tipoLabel = a.tipo === 'cartel' ? 'Cartel' : (a.tipo === 'etiqueta' ? 'Etiqueta' : 'Otros');
                    const m2 = Number(a.area_m2 || a.area_piezas_m2 || 0);
                    const notaHtml = a.nota_linea ? `
                        <div class="wl-panel-nota">
                            <strong>Nota:</strong>
                            ${a.nota_linea.replace(/</g,'&lt;').replace(/>/g,'&gt;')}
                        </div>` : '';
                    return `
                        <div class="wl-panel-linea" data-linea-id="${a.id}">
                            ${puedeEditarLineas
                                ? `<button type="button" class="wl-panel-chk s-${estado}" title="Cambiar estado: click para avanzar, botón ⏸ para bloquear" onclick="wlPanelCambiarEstado(${a.id}, this)"></button>`
                                : `<span class="wl-panel-chk s-${estado}" style="cursor:default;"></span>`}
                            <div class="wl-panel-info">
                                <div class="wl-panel-nombre ${estado === 'listo' ? 'done' : ''}">${a.nombre || 'Sin nombre'}</div>
                                <div class="wl-panel-meta">
                                    ${chips.join('')}
                                    <span style="color:#a8854f;">${tipoLabel}</span>
                                    <span style="font-family:'Montserrat',sans-serif;font-weight:700;color:#1c1c1e;">${m2.toFixed(1)} m²</span>
                                </div>
                                ${notaHtml}
                            </div>
                            ${puedeEditarLineas
                                ? `<button type="button" class="wl-panel-block" title="Marcar como pendiente (bloqueada/en espera)" onclick="wlPanelForzarPendiente(${a.id}, this)">⏸</button>`
                                : ''}
                        </div>
                    `;
                }).join('');

                body.innerHTML = `
                    <div class="campo">
                        <span class="label">Cliente</span>
                        <span class="valor">${puedeVerCliente ? `<a onclick="irCliente(${data.cliente_id})">${data.cliente}</a>` : data.cliente}</span>
                    </div>
                    <div class="campo">
                        <span class="label">Teléfono</span>
                        <span class="valor">${data.telefono_cliente || '—'}</span>
                    </div>
                    <div class="campo">
                        <span class="label">Prioridad</span>
                        <span class="valor"><span class="badge prioridad ${data.prioridad}">${data.prioridad}</span></span>
                    </div>
                    <div class="campo">
                        <span class="label">Tipo de proyecto</span>
                        <span class="valor">${TIPO_LABELS[data.tipo_proyecto || data.ruta || 'grafica'] || (data.tipo_proyecto || 'Gráfica')}</span>
                    </div>
                    <div class="campo">
                        <span class="label">Columna actual</span>
                        <span class="valor">${columnasInfo.find(c=>c.id===data.columna)?.nombre || data.columna}</span>
                    </div>
                    <div class="campo" style="background:#eff6ff; padding:10px; border-radius:10px; border:1px solid #bfdbfe; margin-top:8px;">
                        <span class="label" style="color:#1e40af;">Total Área Producida</span>
                        <span class="valor" style="color:#1e40af; font-weight:700; font-size:18px;">${data.total_m2.toFixed(1)} m²</span>
                    </div>
                    <div class="seccion">
                        <h4>${SVG.barChart} Líneas de trabajo <span style="margin-left:auto;font:700 11px 'Montserrat',sans-serif;color:#10b981;">${(data.archivos||[]).filter(a=>a.estado_linea==='listo').length}/${(data.archivos||[]).length} listas</span></h4>
                        ${lineasHtml || '<div class="historial-item">No hay líneas registradas</div>'}
                    </div>
                    <div class="seccion">
                        <h4>${SVG.history} Historial de movimientos</h4>
                        ${historialHtml || '<div class="historial-item">No hay movimientos</div>'}
                    </div>
                    <div class="seccion">
                        <h4>${SVG.barChart} Tiempo por columna</h4>
                        ${tiemposColumnas}
                    </div>
                `;

                const actions = document.getElementById('panelActions');
                let accionesHtml = '';

                // ===== Claves correctas de detalle_json: tipo + columna =====
                const tipoPanel = data.tipo || data.tipo_proyecto || data.ruta || 'grafica';
                const rutaPanel = RUTAS[tipoPanel] || RUTAS.grafica;
                const idxPanel = rutaPanel.indexOf(data.columna);
                const sigPanel = (idxPanel >= 0 && idxPanel < rutaPanel.length - 1) ? rutaPanel[idxPanel + 1] : null;

                // ===== Botón "Hecho →" (siguiente columna) — PRIMERO =====
                if (sigPanel && puedeEditarWorkflow) {
                    accionesHtml += `<button class="btn-hecho-panel" onclick="moverOrden(${data.id}, '${sigPanel}');cerrarPanel();">${SVG.check} Hecho →</button>`;
                }

                // ===== Selector "Mover a..." (todas las columnas, incluido Entregados) =====
                const colsDisponibles = rutaPanel.filter(c => c !== data.columna);
                if (colsDisponibles.length > 0 && puedeEditarWorkflow) {
                    accionesHtml += `<select class="btn btn-success" id="panelMoverSelect" style="font-family:'Inter',sans-serif;padding:8px 16px;border-radius:30px;border:none;font-weight:600;font-size:13px;cursor:pointer;background:#10b981;color:white;">
                        <option value="">Mover a…</option>
                        ${colsDisponibles.map(c => `<option value="${c}">${columnasInfo.find(x=>x.id===c)?.nombre || c}</option>`).join('')}
                    </select>`;
                }

                if (puedeEditarOrden) {
                    accionesHtml += `<button class="btn btn-whatsapp" onclick="enviarWhatsApp(${data.id});cerrarPanel();">${SVG.whatsapp} WhatsApp</button>`;
                }

                if (puedeVerCliente) {
                    accionesHtml += `<button class="btn btn-outline" onclick="irCliente(${data.client_id || data.cliente_id});cerrarPanel();">${SVG.user} Cliente</button>`;
                }

                if (puedeEditarOrden) {
                    accionesHtml += `<button class="btn btn-outline" onclick="window.location.href='/ordenes/editar/${data.id}'">${SVG.edit} Editar</button>`;
                } else {
                    accionesHtml += `<button class="btn btn-outline" onclick="window.location.href='/ordenes/detalle/${data.id}'">${SVG.eye} Ver orden</button>`;
                }

                if (puedeEliminar) {
                    accionesHtml += `<button class="btn btn-danger" onclick="eliminarOrden(${data.id});cerrarPanel();">${SVG.trash} Eliminar</button>`;
                }

                actions.innerHTML = accionesHtml;
                initAllCustomSelects(actions);

                const panelSelect = document.getElementById('panelMoverSelect');
                if (panelSelect) {
                    panelSelect.addEventListener('change', function() {
                        const nuevaCol = this.value;
                        if (nuevaCol) {
                            moverOrden(data.id, nuevaCol);
                            cerrarPanel();
                        }
                    });
                    panelSelect.addEventListener('click', function(e) {
                        e.stopPropagation();
                    });
                }
            })
            .catch(err => {
                document.getElementById('panelBody').innerHTML = '<div style="color:#dc2626;padding:20px;">Error al cargar los datos.</div>';
                console.error(err);
            });
    };

    // ============================================================
    // LIMPIAR FILTRO
    // ============================================================
    window.limpiarFiltroColumna = function() {
        columnaFiltroActiva = null;
        document.getElementById('filterIndicator').classList.remove('active');
        document.getElementById('filterColumna').textContent = '';
        renderizarKanban();
        if (svgSelection) {
            svgSelection.selectAll('.node').classed('filtro-activo', false);
        }
        mostrarToast('Filtro de columna eliminado', 'info');
    };

    // ============================================================
    // FILTROS
    // ============================================================
    function obtenerFiltros() {
        return {
            search: document.getElementById('searchInput').value.trim(),
            prioridad: document.getElementById('priorityFilter').value,
            ruta: document.getElementById('rutaFilter').value
        };
    }

    // ============================================================
    // PERSISTENCIA DE PESTAÑA
    // ============================================================
    function guardarPestanaActiva(tabId) {
        localStorage.setItem('workflow_tab_activa', tabId);
    }

    function restaurarPestana() {
        const tabId = localStorage.getItem('workflow_tab_activa');
        if (tabId) {
            const btn = document.querySelector(`.tab-btn[data-tab="${tabId}"]`);
            if (btn) btn.click();
        }
    }

    // ============================================================
    // INICIALIZACIÓN
    // ============================================================
    document.addEventListener('DOMContentLoaded', function() {
        // Custom selects (filters-bar + chart-header)
        initAllCustomSelects();

        // Escuchar clics para cerrar el panel de forma robusta
        document.addEventListener('click', function(e) {
            if (e.target.closest('.panel-close') || e.target.id === 'panelOverlay') {
                window.cerrarPanel();
            }
        });

        const todas = [];
        columnasInfo.forEach(col => {
            const items = columnasAgrupadas[col.id] || [];
            items.forEach(o => todas.push(o));
        });
        ordenesCache = todas;

        const tipoInicial = document.getElementById('chartTypeSelector').value;
        renderizarGrafico(chartLabelsIniciales, chartDataIniciales, tipoInicial);
        document.getElementById('chartTypeSelector').addEventListener('change', function() {
            const nuevoTipo = this.value;
            const labels = chartInstance ? chartInstance.data.labels : chartLabelsIniciales;
            const data = chartInstance ? chartInstance.data.datasets[0].data : chartDataIniciales;
            renderizarGrafico(labels, data, nuevoTipo);
        });

        actualizarDashboardCompleto();
        renderizarKanban();
        renderizarHistorial();

        const debounce = (fn, delay) => { let timer; return (...args) => { clearTimeout(timer); timer = setTimeout(() => fn(...args), delay); }; };
        const applyFilters = debounce(() => {
            renderizarKanban();
            renderizarHistorial();
        }, 300);

        document.getElementById('searchInput').addEventListener('input', applyFilters);
        document.getElementById('priorityFilter').addEventListener('change', applyFilters);
        document.getElementById('rutaFilter').addEventListener('change', applyFilters);

        pollingInterval = setInterval(() => {
            actualizarDashboardCompleto();
        }, POLLING_INTERVAL);

        window.addEventListener('beforeunload', function() {
            if (pollingInterval) clearInterval(pollingInterval);
        });

        document.addEventListener('keydown', function(e) {
            if (e.key === 'Escape') cerrarPanel();
        });

        const tabs = document.querySelectorAll('.tab-btn');
        tabs.forEach(btn => {
            const handler = function(e) {
                e.preventDefault();
                const tabId = this.dataset.tab;
                tabs.forEach(b => b.classList.remove('active'));
                this.classList.add('active');
                document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
                const target = document.getElementById('tab-' + tabId);
                if (target) target.classList.add('active');
                guardarPestanaActiva(tabId);
                if (tabId === 'dashboard') {
                    actualizarDashboardCompleto();
                } else if (tabId === 'tareas') {
                    renderizarKanban();
                } else if (tabId === 'entregados') {
                    renderizarHistorial();
                }
            };
            btn.addEventListener('click', handler);
            btn.addEventListener('touchstart', handler, { passive: false });
        });

        restaurarPestana();

        let resizeTimer;
        window.addEventListener('resize', function() {
            clearTimeout(resizeTimer);
            resizeTimer = setTimeout(() => {
                renderizarKanban();
                actualizarDashboardCompleto();
            }, 500);
        });

        if (window.matchMedia) {
            const mediaQuery = window.matchMedia('(orientation: portrait)');
            mediaQuery.addEventListener('change', function() {
                setTimeout(() => {
                    renderizarKanban();
                    actualizarDashboardCompleto();
                }, 300);
            });
        }
    });


    // ============================================================
    // WORKFLOW: cambiar estado de línea desde el panel lateral
    // ============================================================
    window.wlPanelCambiarEstado = function(archivoId, btn) {
        // Ciclo simple: en-proceso → listo → en-proceso
        const actual = btn.classList.contains('s-listo') ? 'listo' : 'en-proceso';
        const nuevo = actual === 'en-proceso' ? 'listo' : 'en-proceso';
        fetch('/ordenes/linea/' + archivoId + '/estado', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({estado: nuevo})
        })
        .then(r => r.json())
        .then(data => {
            if (data.ok) {
                const ordenId = parseInt(document.getElementById('panelTitulo').dataset.ordenId || 0);
                if (ordenId) abrirPanel(ordenId);
                renderizarKanban();
                mostrarToast(nuevo === 'listo' ? '✓ Línea lista' : 'Línea en proceso', 'success');
            } else {
                mostrarToast(data.error || 'Error', 'error');
            }
        })
        .catch(() => mostrarToast('Error de conexión', 'error'));
    };

    window.wlPanelForzarPendiente = function(archivoId, btn) {
        fetch('/ordenes/linea/' + archivoId + '/estado', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({estado: 'pendiente'})
        })
        .then(r => r.json())
        .then(data => {
            if (data.ok) {
                const ordenId = parseInt(document.getElementById('panelTitulo').dataset.ordenId || 0);
                if (ordenId) abrirPanel(ordenId);
                renderizarKanban();
                mostrarToast('Línea marcada como pendiente (bloqueada)', 'info');
            } else {
                mostrarToast(data.error || 'Error', 'error');
            }
        })
        .catch(() => mostrarToast('Error de conexión', 'error'));
    };

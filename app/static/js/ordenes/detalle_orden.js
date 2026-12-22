// =============================================
// HELPERS UVJ
// =============================================
function esParamsUVJ(params) {
    if (!params) return false;
    return params.impresion_tipo === 'uvj' || !!params.hojas_necesarias;
}

function calcularDetalleHojasUVJ(params) {
    const hojas = parseInt(params.hojas_necesarias) || 0;
    const columnasRaw = parseInt(params.columnas) || 1;
    const anchoHoja = parseFloat(params.ancho_util_hoja) || parseFloat(params.ancho_util_usado) || 0.96;
    const areaHoja = parseFloat(params.area_por_hoja) || 0.44;
    const largoHoja = parseFloat(params.largo_hoja_m) || (areaHoja / anchoHoja);
    const anchoCell = parseFloat(params.ancho_cell_usado_m) || 0.06;
    const altoCell = parseFloat(params.alto_cell_usado_m) || 0.07;
    const colsQueCaben = anchoCell > 0 ? Math.max(1, Math.floor(anchoHoja / anchoCell + 1e-6)) : columnasRaw;
    const columnas = Math.min(columnasRaw, colsQueCaben);
    let filasHoja = parseInt(params.filas_hoja);
    if (!filasHoja) {
        const etiqHoja = parseInt(params.etiquetas_por_hoja) || 0;
        filasHoja = etiqHoja > 0 ? Math.ceil(etiqHoja / columnasRaw) : 0;
    }
    const filasQueCaben = altoCell > 0 ? Math.max(1, Math.floor(largoHoja / altoCell + 1e-6)) : filasHoja;
    if (filasHoja > filasQueCaben) filasHoja = filasQueCaben;
    const etiqPorHoja = columnas * filasHoja;
    return { hojas, columnas, filasHoja, etiqPorHoja, anchoHoja, largoHoja, anchoCell, altoCell };
}

// =============================================
// COPIAR NÚMERO DE ORDEN AL PORTAPAPELES
// =============================================
(function() {
    document.querySelectorAll('.order-num-copy').forEach(btn => {
        btn.addEventListener('click', function(e) {
            e.preventDefault();
            const texto = this.dataset.copy || '';
            if (!texto.trim()) return;
            const showFeedback = () => {
                this.classList.add('copiado');
                clearTimeout(this._copyTimer);
                this._copyTimer = setTimeout(() => this.classList.remove('copiado'), 1600);
            };
            const fallback = () => {
                const ta = document.createElement('textarea');
                ta.value = texto;
                ta.style.position = 'fixed';
                ta.style.opacity = '0';
                document.body.appendChild(ta);
                ta.select();
                try { document.execCommand('copy'); showFeedback(); } catch (_) {}
                document.body.removeChild(ta);
            };
            if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(texto).then(showFeedback).catch(fallback);
            } else {
                fallback();
            }
        });
    });
})();

// =============================================
// ACORDEÓN POR LÍNEA
// =============================================
function toggleLineaCollapse(headerEl) {
    const tarjeta = headerEl.closest('.tarjeta-linea');
    if (!tarjeta) return;
    const isOpen = tarjeta.classList.toggle('open');
    const archivoId = tarjeta.dataset.archivoId;
    try {
        if (isOpen) localStorage.setItem('linea_open_' + archivoId, '1');
        else localStorage.removeItem('linea_open_' + archivoId);
    } catch (_) {}
    if (isOpen) {
        setTimeout(() => {
            if (typeof inicializarCanvasesDetalle === 'function') inicializarCanvasesDetalle();
        }, 60);
    }
}

(function() {
    const tarjetas = document.querySelectorAll('.tarjeta-linea[data-archivo-id]');
    tarjetas.forEach((t, index) => {
        const archivoId = t.dataset.archivoId;
        let abrir = false;
        try {
            const stored = localStorage.getItem('linea_open_' + archivoId);
            if (stored === '1') abrir = true;
        } catch (_) {}
        if (abrir) t.classList.add('open');
    });
})();

// =============================================
// FORMATEO AUTOMÁTICO DEL TEXTO "TENER EN CUENTA"
// =============================================
(function() {
    const cont = document.getElementById('notaDescripcion');
    if (!cont) return;
    const raw = cont.dataset.texto || '';
    if (!raw.trim()) {
        cont.innerHTML = '<p style="color:#8e8e93;font-style:italic;font-weight:500;">Sin indicaciones especiales</p>';
        return;
    }
    function escapeHtml(s) {
        return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    }
    function resaltar(texto) {
        let html = escapeHtml(texto);
        html = html.replace(/(\d+(?:[.,]\d+)?\s*[x×]\s*\d+(?:[.,]\d+)?\s*(?:cm|mm|m|pulg|"|'))/gi,
                           '<span class="hl">$1</span>');
        html = html.replace(/\b(\d+(?:[.,]\d+)?\s*(?:cm|mm|m|m²|m2))\b/gi,
                           '<span class="hl">$1</span>');
        html = html.replace(/(\$\s*\d+(?:[.,]\d+)?)/g,
                           '<span class="hl-money">$1</span>');
        html = html.replace(/\b(URGENTE|IMPORTANTE|CR[IÍ]TICO|OJO|ATENCI[OÓ]N|NO\s+OLVIDAR)\b/gi,
                           '<span class="hl-alert">$1</span>');
        html = html.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
        return html;
    }
    const lineas = raw.split(/\r?\n/);
    const bloques = [];
    let listaActual = null;
    function cerrarLista() {
        if (listaActual) {
            bloques.push('<' + listaActual.tag + '>' + listaActual.items.join('') + '</' + listaActual.tag + '>');
            listaActual = null;
        }
    }
    lineas.forEach(linea => {
        const t = linea.trim();
        if (!t) { cerrarLista(); return; }
        const bullet = t.match(/^[-*•·]\s+(.+)$/);
        const numerada = t.match(/^(\d+)[.)]\s+(.+)$/);
        if (bullet) {
            if (!listaActual || listaActual.tag !== 'ul') { cerrarLista(); listaActual = { tag: 'ul', items: [] }; }
            listaActual.items.push('<li>' + resaltar(bullet[1]) + '</li>');
        } else if (numerada) {
            if (!listaActual || listaActual.tag !== 'ol') { cerrarLista(); listaActual = { tag: 'ol', items: [] }; }
            listaActual.items.push('<li>' + resaltar(numerada[2]) + '</li>');
        } else {
            cerrarLista();
            bloques.push('<p>' + resaltar(t) + '</p>');
        }
    });
    cerrarLista();
    cont.innerHTML = bloques.join('');
})();

// =============================================
// DESGLOSE POR PAÑO / HOJA
// =============================================
(function() {
    function calcularDetallePaños(params) {
        if (!params) return { modo: null, paños: [] };

        if (esParamsUVJ(params)) {
            const info = calcularDetalleHojasUVJ(params);
            return {
                modo: 'uvj',
                hojas: info.hojas,
                etiqPorHoja: info.etiqPorHoja,
                columnas: info.columnas,
                filasHoja: info.filasHoja,
                anchoHoja: info.anchoHoja,
                largoHoja: info.largoHoja,
                anchoCell: info.anchoCell,
                altoCell: info.altoCell
            };
        }

        const n_paños = parseInt(params.n_paños) || 1;
        const alto_cell = parseFloat(params.alto_cell_usado_m) || 0.05;
        const ancho_util = parseFloat(params.ancho_util_usado) || 1.30;
        const columnas = parseInt(params.columnas) || 1;
        const filasTotales = parseInt(params.filas) || 0;
        const filas_minimas = params.filas_minimas !== undefined && params.filas_minimas !== null
            ? parseInt(params.filas_minimas) : null;
        const modo = (params.modo === 'unidades' || filas_minimas !== null) ? 'unidades' : 'm2';
        if (filasTotales <= 0 || n_paños <= 0) return { modo, paños: [], columnas };
        const filasPorPañoMax = alto_cell > 0 ? Math.max(1, Math.floor((1.0 / ancho_util) / alto_cell)) : 1;
        const paños = [];
        let filasConsumidas = 0;
        if (modo === 'unidades' && filas_minimas !== null) {
            for (let i = 0; i < n_paños; i++) {
                const restantes = filas_minimas - filasConsumidas;
                if (restantes <= 0) break;
                const filasEste = Math.min(filasPorPañoMax, restantes);
                const esUltimo = (filasConsumidas + filasEste) >= filas_minimas;
                const esParcial = filasEste < filasPorPañoMax;
                paños.push({ numero: i + 1, filas: filasEste, etiquetas: filasEste * columnas, esParcial: esParcial, esExtra: esUltimo && i > 0 && esParcial });
                filasConsumidas += filasEste;
            }
        } else {
            for (let i = 0; i < n_paños; i++) {
                const restantes = filasTotales - filasConsumidas;
                if (restantes <= 0) break;
                const filasEste = i === n_paños - 1 ? restantes : Math.min(filasPorPañoMax, restantes);
                paños.push({ numero: i + 1, filas: filasEste, etiquetas: filasEste * columnas, esParcial: filasEste < filasPorPañoMax, esExtra: false });
                filasConsumidas += filasEste;
            }
        }
        return { modo, paños, columnas };
    }

    function renderPañosDetalle(cont, info) {
        if (!info) { cont.innerHTML = ''; return; }

        if (info.modo === 'uvj') {
            if (!info.hojas) { cont.innerHTML = ''; return; }
            const totalEtiq = info.hojas * info.etiqPorHoja;
            let html = `
                <div class="paños-detalle-titulo">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                        <rect x="3" y="3" width="7" height="7"></rect>
                        <rect x="14" y="3" width="7" height="7"></rect>
                        <rect x="14" y="14" width="7" height="7"></rect>
                        <rect x="3" y="14" width="7" height="7"></rect>
                    </svg>
                    <span>Distribución por hoja · Total <span class="num-mont">${totalEtiq}</span> etiqueta${totalEtiq !== 1 ? 's' : ''}</span>
                </div>
                <div class="paños-detalle-lista">
            `;
            const label = info.hojas > 1
                ? `<span class="paño-num">Hojas 1–${info.hojas}</span>`
                : `<span class="paño-num">Hoja 1</span>`;
            const etiqLabel = info.hojas > 1
                ? `<span class="paño-etiquetas">×${info.hojas} · <span class="num-mont">${info.etiqPorHoja}</span> etiq. c/u</span>`
                : `<span class="paño-etiquetas"><span class="num-mont">${info.etiqPorHoja}</span> etiq.</span>`;
            html += `
                <div class="paño-item">
                    ${label}
                    <span class="paño-info">
                        ${etiqLabel}
                        <span class="paño-filas"><span class="num-mont">${info.filasHoja}</span> fila${info.filasHoja !== 1 ? 's' : ''} × <span class="num-mont">${info.columnas}</span> col</span>
                    </span>
                </div>
            `;
            html += '</div>';
            cont.innerHTML = html;
            return;
        }

        if (!info.paños || !info.paños.length) { cont.innerHTML = ''; return; }
        const totalEtiq = info.paños.reduce((s, p) => s + p.etiquetas, 0);

        const grupos = [];
        info.paños.forEach(p => {
            const last = grupos[grupos.length - 1];
            if (last &&
                last.etiquetas === p.etiquetas &&
                last.filas === p.filas &&
                last.esParcial === p.esParcial &&
                last.esExtra === p.esExtra) {
                last.hasta = p.numero;
                last.count++;
            } else {
                grupos.push({
                    desde: p.numero,
                    hasta: p.numero,
                    etiquetas: p.etiquetas,
                    filas: p.filas,
                    count: 1,
                    esParcial: p.esParcial,
                    esExtra: p.esExtra
                });
            }
        });

        let titulo = 'Distribución por paño';
        if (info.modo === 'unidades') titulo += ' · pedido por unidades';

        let html = `
            <div class="paños-detalle-titulo">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                    <rect x="3" y="3" width="7" height="7"></rect>
                    <rect x="14" y="3" width="7" height="7"></rect>
                    <rect x="14" y="14" width="7" height="7"></rect>
                    <rect x="3" y="14" width="7" height="7"></rect>
                </svg>
                <span>${titulo} · Total <span class="num-mont">${totalEtiq}</span> etiqueta${totalEtiq !== 1 ? 's' : ''}</span>
            </div>
            <div class="paños-detalle-lista">
        `;
        grupos.forEach(g => {
            const clases = ['paño-item'];
            if (g.esExtra) clases.push('extra');
            else if (g.esParcial) clases.push('parcial');
            const extraBadge = g.esExtra ? '<span class="badge-extra">Extra</span>' : '';
            const label = g.count > 1
                ? `<span class="paño-num">Paños ${g.desde}–${g.hasta}</span>`
                : `<span class="paño-num">Paño ${g.desde}</span>`;
            const etiqLabel = g.count > 1
                ? `<span class="paño-etiquetas">×${g.count} · <span class="num-mont">${g.etiquetas}</span> etiq. c/u</span>`
                : `<span class="paño-etiquetas"><span class="num-mont">${g.etiquetas}</span> etiq.</span>`;
            html += `
                <div class="${clases.join(' ')}">
                    ${label}
                    <span class="paño-info">
                        ${etiqLabel}
                        <span class="paño-filas"><span class="num-mont">${g.filas}</span> fila${g.filas !== 1 ? 's' : ''} × <span class="num-mont">${info.columnas || 1}</span> col</span>
                    </span>
                    ${extraBadge}
                </div>
            `;
        });
        html += '</div>';
        cont.innerHTML = html;
    }

    function init() {
        document.querySelectorAll('.paños-detalle[data-paños-params]').forEach(cont => {
            try {
                const raw = cont.dataset.pañosParams || '{}';
                const params = JSON.parse(raw);
                if (!params || !Object.keys(params).length) { cont.innerHTML = ''; return; }
                const info = calcularDetallePaños(params);
                renderPañosDetalle(cont, info);
            } catch (e) {
                console.warn('[paños] error parseando params', e);
                cont.innerHTML = '';
            }
        });
    }
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();

// =============================================
// CACHÉ DE IMÁGENES DE FAVORITOS
// =============================================
const imagenesFavoritasDetalle = new Map();

function cargarImagenConFallback(url) {
    return new Promise((resolve, reject) => {
        const intentar = (conCrossOrigin, esReintento) => {
            const img = new Image();
            if (conCrossOrigin) img.crossOrigin = 'anonymous';
            img.onload = () => resolve(img);
            img.onerror = () => {
                if (conCrossOrigin) intentar(false, true);
                else reject(new Error('No se pudo cargar imagen: ' + url));
            };
            img.src = url;
        };
        intentar(true, false);
    });
}

async function renderizarPdfACanvasDetalle(url, targetWidth = 800) {
    if (typeof pdfjsLib === 'undefined') throw new Error('pdf.js no disponible');
    const loadingTask = pdfjsLib.getDocument(url);
    const pdf = await loadingTask.promise;
    const page = await pdf.getPage(1);
    const viewport = page.getViewport({ scale: 1.0 });
    const scale = targetWidth / viewport.width;
    const scaled = page.getViewport({ scale });
    const canvas = document.createElement('canvas');
    canvas.width = Math.round(scaled.width);
    canvas.height = Math.round(scaled.height);
    const ctx = canvas.getContext('2d');
    await page.render({ canvasContext: ctx, viewport: scaled }).promise;
    return canvas;
}

const canvasViewStateDetalle = new Map();

function getCanvasViewState(canvasId) {
    if (!canvasViewStateDetalle.has(canvasId)) {
        canvasViewStateDetalle.set(canvasId, { scale: 1, offsetX: 0, offsetY: 0 });
    }
    return canvasViewStateDetalle.get(canvasId);
}

function actualizarZoomLabel(canvasId) {
    const state = getCanvasViewState(canvasId);
    const canvasEl = document.getElementById(canvasId);
    if (!canvasEl) return;
    const previewSection = canvasEl.closest('.preview-section');
    if (!previewSection) return;
    const label = previewSection.querySelector('.preview-zoom-controls .zoom-label');
    if (label) label.textContent = state.scale.toFixed(1) + 'x';
}

function redibujarCanvas(canvasId) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    const raw = canvas.dataset.params || '{}';
    let params;
    try { params = JSON.parse(raw); } catch (_) { return; }
    if (!params || Object.keys(params).length === 0) return;
    if (canvasId.startsWith('preview-detalle-etiqueta-')) dibujarPreviewEtiquetasDetalle(canvas, params);
    else if (canvasId.startsWith('preview-detalle-cartel-')) dibujarPreviewCartelDetalle(canvas, params);
}

function zoomCanvasBtn(btn, factor) {
    const previewSection = btn.closest('.preview-section');
    if (!previewSection) return;
    const canvas = previewSection.querySelector('.preview-canvas-wrap canvas');
    if (!canvas) return;
    const state = getCanvasViewState(canvas.id);
    state.scale = Math.max(0.2, Math.min(10, state.scale * factor));
    actualizarZoomLabel(canvas.id);
    redibujarCanvas(canvas.id);
}

function resetCanvasZoomBtn(btn) {
    const previewSection = btn.closest('.preview-section');
    if (!previewSection) return;
    const canvas = previewSection.querySelector('.preview-canvas-wrap canvas');
    if (!canvas) return;
    const state = getCanvasViewState(canvas.id);
    state.scale = 1; state.offsetX = 0; state.offsetY = 0;
    actualizarZoomLabel(canvas.id);
    redibujarCanvas(canvas.id);
}

let _draggingCanvas = null;
let _dragStartX = 0, _dragStartY = 0;

document.addEventListener('mousedown', (e) => {
    if (e.button !== 0) return;
    const canvas = e.target.closest('canvas[id^="preview-detalle-etiqueta-"], canvas[id^="preview-detalle-cartel-"]');
    if (!canvas) return;
    e.preventDefault();
    _draggingCanvas = canvas;
    const state = getCanvasViewState(canvas.id);
    _dragStartX = e.clientX - state.offsetX;
    _dragStartY = e.clientY - state.offsetY;
    canvas.style.cursor = 'grabbing';
});

document.addEventListener('mousemove', (e) => {
    if (!_draggingCanvas) return;
    const state = getCanvasViewState(_draggingCanvas.id);
    state.offsetX = e.clientX - _dragStartX;
    state.offsetY = e.clientY - _dragStartY;
    redibujarCanvas(_draggingCanvas.id);
});

document.addEventListener('mouseup', () => {
    if (_draggingCanvas) {
        _draggingCanvas.style.cursor = '';
        _draggingCanvas = null;
    }
});

function calcularPañosGrupos(params) {
    if (!params) return [];
    const n_paños = parseInt(params.n_paños) || 1;
    const alto_cell = parseFloat(params.alto_cell_usado_m) || 0.05;
    const ancho_util = parseFloat(params.ancho_util_usado) || 1.30;
    let filasTotales = parseInt(params.filas);
    if (!filasTotales && params.n_etiquetas && params.columnas) {
        filasTotales = Math.ceil(parseInt(params.n_etiquetas) / parseInt(params.columnas));
    }
    filasTotales = filasTotales || 0;
    if (filasTotales <= 0 || n_paños <= 0) return [];
    const filasPorPañoMax = alto_cell > 0 ? Math.floor((1.0 / ancho_util) / alto_cell) : 1;
    if (filasPorPañoMax <= 0) return [{ filas: filasTotales, count: 1 }];
    const grupos = [];
    const pañosCompletos = Math.floor(filasTotales / filasPorPañoMax);
    const filasRestantes = filasTotales % filasPorPañoMax;
    if (pañosCompletos > 0) grupos.push({ filas: filasPorPañoMax, count: pañosCompletos });
    if (filasRestantes > 0) grupos.push({ filas: filasRestantes, count: 1 });
    const totalPañosCalc = grupos.reduce((s, g) => s + g.count, 0);
    if (totalPañosCalc !== n_paños) {
        const grupos2 = [];
        const promedio = Math.floor(filasTotales / n_paños);
        const resto = filasTotales % n_paños;
        for (let i = 0; i < n_paños; i++) {
            const f = promedio + (i < resto ? 1 : 0);
            if (f <= 0) continue;
            const last = grupos2[grupos2.length - 1];
            if (last && last.filas === f) last.count++;
            else grupos2.push({ filas: f, count: 1 });
        }
        return grupos2;
    }
    return grupos;
}

function dibujarPreviewUVJ(canvas, params) {
    if (!canvas || !params) return;
    const ctx = canvas.getContext('2d');
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    const W = canvas.width, H = canvas.height;
    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = '#f8f6f4';
    ctx.fillRect(0, 0, W, H);

    const info = calcularDetalleHojasUVJ(params);
    if (!info.hojas) {
        ctx.fillStyle = '#8e8e93';
        ctx.font = '13px Inter, sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('Sin datos de hojas', W / 2, H / 2);
        return;
    }

    const viewState = getCanvasViewState(canvas.id);
    ctx.save();
    ctx.translate(W / 2 + viewState.offsetX, H / 2 + viewState.offsetY);
    ctx.scale(viewState.scale, viewState.scale);
    ctx.translate(-W / 2, -H / 2);

    const n = info.hojas;
    const gridCols = Math.max(1, Math.min(n, Math.ceil(Math.sqrt(n))));
    const gridRows = Math.ceil(n / gridCols);
    const pad = 16, gapX = 20, gapY = 30, topReserve = 26;
    const avail_w = W - 2 * pad - (gridCols - 1) * gapX;
    const avail_h = H - 2 * pad - topReserve - (gridRows - 1) * gapY;
    const cell_w = avail_w / gridCols;
    const cell_h = avail_h / gridRows;
    const scale = Math.min(cell_w / info.anchoHoja, cell_h / info.largoHoja);
    const sheet_w_px = info.anchoHoja * scale;
    const sheet_h_px = info.largoHoja * scale;
    const col_w_px = info.anchoCell * scale;
    const row_h_px = info.altoCell * scale;
    const total_w_px = info.columnas * col_w_px;
    const total_h_px = info.filasHoja * row_h_px;

    const fuente = imagenesFavoritasDetalle.get(canvas.id) || null;
    const fuenteLista = fuente && (
        (fuente instanceof HTMLImageElement && fuente.complete && fuente.naturalWidth > 0) ||
        (fuente instanceof HTMLCanvasElement && fuente.width > 0 && fuente.height > 0)
    );
    const esRotado = params.es_rotado === true;

    for (let i = 0; i < n; i++) {
        const row = Math.floor(i / gridCols);
        const col = i % gridCols;
        const cellX = pad + col * (cell_w + gapX);
        const cellY = pad + topReserve + row * (cell_h + gapY);
        const x = cellX + (cell_w - sheet_w_px) / 2;
        const y = cellY + (cell_h - sheet_h_px) / 2;

        ctx.fillStyle = 'rgba(0,0,0,0.06)';
        ctx.fillRect(x, y, sheet_w_px, sheet_h_px);
        ctx.strokeStyle = '#8e8e93';
        ctx.lineWidth = 1;
        ctx.strokeRect(x, y, sheet_w_px, sheet_h_px);

        const startX = x + (sheet_w_px - total_w_px) / 2;
        const startY = y + (sheet_h_px - total_h_px) / 2;

        for (let r = 0; r < info.filasHoja; r++) {
            for (let c = 0; c < info.columnas; c++) {
                const lx = startX + c * col_w_px;
                const ly = startY + r * row_h_px;
                if (fuenteLista && col_w_px > 6 && row_h_px > 6) {
                    const natW = fuente.naturalWidth || fuente.width;
                    const natH = fuente.naturalHeight || fuente.height;
                    ctx.save();
                    ctx.beginPath();
                    ctx.rect(lx + 0.5, ly + 0.5, col_w_px - 1, row_h_px - 1);
                    ctx.clip();
                    if (esRotado) {
                        const cx = lx + col_w_px / 2;
                        const cy = ly + row_h_px / 2;
                        ctx.translate(cx, cy);
                        ctx.rotate(-Math.PI / 2);
                        const w = row_h_px - 2;
                        const h = col_w_px - 2;
                        const cellRatio = w / h;
                        const imgRatio = natW / natH;
                        let dw, dh;
                        if (imgRatio > cellRatio) { dw = w; dh = w / imgRatio; }
                        else { dh = h; dw = h * imgRatio; }
                        ctx.drawImage(fuente, -dw / 2, -dh / 2, dw, dh);
                    } else {
                        const cellRatio = (col_w_px - 2) / (row_h_px - 2);
                        const imgRatio = natW / natH;
                        let dw, dh;
                        if (imgRatio > cellRatio) { dw = col_w_px - 2; dh = dw / imgRatio; }
                        else { dh = row_h_px - 2; dw = dh * imgRatio; }
                        const dx = lx + 1 + ((col_w_px - 2) - dw) / 2;
                        const dy = ly + 1 + ((row_h_px - 2) - dh) / 2;
                        ctx.drawImage(fuente, dx, dy, dw, dh);
                    }
                    ctx.restore();
                    ctx.strokeStyle = '#f59e0b';
                    ctx.lineWidth = 0.5;
                    ctx.strokeRect(lx + 0.5, ly + 0.5, col_w_px - 1, row_h_px - 1);
                } else {
                    ctx.fillStyle = '#fef3c7';
                    ctx.fillRect(lx + 0.5, ly + 0.5, col_w_px - 1, row_h_px - 1);
                    ctx.strokeStyle = '#f59e0b';
                    ctx.lineWidth = 0.5;
                    ctx.strokeRect(lx + 0.5, ly + 0.5, col_w_px - 1, row_h_px - 1);
                }
            }
        }

        ctx.fillStyle = '#1c1c1e';
        ctx.font = 'bold 12px Inter, sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText(`Hoja ${i + 1} de ${n}`, x + sheet_w_px / 2, y - 8);

        ctx.fillStyle = '#8e8e93';
        ctx.font = '10px Inter, sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText(`${info.etiqPorHoja} etiq · ${info.columnas}×${info.filasHoja}`, x + sheet_w_px / 2, y + sheet_h_px + 13);

        ctx.fillStyle = '#8e8e93';
        ctx.font = '9px Inter, sans-serif';
        ctx.textAlign = 'right';
        ctx.fillText(`${info.anchoHoja.toFixed(2)} m`, x + sheet_w_px - 2, y + 11);
    }

    ctx.restore();
}

function dibujarPreviewEtiquetasDetalle(canvas, params) {
    if (!canvas || !params) return;

    if (esParamsUVJ(params)) {
        dibujarPreviewUVJ(canvas, params);
        return;
    }

    const ctx = canvas.getContext('2d');
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    const W = canvas.width, H = canvas.height;
    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = '#f8f6f4';
    ctx.fillRect(0, 0, W, H);
    const grupos = calcularPañosGrupos(params);
    if (grupos.length === 0) {
        ctx.fillStyle = '#8e8e93';
        ctx.font = '13px Inter, sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('Sin datos de paños', W/2, H/2);
        return;
    }
    const viewState = getCanvasViewState(canvas.id);
    ctx.save();
    ctx.translate(W/2 + viewState.offsetX, H/2 + viewState.offsetY);
    ctx.scale(viewState.scale, viewState.scale);
    ctx.translate(-W/2, -H/2);
    const nGrupos = grupos.length;
    const pad = 14, gapBetween = 26, topReserve = 28;
    const avail_w = W - 2 * pad - (nGrupos - 1) * gapBetween;
    const avail_h = H - 2 * pad - topReserve;
    const cell_w = avail_w / nGrupos;
    const ancho_real = params.ancho_real_usado || 1.34;
    const ancho_util = params.ancho_util_usado || ancho_real;
    const alto_cell_m = params.alto_cell_usado_m || 0.05;
    const ancho_cell_m = params.ancho_cell_usado_m || 0.05;
    const columnas = params.columnas || 1;
    const gap_m = (params.gap_usado_cm || 6.5) / 100.0;
    const centrar = params.centrar === undefined ? true : !!params.centrar;
    const esRotado = params.es_rotado === true;
    const fuente = imagenesFavoritasDetalle.get(canvas.id) || null;
    const fuenteLista = fuente && (
        (fuente instanceof HTMLImageElement && fuente.complete && fuente.naturalWidth > 0) ||
        (fuente instanceof HTMLCanvasElement && fuente.width > 0 && fuente.height > 0)
    );
    grupos.forEach((grupo, g) => {
        const filasGrupo = grupo.filas;
        if (filasGrupo <= 0) return;
        const paño_h_m = filasGrupo * alto_cell_m + gap_m;
        const paño_w_m = ancho_real;
        const scale = Math.min(cell_w / paño_w_m, avail_h / paño_h_m);
        const paño_w_px = paño_w_m * scale;
        const paño_h_px = paño_h_m * scale;
        const offsetX = pad + g * (cell_w + gapBetween) + (cell_w - paño_w_px) / 2;
        const offsetY = pad + topReserve + (avail_h - paño_h_px) / 2;
        ctx.fillStyle = 'rgba(0,0,0,0.06)';
        ctx.fillRect(offsetX, offsetY, paño_w_px, paño_h_px);
        ctx.strokeStyle = '#8e8e93';
        ctx.lineWidth = 1;
        ctx.strokeRect(offsetX, offsetY, paño_w_px, paño_h_px);
        const ancho_util_px = ancho_util * scale;
        const impresion_h_px = filasGrupo * alto_cell_m * scale;
        const gap_px = gap_m * scale;
        const ancho_cell_px = ancho_cell_m * scale;
        const alto_cell_px = alto_cell_m * scale;
        const total_pieces_w_px = columnas * ancho_cell_px;
        let offsetX_piezas = offsetX;
        if (centrar) offsetX_piezas = offsetX + (ancho_util_px - total_pieces_w_px) / 2;
        for (let f = 0; f < filasGrupo; f++) {
            for (let c = 0; c < columnas; c++) {
                const x = offsetX_piezas + c * ancho_cell_px;
                const y = offsetY + f * alto_cell_px;
                if (fuenteLista && ancho_cell_px > 8 && alto_cell_px > 8) {
                    const natW = fuente.naturalWidth || fuente.width;
                    const natH = fuente.naturalHeight || fuente.height;
                    ctx.save();
                    ctx.beginPath();
                    ctx.rect(x + 0.5, y + 0.5, ancho_cell_px - 1, alto_cell_px - 1);
                    ctx.clip();
                    if (esRotado) {
                        const cx = x + ancho_cell_px / 2;
                        const cy = y + alto_cell_px / 2;
                        ctx.translate(cx, cy);
                        ctx.rotate(-Math.PI / 2);
                        const w = alto_cell_px - 2;
                        const h = ancho_cell_px - 2;
                        const cellRatio = w / h;
                        const imgRatio = natW / natH;
                        let dw, dh;
                        if (imgRatio > cellRatio) { dw = w; dh = w / imgRatio; }
                        else { dh = h; dw = h * imgRatio; }
                        ctx.drawImage(fuente, -dw / 2, -dh / 2, dw, dh);
                    } else {
                        const cellRatio = (ancho_cell_px - 2) / (alto_cell_px - 2);
                        const imgRatio = natW / natH;
                        let dw, dh;
                        if (imgRatio > cellRatio) { dw = ancho_cell_px - 2; dh = dw / imgRatio; }
                        else { dh = alto_cell_px - 2; dw = dh * imgRatio; }
                        const dx = x + 1 + ((ancho_cell_px - 2) - dw) / 2;
                        const dy = y + 1 + ((alto_cell_px - 2) - dh) / 2;
                        ctx.drawImage(fuente, dx, dy, dw, dh);
                    }
                    ctx.restore();
                    ctx.strokeStyle = '#f59e0b';
                    ctx.lineWidth = 0.5;
                    ctx.strokeRect(x + 0.5, y + 0.5, ancho_cell_px - 1, alto_cell_px - 1);
                } else {
                    ctx.fillStyle = '#fef3c7';
                    ctx.fillRect(x + 0.5, y + 0.5, ancho_cell_px - 1, alto_cell_px - 1);
                    ctx.strokeStyle = '#f59e0b';
                    ctx.lineWidth = 0.5;
                    ctx.strokeRect(x + 0.5, y + 0.5, ancho_cell_px - 1, alto_cell_px - 1);
                }
            }
        }
        if (gap_px > 0.5) {
            ctx.fillStyle = 'rgba(245,158,11,0.35)';
            ctx.fillRect(offsetX, offsetY + impresion_h_px, paño_w_px, gap_px);
            ctx.strokeStyle = '#f59e0b';
            ctx.setLineDash([3, 2]);
            ctx.strokeRect(offsetX, offsetY + impresion_h_px, paño_w_px, gap_px);
            ctx.setLineDash([]);
        }
        ctx.fillStyle = '#1c1c1e';
        ctx.font = 'bold 12px Inter, sans-serif';
        ctx.textAlign = 'center';
        const label = grupo.count > 1 ? `×${grupo.count} paños` : `Paño ${g + 1}`;
        ctx.fillText(label, offsetX + paño_w_px / 2, offsetY - 10);
        ctx.fillStyle = '#1c1c1e';
        ctx.font = 'bold 10px Inter, sans-serif';
        ctx.textAlign = 'left';
        ctx.fillText(`${columnas}×${filasGrupo}`, offsetX_piezas + 4, offsetY + 12);
        ctx.fillStyle = '#8e8e93';
        ctx.font = '9px Inter, sans-serif';
        ctx.textAlign = 'right';
        ctx.fillText(`${ancho_real.toFixed(2)} m`, offsetX + paño_w_px - 4, offsetY + 11);
    });
    ctx.restore();
}

function dibujarPreviewCartelDetalle(canvas, params) {
    if (!canvas || !params) return;
    const ctx = canvas.getContext('2d');
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    const W = canvas.width, H = canvas.height;
    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = '#f8f6f4';
    ctx.fillRect(0, 0, W, H);
    const ancho_real = params.ancho_real_usado || 1.34;
    const ancho_util = params.ancho_util_usado || ancho_real;
    const alto_impresion_cm = params.alto_impresion_cm || 0;
    const gap_final_cm = params.gap_final_cm || 6.5;
    const cols = params.cols || 1;
    const filas = params.filas || 1;
    const cantidad = params.cantidad || 0;
    const centrar = params.centrar === undefined ? true : !!params.centrar;
    if (alto_impresion_cm <= 0) {
        ctx.fillStyle = '#8e8e93';
        ctx.font = '13px Inter, sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('Sin datos de impresión', W/2, H/2);
        return;
    }
    const viewState = getCanvasViewState(canvas.id);
    ctx.save();
    ctx.translate(W/2 + viewState.offsetX, H/2 + viewState.offsetY);
    ctx.scale(viewState.scale, viewState.scale);
    ctx.translate(-W/2, -H/2);
    const impresion_h_m = alto_impresion_cm / 100.0;
    const gap_m = gap_final_cm / 100.0;
    const total_h_m = impresion_h_m + gap_m;
    const pad = 24;
    const avail_w = W - 2 * pad;
    const avail_h = H - 2 * pad - 20;
    const scale = Math.min(avail_w / ancho_real, avail_h / total_h_m);
    const roll_w_px = ancho_real * scale;
    const roll_h_px = total_h_m * scale;
    const offsetX = (W - roll_w_px) / 2;
    const offsetY = pad + 20;
    ctx.fillStyle = 'rgba(0,0,0,0.06)';
    ctx.fillRect(offsetX, offsetY, roll_w_px, roll_h_px);
    ctx.strokeStyle = '#8e8e93';
    ctx.lineWidth = 1;
    ctx.strokeRect(offsetX, offsetY, roll_w_px, roll_h_px);
    const ancho_util_px = ancho_util * scale;
    const impresion_h_px = impresion_h_m * scale;
    const gap_px = gap_m * scale;
    const piece_w_m = (params.ancho_efectivo_cm || params.ancho || 100) / 100.0;
    const piece_h_m = (params.alto_efectivo_cm || params.alto || 200) / 100.0;
    const ancho_pieza_px = piece_w_m * scale;
    const alto_pieza_px = piece_h_m * scale;
    const total_pieces_w_px = cols * ancho_pieza_px;
    let offsetX_piezas = offsetX;
    if (centrar) offsetX_piezas = offsetX + (ancho_util_px - total_pieces_w_px) / 2;
    let count = 0;
    for (let f = 0; f < filas; f++) {
        for (let c = 0; c < cols; c++) {
            if (count >= cantidad) break;
            const x = offsetX_piezas + c * ancho_pieza_px;
            const y = offsetY + f * alto_pieza_px;
            ctx.fillStyle = '#bae6fd';
            ctx.fillRect(x + 0.5, y + 0.5, ancho_pieza_px - 1, alto_pieza_px - 1);
            ctx.strokeStyle = '#0ea5e9';
            ctx.lineWidth = 0.5;
            ctx.strokeRect(x + 0.5, y + 0.5, ancho_pieza_px - 1, alto_pieza_px - 1);
            count++;
        }
        if (count >= cantidad) break;
    }
    if (gap_px > 0.5) {
        ctx.fillStyle = 'rgba(245,158,11,0.35)';
        ctx.fillRect(offsetX, offsetY + impresion_h_px, roll_w_px, gap_px);
        ctx.strokeStyle = '#f59e0b';
        ctx.setLineDash([4, 3]);
        ctx.strokeRect(offsetX, offsetY + impresion_h_px, roll_w_px, gap_px);
        ctx.setLineDash([]);
    }
    ctx.fillStyle = '#1c1c1e';
    ctx.font = 'bold 12px Inter, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText(`${cols}×${filas} · ${cantidad} pieza${cantidad > 1 ? 's' : ''}`, W/2, offsetY - 8);
    ctx.fillStyle = '#1c1c1e';
    ctx.font = 'bold 10px Inter, sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText(`${cols}×${filas}`, offsetX_piezas + 4, offsetY + 12);
    if (gap_px > 8) {
        ctx.fillStyle = '#78350f';
        ctx.font = 'bold 9px Inter, sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('Gap 6.5 cm', offsetX + roll_w_px/2, offsetY + impresion_h_px + gap_px - 3);
    }
    ctx.fillStyle = '#8e8e93';
    ctx.font = '9px Inter, sans-serif';
    ctx.textAlign = 'right';
    ctx.fillText(`${ancho_real.toFixed(2)} m`, W - pad, offsetY + 11);
    ctx.restore();
}

function dibujarPlaceholder(canvas, texto) {
    try {
        const ctx = canvas.getContext('2d');
        ctx.setTransform(1, 0, 0, 1, 0, 0);
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        ctx.fillStyle = '#f8f6f4';
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.fillStyle = '#8e8e93';
        ctx.font = '13px Inter, sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(texto, canvas.width / 2, canvas.height / 2);
    } catch (_) {}
}

function inicializarCanvasesDetalle() {
    let dibujados = 0, saltados = 0, errores = 0;
    document.querySelectorAll('canvas[id^="preview-detalle-etiqueta-"], canvas[id^="preview-detalle-cartel-"]').forEach(canvas => {
        const tarjeta = canvas.closest('.tarjeta-linea');
        if (tarjeta && !tarjeta.classList.contains('open')) return;
        try {
            const ctx = canvas.getContext('2d');
            ctx.setTransform(1, 0, 0, 1, 0, 0);
            const raw = canvas.dataset.params || '';
            if (!raw || raw === '{}') {
                saltados++;
                dibujarPlaceholder(canvas, 'Sin datos de configuración');
                return;
            }
            let params;
            try { params = JSON.parse(raw); } catch (e) {
                errores++;
                dibujarPlaceholder(canvas, 'Datos inválidos');
                return;
            }
            if (!params || Object.keys(params).length === 0) {
                saltados++;
                dibujarPlaceholder(canvas, 'Sin datos de configuración');
                return;
            }
            if (canvas.id.startsWith('preview-detalle-etiqueta-')) {
                dibujarPreviewEtiquetasDetalle(canvas, params);
            } else {
                dibujarPreviewCartelDetalle(canvas, params);
            }
            dibujados++;
        } catch (e) {
            errores++;
            console.error('[detalle] error dibujando:', canvas.id, e);
            dibujarPlaceholder(canvas, 'Error al dibujar');
        }
    });
    console.log(`[detalle] canvases → dibujados: ${dibujados}, saltados: ${saltados}, errores: ${errores}`);
    precargarImagenesFavoritasDetalle();
}

function precargarImagenesFavoritasDetalle() {
    const canvases = document.querySelectorAll('canvas[id^="preview-detalle-etiqueta-"]');
    canvases.forEach(canvas => {
        const favId = canvas.dataset.favId;
        if (!favId) return;
        const tarjeta = canvas.closest('.tarjeta-linea');
        if (tarjeta && !tarjeta.classList.contains('open')) return;
        if (canvas.dataset.favCargado === '1') return;
        canvas.dataset.favCargado = '1';
        fetch(`/ordenes/api/favorito/${favId}`)
            .then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
            .then(fav => {
                if (!fav || !fav.archivo_url) return;
                if (fav.es_imagen) {
                    cargarImagenConFallback(fav.archivo_url)
                        .then(img => { imagenesFavoritasDetalle.set(canvas.id, img); redibujarCanvas(canvas.id); })
                        .catch(err => console.error('[fav] error cargando imagen:', err));
                } else if (fav.es_pdf) {
                    if (typeof renderizarPdfACanvasDetalle !== 'function') return;
                    renderizarPdfACanvasDetalle(fav.archivo_url, 800)
                        .then(pdfCanvas => { imagenesFavoritasDetalle.set(canvas.id, pdfCanvas); redibujarCanvas(canvas.id); })
                        .catch(err => console.error('[fav] error renderizando PDF:', err));
                }
            })
            .catch(err => {
                console.error('[fav] fetch falló para fav_id', favId, err);
                setTimeout(() => { canvas.dataset.favCargado = ''; }, 1500);
            });
    });
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', inicializarCanvasesDetalle);
} else {
    requestAnimationFrame(inicializarCanvasesDetalle);
}
window.addEventListener('load', inicializarCanvasesDetalle);
setTimeout(inicializarCanvasesDetalle, 300);
setTimeout(inicializarCanvasesDetalle, 1000);

// =============================================================
// MARCAR ORDEN COMO REVISADA (Fase 5.2)
// =============================================================
function marcarRevisada(orderId) {
    const btn = document.getElementById('ordRevisionBtn');
    const originalHTML = btn ? btn.innerHTML : '';
    if (btn) { btn.disabled = true; btn.textContent = 'Marcando...'; }

    fetch('/ordenes/' + orderId + '/marcar-revisada', {
        method: 'POST',
        headers: { 'X-Requested-With': 'XMLHttpRequest' }
    })
    .then(r => r.json())
    .then(data => {
        if (data && data.ok) {
            window.location.reload();
        } else {
            alert('Error: ' + ((data && data.error) || 'No se pudo marcar como revisada'));
            if (btn) { btn.disabled = false; btn.innerHTML = originalHTML; }
        }
    })
    .catch(err => {
        alert('Error de conexión: ' + err.message);
        if (btn) { btn.disabled = false; btn.innerHTML = originalHTML; }
    });
}

window.__CLIENTS_LIST__ = window.FORM_ORDEN.clientes;

const MARGEN_MESA_M = 0.002;
const CUT_LARGO_M = 0.04;
const GAP_DEFAULT_M = 0.065;
const ANCHO_REAL_DEFAULT = 1.34;
const ANCHO_UTIL_DEFAULT = 1.30;

const CS_ALERT_ICONS = {
    info:    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="16" x2="12" y2="12"></line><line x1="12" y1="8" x2="12.01" y2="8"></line></svg>',
    warning: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"></path><line x1="12" y1="9" x2="12" y2="13"></line><line x1="12" y1="17" x2="12.01" y2="17"></line></svg>',
    error:   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><line x1="15" y1="9" x2="9" y2="15"></line><line x1="9" y1="9" x2="15" y2="15"></line></svg>',
    success: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg>'
};
const CS_ALERT_TITLES = { info: 'Información', warning: 'Atención', error: 'Error', success: '¡Listo!' };

function csAlert(message, type = 'info', title = null, detalles = null) {
    const overlay = document.getElementById('csAlertOverlay');
    const box = document.getElementById('csAlertBox');
    const iconEl = document.getElementById('csAlertIcon');
    const titleEl = document.getElementById('csAlertTitle');
    const msgEl = document.getElementById('csAlertMessage');

    box.className = 'cs-alert-box ' + type;
    iconEl.innerHTML = CS_ALERT_ICONS[type] || CS_ALERT_ICONS.info;
    titleEl.textContent = title || CS_ALERT_TITLES[type] || '';

    if (Array.isArray(detalles) && detalles.length > 0) {
        msgEl.innerHTML = detalles.map(d => `
            <div class="cs-error-line">
                <span class="cs-error-num">${d.num}</span>
                <span class="cs-error-fields">
                    <strong>Línea ${d.num}:</strong> faltan ${d.campos.length === 1 ? 'el campo' : 'los campos'}
                    <em>${d.campos.join(', ')}</em>.
                </span>
            </div>
        `).join('');
    } else if (Array.isArray(message)) {
        msgEl.innerHTML = message.map(m => `<div style="margin-bottom:6px;">${m}</div>`).join('');
    } else {
        msgEl.innerHTML = String(message || '').split('\n').map(l => `<div>${l}</div>`).join('');
    }

    overlay.classList.add('active');
    setTimeout(() => {
        const btn = box.querySelector('.cs-alert-btn');
        if (btn) btn.focus();
    }, 100);
}
function csAlertClose() {
    const overlay = document.getElementById('csAlertOverlay');
    if (overlay) overlay.classList.remove('active');
}
document.addEventListener('keydown', e => { if (e.key === 'Escape') csAlertClose(); });
document.addEventListener('click', e => {
    const overlay = document.getElementById('csAlertOverlay');
    if (overlay && e.target === overlay) csAlertClose();
});

// ============ CONFIRMAR ============
let csConfirmCallback = null;
function csConfirm(message, callback, btnLabel = 'Eliminar') {
    document.getElementById('csConfirmMessage').textContent = message;
    const okBtn = document.getElementById('csConfirmOkBtn');
    okBtn.textContent = btnLabel;
    csConfirmCallback = callback;
    document.getElementById('csConfirmOverlay').classList.add('active');
    setTimeout(() => okBtn.focus(), 100);
}
function csConfirmClose() {
    const overlay = document.getElementById('csConfirmOverlay');
    if (overlay) overlay.classList.remove('active');
    csConfirmCallback = null;
}
document.addEventListener('keydown', e => { if (e.key === 'Escape') csConfirmClose(); });
document.addEventListener('DOMContentLoaded', function() {
    const okBtn = document.getElementById('csConfirmOkBtn');
    if (okBtn) {
        okBtn.addEventListener('click', function() {
            if (csConfirmCallback) {
                const cb = csConfirmCallback;
                csConfirmClose();
                cb();
            } else {
                csConfirmClose();
            }
        });
    }
    const overlay = document.getElementById('csConfirmOverlay');
    if (overlay) {
        overlay.addEventListener('click', function(e) {
            if (e.target === this) csConfirmClose();
        });
    }
});

// ============ OCULTAR / MOSTRAR PARAMS ============
function ocultarParams(paramsId, tipo) {
    // tipo: 'etiquetas' | 'carteles'
    const claseRow = (tipo === 'carteles') ? 'carteles-params-row' : 'etiquetas-params-row';
    const claseDiv = (tipo === 'carteles') ? '.carteles-params' : '.etiquetas-params';
    const paramsRow = document.querySelector(`tr.${claseRow}[data-params-id="${paramsId}"]`);
    if (!paramsRow) return;
    paramsRow.style.display = 'none';
    const paramsDiv = paramsRow.querySelector(claseDiv);
    if (paramsDiv) {
        paramsDiv.classList.remove('visible');
        paramsDiv.style.display = 'none';
    }
    const mainRow = document.querySelector(`tr.linea-fila[data-params-id="${paramsId}"]`);
    if (mainRow) {
        const tb = mainRow.querySelector('.toggle-etiquetas');
        if (tb) tb.textContent = 'Ver';
    }
}

function mostrarParams(paramsId, tipo) {
    const claseRow = (tipo === 'carteles') ? 'carteles-params-row' : 'etiquetas-params-row';
    const claseDiv = (tipo === 'carteles') ? '.carteles-params' : '.etiquetas-params';
    const paramsRow = document.querySelector(`tr.${claseRow}[data-params-id="${paramsId}"]`);
    if (!paramsRow) return;
    paramsRow.style.display = 'table-row';
    const paramsDiv = paramsRow.querySelector(claseDiv);
    if (paramsDiv) {
        paramsDiv.classList.add('visible');
        paramsDiv.style.display = 'block';
        setTimeout(() => {
            if (tipo === 'carteles') {
                try { calcularLineaCartel(paramsRow); } catch(e) {}
            } else {
                try { calcularLinea(paramsRow); } catch(e) {}
            }
        }, 100);
    }
    const mainRow = document.querySelector(`tr.linea-fila[data-params-id="${paramsId}"]`);
    if (mainRow) {
        const tb = mainRow.querySelector('.toggle-etiquetas');
        if (tb) tb.textContent = 'Ocultar';
    }
}

// ============ CLIENTE ============
function limpiarCliente() {
    const idInput = document.getElementById('client_id');
    const nameInput = document.getElementById('client_name');
    if (idInput) idInput.value = '';
    if (nameInput) { nameInput.value = ''; nameInput.focus(); }
    actualizarTagCliente();
    if (typeof cargarFavoritosCliente === 'function') cargarFavoritosCliente(null);
}

function actualizarTagCliente() {
    const idInput = document.getElementById('client_id');
    const shell = document.getElementById('clientShell');
    if (!shell) return;
    const tieneValor = idInput && idInput.value && idInput.value.trim() !== '';
    shell.classList.toggle('has-value', !!tieneValor);
}

// ============ CÁLCULO ÓPTIMO ============
function calcularTamañoOptimo(N, anchoImprimible, largoNominal, anchoReal, areaFacturada, gapM) {
    if (N < 1) return null;
    const candidatos = [];
    for (let c = 1; c <= N; c++) {
        if (N % c !== 0) continue;
        const r = N / c;
        const anchoCellMax = anchoImprimible / c;
        const anchoCm = (anchoCellMax - MARGEN_MESA_M) * 100;
        if (anchoCm < 1) continue;
        const altoCellMin = largoNominal / (r + 0.999);
        const altoCmMin = (altoCellMin - MARGEN_MESA_M) * 100;
        if (altoCmMin < 1) continue;
        const filasVerif = Math.floor(largoNominal / altoCellMin);
        if (filasVerif !== r) continue;
        const aspect = Math.max(anchoCm / altoCmMin, altoCmMin / anchoCm);
        if (aspect > 3.0) continue;
        const largoEtiquetas = r * altoCellMin;
        const largoTotal = largoEtiquetas + CUT_LARGO_M + gapM;
        const areaUtilRollo = anchoImprimible * largoTotal;
        const areaEtiquetas = r * altoCellMin * c * anchoCellMax;
        const mermaM2 = Math.max(0, areaUtilRollo - areaEtiquetas);
        const mermaPct = areaUtilRollo > 0 ? (mermaM2 / areaUtilRollo) * 100 : 0;
        candidatos.push({ ancho: anchoCm, alto: altoCmMin, cols: c, rows: r, mermaM2, mermaPct, area: anchoCm * altoCmMin, aspect });
    }
    if (candidatos.length === 0) return null;
    candidatos.sort((a, b) => {
        if (Math.abs(a.mermaPct - b.mermaPct) < 0.1) return a.aspect - b.aspect;
        return a.mermaPct - b.mermaPct;
    });
    return candidatos[0];
}

function calcularOptimo(btn) {
    const paramsDiv = btn.closest('.etiquetas-params');
    if (!paramsDiv) return;
    const isEdit = !!paramsDiv.querySelector('.ancho_etiqueta_edit');
    const prefix = isEdit ? '_edit' : '';
    const cantidadInput = paramsDiv.querySelector(`.cantidad_deseada${prefix}`);
    const anchoInput = paramsDiv.querySelector(`.ancho_etiqueta${prefix}`);
    const altoInput = paramsDiv.querySelector(`.alto_etiqueta${prefix}`);
    const anchoUtilInput = paramsDiv.querySelector(`.ancho_util_override${prefix}`);
    const resultadoEl = paramsDiv.querySelector('.optimo-resultado');

    const N = parseInt(cantidadInput.value);
    if (!N || N < 1) {
        csAlert('Ingresa una cantidad válida de etiquetas (número entero mayor a 0).', 'warning', 'Cantidad inválida');
        cantidadInput.focus();
        return;
    }
    let anchoUtil = parseFloat(anchoUtilInput.value) || ANCHO_UTIL_DEFAULT;
    const paramsRow = btn.closest('tr.etiquetas-params-row');
    const paramsId = paramsRow ? paramsRow.dataset.paramsId : null;
    const mainRow = paramsId ? document.querySelector(`tr.linea-fila[data-params-id="${paramsId}"]`) : null;
    if (!mainRow) { csAlert('No se pudo leer el área solicitada. Recarga la página.', 'error'); return; }

    let cantidadInputRow, unidadSelect, productoSelect;
    if (isEdit) {
        const archivoId = paramsId.replace('edit-', '');
        cantidadInputRow = mainRow.querySelector(`.cantidad-edit[data-archivo-id="${archivoId}"]`);
        unidadSelect = mainRow.querySelector(`.unidad-edit[data-archivo-id="${archivoId}"]`);
        productoSelect = mainRow.querySelector(`.producto-select-edit[data-archivo-id="${archivoId}"]`);
    } else {
        cantidadInputRow = mainRow.querySelector('input[name="cantidades[]"]');
        unidadSelect = mainRow.querySelector('select[name="unidades[]"]');
        productoSelect = mainRow.querySelector('select[name="productos_ids[]"]');
    }
    if (!cantidadInputRow || !unidadSelect) { csAlert('No se pudo leer el área. Verifica la fila.', 'error'); return; }
    const unidad = unidadSelect.value;
    if (unidad === 'unidades') {
        csAlert('El cálculo óptimo solo aplica cuando la unidad es "metros cuadrados (m²)".', 'warning');
        return;
    }
    const areaSolicitada = parseFloat(cantidadInputRow.value) || 0;
    if (areaSolicitada <= 0) {
        csAlert('Ingresa primero el área solicitada (m²) en la fila principal.', 'warning');
        cantidadInputRow.focus();
        return;
    }
    let anchoReal = ANCHO_REAL_DEFAULT;
    let gapM = GAP_DEFAULT_M;
    if (productoSelect) {
        const opt = productoSelect.options[productoSelect.selectedIndex];
        anchoReal = parseFloat(opt.getAttribute('data-ancho')) || ANCHO_REAL_DEFAULT;
        const gapCm = parseFloat(opt.getAttribute('data-gap')) || 6.5;
        gapM = gapCm / 100.0;
    }
    if (anchoUtil > anchoReal) anchoUtil = anchoReal;
    const anchoImprimible = anchoUtil - CUT_LARGO_M;
    const largoNominal = areaSolicitada / anchoUtil;
    const resultado = calcularTamañoOptimo(N, anchoImprimible, largoNominal, anchoReal, areaSolicitada, gapM);
    if (!resultado) {
        csAlert('No se pudo calcular un tamaño viable con esa cantidad. Prueba con menos etiquetas o un área distinta.', 'warning', 'Sin solución');
        return;
    }
    anchoInput.value = resultado.ancho.toFixed(2);
    altoInput.value = resultado.alto.toFixed(2);
    if (resultadoEl) {
        resultadoEl.innerHTML = `✅ Sugerido: <strong>${resultado.ancho.toFixed(2)}×${resultado.alto.toFixed(2)} cm</strong> (${resultado.cols}×${resultado.rows}) · Merma: <strong>${resultado.mermaPct.toFixed(1)}%</strong>`;
        resultadoEl.classList.add('visible');
    }
    setTimeout(() => {
        const trigger = new Event('change', { bubbles: true });
        anchoInput.dispatchEvent(trigger);
        altoInput.dispatchEvent(trigger);
    }, 50);
}

function validarAnchoUtil(input) {
    const valor = parseFloat(input.value);
    const row = input.closest('tr');
    const mainRow = row ? (row.previousElementSibling || document.querySelector(`tr.linea-fila[data-params-id="${row.dataset.paramsId}"]`)) : null;
    if (!mainRow) return true;
    const select = mainRow.querySelector('.producto-select-edit') || mainRow.querySelector('.producto-select');
    if (!select) return true;
    const opt = select.options[select.selectedIndex];
    const anchoReal = parseFloat(opt.getAttribute('data-ancho')) || 0;
    if (valor && anchoReal && valor > anchoReal + 0.001) {
        input.classList.add('input-error');
        input.title = `No puede superar el ancho real del rollo (${anchoReal} m)`;
        return false;
    } else {
        input.classList.remove('input-error');
        input.title = '';
        return true;
    }
}
function validarAnchoUtilEdit(input) {
    const valor = parseFloat(input.value);
    const anchoReal = parseFloat(input.getAttribute('data-ancho-rollo')) || 0;
    if (valor && anchoReal && valor > anchoReal + 0.001) {
        input.classList.add('input-error');
        input.title = `No puede superar el ancho real del rollo (${anchoReal} m)`;
        return false;
    } else {
        input.classList.remove('input-error');
        input.title = '';
        return true;
    }
}
function actualizarPlaceholderCantidad(unidadSelect) {
    const row = unidadSelect.closest('tr');
    if (!row) return;
    const cantidadInput = row.querySelector('input[name="cantidades[]"]') || row.querySelector('.cantidad-edit');
    if (!cantidadInput) return;
    if (unidadSelect.value === 'unidades') {
        cantidadInput.placeholder = 'Nº de etiquetas';
        cantidadInput.title = 'Cantidad de etiquetas a imprimir';
    } else {
        cantidadInput.placeholder = 'm²';
        cantidadInput.title = 'Área del paño (m²) que paga el cliente';
    }
}

function dibujarPreviewEtiquetas(canvasId, data) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const W = canvas.width, H = canvas.height;
    if (data) canvasDataCache.set(canvasId, data);
    data = canvasDataCache.get(canvasId);
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = '#f8f6f4';
    ctx.fillRect(0, 0, W, H);
    if (!data || !data.pañosGrupos || data.pañosGrupos.length === 0) {
        ctx.fillStyle = '#8e8e93';
        ctx.font = '13px Inter, sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('Vista previa', W/2, H/2);
        return;
    }
    const _viewState = getCanvasViewState(canvasId);
    ctx.save();
    ctx.translate(W/2 + _viewState.offsetX, H/2 + _viewState.offsetY);
    ctx.scale(_viewState.scale, _viewState.scale);
    ctx.translate(-W/2, -H/2);
    const grupos = data.pañosGrupos;
    const nGrupos = grupos.length;
    const pad = 12, gapBetween = 22, topReserve = 20;
    const avail_w = W - 2 * pad - (nGrupos - 1) * gapBetween;
    const avail_h = H - 2 * pad - topReserve;
    const cell_w = avail_w / nGrupos;
    const fuente = data.imagen && data.imagen.img ? data.imagen.img : null;
    const esRotado = data.imagen && data.imagen.esRotado === true;
    const fuenteLista = fuente && (
        (fuente instanceof HTMLImageElement && fuente.complete && fuente.naturalWidth > 0) ||
        (fuente instanceof HTMLCanvasElement && fuente.width > 0 && fuente.height > 0)
    );
    grupos.forEach((grupo, g) => {
        const filasGrupo = grupo.filas;
        if (filasGrupo <= 0) return;
        const paño_h_m = filasGrupo * data.alto_cell + data.gap;
        const paño_w_m = data.ancho_real;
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
        const ancho_util_px = data.ancho_util * scale;
        const impresion_h_px = filasGrupo * data.alto_cell * scale;
        const gap_px = data.gap * scale;
        const cols = data.cols || 1;
        const ancho_cell_px = data.ancho_cell * scale;
        const alto_cell_px = data.alto_cell * scale;
        const total_pieces_w_px = cols * ancho_cell_px;
        let offsetX_piezas = offsetX;
        if (data.centrar) offsetX_piezas = offsetX + (ancho_util_px - total_pieces_w_px) / 2;
        for (let f = 0; f < filasGrupo; f++) {
            for (let c = 0; c < cols; c++) {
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
        ctx.font = 'bold 11px Inter, sans-serif';
        ctx.textAlign = 'center';
        const label = grupo.count > 1 ? `×${grupo.count}` : `Paño ${g + 1}`;
        ctx.fillText(label, offsetX + paño_w_px / 2, offsetY - 6);
        ctx.fillStyle = '#1c1c1e';
        ctx.font = 'bold 9px Inter, sans-serif';
        ctx.textAlign = 'left';
        ctx.fillText(`${cols}×${filasGrupo}`, offsetX_piezas + 4, offsetY + 11);
        ctx.fillStyle = '#8e8e93';
        ctx.font = '8px Inter, sans-serif';
        ctx.textAlign = 'right';
        ctx.fillText(`${data.ancho_real.toFixed(2)} m`, offsetX + paño_w_px - 3, offsetY + 10);
    });
    ctx.restore();
}

function dibujarPreviewCartel(canvasId, simData) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const W = canvas.width, H = canvas.height;
    if (simData) canvasDataCache.set(canvasId, simData);
    simData = canvasDataCache.get(canvasId);
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = '#f8f6f4';
    ctx.fillRect(0, 0, W, H);
    if (!simData || simData.error || !simData.filas || !simData.ancho_real) {
        ctx.fillStyle = '#8e8e93';
        ctx.font = '13px Inter, sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText(simData && simData.error ? '⚠️ No cabe en el rollo' : 'Vista previa', W/2, H/2);
        return;
    }
    const _viewState = getCanvasViewState(canvasId);
    ctx.save();
    ctx.translate(W/2 + _viewState.offsetX, H/2 + _viewState.offsetY);
    ctx.scale(_viewState.scale, _viewState.scale);
    ctx.translate(-W/2, -H/2);
    const roll_w_m = simData.ancho_real;
    const ancho_util_m = simData.ancho_util;
    const impresion_h_m = (simData.alto_impresion_cm || 0) / 100.0;
    const gap_m = (simData.gap_final_cm || 6.5) / 100.0;
    const total_h_m = impresion_h_m + gap_m;
    const centrar = simData.centrar !== false;
    const pad = 14;
    const avail_w = W - 2 * pad;
    const avail_h = H - 2 * pad;
    const scale = Math.min(avail_w / roll_w_m, avail_h / total_h_m);
    const roll_w_px = roll_w_m * scale;
    const roll_h_px = total_h_m * scale;
    const offsetX = (W - roll_w_px) / 2;
    const offsetY = (H - roll_h_px) / 2;
    ctx.fillStyle = 'rgba(0,0,0,0.06)';
    ctx.fillRect(offsetX, offsetY, roll_w_px, roll_h_px);
    ctx.strokeStyle = '#8e8e93';
    ctx.lineWidth = 1;
    ctx.strokeRect(offsetX, offsetY, roll_w_px, roll_h_px);
    const ancho_util_px = ancho_util_m * scale;
    const impresion_h_px = impresion_h_m * scale;
    const cols = simData.cols || 1;
    const filas = simData.filas || 1;
    const cantidad = simData.cantidad || 0;
    const piece_w_m = (simData.ancho_efectivo_cm || simData.ancho_cm) / 100.0;
    const piece_h_m = (simData.alto_efectivo_cm || simData.alto_cm) / 100.0;
    const ancho_pieza_px = piece_w_m * scale;
    const alto_pieza_px = piece_h_m * scale;
    const total_pieces_width_px = cols * ancho_pieza_px;
    let offsetX_piezas = offsetX;
    if (centrar) offsetX_piezas = offsetX + (ancho_util_px - total_pieces_width_px) / 2;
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
    const gap_px = gap_m * scale;
    ctx.fillStyle = 'rgba(245,158,11,0.35)';
    ctx.fillRect(offsetX, offsetY + impresion_h_px, roll_w_px, gap_px);
    ctx.strokeStyle = '#f59e0b';
    ctx.setLineDash([4, 3]);
    ctx.strokeRect(offsetX, offsetY + impresion_h_px, roll_w_px, gap_px);
    ctx.setLineDash([]);
    ctx.fillStyle = '#1c1c1e';
    ctx.font = 'bold 10px Inter, sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText(`${cols}×${filas}`, offsetX_piezas + 4, offsetY + 12);
    if (gap_px > 8) {
        ctx.fillStyle = '#78350f';
        ctx.font = 'bold 9px Inter, sans-serif';
        ctx.fillText('Gap 6.5cm', offsetX + 4, offsetY + impresion_h_px + gap_px - 3);
    }
    ctx.fillStyle = '#8e8e93';
    ctx.font = '9px Inter, sans-serif';
    ctx.textAlign = 'right';
    ctx.fillText(`${roll_w_m.toFixed(2)} m`, W - pad, offsetY + 10);
    ctx.restore();
}

// ============ FAVORITOS ============
let favoritosCliente = [];
let favoritosTargetRow = null;
const imagenesFavoritas = new Map();
const thumbnailsFavoritos = new Map();

async function renderizarPdfACanvas(url, targetWidth = 600) {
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

const canvasViewState = new Map();
const canvasDataCache = new Map();

function getCanvasViewState(canvasId) {
    if (!canvasViewState.has(canvasId)) {
        canvasViewState.set(canvasId, { scale: 1, offsetX: 0, offsetY: 0 });
    }
    return canvasViewState.get(canvasId);
}

function actualizarZoomLabel(canvasId) {
    const state = getCanvasViewState(canvasId);
    const wrap = document.querySelector(`canvas[id="${canvasId}"]`);
    if (!wrap) return;
    const formGroup = wrap.closest('.form-group');
    if (!formGroup) return;
    const label = formGroup.querySelector('.preview-zoom-controls .zoom-label');
    if (label) label.textContent = state.scale.toFixed(1) + 'x';
}

function redibujarCanvas(canvasId) {
    const data = canvasDataCache.get(canvasId);
    if (!data) return;
    if (canvasId.startsWith('preview-etiqueta-')) {
        dibujarPreviewEtiquetas(canvasId, data);
    } else if (canvasId.startsWith('preview-cartel-')) {
        dibujarPreviewCartel(canvasId, data);
    }
}

function zoomCanvasBtn(btn, factor) {
    const wrap = btn.closest('.form-group')?.querySelector('.preview-canvas-wrap canvas');
    if (!wrap) return;
    const state = getCanvasViewState(wrap.id);
    state.scale = Math.max(0.2, Math.min(10, state.scale * factor));
    actualizarZoomLabel(wrap.id);
    redibujarCanvas(wrap.id);
}

function resetCanvasZoomBtn(btn) {
    const wrap = btn.closest('.form-group')?.querySelector('.preview-canvas-wrap canvas');
    if (!wrap) return;
    const state = getCanvasViewState(wrap.id);
    state.scale = 1; state.offsetX = 0; state.offsetY = 0;
    actualizarZoomLabel(wrap.id);
    redibujarCanvas(wrap.id);
}

let _draggingCanvas = null;
let _dragStartX = 0, _dragStartY = 0;



document.addEventListener('mousedown', (e) => {
    if (e.button !== 0) return;
    const canvas = e.target.closest('canvas[id^="preview-etiqueta-"], canvas[id^="preview-cartel-"]');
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

function cargarFavoritosCliente(clientId) {
    if (!clientId) {
        favoritosCliente = [];
        actualizarFavBars();
        return;
    }
    fetch(`/ordenes/api/favoritos-cliente/${clientId}`)
        .then(r => r.json())
        .then(data => {
            favoritosCliente = data.favoritos || [];
            actualizarFavBars();
        })
        .catch(err => {
            console.error('Error cargando favoritos:', err);
            favoritosCliente = [];
            actualizarFavBars();
        });
}

function actualizarFavBars() {
    const clientNameEl = document.getElementById('client_name');
    const clientName = clientNameEl ? clientNameEl.value.trim() : '';
    document.querySelectorAll('.fav-picker-bar').forEach(bar => {
        if (favoritosCliente.length > 0) {
            bar.style.display = 'flex';
            const nameSpan = bar.querySelector('.fav-client-name');
            if (nameSpan) nameSpan.textContent = clientName || 'cliente';
        } else {
            bar.style.display = 'none';
        }
    });
}

function escapeFavHtml(str) {
    if (str == null) return '';
    return String(str).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}

function abrirFavoritosPicker(btn) {
    if (favoritosCliente.length === 0) {
        csAlert('Este cliente no tiene etiquetas favoritas guardadas.', 'info');
        return;
    }
    favoritosTargetRow = btn.closest('tr.etiquetas-params-row');
    if (!favoritosTargetRow) return;

    const body = document.getElementById('favPickerBody');
    body.innerHTML = favoritosCliente.map(f => {
        const usoHtml = f.veces_usado > 0
            ? `<div class="fav-pick-uso">🖨️ ${f.veces_usado} ${f.veces_usado === 1 ? 'vez' : 'veces'} impresa</div>`
            : '';
        let thumbHtml;
        if (f.archivo_url && f.es_imagen) {
            thumbHtml = `<img src="${f.archivo_url}" alt="" loading="lazy">`;
        } else if (f.archivo_url && f.es_pdf) {
            thumbHtml = `<div class="fav-pick-pdf-loading" data-pdf-url="${f.archivo_url}" data-pdf-id="${f.id}">⏳</div>`;
        } else {
            thumbHtml = '<span style="color:#a8854f; font-size:32px;">⭐</span>';
        }
        return `
            <div class="fav-pick-card" onclick="aplicarFavorito(${f.id})">
                <div class="fav-pick-thumb">${thumbHtml}</div>
                <div class="fav-pick-name">${escapeFavHtml(f.nombre)}</div>
                <div class="fav-pick-dim">${f.ancho_cm}×${f.alto_cm} cm</div>
                ${usoHtml}
                <div class="fav-pick-actions">
                    <button type="button" class="fav-pick-btn primary"
                            onclick="event.stopPropagation(); aplicarFavorito(${f.id})">
                        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                            <polyline points="20 6 9 17 4 12"></polyline>
                        </svg>
                        Seleccionar
                    </button>
                </div>
            </div>
        `;
    }).join('');

    document.getElementById('favPickerOverlay').classList.add('active');
    document.body.style.overflow = 'hidden';

    body.querySelectorAll('.fav-pick-pdf-loading').forEach(async (el) => {
        const url = el.dataset.pdfUrl;
        const favId = el.dataset.pdfId;
        try {
            if (thumbnailsFavoritos.has(favId)) {
                el.outerHTML = `<img src="${thumbnailsFavoritos.get(favId)}" alt="" style="width:100%;height:100%;object-fit:contain;">`;
                return;
            }
            const canvas = await renderizarPdfACanvas(url, 400);
            const dataUrl = canvas.toDataURL('image/jpeg', 0.85);
            thumbnailsFavoritos.set(favId, dataUrl);
            el.outerHTML = `<img src="${dataUrl}" alt="" style="width:100%;height:100%;object-fit:contain;">`;
        } catch (e) {
            console.error('Error renderizando preview PDF:', e);
            el.outerHTML = '<span class="pdf-ico" style="color:#dc2626;font-size:32px;">📄</span>';
        }
    });
}

function cerrarFavPreview() {
    const overlay = document.getElementById('favPreviewOverlay');
    if (!overlay) return;
    overlay.classList.remove('active');
    const bodyEl = document.getElementById('favPreviewBody');
    if (bodyEl) bodyEl.innerHTML = '';
}

function registrarFavIdUsado(targetRow, favId) {
    const paramsId = targetRow.dataset.paramsId;
    const isEdit = paramsId && paramsId.startsWith('edit-');
    const mainRow = document.querySelector(`tr.linea-fila[data-params-id="${paramsId}"]`);
    if (!mainRow) return;
    let hidden;
    if (isEdit) {
        const archivoId = paramsId.replace('edit-', '');
        hidden = mainRow.querySelector(`input[name="fav_id_${archivoId}"]`);
        if (!hidden) {
            hidden = document.createElement('input');
            hidden.type = 'hidden';
            hidden.name = `fav_id_${archivoId}`;
            mainRow.appendChild(hidden);
        }
    } else {
        hidden = mainRow.querySelector('input[name="fav_ids_new[]"]');
        if (!hidden) {
            hidden = document.createElement('input');
            hidden.type = 'hidden';
            hidden.name = 'fav_ids_new[]';
            mainRow.appendChild(hidden);
        }
    }
    hidden.value = favId;
}

function aplicarFavorito(favId) {
    const fav = favoritosCliente.find(x => x.id === favId);
    if (!fav || !favoritosTargetRow) { cerrarFavPicker(); return; }
    const targetRow = favoritosTargetRow;
    const paramsId = targetRow.dataset.paramsId;
    const isEdit = paramsId && paramsId.startsWith('edit-');
    const prefix = isEdit ? '_edit' : '';
    const paramsDiv = targetRow.querySelector('.etiquetas-params');
    if (!paramsDiv) { cerrarFavPicker(); return; }

    const anchoInput = paramsDiv.querySelector(`.ancho_etiqueta${prefix}`);
    const altoInput = paramsDiv.querySelector(`.alto_etiqueta${prefix}`);
    if (anchoInput) anchoInput.value = fav.ancho_cm;
    if (altoInput) altoInput.value = fav.alto_cm;

    const mainRow = document.querySelector(`tr.linea-fila[data-params-id="${paramsId}"]`);
    if (mainRow) {
        let nombreInput = isEdit
            ? mainRow.querySelector(`input[name="nombre_visible_${paramsId.replace('edit-','')}"]`)
            : mainRow.querySelector('input[name="nombres_visibles[]"]');
        if (nombreInput) nombreInput.value = fav.nombre;
    }

    const recalcular = () => setTimeout(() => {
        try { if (typeof calcularLinea === 'function') calcularLinea(targetRow); }
        catch(e) { console.error(e); }
    }, 30);

    if (fav.es_imagen && fav.archivo_url) {
        targetRow.dataset.favImageTipo = 'image';
        const img = new Image();
        img.crossOrigin = 'anonymous';
        img.onload = function() { imagenesFavoritas.set(paramsId, img); recalcular(); };
        img.onerror = function() { imagenesFavoritas.delete(paramsId); targetRow.dataset.favImageTipo = ''; recalcular(); };
        img.src = fav.archivo_url;
    } else if (fav.es_pdf && fav.archivo_url) {
        targetRow.dataset.favImageTipo = 'pdf';
        renderizarPdfACanvas(fav.archivo_url, 800)
            .then(canvas => { imagenesFavoritas.set(paramsId, canvas); recalcular(); })
            .catch(err => { console.warn('No se pudo renderizar PDF:', err); imagenesFavoritas.delete(paramsId); recalcular(); });
    } else {
        imagenesFavoritas.delete(paramsId);
        targetRow.dataset.favImageTipo = '';
        recalcular();
    }

    registrarFavIdUsado(targetRow, fav.id);
    cerrarFavPicker();
    csAlert(`Aplicado: ${fav.nombre} · ${fav.ancho_cm}×${fav.alto_cm} cm`, 'success', '⭐ Etiqueta cargada');
}

function cerrarFavPicker() {
    const overlay = document.getElementById('favPickerOverlay');
    if (overlay) overlay.classList.remove('active');
    document.body.style.overflow = '';
    favoritosTargetRow = null;
}

function abrirModalCliente() { document.getElementById('modalCliente').style.display = 'block'; }
function cerrarModalCliente() {
    document.getElementById('modalCliente').style.display = 'none';
    document.getElementById('formNuevoCliente').reset();
}
function guardarNuevoCliente() {
    const nombre = document.getElementById('nuevo_cliente_nombre').value.trim();
    if (!nombre) { csAlert('El nombre es obligatorio', 'warning'); return; }
    const telefono = document.getElementById('nuevo_cliente_telefono').value.trim();
    const email = document.getElementById('nuevo_cliente_email').value.trim();
    const direccion = document.getElementById('nuevo_cliente_direccion').value.trim();
    fetch(window.FORM_ORDEN.urls.crearCliente, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ nombre, telefono, email, direccion })
    })
    .then(response => response.json())
    .then(data => {
        if (data.error) { csAlert(data.error, 'error'); return; }
        if (!window.__CLIENTS_LIST__) window.__CLIENTS_LIST__ = [];
        window.__CLIENTS_LIST__.push({ id: data.id, nombre: data.nombre, referencia: data.referencia || '' });
        document.getElementById('client_name').value = data.nombre;
        document.getElementById('client_id').value = data.id;
        actualizarTagCliente();
        if (typeof cargarFavoritosCliente === 'function') cargarFavoritosCliente(data.id);
        cerrarModalCliente();
    })
    .catch(error => csAlert('Error al crear el cliente: ' + error, 'error'));
}
window.onclick = function(event) {
    const modal = document.getElementById('modalCliente');
    if (event.target === modal) cerrarModalCliente();
}

// ============ CUSTOM SELECT (solo fuera de la tabla) ============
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

    // Auto-activar búsqueda si hay muchas opciones o si el select lo pide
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
        // Evitar que clicks dentro del search cierren el menú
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
            valueEl.textContent = opt ? opt.textContent : '-- Seleccionar --';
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
            if (filteredIndexes.length - 1 === highlightedIndex) item.classList.add('highlighted');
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
            item.addEventListener('mouseenter', () => {
                highlightedIndex = filteredIndexes.length - 1;
                updateHighlight();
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
        const menuH = Math.min(320, menu.scrollHeight || 200);
        const spaceBelow = window.innerHeight - rect.bottom;
        menu.style.left = rect.left + 'px';
        menu.style.width = rect.width + 'px';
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
        // Foco automático en el search cuando se abre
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

    // Cerrar menú al scrollear la página (NO cuando se scrollea dentro del menú)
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

// ============================================
// MARCAR CAMPOS CON ERROR (inline highlight)
// ============================================
function marcarCamposConError(errores) {
    // Limpiar highlights previos
    document.querySelectorAll('.cs-field-error').forEach(el => el.classList.remove('cs-field-error'));

    errores.forEach(err => {
        const row = document.querySelector(`tr.linea-fila[data-num-linea="${err.num}"]`);
        if (!row) return;

        err.campos.forEach(campo => {
            let selector = null;
            if (campo === 'Nombre visible') {
                selector = 'input[name^="nombre_visible_"], input[name="nombres_visibles[]"]';
            } else if (campo === 'Material (Producto)') {
                selector = 'select[name^="producto_"], select[name="productos_ids[]"]';
            } else if (campo === 'Cantidad') {
                selector = 'input[name^="cantidad_"], input[name="cantidades[]"]';
            } else if (campo === 'Unidad') {
                selector = 'select[name^="unidad_"], select[name="unidades[]"]';
            } else if (campo === 'Proyecto/Producto') {
                selector = 'select[name="proyecto_linea[]"]';
            }
            if (!selector) return;

            const el = row.querySelector(selector);
            if (!el) return;

            el.classList.add('cs-field-error');

            // Auto-limpiar al primer cambio del usuario
            const limpiar = () => el.classList.remove('cs-field-error');
            el.addEventListener('input', limpiar, { once: true });
            el.addEventListener('change', limpiar, { once: true });
        });
    });
}

// ============ LÍNEAS DINÁMICAS ============
let nuevaLineaCounter = 0;
const productosData = window.FORM_ORDEN.productos;
const materialesCartel = window.FORM_ORDEN.materialesCartel;

function actualizarEmptyState() {
    const tbody = document.getElementById('cuerpoLineas');
    const emptyEl = document.getElementById('emptyLineasState');
    if (!tbody || !emptyEl) return;
    const filasReales = tbody.querySelectorAll('tr.linea-fila').length;
    emptyEl.style.display = filasReales === 0 ? 'block' : 'none';
}
// ============================================
// VALIDACIÓN DE LÍNEAS DE TRABAJO
// Devuelve { valid, errores: [{num, campos[]}] }
// ============================================
function validarLineasTrabajo() {
    const tbody = document.getElementById('cuerpoLineas');
    if (!tbody) return { valid: true, errores: [] };

    const filas = tbody.querySelectorAll('tr.linea-fila');
    const errores = [];

    filas.forEach((row) => {
        // Saltar filas eliminadas u ocultas
        if (row.dataset.eliminado === 'true') return;
        if (row.style.display === 'none') return;

        const num = parseInt(row.dataset.numLinea) || (errores.length + 1);
        const tipo = (row.dataset.tipo || 'otros').toLowerCase();
        const camposFaltantes = [];

        // 1) Nombre visible
        const nombreInput = row.querySelector(
            'input[name^="nombre_visible_"], input[name="nombres_visibles[]"]'
        );
        if (nombreInput && !nombreInput.value.trim()) {
            camposFaltantes.push('Nombre visible');
        }

        // 2) Material (Producto)
        const productoSelect = row.querySelector(
            'select[name^="producto_"], select[name="productos_ids[]"]'
        );
        if (productoSelect && !productoSelect.value) {
            camposFaltantes.push('Material (Producto)');
        }

        // 3) Cantidad — solo si NO es cartel (en cartel está oculto)
        if (tipo !== 'cartel') {
            const cantidadInput = row.querySelector(
                'input[name^="cantidad_"], input[name="cantidades[]"]'
            );
            if (cantidadInput && cantidadInput.style.display !== 'none') {
                const v = (cantidadInput.value || '').trim();
                if (!v || isNaN(parseFloat(v)) || parseFloat(v) <= 0) {
                    camposFaltantes.push('Cantidad');
                }
            }
        }

        // 4) Unidad — solo si NO es cartel
        if (tipo !== 'cartel') {
            const unidadSelect = row.querySelector(
                'select[name^="unidad_"], select[name="unidades[]"]'
            );
            if (unidadSelect && unidadSelect.style.display !== 'none' && !unidadSelect.value) {
                camposFaltantes.push('Unidad');
            }
        }

        // 5) Proyecto/Producto — solo en filas nuevas (las de edición ya tienen tipo fijo)
        const proyectoSelect = row.querySelector('select[name="proyecto_linea[]"]');
        if (proyectoSelect && !proyectoSelect.value) {
            camposFaltantes.push('Proyecto/Producto');
        }

        if (camposFaltantes.length > 0) {
            errores.push({ num, campos: camposFaltantes });
        }
    });

    return { valid: errores.length === 0, errores };
}

function agregarLinea() {
    const tbody = document.getElementById('cuerpoLineas');
    const idx = nuevaLineaCounter++;
    const paramsId = 'params-' + idx;

    const row = document.createElement('tr');
    row.className = 'linea-fila';
    row.dataset.nuevo = 'true';
    row.dataset.paramsId = paramsId;
    row.dataset.tipo = 'otros';

    let prodOptions = '<option value="">-- Seleccionar --</option>';
    for (let p of productosData) {
        prodOptions += `<option value="${p.id}" 
            data-ancho="${p.ancho_rollo || ''}" 
            data-ancho-rollo="${p.ancho_rollo || ''}"
            data-formato="${p.formato || 'rollo'}"
            data-ancho-util-hoja="${p.ancho_util_hoja || 0.96}"
            data-area-por-hoja="${p.area_por_hoja || 0.44}"
            data-gap="${p.gap_panno_cm || 6.5}">
            ${p.nombre} (stock: ${p.stock})
        </option>`;
    }

    row.innerHTML = `
        <td data-label="Nombre visible">
            <input type="hidden" name="fav_ids_new[]" value="">
            <input type="text" name="nombres_visibles[]" placeholder="Nombre visible">
            <div class="linea-extras">
                <label class="linea-uvj" title="Impresión UVJ"><input type="checkbox" name="uvj_nuevo[]" value="1"> UVJ</label>
            </div>
        </td>
        <td data-label="Material (Producto)">
            <select name="productos_ids[]" class="producto-select">${prodOptions}</select>
        </td>
        <td data-label="Cantidad" class="col-cantidad">
            <span class="cartel-dash" style="display:none;">-</span>
            <input type="number" step="0.01" name="cantidades[]" placeholder="m²">
        </td>
        <td data-label="Unidad" class="col-unidad">
            <span class="cartel-dash" style="display:none;">-</span>
            <select name="unidades[]" class="unidad-select">
                <option value="m2" selected>metros cuadrados (m²)</option>
                <option value="unidades">unidades</option>
            </select>
        </td>
        <td data-label="Proyecto/Producto">
            <select name="proyecto_linea[]" class="proyecto-linea" data-params-id="${paramsId}">
                <option value="">-- Seleccionar --</option>
                <option value="etiquetas">Etiquetas</option>
                <option value="cartel">Cartel</option>
                <option value="otros">Otros</option>
            </select>
            <button type="button" class="btn btn-sm btn-outline toggle-etiquetas" data-params-id="${paramsId}" style="display:none; margin-left:4px;"></button>
        </td>
        <td data-label="Acciones" class="td-hidden-label" style="text-align:right;">
            <button type="button" class="btn-eliminar" onclick="eliminarLinea(this)" title="Eliminar línea">
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                    <polyline points="3 6 5 6 21 6"></polyline>
                    <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path>
                </svg>
            </button>
        </td>
    `;

    tbody.appendChild(row);
    row.dataset.numLinea = tbody.querySelectorAll('tr.linea-fila').length;

    const paramsRow = document.createElement('tr');
    paramsRow.className = 'etiquetas-params-row';
    paramsRow.dataset.paramsId = paramsId;
    paramsRow.dataset.paramsRow = 'true';
    paramsRow.style.display = 'none';
    paramsRow.innerHTML = `
        <td colspan="6">
            <div class="etiquetas-params" id="etiquetas-params-${paramsId}">
                <div class="fav-picker-bar" style="display:none;">
                    <span class="fav-picker-info">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                            <polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"></polygon>
                        </svg>
                        <strong>Favoritos de <span class="fav-client-name">cliente</span></strong>
                    </span>
                    <button type="button" class="btn-fav-picker" onclick="abrirFavoritosPicker(this)">
                        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                            <line x1="8" y1="6" x2="21" y2="6"></line>
                            <line x1="8" y1="12" x2="21" y2="12"></line>
                            <line x1="8" y1="18" x2="21" y2="18"></line>
                            <line x1="3" y1="6" x2="3.01" y2="6"></line>
                            <line x1="3" y1="12" x2="3.01" y2="12"></line>
                            <line x1="3" y1="18" x2="3.01" y2="18"></line>
                        </svg>
                        Elegir favorito
                    </button>
                </div>
                <div class="form-grid-2">
                    <div class="form-group">
                        <label>Ancho (cm)</label>
                        <input type="number" step="0.01" min="0.01" class="ancho_etiqueta" name="ancho_etiqueta[]" value="10">
                    </div>
                    <div class="form-group">
                        <label>Alto (cm)</label>
                        <input type="number" step="0.01" min="0.01" class="alto_etiqueta" name="alto_etiqueta[]" value="10">
                    </div>
                </div>
                <div class="form-group">
                    <label>¿El cliente sabe cuántas etiquetas quiere? <span style="font-weight:400; color:#8e8e93; text-transform:none; letter-spacing:0; font-size:11px;">(sugerimos el tamaño con menor merma)</span></label>
                    <div class="calcular-optimo-wrap">
                        <input type="number" min="1" step="1" class="cantidad_deseada" placeholder="Ej. 240">
                        <button type="button" class="btn-calcular-optimo" onclick="calcularOptimo(this)">
                            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                                <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"></polygon>
                            </svg>
                            Sugerir tamaño
                        </button>
                    </div>
                    <span class="optimo-hint">El sistema buscará el tamaño que minimice la merma operativa manteniendo esa cantidad de etiquetas.</span>
                    <span class="optimo-resultado"></span>
                </div>
                <div class="form-group">
                    <label>Ancho útil (m) <span style="font-weight:400; color:#8e8e93; text-transform:none; letter-spacing:0; font-size:11px;">(por defecto 1.30, máx. ancho real del rollo)</span></label>
                    <input type="number" step="0.01" min="0.01" class="ancho_util_override" name="ancho_util_override[]" value="1.30" placeholder="Ej. 1.30" oninput="validarAnchoUtil(this)">
                </div>
                <div class="form-group">
                    <label>Precio (USD/m²)</label>
                    <input type="text" inputmode="decimal" class="precio_etiqueta" name="precio_etiqueta[]" value="10">
                </div>
                <div class="checkbox-grid">
                    <label><input type="checkbox" class="mesa_etiqueta" name="mesa_etiqueta[]" value="1" checked> Margen de mesa (2 mm)</label>
                    <label><input type="checkbox" class="girar_etiqueta" name="girar_etiqueta[]" value="1"> Girar 90° (manual)</label>
                    <label><input type="checkbox" class="auto_girar_etiqueta" name="auto_girar_etiqueta[]" value="1" checked>Modo Inteligente</label>
                    <label><input type="checkbox" class="centrar_etiqueta" name="centrar_etiqueta[]" value="1" checked>Centrar en el rollo</label>
                </div>
                <div class="form-group">
                    <label>Vista previa</label>
                    <div class="preview-canvas-wrap">
                        <canvas id="preview-etiqueta-${paramsId}" width="500" height="220"></canvas>
                    </div>
                    <div class="preview-legend">
                        <span class="item"><span class="swatch" style="background:#fef3c7;border:1px solid #f59e0b;"></span> Etiqueta</span>
                        <span class="item"><span class="swatch" style="background:rgba(0,0,0,0.06);"></span> Borde rollo</span>
                        <span class="item"><span class="swatch" style="background:rgba(245,158,11,0.35);border:1px dashed #f59e0b;"></span> Gap/Cut</span>
                    </div>
                </div>
                <div class="calc-result-linea">
                    <div class="item"><span class="label">Etiquetas producidas</span><span class="value etiquetas_por_m2_display">—</span><span class="hint filas_cols_display">—</span></div>
                    <div class="item"><span class="label">Área solicitada</span><span class="value area_total_display">—</span><span class="hint area_formula_display">—</span></div>
                    <div class="item"><span class="label">Material consumido</span><span class="value material_consumido_display">—</span><span class="hint largo_total_display">—</span></div>
                    <div class="item"><span class="label">Costo estimado</span><span class="value costo_estimado_display">—</span></div>
                    <div class="item"><span class="label">Merma operativa</span><span class="value merma_pct_display merma">—</span><span class="hint merma_m2_display">—</span></div>
                </div>
                <div style="margin-top:8px;">
                    <button type="button" class="btn btn-sm btn-outline ocultar-etiquetas" data-params-id="${paramsId}" onclick="ocultarParams('${paramsId}', 'etiquetas')">Ocultar</button>
                </div>
            </div>
        </td>
    `;
    tbody.appendChild(paramsRow);

    const cartelesRow = document.createElement('tr');
    cartelesRow.className = 'carteles-params-row';
    cartelesRow.dataset.paramsId = paramsId;
    cartelesRow.dataset.paramsRow = 'true';
    cartelesRow.style.display = 'none';

    let materialesOpts = '';
    for (const [key, mat] of Object.entries(materialesCartel)) {
        materialesOpts += `<option value="${key}" data-impresion="${mat.impresion}" data-merma="${mat.merma}">${key}</option>`;
    }

    cartelesRow.innerHTML = `
        <td colspan="6">
            <div class="carteles-params" id="carteles-params-${paramsId}">
                <div class="form-grid-2">
                    <div class="form-group">
                        <label>Ancho (cm)</label>
                        <input type="number" step="0.01" min="0.01" class="ancho_cartel" name="ancho_cartel[]" value="100">
                    </div>
                    <div class="form-group">
                        <label>Alto (cm)</label>
                        <input type="number" step="0.01" min="0.01" class="alto_cartel" name="alto_cartel[]" value="200">
                    </div>
                </div>
                <div class="form-group">
                    <label>Cantidad de piezas</label>
                    <input type="number" min="1" step="1" class="cantidad_cartel" name="cantidad_cartel[]" value="1">
                </div>
                <div class="form-grid-2">
                    <div class="form-group">
                        <label>Ancho útil (m) <span style="font-weight:400; color:#8e8e93; text-transform:none; letter-spacing:0; font-size:11px;">(default = ancho real)</span></label>
                        <input type="number" step="0.01" min="0.01" class="ancho_util_override_cartel" name="ancho_util_override_cartel[]" placeholder="Ej. 1.30">
                    </div>
                    <div class="form-group">
                        <label>Tipo de material <span style="font-weight:400; color:#8e8e93; text-transform:none; letter-spacing:0; font-size:11px;">(precios sugeridos)</span></label>
                        <select class="tipo_material_cartel" name="tipo_material_cartel[]">${materialesOpts}</select>
                    </div>
                </div>
                <div class="form-grid-2">
                    <div class="form-group">
                        <label>Precio impresión ($/m²)</label>
                        <input type="text" inputmode="decimal" class="precio_impresion_cartel" name="precio_impresion_cartel[]" value="10.00">
                    </div>
                    <div class="form-group">
                        <label>Precio merma ($/m²)</label>
                        <input type="text" inputmode="decimal" class="precio_merma_cartel" name="precio_merma_cartel[]" value="4.00">
                        <span class="precio-hint">💡 La merma se cobra al cliente a este precio (más económico)</span>
                    </div>
                </div>
                <div class="checkbox-grid">
                    <label><input type="checkbox" class="girar_cartel" name="girar_cartel[]" value="1"> Girar 90° (manual)</label>
                    <label><input type="checkbox" class="auto_girar_cartel" name="auto_girar_cartel[]" value="1" checked>Modo Inteligente</label>
                    <label><input type="checkbox" class="centrar_cartel" name="centrar_cartel[]" value="1" checked>Centrar en el rollo</label>
                </div>
                <div class="form-group">
                    <label>Vista previa</label>
                    <div class="preview-canvas-wrap">
                        <canvas id="preview-cartel-${paramsId}" width="500" height="220"></canvas>
                    </div>
                    <div class="preview-legend">
                        <span class="item"><span class="swatch" style="background:#bae6fd;border:1px solid #0ea5e9;"></span> Pieza</span>
                        <span class="item"><span class="swatch" style="background:rgba(0,0,0,0.06);"></span> Borde rollo</span>
                        <span class="item"><span class="swatch" style="background:rgba(245,158,11,0.35);border:1px dashed #f59e0b;"></span> Gap 6.5 cm</span>
                    </div>
                </div>
                <div class="calc-result-linea">
                    <div class="item"><span class="label">Piezas producidas</span><span class="value piezas_cartel_display">—</span><span class="hint distribucion_cartel_display">—</span></div>
                    <div class="item"><span class="label">Área piezas</span><span class="value area_piezas_cartel_display">—</span></div>
                    <div class="item"><span class="label">Material consumido</span><span class="value material_consumido_cartel_display">—</span><span class="hint largo_total_cartel_display">—</span></div>
                    <div class="item"><span class="label">Costo impresión</span><span class="value costo_impresion_cartel_display">—</span></div>
                    <div class="item"><span class="label">Costo merma</span><span class="value costo_merma_cartel_display merma">—</span><span class="hint sobrante_m2_cartel_display">—</span></div>
                    <div class="item"><span class="label">Costo total</span><span class="value costo_total_cartel_display">—</span></div>
                    <div class="item"><span class="label">Merma operativa (gap)</span><span class="value merma_pct_cartel_display merma">—</span><span class="hint merma_m2_cartel_display">—</span></div>
                </div>
                <div style="margin-top:8px;">
                    <button type="button" class="btn btn-sm btn-outline ocultar-carteles" data-params-id="${paramsId}" onclick="ocultarParams('${paramsId}', 'carteles')">Ocultar</button>
                </div>
            </div>
        </td>
    `;
    tbody.appendChild(cartelesRow);

    const proyectoSelect = row.querySelector('.proyecto-linea');
    const cantidadInput = row.querySelector('input[name="cantidades[]"]');
    const unidadSelect = row.querySelector('.unidad-select');
    const productoSelect = row.querySelector('.producto-select');
    const toggleBtn = row.querySelector('.toggle-etiquetas');
    const paramsDiv = paramsRow.querySelector('.etiquetas-params');
    const cartelParamsDiv = cartelesRow.querySelector('.carteles-params');
    const tdCantidad = row.querySelector('.col-cantidad');
    const tdUnidad = row.querySelector('.col-unidad');
    const dashCantidad = tdCantidad.querySelector('.cartel-dash');
    const dashUnidad = tdUnidad.querySelector('.cartel-dash');

    const anchoInput = paramsDiv.querySelector('.ancho_etiqueta');
    const altoInput = paramsDiv.querySelector('.alto_etiqueta');
    const precioInput = paramsDiv.querySelector('.precio_etiqueta');
    const anchoUtilOverride = paramsDiv.querySelector('.ancho_util_override');
    const mesaCheck = paramsDiv.querySelector('.mesa_etiqueta');
    const girarCheck = paramsDiv.querySelector('.girar_etiqueta');
    const autoGirarCheck = paramsDiv.querySelector('.auto_girar_etiqueta');
    const centrarEtiqCheck = paramsDiv.querySelector('.centrar_etiqueta');

    const anchoCartel = cartelParamsDiv.querySelector('.ancho_cartel');
    const altoCartel = cartelParamsDiv.querySelector('.alto_cartel');
    const cantidadCartel = cartelParamsDiv.querySelector('.cantidad_cartel');
    const anchoUtilCartel = cartelParamsDiv.querySelector('.ancho_util_override_cartel');
    const tipoMaterialCartel = cartelParamsDiv.querySelector('.tipo_material_cartel');
    const precioImpresionCartel = cartelParamsDiv.querySelector('.precio_impresion_cartel');
    const precioMermaCartel = cartelParamsDiv.querySelector('.precio_merma_cartel');
    const girarCartel = cartelParamsDiv.querySelector('.girar_cartel');
    const autoGirarCartel = cartelParamsDiv.querySelector('.auto_girar_cartel');
    const centrarCartel = cartelParamsDiv.querySelector('.centrar_cartel');

    function triggerCalculo() {
        if (proyectoSelect.value === 'etiquetas' && paramsRow.style.display !== 'none') {
            calcularLinea(paramsRow);
        }
    }
    function triggerCartel() {
        if (proyectoSelect.value === 'cartel' && cartelesRow.style.display !== 'none') {
            calcularLineaCartel(cartelesRow);
        }
    }

    [cantidadInput, anchoInput, altoInput, precioInput].forEach(el => {
        el.addEventListener('input', triggerCalculo);
        el.addEventListener('change', triggerCalculo);
    });
    unidadSelect.addEventListener('change', function() {
        actualizarPlaceholderCantidad(this);
        triggerCalculo();
    });
    productoSelect.addEventListener('change', function() {
        if (anchoUtilOverride && !anchoUtilOverride.value) anchoUtilOverride.value = '1.30';
        triggerCalculo();
        triggerCartel();
    });
    [mesaCheck, girarCheck, autoGirarCheck].forEach(el => el.addEventListener('change', triggerCalculo));
    if (centrarEtiqCheck) centrarEtiqCheck.addEventListener('change', triggerCalculo);
    anchoUtilOverride.addEventListener('input', function() { validarAnchoUtil(this); triggerCalculo(); });
    anchoUtilOverride.addEventListener('change', function() { validarAnchoUtil(this); triggerCalculo(); });

    [anchoCartel, altoCartel, cantidadCartel, anchoUtilCartel, precioImpresionCartel, precioMermaCartel].forEach(el => {
        el.addEventListener('input', triggerCartel);
        el.addEventListener('change', triggerCartel);
    });
    if (girarCartel) girarCartel.addEventListener('change', function() {
        if (this.checked && autoGirarCartel) autoGirarCartel.checked = false;
        triggerCartel();
    });
    if (autoGirarCartel) autoGirarCartel.addEventListener('change', function() {
        if (this.checked && girarCartel) girarCartel.checked = false;
        triggerCartel();
    });
    if (centrarCartel) centrarCartel.addEventListener('change', triggerCartel);

    if (tipoMaterialCartel) {
        tipoMaterialCartel.addEventListener('change', function() {
            const opt = this.options[this.selectedIndex];
            if (opt && opt.dataset.impresion) {
                precioImpresionCartel.value = parseFloat(opt.dataset.impresion).toFixed(2);
                precioMermaCartel.value = parseFloat(opt.dataset.merma).toFixed(2);
            }
            triggerCartel();
        });
    }

    function mostrarEtiquetas() {
        paramsRow.style.display = 'table-row';
        paramsDiv.classList.add('visible');
        paramsDiv.style.display = 'block';
        cartelesRow.style.display = 'none';
        cartelParamsDiv.classList.remove('visible');
        cartelParamsDiv.style.display = 'none';
        dashCantidad.style.display = 'none';
        cantidadInput.style.display = 'block';
        dashUnidad.style.display = 'none';
        unidadSelect.style.display = 'block';
        cantidadInput.required = true;
        toggleBtn.style.display = 'inline-flex';
        toggleBtn.textContent = 'Ocultar';
        row.dataset.tipo = 'etiquetas';
        setTimeout(triggerCalculo, 100);
    }
    function mostrarCarteles() {
        paramsRow.style.display = 'none';
        paramsDiv.classList.remove('visible');
        paramsDiv.style.display = 'none';
        cartelesRow.style.display = 'table-row';
        cartelParamsDiv.classList.add('visible');
        cartelParamsDiv.style.display = 'block';
        dashCantidad.style.display = 'block';
        cantidadInput.style.display = 'none';
        dashUnidad.style.display = 'block';
        unidadSelect.style.display = 'none';
        cantidadInput.required = false;
        toggleBtn.style.display = 'inline-flex';
        toggleBtn.textContent = 'Ocultar';
        row.dataset.tipo = 'cartel';
        setTimeout(triggerCartel, 100);
    }
    function ocultarTodo() {
        paramsRow.style.display = 'none';
        paramsDiv.classList.remove('visible');
        paramsDiv.style.display = 'none';
        cartelesRow.style.display = 'none';
        cartelParamsDiv.classList.remove('visible');
        cartelParamsDiv.style.display = 'none';
        dashCantidad.style.display = 'none';
        cantidadInput.style.display = 'block';
        dashUnidad.style.display = 'none';
        unidadSelect.style.display = 'block';
        cantidadInput.required = true;
        toggleBtn.style.display = 'none';
        toggleBtn.textContent = 'Ver';
        row.dataset.tipo = 'otros';
    }

    proyectoSelect.addEventListener('change', function() {
        if (this.value === 'etiquetas') mostrarEtiquetas();
        else if (this.value === 'cartel') mostrarCarteles();
        else ocultarTodo();
    });

    if (typeof actualizarFavBars === 'function') {
        setTimeout(actualizarFavBars, 20);
    }
    actualizarEmptyState();

    // FIX: inicializar custom selects en TODOS los <select> recién creados
    // (incluye los de las sub-rows de etiquetas y carteles)
    if (typeof initAllCustomSelects === 'function') {
        setTimeout(() => initAllCustomSelects(tbody), 10);
    }
}

function eliminarLinea(btn) {
    const row = btn.closest('tr');
    if (row) {
        const paramsId = row.dataset.paramsId;
        const paramsRow = document.querySelector(`tr.etiquetas-params-row[data-params-id="${paramsId}"]`);
        const cartelesRow = document.querySelector(`tr.carteles-params-row[data-params-id="${paramsId}"]`);
        if (paramsRow) paramsRow.remove();
        if (cartelesRow) cartelesRow.remove();
        row.remove();
        actualizarEmptyState();
    }
}

function marcarEliminarLinea(archivoId) {
    csConfirm('¿Eliminar esta línea permanentemente? Esta acción no se puede deshacer.', function() {
        const mainRow = document.querySelector(`tr.linea-fila[data-id="${archivoId}"]`);
        const paramsRow = document.querySelector(`tr.etiquetas-params-row[data-id="${archivoId}"]`);
        const cartelesRow = document.querySelector(`tr.carteles-params-row[data-id="${archivoId}"]`);
        if (mainRow) {
            mainRow.style.display = 'none';
            mainRow.dataset.eliminado = 'true';
            const input = document.createElement('input');
            input.type = 'hidden';
            input.name = 'eliminar_archivos[]';
            input.value = archivoId;
            mainRow.appendChild(input);
        }
        // Los campos de la línea eliminada no se envían: precios y anchos viajan en
        // listas por posición y, si fueran, se aplicarían a la línea siguiente.
        [paramsRow, cartelesRow].forEach(function(fila) {
            if (!fila) return;
            fila.style.display = 'none';
            fila.querySelectorAll('input, select, textarea').forEach(function(campo) { campo.disabled = true; });
        });
    });
}

// ============ DELEGACIÓN CLICKS (botón Ver/Ocultar) ============
document.addEventListener('DOMContentLoaded', function() {
    const tbody = document.getElementById('cuerpoLineas');
    if (!tbody) return;

    tbody.addEventListener('click', function(e) {
        const toggleBtn = e.target.closest('.toggle-etiquetas');
        if (!toggleBtn) return;
        const mainRow = toggleBtn.closest('tr.linea-fila');
        if (!mainRow) return;
        if (mainRow.dataset.eliminado === 'true') return;
        if (mainRow.dataset.nuevo === 'true') return;  // filas nuevas tienen su propio listener

        e.preventDefault();
        const paramsId = toggleBtn.dataset.paramsId;

        // FIX: leer tipo de data-tipo-accion (que agregamos al botón) o normalizar
        let tipoAccion = toggleBtn.dataset.tipoAccion;
        if (!tipoAccion) {
            const tipoRaw = (mainRow.dataset.tipo || 'otros').toLowerCase();
            if (tipoRaw === 'etiqueta' || tipoRaw === 'etiquetas') tipoAccion = 'etiquetas';
            else if (tipoRaw === 'cartel' || tipoRaw === 'carteles') tipoAccion = 'carteles';
        }
        if (!tipoAccion) return;

        const claseRow = (tipoAccion === 'carteles') ? 'carteles-params-row' : 'etiquetas-params-row';
        const paramsRow = document.querySelector(`tr.${claseRow}[data-params-id="${paramsId}"]`);
        if (!paramsRow) return;

        const isVisible = paramsRow.style.display !== 'none';
        if (isVisible) ocultarParams(paramsId, tipoAccion);
        else mostrarParams(paramsId, tipoAccion);
    });
});

// ============ CÁLCULO ETIQUETAS ============
function limpiarResultados(paramsRow) {
    const paramsDiv = paramsRow.querySelector('.etiquetas-params');
    if (!paramsDiv) return;
    const fields = [
        'etiquetas_por_m2_display', 'area_total_display', 'material_consumido_display',
        'costo_estimado_display', 'merma_m2_display', 'merma_pct_display',
        'filas_cols_display', 'area_formula_display', 'largo_total_display',
        'etiquetas_por_m2_display_edit', 'area_total_display_edit', 'material_consumido_display_edit',
        'costo_estimado_display_edit', 'merma_m2_display_edit', 'merma_pct_display_edit',
        'filas_cols_display_edit', 'area_formula_display_edit', 'largo_total_display_edit'
    ];
    fields.forEach(f => {
        const el = paramsDiv.querySelector('.' + f);
        if (el) el.textContent = '—';
    });
}
// ============ DESGLOSE POR PAÑO ============
function renderPañosBreakdownForm(container, filasPorPaño, columnas, modo) {
    if (!container) return;
    if (!filasPorPaño || filasPorPaño.length === 0) {
        container.innerHTML = '';
        return;
    }

    // Agrupar paños consecutivos con el mismo número de filas
    const grupos = [];
    filasPorPaño.forEach((f, i) => {
        const last = grupos[grupos.length - 1];
        if (last && last.filas === f) {
            last.hasta = i + 1;
            last.count++;
        } else {
            grupos.push({ desde: i + 1, hasta: i + 1, filas: f, count: 1 });
        }
    });

    const totalEtiq = filasPorPaño.reduce((s, f) => s + f * columnas, 0);
    const esModoUnidades = (modo === 'unidades');
    let titulo = 'Distribución por paño';
    if (esModoUnidades) titulo += ' · pedido por unidades';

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

    grupos.forEach((g, idx) => {
        const filasMaxDelGrupo = g.filas;
        const esUltimoGrupo = (idx === grupos.length - 1);
        const esParcial = esModoUnidades && esUltimoGrupo;
        const clases = ['paño-item'];
        if (esParcial && g.count === 1) clases.push('extra');
        else if (esParcial) clases.push('parcial');

        const label = g.count > 1
            ? `<span class="paño-num">Paños ${g.desde}–${g.hasta}</span>`
            : `<span class="paño-num">Paño ${g.desde}</span>`;
        const etiqPorPaño = g.filas * columnas;
        const etiqLabel = g.count > 1
            ? `<span class="paño-etiquetas">×${g.count} · <span class="num-mont">${etiqPorPaño}</span> etiq. c/u</span>`
            : `<span class="paño-etiquetas"><span class="num-mont">${etiqPorPaño}</span> etiq.</span>`;
        const extraBadge = esParcial && g.count === 1 ? '<span class="badge-extra">Extra</span>' : '';

        html += `
            <div class="${clases.join(' ')}">
                ${label}
                <span class="paño-info">
                    ${etiqLabel}
                    <span class="paño-filas"><span class="num-mont">${g.filas}</span> fila${g.filas !== 1 ? 's' : ''} × <span class="num-mont">${columnas}</span> col</span>
                </span>
                ${extraBadge}
            </div>
        `;
    });

    html += '</div>';
    container.innerHTML = html;
}

function calcularLinea(paramsRow) {
    if (!paramsRow) return;
    const paramsDiv = paramsRow.querySelector('.etiquetas-params');
    if (!paramsDiv) return;
    const isEdit = paramsRow.dataset.paramsId && paramsRow.dataset.paramsId.startsWith('edit-');
    const prefix = isEdit ? '_edit' : '';
    const anchoEl = paramsDiv.querySelector(`.ancho_etiqueta${prefix}`);
    const altoEl = paramsDiv.querySelector(`.alto_etiqueta${prefix}`);
    const precioEl = paramsDiv.querySelector(`.precio_etiqueta${prefix}`);
    const mesaEl = paramsDiv.querySelector(`.mesa_etiqueta${prefix}`);
    const girarEl = paramsDiv.querySelector(`.girar_etiqueta${prefix}`);
    const autoGirarEl = paramsDiv.querySelector(`.auto_girar_etiqueta${prefix}`);
    const centrarEl = paramsDiv.querySelector(`.centrar_etiqueta${prefix}`);
    const anchoUtilOverrideInput = paramsDiv.querySelector(`.ancho_util_override${prefix}`);
    if (!anchoEl || !altoEl || !precioEl) return;
    const ancho = anchoEl.value;
    const alto = altoEl.value;
    const precio = (precioEl.value || '10').replace(',', '.');
    const mesa = mesaEl && mesaEl.checked ? '1' : '0';
    const girar = girarEl && girarEl.checked ? '1' : '0';
    const auto_girar = autoGirarEl && autoGirarEl.checked ? '1' : '0';
    const centrar = centrarEl && centrarEl.checked ? '1' : '0';
    const anchoUtilOverride = anchoUtilOverrideInput ? anchoUtilOverrideInput.value : '';
    const paramsId = paramsRow.dataset.paramsId;
    const mainRow = document.querySelector(`tr.linea-fila[data-params-id="${paramsId}"]`);
    if (!mainRow) return;
    let cantidadInput, unidadSelect, productoSelect;
    if (isEdit) {
        const archivoId = paramsId.replace('edit-', '');
        cantidadInput = mainRow.querySelector(`.cantidad-edit[data-archivo-id="${archivoId}"]`);
        unidadSelect = mainRow.querySelector(`.unidad-edit[data-archivo-id="${archivoId}"]`);
        productoSelect = mainRow.querySelector(`.producto-select-edit[data-archivo-id="${archivoId}"]`);
    } else {
        cantidadInput = mainRow.querySelector('input[name="cantidades[]"]');
        unidadSelect = mainRow.querySelector('select[name="unidades[]"]');
        productoSelect = mainRow.querySelector('select[name="productos_ids[]"]');
    }
    if (!cantidadInput || !unidadSelect || !productoSelect) return;
    const cantidad = cantidadInput.value;
    const unidad = unidadSelect.value;
    const selectedOption = productoSelect.options[productoSelect.selectedIndex];
    const anchoRollo = parseFloat(selectedOption.getAttribute('data-ancho')) || ANCHO_REAL_DEFAULT;
    const gapCm = parseFloat(selectedOption.getAttribute('data-gap')) || 6.5;
    let anchoUtilEfectivo = (anchoUtilOverride && anchoUtilOverride.trim() !== '') ? parseFloat(anchoUtilOverride) : anchoRollo;
    if (anchoUtilEfectivo > anchoRollo + 0.001) {
        const eP2 = paramsDiv.querySelector(`.etiquetas_por_m2_display${prefix}`);
        if (eP2) eP2.textContent = '⚠️';
        const eArea = paramsDiv.querySelector(`.area_total_display${prefix}`);
        if (eArea) eArea.textContent = 'Ancho útil > real';
        return;
    }
    if (!ancho || !alto || !cantidad) { limpiarResultados(paramsRow); return; }
    const formData = new FormData();
    formData.append('ancho', ancho);
    formData.append('alto', alto);
    formData.append('precio', precio);
    formData.append('mesa', mesa);
    formData.append('girar', girar);
    formData.append('auto_girar', auto_girar);
    formData.append('ancho_rollo', anchoUtilEfectivo);
    if (unidad === 'unidades') {
        formData.append('cantidad', cantidad);
        formData.append('area', '');
    } else {
        formData.append('area', cantidad);
        formData.append('cantidad', '');
    }
    fetch(window.FORM_ORDEN.urls.calcularEtiqueta, { method: 'POST', body: formData })
    .then(r => r.json())
    .then(data => {
        if (data.error) {
            const eP2 = paramsDiv.querySelector(`.etiquetas_por_m2_display${prefix}`);
            if (eP2) eP2.textContent = 'Error';
            const eArea = paramsDiv.querySelector(`.area_total_display${prefix}`);
            if (eArea) eArea.textContent = 'Error';
            return;
        }
        const simData = data.simData;
        const columnas = simData.columnas || 1;
        const areaTotalOriginal = simData.areaTotal || 0;
        const precioUnitario = parseFloat(precio) || 10;
        const anchoCmNum = parseFloat(ancho);
        const altoCmNum = parseFloat(alto);
        const anchoColumnaEfectivo = anchoUtilEfectivo / columnas;
        
        const anchoColM = anchoCmNum / 100;
        const altoColM = altoCmNum / 100;
        let esRotado = false;

        // ✅ NUEVA LÓGICA DE DETECCIÓN
        if (anchoColM > anchoColumnaEfectivo) {
            esRotado = true;
        } else if (altoColM > anchoColumnaEfectivo) {
            esRotado = false;
        } else {
            const diffUnrotado = Math.abs(anchoColumnaEfectivo - anchoColM);
            const diffRotado = Math.abs(anchoColumnaEfectivo - altoColM);
            esRotado = diffRotado < diffUnrotado;
        }

        const margenMesa = mesa === '1' ? MARGEN_MESA_M : 0;
        const altoCellM = esRotado ? (anchoCmNum / 100) + margenMesa : (altoCmNum / 100) + margenMesa;
        const anchoCellM = esRotado ? (altoCmNum / 100) + margenMesa : (anchoCmNum / 100) + margenMesa;
        const esUnidades = (unidad === 'unidades');
        const gapM = gapCm / 100.0;
        const filasPorPañoMax = altoCellM > 0 ? Math.floor((1.0 / anchoUtilEfectivo) / altoCellM) : 1;
        const filasPorPañoMaxEff = filasPorPañoMax > 0 ? filasPorPañoMax : 1;
        let filasMinimas = null;
        if (esUnidades) {
            const cantidadNum = parseInt(cantidad);
            if (cantidadNum > 0) filasMinimas = Math.ceil(cantidadNum / columnas);
        }
        let areaFacturada, nPaños;
        if (esUnidades && filasMinimas !== null) {
            const pañosCompletos = Math.floor(filasMinimas / filasPorPañoMaxEff);
            const filasRestantes = filasMinimas % filasPorPañoMaxEff;
            if (filasRestantes > 0) {
                const areaUltimo = filasRestantes * altoCellM * anchoUtilEfectivo;
                areaFacturada = pañosCompletos + areaUltimo;
                nPaños = pañosCompletos + 1;
            } else {
                areaFacturada = pañosCompletos;
                nPaños = pañosCompletos;
            }
        } else {
            areaFacturada = areaTotalOriginal;
            nPaños = Math.max(1, Math.ceil(areaFacturada));
        }
        let filasTotales = 0;
        let largoEtiquetasTotal = 0;
        let materialTotal = 0;
        let areaFacturadaReal = 0;
        let sobranteAcumulado = 0;
        let areaRestanteM2 = areaFacturada;
        const filasPorPaño = [];
        for (let i = 0; i < nPaños; i++) {
            let areaPaño;
            if (esUnidades && filasMinimas !== null) {
                const filasRestantesAhora = filasMinimas - filasTotales;
                if (filasRestantesAhora <= 0) break;
                areaPaño = filasRestantesAhora <= filasPorPañoMaxEff ? filasRestantesAhora * altoCellM * anchoUtilEfectivo : 1.0;
            } else {
                areaPaño = Math.min(1.0, areaRestanteM2);
                areaRestanteM2 -= areaPaño;
            }
            areaFacturadaReal += areaPaño;
            const largoNominalPaño = anchoUtilEfectivo > 0 ? areaPaño / anchoUtilEfectivo : 0;
            let filasPaño;
            if (areaPaño < 1.0 - 0.001) {
                filasPaño = altoCellM > 0 ? Math.ceil(largoNominalPaño / altoCellM) : 0;
            } else {
                filasPaño = altoCellM > 0 ? Math.floor(largoNominalPaño / altoCellM) : 0;
            }
            if (esUnidades && filasMinimas !== null) {
                const filasRestantesAntes = filasMinimas - filasTotales;
                if (filasPaño > filasRestantesAntes) filasPaño = filasRestantesAntes;
            }
            const largoEtiqPaño = filasPaño * altoCellM;
            const airePaño = Math.max(0, largoNominalPaño - largoEtiqPaño);
            const aireTotalPaño = airePaño + sobranteAcumulado;
            const gapEfectivoPaño = Math.max(0, gapM - aireTotalPaño);
            sobranteAcumulado = Math.max(0, aireTotalPaño - gapM);
            const largoAvancePaño = largoEtiqPaño + CUT_LARGO_M + gapEfectivoPaño;
            const materialPaño = anchoRollo * largoAvancePaño;
            filasTotales += filasPaño;
            filasPorPaño.push(filasPaño);
            largoEtiquetasTotal += largoEtiqPaño;
            materialTotal += materialPaño;
            if (esUnidades && filasMinimas !== null && filasTotales >= filasMinimas) break;
        }
        const areaTotalFinal = esUnidades ? areaFacturadaReal : areaFacturada;
        const nEtiquetas = columnas * filasTotales;
        const materialConsumido = materialTotal;
        const largoTotalReal = materialConsumido / anchoRollo;
        const areaUtilRolloM2 = anchoUtilEfectivo * largoTotalReal;
        const areaEtiquetasM2 = filasTotales * altoCellM * columnas * anchoCellM;
        const mermaOperativaM2 = Math.max(0, areaUtilRolloM2 - areaEtiquetasM2);
        const mermaPct = areaUtilRolloM2 > 0 ? (mermaOperativaM2 / areaUtilRolloM2) * 100 : 0;
        // Redondear área a 1 decimal ANTES de calcular costo (coherencia con UI)
        const areaRedondeada = Math.round(areaTotalFinal * 10) / 10;
        let costoEstimado = Math.round(areaRedondeada * precioUnitario * 100) / 100;
        const eP2 = paramsDiv.querySelector(`.etiquetas_por_m2_display${prefix}`);
        if (eP2) eP2.textContent = nEtiquetas;
        const eFilasCols = paramsDiv.querySelector(`.filas_cols_display${prefix}`);
        if (eFilasCols) eFilasCols.textContent = `${filasTotales} filas × ${columnas} cols · ${nPaños} paño${nPaños > 1 ? 's' : ''}`;
        const eArea = paramsDiv.querySelector(`.area_total_display${prefix}`);
        if (eArea) eArea.textContent = areaTotalFinal.toFixed(1) + ' m²';
        const eFormula = paramsDiv.querySelector(`.area_formula_display${prefix}`);
        if (eFormula) {
            eFormula.textContent = esUnidades ? `solicitado: ${cantidad} · entregar: ${nEtiquetas}` : `solicitado: ${parseFloat(cantidad).toFixed(1)} m²`;
        }
        const eMat = paramsDiv.querySelector(`.material_consumido_display${prefix}`);
        if (eMat) eMat.textContent = materialConsumido.toFixed(1) + ' m²';
        const eLargo = paramsDiv.querySelector(`.largo_total_display${prefix}`);
        if (eLargo) eLargo.textContent = `${largoTotalReal.toFixed(1)} m × ${anchoRollo.toFixed(1)} m`;
        const eCosto = paramsDiv.querySelector(`.costo_estimado_display${prefix}`);
        if (eCosto) eCosto.textContent = '$' + costoEstimado.toFixed(2);
        const eMermaPct = paramsDiv.querySelector(`.merma_pct_display${prefix}`);
        if (eMermaPct) eMermaPct.textContent = mermaPct.toFixed(1) + '%';
        const eMermaM2 = paramsDiv.querySelector(`.merma_m2_display${prefix}`);
        if (eMermaM2) eMermaM2.textContent = mermaOperativaM2.toFixed(2) + ' m²';
        const nombreInput = mainRow.querySelector('input[name^="nombre_visible"]') || mainRow.querySelector('input[name="nombres_visibles[]"]');
        if (nombreInput) {
            const currentName = nombreInput.value.trim();
            const esAutogenerado = !currentName || /^(Etiquetas|Cartel) \d+(\.\d+)?x\d+(\.\d+)? cm$/.test(currentName);
            if (esAutogenerado) nombreInput.value = `Etiquetas ${ancho}x${alto} cm`;
        }
        const pañosGrupos = [];
        for (const f of filasPorPaño) {
            const last = pañosGrupos[pañosGrupos.length - 1];
            if (last && last.filas === f) last.count++;
            else pañosGrupos.push({ filas: f, count: 1 });
        }
        const imgFav = imagenesFavoritas.get(paramsId);
        let imagen = null;
        if (imgFav) {
            imagen = { img: imgFav, esRotado: esRotado };
        }
        dibujarPreviewEtiquetas('preview-etiqueta-' + paramsId, {
            ancho_real: anchoRollo,
            ancho_util: anchoUtilEfectivo,
            cols: columnas,
            ancho_cell: anchoCellM,
            alto_cell: altoCellM,
            gap: gapM,
            pañosGrupos: pañosGrupos,
            centrar: centrar === '1',
            imagen: imagen
        });

        // Desglose por paño debajo de las mini-KPIs
        const pañosContainer = paramsDiv.querySelector('.paños-detalle-form[data-paños-id="paños-' + paramsId + '"]');
        if (pañosContainer) {
            renderPañosBreakdownForm(pañosContainer, filasPorPaño, columnas, unidad);
        }
    })
    .catch(err => {
        console.error('Error al calcular:', err);
        const eP2 = paramsDiv.querySelector(`.etiquetas_por_m2_display${prefix}`);
        if (eP2) eP2.textContent = 'Error';
    });
}

function calcularLineaCartel(cartelesRow) {
    if (!cartelesRow) return;
    const cartelDiv = cartelesRow.querySelector('.carteles-params');
    if (!cartelDiv) return;
    const isEdit = cartelesRow.dataset.paramsId && cartelesRow.dataset.paramsId.startsWith('edit-');
    const prefix = isEdit ? '_edit' : '';
    const anchoEl = cartelDiv.querySelector(`.ancho_cartel${prefix}`);
    const altoEl = cartelDiv.querySelector(`.alto_cartel${prefix}`);
    const cantidadEl = cartelDiv.querySelector(`.cantidad_cartel${prefix}`);
    const anchoUtilEl = cartelDiv.querySelector(`.ancho_util_override_cartel${prefix}`);
    const tipoMaterialEl = cartelDiv.querySelector(`.tipo_material_cartel${prefix}`);
    const precioImpresionEl = cartelDiv.querySelector(`.precio_impresion_cartel${prefix}`);
    const precioMermaEl = cartelDiv.querySelector(`.precio_merma_cartel${prefix}`);
    const girarEl = cartelDiv.querySelector(`.girar_cartel${prefix}`);
    const autoGirarEl = cartelDiv.querySelector(`.auto_girar_cartel${prefix}`);
    const centrarEl = cartelDiv.querySelector(`.centrar_cartel${prefix}`);
    if (!anchoEl || !altoEl || !cantidadEl) return;
    const ancho = anchoEl.value;
    const alto = altoEl.value;
    const cantidad = cantidadEl.value;
    const anchoUtilOverride = anchoUtilEl ? anchoUtilEl.value : '';
    const tipoMaterial = tipoMaterialEl ? tipoMaterialEl.value : 'Vinilo';
    const precioImpresion = precioImpresionEl ? precioImpresionEl.value.replace(',', '.') : '10';
    const precioMerma = precioMermaEl ? precioMermaEl.value.replace(',', '.') : '4';
    const girar = girarEl && girarEl.checked ? '1' : '0';
    const auto_girar = autoGirarEl && autoGirarEl.checked ? '1' : '0';
    const centrar = centrarEl && centrarEl.checked ? '1' : '0';
    const paramsId = cartelesRow.dataset.paramsId;
    const mainRow = document.querySelector(`tr.linea-fila[data-params-id="${paramsId}"]`);
    if (!mainRow) return;
    let productoSelect;
    if (isEdit) {
        const archivoId = paramsId.replace('edit-', '');
        productoSelect = mainRow.querySelector(`.producto-select-edit[data-archivo-id="${archivoId}"]`);
    } else {
        productoSelect = mainRow.querySelector('.producto-select');
    }
    if (!productoSelect || !productoSelect.value) return;
    if (!ancho || !alto || !cantidad) return;
    const formData = new FormData();
    formData.append('ancho', ancho);
    formData.append('alto', alto);
    formData.append('cantidad', cantidad);
    formData.append('girar', girar);
    formData.append('auto_girar', auto_girar);
    formData.append('centrar', centrar);
    formData.append('ancho_util', anchoUtilOverride);
    formData.append('tipo_material', tipoMaterial);
    formData.append('precio_impresion', precioImpresion);
    formData.append('precio_merma', precioMerma);
    formData.append('producto_id', productoSelect.value);
    fetch(window.FORM_ORDEN.urls.calcularCartel, { method: 'POST', body: formData })
        .then(r => r.json())
        .then(data => {
            if (data.error) {
                const el = cartelDiv.querySelector(`.piezas_cartel_display${prefix}`);
                if (el) el.textContent = '⚠️';
                const dist = cartelDiv.querySelector(`.distribucion_cartel_display${prefix}`);
                if (dist) dist.textContent = data.error;
                ['area_piezas_cartel_display', 'material_consumido_cartel_display', 'largo_total_cartel_display',
                 'costo_impresion_cartel_display', 'costo_merma_cartel_display', 'costo_total_cartel_display',
                 'merma_pct_cartel_display', 'merma_m2_cartel_display', 'sobrante_m2_cartel_display'].forEach(cls => {
                    const el = cartelDiv.querySelector('.' + cls + prefix);
                    if (el) el.textContent = '—';
                });
                dibujarPreviewCartel('preview-cartel-' + paramsId, { error: true });
                return;
            }
            const s = data.simData;
            const set = (cls, val) => {
                const el = cartelDiv.querySelector('.' + cls + prefix);
                if (el) el.textContent = val;
            };
            set('piezas_cartel_display', s.cantidad);
            set('distribucion_cartel_display', `${s.filas} filas × ${s.cols} cols · ${s.alto_impresion_cm}cm + gap`);
            // Áreas a 1 decimal (coherente con lo que ve el usuario)
            set('area_piezas_cartel_display', s.area_piezas_m2.toFixed(1) + ' m²');
            set('material_consumido_cartel_display', s.area_rollo_m2.toFixed(1) + ' m²');
            set('largo_total_cartel_display', `${s.largo_total_m.toFixed(1)} m × ${s.ancho_real.toFixed(2)} m`);
            // Costos: usar el área ya redondeada → 7.2 × 10 = 72.00
            const areaPiezasRed = Math.round(s.area_piezas_m2 * 10) / 10;
            const mermaFactRed = Math.round((s.merma_facturada_m2 || 0) * 10) / 10;
            const precioImpr = parseFloat(precioImpresion) || 10;
            const precioMer = parseFloat(precioMerma) || 5;
            const costoImprCalc = Math.round(areaPiezasRed * precioImpr * 100) / 100;
            const costoMerCalc = Math.round(mermaFactRed * precioMer * 100) / 100;
            const costoTotalCalc = Math.round((costoImprCalc + costoMerCalc) * 100) / 100;
            set('costo_impresion_cartel_display', '$' + costoImprCalc.toFixed(2));
            set('costo_merma_cartel_display', '$' + costoMerCalc.toFixed(2));
            set('sobrante_m2_cartel_display', (s.merma_facturada_m2 || 0).toFixed(1) + ' m²');
            set('costo_total_cartel_display', '$' + costoTotalCalc.toFixed(2));
            set('merma_pct_cartel_display', s.merma_operativa_pct.toFixed(1) + '%');
            set('merma_m2_cartel_display', s.merma_operativa_m2.toFixed(3) + ' m²');
            const nombreInput = mainRow.querySelector('input[name^="nombre_visible"]') || mainRow.querySelector('input[name="nombres_visibles[]"]');
            if (nombreInput) {
                const currentName = nombreInput.value.trim();
                const esAutogenerado = !currentName || /^(Etiquetas|Cartel) \d+(\.\d+)?x\d+(\.\d+)? cm$/.test(currentName);
                if (esAutogenerado) nombreInput.value = `Cartel ${ancho}x${alto} cm`;
            }
            dibujarPreviewCartel('preview-cartel-' + paramsId, s);
        })
        .catch(err => {
            console.error('Error cartel:', err);
            const el = cartelDiv.querySelector(`.piezas_cartel_display${prefix}`);
            if (el) el.textContent = 'Error';
        });
}

function seleccionarTodos() {
    const select = document.getElementById('usuarios_notificar');
    for (let i = 0; i < select.options.length; i++) select.options[i].selected = true;
}
function deseleccionarTodos() {
    const select = document.getElementById('usuarios_notificar');
    for (let i = 0; i < select.options.length; i++) select.options[i].selected = false;
}

// ============ DOMContentLoaded ============
document.addEventListener('DOMContentLoaded', function() {
    initAllCustomSelects();

    const dateInput = document.getElementById('date');
    if (dateInput && !dateInput.value) {
        dateInput.value = new Date().toISOString().split('T')[0];
    }

    const checkOtros = document.getElementById('serv_otros_check');
    const inputOtros = document.getElementById('servicios_otros');
    if (checkOtros && inputOtros) {
        function toggleOtros() { inputOtros.style.display = checkOtros.checked ? 'inline-block' : 'none'; }
        checkOtros.addEventListener('change', toggleOtros);
        toggleOtros();
    }

    const buscarInput = document.getElementById('buscarUsuario');
    const selectUsuarios = document.getElementById('usuarios_notificar');
    if (buscarInput && selectUsuarios) {
        buscarInput.addEventListener('keyup', function() {
            const filter = this.value.toLowerCase();
            for (let opt of selectUsuarios.options) {
                opt.style.display = opt.textContent.toLowerCase().includes(filter) ? '' : 'none';
            }
        });
    }

    const clientIdInput = document.getElementById('client_id');
    if (clientIdInput && clientIdInput.value) {
        cargarFavoritosCliente(clientIdInput.value);
    }
    actualizarTagCliente();

    const pickerOverlay = document.getElementById('favPickerOverlay');
    if (pickerOverlay) {
        pickerOverlay.addEventListener('click', function(e) {
            if (e.target === this) cerrarFavPicker();
        });
    }
    const previewOverlay = document.getElementById('favPreviewOverlay');
    if (previewOverlay) {
        previewOverlay.addEventListener('click', function(e) {
            if (e.target === this) cerrarFavPreview();
        });
    }
    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') {
            const preview = document.getElementById('favPreviewOverlay');
            if (preview && preview.classList.contains('active')) cerrarFavPreview();
            else cerrarFavPicker();
        }
    });

    // Edit init
    const _editEtiquetasInited = new WeakSet();
    function initEtiquetaEditRow(paramsRow) {
        if (_editEtiquetasInited.has(paramsRow)) return;
        _editEtiquetasInited.add(paramsRow);
        const paramsDiv = paramsRow.querySelector('.etiquetas-params');
        if (!paramsDiv) return;
        const anchoInput = paramsDiv.querySelector('.ancho_etiqueta_edit');
        const altoInput = paramsDiv.querySelector('.alto_etiqueta_edit');
        const precioInput = paramsDiv.querySelector('.precio_etiqueta_edit');
        const mesaCheck = paramsDiv.querySelector('.mesa_etiqueta_edit');
        const girarCheck = paramsDiv.querySelector('.girar_etiqueta_edit');
        const autoGirarCheck = paramsDiv.querySelector('.auto_girar_etiqueta_edit');
        const anchoUtilOverride = paramsDiv.querySelector('.ancho_util_override_edit');
        const centrarCheck = paramsDiv.querySelector('.centrar_etiqueta_edit');
        const archivoId = anchoInput ? anchoInput.dataset.archivoId : null;
        if (!archivoId) return;
        const mainRow = document.querySelector(`tr.linea-fila[data-id="${archivoId}"]`);
        if (!mainRow) return;
        const productoSelect = mainRow.querySelector('.producto-select-edit');
        const cantidadInput = mainRow.querySelector('.cantidad-edit');
        const unidadSelect = mainRow.querySelector('.unidad-edit');
        function triggerCalculoEdit() { calcularLinea(paramsRow); }
        [anchoInput, altoInput, precioInput].forEach(el => {
            if (el) { el.addEventListener('input', triggerCalculoEdit); el.addEventListener('change', triggerCalculoEdit); }
        });
        [mesaCheck, girarCheck, autoGirarCheck].forEach(el => el && el.addEventListener('change', triggerCalculoEdit));
        if (centrarCheck) centrarCheck.addEventListener('change', triggerCalculoEdit);
        if (productoSelect) productoSelect.addEventListener('change', triggerCalculoEdit);
        if (cantidadInput) { cantidadInput.addEventListener('input', triggerCalculoEdit); cantidadInput.addEventListener('change', triggerCalculoEdit); }
        if (unidadSelect) {
            unidadSelect.addEventListener('change', function() {
                actualizarPlaceholderCantidad(this);
                triggerCalculoEdit();
            });
        }
        if (anchoUtilOverride) {
            anchoUtilOverride.addEventListener('input', function() { validarAnchoUtilEdit(this); triggerCalculoEdit(); });
            anchoUtilOverride.addEventListener('change', function() { validarAnchoUtilEdit(this); triggerCalculoEdit(); });
        }
        if (unidadSelect) actualizarPlaceholderCantidad(unidadSelect);
    }

    function initTodasEtiquetasEdit() {
        document.querySelectorAll('tr.etiquetas-params-row[data-params-id^="edit-"]').forEach(function(paramsRow) {
            initEtiquetaEditRow(paramsRow);
            [0, 150, 400, 900].forEach((delay, idx) => {
                setTimeout(() => {
                    try { calcularLinea(paramsRow); } catch(e) { console.warn('calc edit retry', idx, e); }
                }, delay);
            });
        });
    }

    const _editCartelesInited = new WeakSet();
    function initCartelEditRow(cartelesRow) {
        if (_editCartelesInited.has(cartelesRow)) return;
        _editCartelesInited.add(cartelesRow);
        const cartelDiv = cartelesRow.querySelector('.carteles-params');
        if (!cartelDiv) return;
        const archivoId = cartelesRow.dataset.id;
        const mainRow = document.querySelector(`tr.linea-fila[data-id="${archivoId}"]`);
        if (!mainRow) return;
        const anchoInput = cartelDiv.querySelector('.ancho_cartel_edit');
        const altoInput = cartelDiv.querySelector('.alto_cartel_edit');
        const cantidadInput = cartelDiv.querySelector('.cantidad_cartel_edit');
        const anchoUtilInput = cartelDiv.querySelector('.ancho_util_override_cartel_edit');
        const tipoMatSelect = cartelDiv.querySelector('.tipo_material_cartel_edit');
        const precioImpresionInput = cartelDiv.querySelector('.precio_impresion_cartel_edit');
        const precioMermaInput = cartelDiv.querySelector('.precio_merma_cartel_edit');
        const girarInput = cartelDiv.querySelector('.girar_cartel_edit');
        const autoGirarInput = cartelDiv.querySelector('.auto_girar_cartel_edit');
        const centrarInput = cartelDiv.querySelector('.centrar_cartel_edit');
        function triggerCartelEdit() { calcularLineaCartel(cartelesRow); }
        [anchoInput, altoInput, cantidadInput, anchoUtilInput, precioImpresionInput, precioMermaInput].forEach(el => {
            if (el) { el.addEventListener('input', triggerCartelEdit); el.addEventListener('change', triggerCartelEdit); }
        });
        if (girarInput) girarInput.addEventListener('change', function() {
            if (this.checked && autoGirarInput) autoGirarInput.checked = false;
            triggerCartelEdit();
        });
        if (autoGirarInput) autoGirarInput.addEventListener('change', function() {
            if (this.checked && girarInput) girarInput.checked = false;
            triggerCartelEdit();
        });
        if (centrarInput) centrarInput.addEventListener('change', triggerCartelEdit);
        if (tipoMatSelect) {
            tipoMatSelect.addEventListener('change', function() {
                const opt = this.options[this.selectedIndex];
                if (opt && opt.dataset.impresion) {
                    precioImpresionInput.value = parseFloat(opt.dataset.impresion).toFixed(2);
                    precioMermaInput.value = parseFloat(opt.dataset.merma).toFixed(2);
                }
                triggerCartelEdit();
            });
        }
    }

    function initTodosCartelesEdit() {
        document.querySelectorAll('tr.carteles-params-row[data-params-id^="edit-"]').forEach(function(cartelesRow) {
            initCartelEditRow(cartelesRow);
            [0, 150, 400, 900].forEach((delay, idx) => {
                setTimeout(() => {
                    try { calcularLineaCartel(cartelesRow); } catch(e) { console.warn('calc cartel edit retry', idx, e); }
                }, delay);
            });
        });
    }

    initTodasEtiquetasEdit();
    initTodosCartelesEdit();

    function precargarImagenesFavoritasIniciales() {
        const rows = document.querySelectorAll('tr.etiquetas-params-row[data-params-id^="edit-"]');
        rows.forEach(row => {
            const favId = row.dataset.favId;
            if (!favId) return;
            const paramsId = row.dataset.paramsId;
            fetch(`/ordenes/api/favorito/${favId}`)
                .then(r => r.json())
                .then(fav => {
                    if (!fav.archivo_url) {
                        setTimeout(() => { try { calcularLinea(row); } catch(e) {} }, 30);
                        return;
                    }
                    if (fav.es_imagen) {
                        const img = new Image();
                        img.crossOrigin = 'anonymous';
                        img.onload = function() {
                            imagenesFavoritas.set(paramsId, img);
                            setTimeout(() => { try { calcularLinea(row); } catch(e) {} }, 30);
                        };
                        img.onerror = function() {
                            console.warn('[fav] no se pudo cargar imagen', fav.archivo_url);
                            setTimeout(() => { try { calcularLinea(row); } catch(e) {} }, 30);
                        };
                        img.src = fav.archivo_url;
                    } else if (fav.es_pdf) {
                        if (typeof renderizarPdfACanvas !== 'function') return;
                        renderizarPdfACanvas(fav.archivo_url, 800)
                            .then(canvas => {
                                imagenesFavoritas.set(paramsId, canvas);
                                setTimeout(() => { try { calcularLinea(row); } catch(e) {} }, 30);
                            })
                            .catch(err => {
                                console.warn('[fav] no se pudo renderizar PDF', err);
                                setTimeout(() => { try { calcularLinea(row); } catch(e) {} }, 30);
                            });
                    } else {
                        setTimeout(() => { try { calcularLinea(row); } catch(e) {} }, 30);
                    }
                })
                .catch(err => console.warn('[fav] fetch falló para fav_id', favId, err));
        });
    }
    setTimeout(precargarImagenesFavoritasIniciales, 200);

    actualizarEmptyState();

    // ============ VALIDACIÓN CLIENT-SIDE AL ENVIAR ============
    const orderForm = document.getElementById('orderForm');
    if (orderForm) {
        orderForm.addEventListener('submit', function(e) {
            const res = validarLineasTrabajo();
            if (!res.valid) {
                e.preventDefault();
                e.stopPropagation();

                // 1) Modal compacto con la lista
                csAlert(
                    'Revisa los siguientes campos antes de guardar:',
                    'error',
                    'Faltan datos por completar',
                    res.errores
                );

                // 2) Highlight inline de los campos con error
                marcarCamposConError(res.errores);

                // 3) Scroll suave a la primera fila con error
                const primerError = res.errores[0];
                const row = document.querySelector(`tr.linea-fila[data-num-linea="${primerError.num}"]`);
                if (row) {
                    row.scrollIntoView({ behavior: 'smooth', block: 'center' });
                }
                return false;
            }
            // Las casillas de las líneas nuevas viajan en listas por posición
            // (mesa_etiqueta[], girar_cartel[]...). Una casilla desmarcada no se envía,
            // así que la lista se corría y la opción caía en la línea siguiente.
            // Se añade un "0" oculto junto a cada casilla desmarcada para mantener la posición.
            orderForm.querySelectorAll('input.cb-cero').forEach(function(h) { h.remove(); });
            const NOMBRES_POSICIONALES = ['mesa_etiqueta[]', 'girar_etiqueta[]', 'auto_girar_etiqueta[]',
                'centrar_etiqueta[]', 'girar_cartel[]', 'auto_girar_cartel[]', 'centrar_cartel[]', 'uvj_nuevo[]'];
            orderForm.querySelectorAll('input[type="checkbox"]').forEach(function(cb) {
                if (cb.checked || cb.disabled || NOMBRES_POSICIONALES.indexOf(cb.name) === -1) return;
                const h = document.createElement('input');
                h.type = 'hidden';
                h.name = cb.name;
                h.value = '0';
                h.className = 'cb-cero';
                cb.insertAdjacentElement('afterend', h);
            });
        });
    }
});

// ============ CLIENTE AUTOCOMPLETE ============
(function() {
    const clientNameInput = document.getElementById('client_name');
    const clientIdInput   = document.getElementById('client_id');
    const clientShell     = document.getElementById('clientShell');
    const dropdown        = document.getElementById('clientDropdown');
    if (!clientNameInput || !clientShell || !dropdown) return;

    let highlightedIndex = -1;
    let filtered = [];

    function getClientsList() {
        return window.__CLIENTS_LIST__ || [];
    }

    function getInitials(name) {
        if (!name) return '?';
        const parts = name.trim().split(/\s+/);
        return (parts[0][0] + (parts[1] ? parts[1][0] : '')).toUpperCase();
    }

    function renderDropdown(items, query) {
        dropdown.innerHTML = '';
        if (items.length === 0) {
            const empty = document.createElement('div');
            empty.className = 'client-dropdown-empty';
            empty.textContent = query ? 'Sin coincidencias' : 'Escribe para buscar';
            dropdown.appendChild(empty);
            if (query) {
                const add = document.createElement('button');
                add.type = 'button';
                add.className = 'client-dropdown-add';
                add.innerHTML = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="5" x2="12" y2="19"></line><line x1="5" y1="12" x2="19" y2="12"></line></svg> Crear cliente "${query}"`;
                add.addEventListener('click', (e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    document.getElementById('nuevo_cliente_nombre').value = query;
                    abrirModalCliente();
                    closeDropdown();
                });
                dropdown.appendChild(add);
            }
        } else {
            items.forEach((c, i) => {
                const item = document.createElement('button');
                item.type = 'button';
                item.className = 'client-dropdown-item';
                if (i === highlightedIndex) item.classList.add('highlighted');
                item.innerHTML = `
                    <span class="cd-ico">${getInitials(c.nombre)}</span>
                    <span class="cd-name">${escapeFavHtml(c.nombre)}</span>
                    ${c.referencia ? `<span class="cd-ref">${escapeFavHtml(c.referencia)}</span>` : ''}
                `;
                item.addEventListener('click', (e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    selectClient(c);
                });
                dropdown.appendChild(item);
            });
        }
    }

    function selectClient(c) {
        clientNameInput.value = c.nombre;
        clientIdInput.value = c.id;
        actualizarTagCliente();
        cargarFavoritosCliente(c.id);
        closeDropdown();
    }

    function openDropdown() {
        dropdown.classList.add('open');
    }
    function closeDropdown() {
        dropdown.classList.remove('open');
        highlightedIndex = -1;
    }

    function filterClients(query) {
        const list = getClientsList();
        const q = (query || '').trim().toLowerCase();
        if (!q) return list.slice(0, 12);
        return list.filter(c => c.nombre && c.nombre.toLowerCase().includes(q)).slice(0, 20);
    }

    clientNameInput.addEventListener('focus', function() {
        filtered = filterClients(this.value);
        highlightedIndex = -1;
        renderDropdown(filtered, this.value.trim());
        openDropdown();
    });

    clientNameInput.addEventListener('input', function() {
        const value = this.value.trim();
        const list = getClientsList();
        const exact = list.find(c => c.nombre && c.nombre.toLowerCase() === value.toLowerCase());
        if (exact) {
            clientIdInput.value = exact.id;
            actualizarTagCliente();
            cargarFavoritosCliente(exact.id);
        } else {
            clientIdInput.value = '';
            actualizarTagCliente();
            if (typeof cargarFavoritosCliente === 'function') cargarFavoritosCliente(null);
        }
        filtered = filterClients(value);
        highlightedIndex = -1;
        renderDropdown(filtered, value);
        openDropdown();
    });

    clientNameInput.addEventListener('keydown', function(e) {
        if (!dropdown.classList.contains('open')) return;
        if (e.key === 'ArrowDown') {
            e.preventDefault();
            highlightedIndex = Math.min(highlightedIndex + 1, filtered.length - 1);
            renderDropdown(filtered, this.value.trim());
        } else if (e.key === 'ArrowUp') {
            e.preventDefault();
            highlightedIndex = Math.max(highlightedIndex - 1, 0);
            renderDropdown(filtered, this.value.trim());
        } else if (e.key === 'Enter') {
            if (highlightedIndex >= 0 && filtered[highlightedIndex]) {
                e.preventDefault();
                selectClient(filtered[highlightedIndex]);
            }
        } else if (e.key === 'Escape') {
            closeDropdown();
        }
    });

    document.addEventListener('click', (e) => {
        if (!clientShell.contains(e.target)) closeDropdown();
    });

    actualizarTagCliente();
})();

// ============ NOTA POR LÍNEA: botón que abre/cierra la nota ============
document.addEventListener('click', function(e) {
    const btn = e.target.closest('.linea-nota-btn');
    if (!btn) return;
    const panel = btn.closest('td').querySelector('.linea-nota-panel');
    if (!panel) return;
    const abrir = panel.hidden;
    panel.hidden = !abrir;
    btn.setAttribute('aria-expanded', abrir ? 'true' : 'false');
    if (abrir) panel.querySelector('textarea').focus();
});
document.addEventListener('input', function(e) {
    if (!e.target.matches('.linea-nota-panel textarea')) return;
    const btn = e.target.closest('td').querySelector('.linea-nota-btn');
    const txt = e.target.value.trim();
    btn.classList.toggle('tiene-nota', !!txt);
    btn.querySelector('.linea-nota-txt').textContent = txt || 'Nota';
});

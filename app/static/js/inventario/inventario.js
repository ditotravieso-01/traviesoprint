/* ============================================================
   INVENTARIO · INVENTARIO
   Funcionamiento de: listado principal de inventario (resumen, gráfico de stock total y tabla de movimientos recientes con unidad seleccionable)
   Plantilla: modulos/inventario/templates/inventario.html
   ============================================================ */
document.addEventListener('DOMContentLoaded', function() {
    const ctx = document.getElementById('stockChart').getContext('2d');
    const datosStock = JSON.parse(document.getElementById('datos-stock-inventario').textContent);
    const fechas = datosStock.fechas;
    const valores = datosStock.valores;
    const fontFamily = "'Inter', sans-serif";

    new Chart(ctx, {
        type: 'line',
        data: {
            labels: fechas,
            datasets: [{
                label: 'Stock total (unidades)',
                data: valores,
                borderColor: '#a8854f',
                backgroundColor: 'rgba(168,133,79,0.08)',
                borderWidth: 2,
                pointBackgroundColor: '#a8854f',
                pointRadius: 2,
                tension: 0.3,
                fill: true
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
                x: { grid: { display: false }, ticks: { font: { size: 10, family: fontFamily } } },
                y: { grid: { color: 'rgba(0,0,0,0.03)' }, ticks: { font: { size: 10, family: fontFamily } } }
            }
        }
    });

    const pref = localStorage.getItem('movimientos_unit_preference') || 'metros-lineales';
    cambiarUnidadMovimientos(pref);
});

function cambiarUnidadMovimientos(unidad) {
    localStorage.setItem('movimientos_unit_preference', unidad);
    const wrap = document.getElementById('movimientosTableWrap');
    const btns = document.querySelectorAll('#unitToggleMovimientos .unit-btn');
    btns.forEach(b => b.classList.toggle('active', b.dataset.unit === unidad));
    const labelMap = { 'unidades': '(mostrando en unidades)', 'metros-lineales': '(mostrando en metros lineales)', 'metros-cuadrados': '(mostrando en m²)' };
    document.getElementById('unitLabelMovimientos').textContent = labelMap[unidad] || '';
    wrap.className = 'movimientos-table-wrap';
    if (unidad === 'unidades') wrap.classList.add('show-unidades');
    else if (unidad === 'metros-lineales') wrap.classList.add('show-metros-lineales');
    else if (unidad === 'metros-cuadrados') wrap.classList.add('show-metros-cuadrados');
}

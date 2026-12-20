/* ============================================================
   INVENTARIO · REPORTE CONTEOS
   Funcionamiento de: reporte de conteos
   Plantilla: modulos/inventario/templates/reporte_conteos.html
   ============================================================ */
// ============================================================
// TOGGLE ORDEN CARD
// ============================================================
function toggleOrdenCard(headerEl) {
    const card = headerEl.closest('.rc-orden-card');
    if (!card) return;
    card.classList.toggle('open');
}

// ============================================================
// TOGGLE PAÑOS
// ============================================================
function togglePaños(btn) {
    const row = btn.closest('tr').nextElementSibling;
    if (row && row.classList.contains('rc-paños-row')) {
        const isOpen = row.style.display !== 'none';
        row.style.display = isOpen ? 'none' : 'table-row';
        const n = btn.dataset.n || '';
        btn.textContent = isOpen ? `Ver (${n})` : 'Ocultar';
    }
}

// ============================================================
// MODAL cs-confirm
// ============================================================
let rcConfirmCallback = null;

function rcConfirm(opts) {
    const overlay = document.getElementById('rcConfirmOverlay');
    const modal = document.getElementById('rcConfirmModal');
    const iconEl = document.getElementById('rcConfirmIcon');
    const titleEl = document.getElementById('rcConfirmTitle');
    const messageEl = document.getElementById('rcConfirmMessage');
    const okBtn = document.getElementById('rcConfirmOk');
    if (!overlay) return;

    const variant = opts.variant || 'danger';
    modal.className = 'rc-confirm-modal ' + variant;
    iconEl.className = 'rc-confirm-icon ' + variant;

    if (variant === 'warning') {
        iconEl.innerHTML = '<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"></path><line x1="12" y1="9" x2="12" y2="13"></line><line x1="12" y1="17" x2="12.01" y2="17"></line></svg>';
        okBtn.className = 'rc-confirm-btn warning';
    } else {
        iconEl.innerHTML = '<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path></svg>';
        okBtn.className = 'rc-confirm-btn danger';
    }

    titleEl.textContent = opts.title || 'Confirmar acción';
    messageEl.textContent = opts.message || '¿Estás seguro?';
    okBtn.textContent = opts.okText || 'Eliminar';

    rcConfirmCallback = opts.onConfirm || null;
    overlay.classList.add('active');
    document.body.style.overflow = 'hidden';
}

function rcConfirmClose() {
    const overlay = document.getElementById('rcConfirmOverlay');
    if (!overlay) return;
    overlay.classList.remove('active');
    document.body.style.overflow = '';
    rcConfirmCallback = null;
}

document.addEventListener('DOMContentLoaded', function() {
    const okBtn = document.getElementById('rcConfirmOk');
    const cancelBtn = document.getElementById('rcConfirmCancel');
    const overlay = document.getElementById('rcConfirmOverlay');

    if (okBtn) {
        okBtn.addEventListener('click', function() {
            const cb = rcConfirmCallback;
            rcConfirmClose();
            if (typeof cb === 'function') cb();
        });
    }
    if (cancelBtn) cancelBtn.addEventListener('click', rcConfirmClose);
    if (overlay) overlay.addEventListener('click', function(e) {
        if (e.target === overlay) rcConfirmClose();
    });
    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') rcConfirmClose();
    });

    // Interceptar forms con class form-rc-confirm
    document.querySelectorAll('form.form-rc-confirm').forEach(function(form) {
        form.addEventListener('submit', function(e) {
            e.preventDefault();
            const self = this;
            rcConfirm({
                title: self.dataset.titulo || 'Confirmar acción',
                message: self.dataset.mensaje || '¿Estás seguro?',
                okText: self.dataset.okText || 'Eliminar',
                variant: self.dataset.variant || 'danger',
                onConfirm: function() {
                    self.submit();
                }
            });
        });
    });

    // Abrir automáticamente la primera orden card (solo desktop)
    const firstCard = document.querySelector('.rc-orden-card');
    if (firstCard && window.innerWidth >= 768) firstCard.classList.add('open');
});

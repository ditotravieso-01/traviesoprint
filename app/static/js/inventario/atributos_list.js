/* ============================================================
   INVENTARIO · ATRIBUTOS LIST
   Funcionamiento de: lista de atributos de un grupo
   Plantilla: modulos/inventario/templates/atributos_list.html
   ============================================================ */
// ============================================================
// VIEW TOGGLE (Kanban / Lista)
// ============================================================
function cambiarVista(vista) {
    document.querySelectorAll('.view-btn').forEach(b => {
        b.classList.toggle('active', b.dataset.view === vista);
    });
    document.querySelectorAll('.view-section').forEach(el => el.classList.remove('active'));
    const target = document.getElementById(vista === 'kanban' ? 'vistaKanban' : 'vistaLista');
    if (target) target.classList.add('active');
    localStorage.setItem('atributos_view_preference', vista);
}

document.addEventListener('DOMContentLoaded', function() {
    const vistaGuardada = localStorage.getItem('atributos_view_preference') || 'kanban';
    cambiarVista(vistaGuardada);
});

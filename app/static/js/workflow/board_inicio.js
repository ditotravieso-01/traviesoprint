    /* ============================================================
       PANEL LATERAL: LÍNEAS CON ESTADO CLICABLE (Parte 35)
       ============================================================ */
    .wl-panel-linea{
        display:flex;align-items:flex-start;gap:8px;
        padding:10px 12px;border-radius:10px;margin-bottom:6px;
        background:#fafaf9;border:1px solid #f0ece8;
        transition:background .15s;
    }
    .wl-panel-linea:hover{background:#f5f2ef;}
    .wl-panel-linea .wl-panel-chk{
        width:22px;height:22px;border-radius:6px;border:2px solid #d0d0d0;
        background:#fff;cursor:pointer;display:inline-flex;
        align-items:center;justify-content:center;
        font-size:11px;font-weight:800;color:#fff;
        flex-shrink:0;margin-top:2px;transition:all .12s;
    }
    .wl-panel-linea .wl-panel-chk:hover{border-color:#a8854f;transform:scale(1.08);}
    .wl-panel-linea .wl-panel-chk.s-pendiente{color:transparent;}
    .wl-panel-linea .wl-panel-chk.s-en-proceso{background:#f59e0b;border-color:#f59e0b;}
    .wl-panel-linea .wl-panel-chk.s-en-proceso::after{content:'◐';}
    .wl-panel-linea .wl-panel-chk.s-listo{background:#10b981;border-color:#10b981;}
    .wl-panel-linea .wl-panel-chk.s-listo::after{content:'✓';}
    .wl-panel-linea .wl-panel-info{flex:1;min-width:0;}
    .wl-panel-linea .wl-panel-nombre{
        font:600 13px 'Inter',sans-serif;color:#1c1c1e;
        overflow:hidden;text-overflow:ellipsis;white-space:nowrap;
    }
    .wl-panel-linea .wl-panel-nombre.done{text-decoration:line-through;color:#9ca3af;}
    .wl-panel-linea .wl-panel-meta{
        font:500 11px 'Inter',sans-serif;color:#8e8e93;margin-top:2px;
        display:flex;gap:6px;flex-wrap:wrap;align-items:center;
    }
    .wl-panel-linea .wl-panel-chip{
        font:700 9px 'Inter',sans-serif;text-transform:uppercase;
        letter-spacing:.4px;padding:1px 7px;border-radius:30px;
    }
    .wl-panel-linea .wl-panel-chip.pendiente{background:#e5e5e7;color:#6b6b7a;}
    .wl-panel-linea .wl-panel-chip.en-proceso{background:#fef3c7;color:#92400e;}
    .wl-panel-linea .wl-panel-chip.listo{background:#d1fae5;color:#065f46;}
    .wl-panel-linea .wl-panel-chip.manual{background:#ede9fe;color:#5b21b6;}
    .wl-panel-linea .wl-panel-chip.uvj{background:#ede9fe;color:#4c1d95;}
    .wl-panel-linea .wl-panel-chip.urg{background:#fee2e2;color:#991b1b;}
    .wl-panel-linea .wl-panel-chip.crit{background:#7f1d1d;color:#fff;}
    .wl-panel-linea .wl-panel-nota{
        margin-top:6px;padding:6px 10px;border-radius:8px;
        background:linear-gradient(135deg,#fffbeb,#fef3c7);
        border:1px solid #fcd34d;border-left:3px solid #f59e0b;
        font:500 11.5px 'Inter',sans-serif;color:#92400e;
        line-height:1.45;white-space:pre-line;
    }
    .wl-panel-linea .wl-panel-nota strong{
        display:block;font:700 9.5px 'Inter',sans-serif;
        text-transform:uppercase;letter-spacing:.5px;color:#78350f;margin-bottom:2px;
    }
    .wl-panel-linea .wl-panel-block{
        background:none;border:1px solid #fca5a5;color:#dc2626;
        border-radius:6px;padding:2px 7px;font:700 10px 'Inter',sans-serif;
        cursor:pointer;flex-shrink:0;margin-top:2px;
    }
    .wl-panel-linea .wl-panel-block:hover{background:#fef2f2;}

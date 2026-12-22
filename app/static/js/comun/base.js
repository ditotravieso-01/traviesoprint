        (function() {
            'use strict';

            // ===== SIDEBAR =====
            const sidebar = document.getElementById('mainSidebar');
            const icon = document.getElementById('sidebarIcon');
            const overlayMob = document.getElementById('sidebarOverlay');

            // Iconos SVG para toggle
            const SVG_MENU = '<line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="18" x2="21" y2="18"/>';
            const SVG_X    = '<line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>';

            const isCollapsed = document.documentElement.classList.contains('sidebar-collapsed');
            if (isCollapsed) {
                sidebar.classList.add('collapsed');
                if (icon) icon.innerHTML = SVG_X;
            } else {
                sidebar.classList.remove('collapsed');
                if (icon) icon.innerHTML = SVG_MENU;
            }

            window.toggleSidebar = function() {
                const isMobile = window.innerWidth < 768;
                if (isMobile) {
                    const isOpen = sidebar.classList.toggle('open');
                    overlayMob.classList.toggle('active', isOpen);
                    icon.innerHTML = isOpen ? SVG_X : SVG_MENU;
                } else {
                    const isCollapsed = sidebar.classList.toggle('collapsed');
                    icon.innerHTML = isCollapsed ? SVG_X : SVG_MENU;
                    localStorage.setItem('sidebar_collapsed', isCollapsed ? 'true' : 'false');
                    document.documentElement.classList.toggle('sidebar-collapsed', isCollapsed);
                }
            };

            // ===== OVERLAY Y NAVEGACIÓN =====
            const overlay = document.getElementById('transitionOverlay');
            let timeoutId = null;
            let isNavigating = false;

            function showOverlay() {
                overlay.classList.add('active');
                if (timeoutId) { clearTimeout(timeoutId); timeoutId = null; }
            }
            function hideOverlay() {
                if (timeoutId) { clearTimeout(timeoutId); timeoutId = null; }
                timeoutId = setTimeout(function() {
                    overlay.classList.remove('active');
                    timeoutId = null;
                }, 250);
            }

            document.addEventListener('click', function(e) {
                const link = e.target.closest('a[href]');
                if (!link) return;
                if (link.closest('.logout')) return;
                if (link.hasAttribute('data-no-transition')) return;
                if (link.hasAttribute('onclick')) return;
                const href = link.getAttribute('href');
                if (!href) return;
                if (href.startsWith('#') || href.startsWith('javascript:') || href.startsWith('mailto:') || href.startsWith('tel:')) return;
                if (link.target === '_blank') return;
                try {
                    const url = new URL(href, window.location.origin);
                    if (url.origin !== window.location.origin) return;
                } catch (_) { return; }
                const currentPath = window.location.pathname;
                if (href === currentPath || href === window.location.href) return;
                if (href === '/' && currentPath === '/dashboard/') return;
                if (e.ctrlKey || e.metaKey || e.shiftKey) return;
                e.preventDefault();
                if (isNavigating) return;
                isNavigating = true;
                showOverlay();
                setTimeout(function() { window.location.href = href; }, 150);
            });

            window.addEventListener('load', function() {
                isNavigating = false;
                hideOverlay();
            });

            setTimeout(function() {
                if (overlay.classList.contains('active')) hideOverlay();
            }, 4000);

            setTimeout(function() {
                document.querySelectorAll('.flash-message').forEach(function(el) {
                    el.style.opacity = '0';
                    setTimeout(function() { el.remove(); }, 300);
                });
            }, 5000);

            // ============================================================
            // ===== SISTEMA DE NOTIFICACIONES =====
            // ============================================================
            const badge = document.getElementById('notificacionesBadge');
            const listContainer = document.getElementById('notificacionesList');
            const campanaContainer = document.getElementById('campanaContainer');
            const dropdown = document.getElementById('notificacionesDropdown');
            const marcarTodasBtn = document.getElementById('marcarTodasBtn');

            if (campanaContainer) {
                campanaContainer.addEventListener('click', function(e) {
                    e.stopPropagation();
                    dropdown.classList.toggle('open');
                    if (dropdown.classList.contains('open')) cargarNotificaciones();
                });
            }

            document.addEventListener('click', function(e) {
                if (!dropdown.contains(e.target) && !campanaContainer.contains(e.target)) {
                    dropdown.classList.remove('open');
                }
            });

            function cargarNotificaciones() {
                fetch('/notificaciones/contar')
                    .then(response => {
                        if (!response.ok) throw new Error('Error al contar notificaciones');
                        return response.json();
                    })
                    .then(data => {
                        if (data.total > 0) {
                            badge.textContent = data.total;
                            badge.style.display = 'inline';
                        } else {
                            badge.style.display = 'none';
                        }
                    })
                    .catch(error => console.error('Error al contar notificaciones:', error));

                fetch('/notificaciones/lista')
                    .then(response => {
                        if (!response.ok) throw new Error('Error al obtener notificaciones');
                        return response.json();
                    })
                    .then(data => {
                        if (!data || data.length === 0) {
                            listContainer.innerHTML = '<span class="sin-notificaciones">No tienes notificaciones</span>';
                            return;
                        }
                        let html = '';
                        data.forEach(notif => {
                            const clases = notif.leida ? 'notificacion-item' : 'notificacion-item no-leida';
                            const enlace = notif.enlace || '#';
                            html += `
                                <a href="${enlace}" class="${clases}" data-id="${notif.id}" data-enlace="${enlace}">
                                    <div class="mensaje">${notif.mensaje}</div>
                                    <div class="fecha">${notif.fecha}</div>
                                </a>
                            `;
                        });
                        listContainer.innerHTML = html;
                    })
                    .catch(error => {
                        console.error('Error al obtener notificaciones:', error);
                        listContainer.innerHTML = '<span class="sin-notificaciones">Error al cargar notificaciones</span>';
                    });
            }

            document.addEventListener('click', function(e) {
                const item = e.target.closest('.notificacion-item');
                if (!item) return;
                if (item.classList.contains('leida')) {
                    const enlace = item.dataset.enlace;
                    if (enlace && enlace !== '#') window.location.href = enlace;
                    return;
                }
                const id = item.dataset.id;
                if (!id) return;
                e.preventDefault();
                fetch(`/notificaciones/marcar-leida/${id}`, { method: 'POST' })
                    .then(response => {
                        if (!response.ok) throw new Error('Error al marcar como leída');
                        return response.json();
                    })
                    .then(() => {
                        cargarNotificaciones();
                        const enlace = item.dataset.enlace;
                        if (enlace && enlace !== '#') window.location.href = enlace;
                    })
                    .catch(error => {
                        console.error('Error al marcar como leída:', error);
                        const enlace = item.dataset.enlace;
                        if (enlace && enlace !== '#') window.location.href = enlace;
                    });
            });

            if (marcarTodasBtn) {
                marcarTodasBtn.addEventListener('click', function(e) {
                    e.stopPropagation();
                    fetch('/notificaciones/marcar-todas-leidas', { method: 'POST' })
                        .then(response => {
                            if (!response.ok) throw new Error('Error al marcar todas');
                            return response.json();
                        })
                        .then(() => cargarNotificaciones())
                        .catch(error => console.error('Error al marcar todas:', error));
                });
            }

            if (document.body.dataset.autenticado === '1') {
                cargarNotificaciones();
                setInterval(cargarNotificaciones, 10000);
            }
        })();

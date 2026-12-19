"""Smoke test: todas las páginas GET sin parámetros responden con admin.

Se generan a partir de las rutas registradas, así que una pantalla nueva queda
cubierta sola. Se excluyen las que no son páginas (logout, sincronización con
Odoo, asistente de instalación ya completado).
"""
import tempfile

import pytest

from app import create_app

EXCLUIDAS_PREFIJOS = ('/setup', '/static')
EXCLUIDAS = {
    '/auth/logout',
    '/ordenes/odoo-sync/estado',
}
# Rutas que redirigen por diseño (a otra pantalla, nunca al login).
REDIRIGEN = {
    '/',                       # inicio -> dashboard
    '/admin/configuracion',    # ruta antigua -> nueva configuración
    '/inventario/areas',       # áreas se gestionan en el panel de administración
    '/inventario/area/crear',
    '/auth/login',             # con sesión iniciada -> inicio
    '/empleados/',             # admin sin empleado asociado -> panel económico
    '/empleados/panel/empleado',
}
# Fallos conocidos y documentados (marcar con xfail estricto si aparece alguno).
FALLOS_CONOCIDOS = {}


def _rutas_get():
    app = create_app({'TESTING': True, 'SECRET_KEY': 'x',
                      'SQLALCHEMY_DATABASE_URI': 'sqlite://',
                      'LOG_FOLDER': tempfile.mkdtemp(prefix='tp-logs-')})
    rutas = set()
    for regla in app.url_map.iter_rules():
        if 'GET' not in regla.methods or regla.arguments:
            continue
        if regla.rule in EXCLUIDAS or regla.rule.startswith(EXCLUIDAS_PREFIJOS):
            continue
        rutas.add(regla.rule)
    return sorted(rutas)


def _param(ruta):
    if ruta in FALLOS_CONOCIDOS:
        return pytest.param(ruta, marks=pytest.mark.xfail(reason=FALLOS_CONOCIDOS[ruta], strict=True))
    return ruta


@pytest.mark.parametrize('ruta', [_param(r) for r in _rutas_get()])
def test_pagina_responde(app, admin_client, ruta):
    app.config['PROPAGATE_EXCEPTIONS'] = False
    r = admin_client.get(ruta)
    if ruta in REDIRIGEN:
        assert r.status_code in (301, 302, 307, 308), r.status_code
        assert '/auth/login' not in r.headers['Location']
    else:
        assert r.status_code == 200, f'{ruta} -> {r.status_code} {r.headers.get("Location", "")}'


# ------------------------------------------------------------------
# Archivos estáticos: al sacar el CSS y el JS de las plantillas a static/
# (etapa 2), cada página debe seguir encontrando todo lo que enlaza.
# ------------------------------------------------------------------
import os
import re

_STATIC_RE = re.compile(r'(?:href|src)="(/static/[^"?#]+)')


@pytest.mark.parametrize('ruta', [r for r in _rutas_get() if r not in REDIRIGEN and r not in FALLOS_CONOCIDOS])
def test_pagina_encuentra_sus_archivos_estaticos(app, admin_client, ruta):
    r = admin_client.get(ruta)
    if not r.mimetype == 'text/html':
        return  # descargas (Excel, PDF...): no son páginas
    html = r.get_data(as_text=True)
    carpeta = os.path.join(app.root_path, 'static')
    faltan = sorted({u for u in _STATIC_RE.findall(html)
                     if not u.startswith('/static/uploads/')
                     and not os.path.isfile(os.path.join(carpeta, u[len('/static/'):]))})
    assert not faltan, f'{ruta} enlaza archivos que no existen: {faltan}'

"""Smoke test: todas las páginas GET sin parámetros responden con admin.

Se generan a partir de las rutas registradas, así que una pantalla nueva queda
cubierta sola. Se excluyen las que no son páginas (logout, sincronización con
Odoo, asistente de instalación ya completado).
"""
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
# Fallos conocidos y documentados: se corrigen en la fase 1.3.
FALLOS_CONOCIDOS = {
    '/inventario/tipos': 'plantilla tipos.html borrada en 93239ef (código muerto)',
    '/inventario/tipo/crear': 'plantilla form_tipo.html borrada en 93239ef (código muerto)',
    '/calendario/eventos': 'sin ?start=&end= da AttributeError (None.replace) en vez de []',
}


def _rutas_get():
    app = create_app({'TESTING': True, 'SECRET_KEY': 'x',
                      'SQLALCHEMY_DATABASE_URI': 'sqlite://'})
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

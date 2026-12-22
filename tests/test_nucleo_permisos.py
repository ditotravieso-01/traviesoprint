"""Núcleo B1: permissions.py, decorators.py y qué rol entra en cada pantalla.

tests/referencia/accesos_get.txt guarda, para cada pantalla GET sin parámetros,
qué recibe cada rol con sus permisos por defecto. Si un cambio es a propósito:

    ACTUALIZAR_REFERENCIAS=1 python -m pytest -q tests/test_nucleo_permisos.py

y revisar el diff del archivo antes de hacer commit.
"""
import pytest
from flask import jsonify

from app import db
from app.decorators import (
    permission_required, permission_required_any, permission_required_json,
    user_has_any_perm, user_has_perm,
)
from app.models import Permiso, Rol, User
from app.permissions import (
    DEFAULT_PERMISOS_POR_ROL, DEFAULT_ROLES, MODULOS_IDS, PERMISOS_IDS, permiso_valido,
)
from tests.conftest import login
from tests.referencias import comparar_con_referencia

ROLES = ['admin', 'manager', 'operario', 'disenador', 'comercial', 'economico']
AJAX = {'X-Requested-With': 'XMLHttpRequest'}


@pytest.fixture
def entrar(app, crear_usuario):
    """Cliente con la sesión de un usuario nuevo del rol indicado."""
    def _entrar(rol):
        crear_usuario(f'u_{rol}', role=rol)
        c = app.test_client()
        assert login(c, (f'u_{rol}', 'Clave-Test-123')).status_code == 302
        return c
    return _entrar


# ---------- registro de módulos, roles y permisos ----------

def test_modulos_y_acciones():
    assert MODULOS_IDS == ['ordenes', 'workflow', 'clientes', 'inventario', 'etiquetas', 'carteles',
                           'empleados', 'calendario', 'usuarios', 'configuracion']
    assert PERMISOS_IDS == ['view', 'edit']
    assert permiso_valido('ordenes', 'edit')
    assert not permiso_valido('ordenes', 'borrar') and not permiso_valido('dashboard', 'view')


def test_permisos_por_defecto_sembrados(app):
    ver, todo = {'view'}, {'view', 'edit'}
    esperado = {
        'manager': dict.fromkeys(
            ['ordenes', 'workflow', 'clientes', 'inventario', 'etiquetas', 'carteles'], todo),
        'operario': {'workflow': todo, 'etiquetas': ver, 'carteles': ver},
        'disenador': {'ordenes': ver, 'workflow': todo, 'etiquetas': todo, 'carteles': todo},
        'comercial': {'ordenes': todo, 'workflow': todo, 'clientes': todo, 'etiquetas': ver, 'carteles': ver},
        'economico': {'ordenes': ver, 'workflow': ver, 'clientes': ver, 'inventario': todo,
                      'etiquetas': ver, 'carteles': ver, 'empleados': todo},
    }
    with app.app_context():
        assert [r.nombre for r in Rol.opciones()] == ROLES == [r['nombre'] for r in DEFAULT_ROLES]
        assert all(r.es_sistema for r in Rol.opciones())
        assert set(DEFAULT_PERMISOS_POR_ROL) == set(esperado)
        for rol, modulos in esperado.items():
            real = {m: set(p) for m, p in Permiso.get_role_permissions(rol).items()}
            assert real == modulos, rol
        assert Permiso.get_role_permissions('admin') == {}       # implícito, no se guarda


def test_volver_a_sembrar_no_duplica_pero_repone_lo_quitado(app):
    """Los permisos por defecto que se quiten a un rol vuelven si se siembra otra vez (init-db)."""
    with app.app_context():
        antes = Permiso.query.count()
        Permiso.set_permission('operario', 'carteles', 'view', False)
        assert Permiso.query.count() == antes - 1
        Permiso.init_default_permissions()
        Permiso.init_default_permissions()
        assert Permiso.query.count() == antes


def test_ensure_default_roles_registra_roles_sueltos(app, crear_usuario):
    crear_usuario('ana', role='jefe_taller')
    with app.app_context():
        assert Rol.ensure_default_roles() == 1
        rol = Rol.get_by_nombre('jefe_taller')
        assert (rol.etiqueta, rol.es_sistema) == ('Jefe Taller', False)


# ---------- funciones de comprobación ----------

def test_user_has_perm(app):
    with app.test_request_context():
        assert not user_has_perm('ordenes')                                  # sin sesión
        admin = User(username='a', role='admin', is_active=True)
        operario = User(username='o', role='operario', is_active=True)
        assert user_has_perm('modulo_inventado', 'edit', admin)              # admin: todo
        assert user_has_perm('workflow', 'edit', operario)
        assert user_has_perm('etiquetas', user=operario)
        assert not user_has_perm('etiquetas', 'edit', operario)
        assert user_has_any_perm([('ordenes', 'view'), ('workflow', 'view')], operario)
        assert not user_has_any_perm([('ordenes', 'view'), ('clientes', 'view')], operario)
        assert not user_has_any_perm([], admin)
        # Una cuenta desactivada no tiene permisos, aunque sea admin.
        assert not user_has_perm('ordenes', user=User(username='x', role='admin', is_active=False))
        # Un rol que no existe no tiene ninguno.
        assert not user_has_perm('workflow', user=User(username='y', role='perdido', is_active=True))


def test_gestionar_no_incluye_ver_al_comprobar(app):
    """«Gestionar» incluye «Ver» solo al guardar desde la web; la comprobación mira cada uno."""
    with app.app_context():
        Permiso.set_permission('operario', 'clientes', 'edit', True)
        operario = User(username='o', role='operario', is_active=True)
        assert user_has_perm('clientes', 'edit', operario)
        assert not user_has_perm('clientes', 'view', operario)


def test_roles_with_permission_y_admin_intocable(app):
    with app.app_context():
        assert Permiso.roles_with_permission('inventario', 'edit') == {'admin', 'manager', 'economico'}
        Permiso.set_permission('admin', 'ordenes', 'view', True)
        Permiso.reemplazar_permisos('admin', [('ordenes', 'view')])
        assert Permiso.query.filter_by(rol='admin').count() == 0


# ---------- decoradores ----------

@pytest.fixture
def rutas_decoradas(app):
    """Una ruta de prueba por decorador, sin @login_required delante."""
    varios = [('ordenes', 'view'), ('clientes', 'view')]
    for url, decorador in {
        '/_p/html': permission_required('clientes', 'view'),
        '/_p/json': permission_required_json('clientes', 'view'),
        '/_p/varios': permission_required_any(varios),
        '/_p/varios-json': permission_required_any(varios, json_response=True),
    }.items():
        def vista():
            return jsonify(ok=True)
        app.add_url_rule(url, endpoint=url, view_func=decorador(vista))
    return app


@pytest.mark.parametrize('quien,url,cabeceras,estado,resultado', [
    (None, '/_p/html', {}, 302, '/auth/login'),
    (None, '/_p/html', AJAX, 302, '/auth/login'),
    (None, '/_p/json', {}, 403, {'ok': False, 'error': 'No tienes permiso'}),
    (None, '/_p/varios', {}, 302, '/auth/login'),
    (None, '/_p/varios', AJAX, 302, '/auth/login'),
    (None, '/_p/varios-json', {}, 401, {'ok': False, 'error': 'Debes iniciar sesión'}),
    ('operario', '/_p/html', {}, 302, '/'),
    ('operario', '/_p/html', AJAX, 302, '/'),                  # este no distingue AJAX
    ('operario', '/_p/json', {}, 403, {'ok': False, 'error': 'No tienes permiso'}),
    ('operario', '/_p/varios', {}, 302, '/'),
    ('operario', '/_p/varios', AJAX, 403, {'ok': False, 'error': 'No tienes permiso'}),
    ('operario', '/_p/varios-json', {}, 403, {'ok': False, 'error': 'No tienes permiso'}),
    ('disenador', '/_p/varios', {}, 200, {'ok': True}),        # le basta uno de los dos
    ('disenador', '/_p/html', {}, 302, '/'),
    ('comercial', '/_p/html', {}, 200, {'ok': True}),
    ('comercial', '/_p/json', {}, 200, {'ok': True}),
    ('admin', '/_p/varios-json', {}, 200, {'ok': True}),
])
def test_decoradores(rutas_decoradas, client, crear_usuario, mensajes, quien, url, cabeceras, estado, resultado):
    if quien:
        crear_usuario('ana', role=quien)
        login(client, ('ana', 'Clave-Test-123'))
        mensajes.clear()
    r = client.get(url, headers=cabeceras)
    assert r.status_code == estado
    if estado == 302:
        assert r.headers['Location'] == resultado
        assert mensajes == [('danger', 'No tienes permiso para acceder a esta sección.') if quien
                            else ('warning', 'Debes iniciar sesión.')]
    else:
        assert r.get_json() == resultado
        assert mensajes == []


# ---------- quién entra en qué ----------

# Cierra la sesión del cliente con el que se recorren las pantallas.
FUERA_DEL_RECORRIDO = {'/auth/logout'}


def _resultado(r):
    return f'{r.status_code} {r.headers["Location"].split("?")[0]}' if r.status_code in (301, 302, 307, 308) \
        else str(r.status_code)


def test_accesos_get_por_rol(app, client, entrar):
    app.config['PROPAGATE_EXCEPTIONS'] = False
    rutas = sorted(r.rule for r in app.url_map.iter_rules()
                   if 'GET' in r.methods and not r.arguments and r.rule not in FUERA_DEL_RECORRIDO)
    clientes = {'sin sesión': client, **{rol: entrar(rol) for rol in ROLES}}
    lineas = ['# pantalla | ' + ' | '.join(clientes)]
    for ruta in rutas:
        lineas.append(f'{ruta} | ' + ' | '.join(_resultado(c.get(ruta)) for c in clientes.values()))
    comparar_con_referencia('accesos_get.txt', lineas)


# POST del núcleo: (ruta, permiso que hace falta). Los ids no importan: el
# permiso se comprueba antes de buscar nada.
POST_NUCLEO = [
    ('/auth/admin/create-user', 'usuarios'),
    ('/auth/admin/user/1/role', 'usuarios'),
    ('/auth/admin/user/1/toggle', 'usuarios'),
    ('/auth/admin/user/1/reset-password', 'usuarios'),
    ('/auth/admin/user/1/delete', 'usuarios'),
    ('/auth/admin/user/1/update-email', 'usuarios'),
    ('/auth/admin/crear-empleado/1', 'usuarios'),
    ('/configuracion', 'configuracion'),
    ('/configuracion/restaurar', 'configuracion'),
    ('/configuracion/modulos/ordenes/estado', 'configuracion'),
    ('/configuracion/roles/crear', 'configuracion'),
    ('/configuracion/roles/3/editar', 'configuracion'),
    ('/configuracion/roles/3/permisos', 'configuracion'),
    ('/configuracion/roles/3/eliminar', 'configuracion'),
    ('/configuracion/actualizaciones/canal', 'configuracion'),
    ('/configuracion/actualizaciones/aplicar', 'configuracion'),
]
SIN_PERMISO = ('danger', 'No tienes permiso para acceder a esta sección.')


def test_post_del_nucleo_sin_sesion_o_sin_gestionar(app, client, entrar, mensajes, sin_actualizar):
    with app.app_context():                       # «Ver» no basta para los POST
        for modulo in ('usuarios', 'configuracion'):
            Permiso.set_permission('manager', modulo, 'view', True)
    clientes = [entrar(rol) for rol in ROLES if rol != 'admin']
    for url, _ in POST_NUCLEO:
        assert '/auth/login' in client.post(url).headers['Location'], url
        for c in clientes:
            mensajes.clear()
            r = c.post(url)
            assert (r.status_code, r.headers['Location']) == (302, '/'), url
            assert mensajes == [SIN_PERMISO], url
    assert sin_actualizar == []


def test_post_del_nucleo_cada_uno_con_su_permiso(app, entrar, mensajes, sin_actualizar):
    """Con «Gestionar» de un módulo se pasa solo en los POST de ese módulo."""
    app.config['PROPAGATE_EXCEPTIONS'] = False    # reset-password sin campos da 500
    with app.app_context():
        Permiso.set_permission('manager', 'usuarios', 'edit', True)
        Permiso.set_permission('comercial', 'configuracion', 'edit', True)
    clientes = {'usuarios': entrar('manager'), 'configuracion': entrar('comercial')}
    for url, modulo in POST_NUCLEO:
        for permiso, c in clientes.items():
            mensajes.clear()
            c.post(url)
            assert (SIN_PERMISO not in mensajes) is (permiso == modulo), (url, permiso)
    assert sin_actualizar == []


def test_todos_los_post_del_nucleo_estan_en_la_lista(app):
    reales = {r.endpoint for r in app.url_map.iter_rules() if 'POST' in r.methods
              and (r.endpoint.startswith('auth.admin_') or r.endpoint.startswith('configuracion.'))}
    adaptador = app.url_map.bind('localhost')
    assert {adaptador.match(url, method='POST')[0] for url, _ in POST_NUCLEO} == reales


def test_cambiar_permisos_se_nota_en_la_siguiente_peticion(app, operario_client):
    assert operario_client.get('/clientes/').status_code == 302
    with app.app_context():
        Permiso.set_permission('operario', 'clientes', 'view', True)
    assert operario_client.get('/clientes/').status_code == 200
    with app.app_context():
        db.session.query(User).filter_by(username='operario_test').one().role = 'disenador'
        db.session.commit()
    assert operario_client.get('/clientes/').status_code == 302
    assert operario_client.get('/ordenes/').status_code == 200

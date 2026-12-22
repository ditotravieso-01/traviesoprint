"""Núcleo B1: administración de usuarios (/auth/admin/...) y perfil propio."""
from datetime import date, datetime

import pytest

from app import db
from app.models import Client, Empleado, EtiquetaFavorita, Notificacion, Order, User
from tests.conftest import ADMIN, OPERARIO, login

LISTA = '/auth/admin/users'


def leer(app, user_id):
    with app.app_context():
        return db.session.get(User, user_id)


def post(cliente, url, **datos):
    """POST que siempre vuelve a la lista de usuarios."""
    r = cliente.post(url, data=datos)
    assert (r.status_code, r.headers['Location']) == (302, LISTA)


def por_nombre(app, username):
    with app.app_context():
        return db.session.query(User).filter_by(username=username).one_or_none()


# ---------- lista y alta ----------

def test_lista_de_usuarios(app, admin_client, crear_usuario, plantillas):
    uid = crear_usuario('ana')
    with app.app_context():
        db.session.add(Empleado(user_id=uid))
        db.session.commit()
    assert admin_client.get(LISTA).status_code == 200
    nombre, ctx = plantillas[-1]
    assert nombre == 'admin/users.html'
    assert [(u.username, u.tiene_empleado) for u in ctx['users']] == [
        ('admin_test', False), ('ana', True), ('operario_test', False)]
    assert [r.nombre for r in ctx['roles']] == [
        'admin', 'manager', 'operario', 'disenador', 'comercial', 'economico']
    assert ctx['puede_editar'] is True


def test_crear_usuario(app, admin_client, mensajes):
    post(admin_client, '/auth/admin/create-user', username='ana', email='', password='123456', role='comercial')
    assert mensajes == [('success', 'Usuario local ana creado correctamente.')]
    u = por_nombre(app, 'ana')
    assert (u.role, u.email, u.is_active, u.is_ldap_user()) == ('comercial', None, True, False)
    assert login(app.test_client(), ('ana', '123456')).status_code == 302


def test_crear_usuario_sin_rol_es_operario(app, admin_client):
    post(admin_client, '/auth/admin/create-user', username='ana', password='123456')
    assert por_nombre(app, 'ana').role == 'operario'


@pytest.mark.parametrize('datos,mensaje', [
    ({'role': 'inventado'}, 'Rol no válido.'),
    ({'username': ''}, 'Usuario y contraseña son obligatorios.'),
    ({'password': ''}, 'Usuario y contraseña son obligatorios.'),
    ({'password': '12345'}, 'La contraseña debe tener al menos 6 caracteres.'),
    ({'username': ADMIN[0]}, 'El usuario ya existe.'),
])
def test_crear_usuario_rechazado(app, admin_client, mensajes, datos, mensaje):
    post(admin_client, '/auth/admin/create-user',
         **{'username': 'ana', 'password': '123456', 'role': 'operario', **datos})
    assert mensajes == [('danger', mensaje)]
    with app.app_context():
        assert db.session.query(User).count() == 2


def test_crear_usuario_con_email_repetido(app, admin_client, crear_usuario, mensajes):
    app.config['PROPAGATE_EXCEPTIONS'] = False
    crear_usuario('ana', email='a@x.test')
    post(admin_client, '/auth/admin/create-user',
         username='eva', email='a@x.test', password='123456', role='operario')
    assert mensajes == [('danger', 'El email ya está en uso por otro usuario.')]
    assert por_nombre(app, 'eva') is None


# ---------- rol, activar, contraseña, email ----------

def test_cambiar_rol(app, admin_client, crear_usuario, mensajes):
    uid = crear_usuario('ana')
    post(admin_client, f'/auth/admin/user/{uid}/role', role='manager')
    assert leer(app, uid).role == 'manager'
    post(admin_client, f'/auth/admin/user/{uid}/role', role='inventado')
    assert leer(app, uid).role == 'manager'
    assert mensajes == [('success', 'Rol de ana actualizado a manager.'), ('danger', 'Rol no válido.')]


def test_el_ultimo_admin_no_pierde_el_rol(app, admin_client, admin_user, crear_usuario, mensajes):
    crear_usuario('admin_inactivo', role='admin', is_active=False)     # inactivo: no cuenta
    post(admin_client, f'/auth/admin/user/{admin_user}/role', role='operario')
    assert mensajes == [('warning', 'No se puede quitar el rol admin al último administrador activo.')]
    crear_usuario('otro_admin', role='admin')
    post(admin_client, f'/auth/admin/user/{admin_user}/role', role='operario')
    assert leer(app, admin_user).role == 'operario'


def test_activar_y_desactivar(app, admin_client, admin_user, crear_usuario, mensajes):
    uid = crear_usuario('ana')
    for esperado in (False, True):
        post(admin_client, f'/auth/admin/user/{uid}/toggle')
        assert leer(app, uid).is_active is esperado
    post(admin_client, f'/auth/admin/user/{admin_user}/toggle')
    assert leer(app, admin_user).is_active is True
    assert mensajes == [('success', 'Usuario ana desactivado.'), ('success', 'Usuario ana activado.'),
                        ('warning', 'No puedes desactivarte a ti mismo.')]


@pytest.fixture
def gestor(app, crear_usuario):
    """Usuario no admin cuyo rol tiene el permiso de gestionar usuarios."""
    from app.models import Permiso
    crear_usuario('gestor', role='manager')
    with app.app_context():
        Permiso.set_permission('manager', 'usuarios', 'edit', True)
    c = app.test_client()
    login(c, ('gestor', 'Clave-Test-123'))
    return c


def test_un_gestor_no_puede_dar_el_rol_admin(app, gestor, mensajes):
    mensajes.clear()
    uid = por_nombre(app, 'gestor').id
    post(gestor, f'/auth/admin/user/{uid}/role', role='admin')
    post(gestor, '/auth/admin/create-user', username='nuevo', password='123456', role='admin')
    assert leer(app, uid).role == 'manager' and por_nombre(app, 'nuevo') is None
    assert mensajes == [('danger', 'Solo un administrador puede asignar el rol admin.')] * 2


@pytest.mark.parametrize('accion', ['role', 'toggle', 'reset-password', 'delete', 'update-email'])
def test_un_gestor_no_puede_tocar_a_un_admin(app, gestor, admin_user, crear_usuario, mensajes, accion):
    crear_usuario('otro_admin', role='admin')         # no es por ser el último
    mensajes.clear()
    post(gestor, f'/auth/admin/user/{admin_user}/{accion}', role='operario', email='x@x.test',
         new_password='Tomada-1', confirm_password='Tomada-1')
    assert mensajes == [('danger', 'Solo un administrador puede modificar a otro administrador.')]
    u = leer(app, admin_user)
    assert (u.role, u.is_active, u.email) == ('admin', True, None) and u.check_password(ADMIN[1])


MAS_PERMISOS = ('danger', 'No puedes asignar un rol con más permisos que el tuyo.')


def test_nadie_da_un_rol_con_permisos_que_no_tiene(app, gestor, crear_usuario, mensajes):
    """«economico» tiene empleados y el gestor no; basta un permiso de más para rechazarlo."""
    uid = crear_usuario('ana')
    mensajes.clear()
    post(gestor, f'/auth/admin/user/{uid}/role', role='economico')
    post(gestor, '/auth/admin/create-user', username='nuevo', password='123456', role='economico')
    assert mensajes == [MAS_PERMISOS] * 2
    assert leer(app, uid).role == 'operario' and por_nombre(app, 'nuevo') is None


def test_tener_solo_ver_no_permite_dar_gestionar(app, gestor, crear_usuario, mensajes):
    from app.models import Permiso
    uid = crear_usuario('ana')
    with app.app_context():
        Permiso.set_permission('manager', 'clientes', 'edit', False)
    mensajes.clear()
    post(gestor, f'/auth/admin/user/{uid}/role', role='comercial')
    assert mensajes == [MAS_PERMISOS]
    assert leer(app, uid).role == 'operario'


@pytest.mark.parametrize('accion', ['role', 'toggle', 'reset-password', 'delete', 'update-email'])
def test_un_gestor_no_toca_a_quien_tiene_mas_permisos(app, gestor, crear_usuario, mensajes, accion):
    uid = crear_usuario('ana', role='economico')      # tiene empleados; el gestor no
    mensajes.clear()
    post(gestor, f'/auth/admin/user/{uid}/{accion}', role='operario', email='x@x.test',
         new_password='Tomada-1', confirm_password='Tomada-1')
    assert mensajes == [('danger', 'No puedes modificar a un usuario con más permisos que tú.')]
    u = leer(app, uid)
    assert (u.role, u.is_active, u.email) == ('economico', True, None)
    assert u.check_password('Clave-Test-123')


def test_un_gestor_no_ve_el_formulario_de_reseteo_de_quien_tiene_mas_permisos(gestor, crear_usuario):
    uid = crear_usuario('ana', role='economico')
    assert gestor.get(f'/auth/admin/user/{uid}/reset-password').headers['Location'] == LISTA


def test_un_gestor_resetea_a_quien_tiene_los_mismos_permisos_o_menos(app, gestor, crear_usuario):
    for nombre, rol in (('igual', 'manager'), ('menos', 'comercial')):
        uid = crear_usuario(nombre, role=rol)
        post(gestor, f'/auth/admin/user/{uid}/reset-password',
             new_password='Nueva-1', confirm_password='Nueva-1')
        assert leer(app, uid).check_password('Nueva-1')


@pytest.mark.parametrize('rol', ['operario', 'manager', 'economico'])
def test_nadie_cambia_su_propio_rol(app, gestor, mensajes, rol):
    uid = por_nombre(app, 'gestor').id
    mensajes.clear()
    post(gestor, f'/auth/admin/user/{uid}/role', role=rol)
    assert mensajes == [('danger', 'No puedes cambiar tu propio rol.')]
    assert leer(app, uid).role == 'manager'


def test_el_admin_da_cualquier_rol(app, admin_client, crear_usuario):
    uid = crear_usuario('ana')
    for rol in ('economico', 'admin'):
        post(admin_client, f'/auth/admin/user/{uid}/role', role=rol)
        assert leer(app, uid).role == rol


def test_un_gestor_sigue_gestionando_al_resto(app, gestor, crear_usuario):
    uid = crear_usuario('ana')
    post(gestor, f'/auth/admin/user/{uid}/role', role='comercial')
    post(gestor, f'/auth/admin/user/{uid}/toggle')
    assert (leer(app, uid).role, leer(app, uid).is_active) == ('comercial', False)


def test_resetear_contrasena(app, admin_client, crear_usuario, mensajes, plantillas):
    uid = crear_usuario('ana')
    url = f'/auth/admin/user/{uid}/reset-password'
    assert admin_client.get(url).status_code == 200
    for nueva, repetir in (('123456', 'otra'), ('12345', '12345')):
        assert admin_client.post(url, data={'new_password': nueva, 'confirm_password': repetir}).status_code == 200
        assert plantillas[-1][0] == 'admin/reset_password.html'
    post(admin_client, url, new_password='654321', confirm_password='654321')
    assert mensajes == [
        ('danger', 'Las contraseñas no coinciden.'),
        ('danger', 'La contraseña debe tener al menos 6 caracteres.'),
        ('success', 'Contraseña de ana reseteada correctamente.')]
    assert login(app.test_client(), ('ana', '654321')).status_code == 302


def test_resetear_contrasena_sin_campos(app, admin_client, crear_usuario, mensajes):
    app.config['PROPAGATE_EXCEPTIONS'] = False
    uid = crear_usuario('ana')
    assert admin_client.post(f'/auth/admin/user/{uid}/reset-password').status_code == 200
    assert mensajes == [('danger', 'La contraseña debe tener al menos 6 caracteres.')]


def test_cambiar_email_de_otro(app, admin_client, crear_usuario, mensajes):
    uid = crear_usuario('ana')
    crear_usuario('eva', email='eva@x.test')
    url = f'/auth/admin/user/{uid}/update-email'
    for email in ('ana@x.test', 'eva@x.test', ''):
        post(admin_client, url, email=email)
    assert leer(app, uid).email == 'ana@x.test'
    assert mensajes == [('success', 'Email de ana actualizado.'),
                        ('danger', 'El email ya está en uso por otro usuario.'),
                        ('danger', 'El email no puede estar vacío.')]


# ---------- eliminar y empleado ----------

def test_eliminar_usuario(app, admin_client, crear_usuario, mensajes):
    uid = crear_usuario('ana')
    post(admin_client, f'/auth/admin/user/{uid}/delete')
    assert leer(app, uid) is None
    assert mensajes == [('success', 'Usuario ana eliminado correctamente.')]


def test_eliminar_usuario_conserva_su_trabajo_sin_autor(app, admin_client, crear_usuario, cliente):
    """SQLite reutiliza el id: nada del usuario eliminado puede pasar al siguiente que se cree."""
    uid = crear_usuario('ana')
    antes = datetime(2026, 1, 2, 3, 4)
    with app.app_context():
        db.session.get(Client, cliente).created_by_id = uid
        db.session.add_all([
            Order(date=date.today(), client_id=cliente, created_by_id=uid),
            EtiquetaFavorita(client_id=cliente, nombre='E', ancho_cm=1, alto_cm=1, created_by_id=uid),
            Notificacion(usuario_id=uid, mensaje='privado', tipo='x'),
            Notificacion(usuario_id=1, mensaje='del admin', tipo='x')])
        db.session.commit()
        for modelo in (Order, Client, EtiquetaFavorita):
            modelo.query.update({'updated_at': antes})
        db.session.commit()
    post(admin_client, f'/auth/admin/user/{uid}/delete')
    assert crear_usuario('eva') == uid
    with app.app_context():
        for modelo in (Order, Client, EtiquetaFavorita):
            fila = modelo.query.one()
            assert (fila.created_by_id, fila.updated_at) == (None, antes)
        assert [n.mensaje for n in Notificacion.query.all()] == ['del admin']


def test_no_puede_eliminarse_a_si_mismo(app, admin_client, admin_user, mensajes):
    post(admin_client, f'/auth/admin/user/{admin_user}/delete')
    assert leer(app, admin_user) is not None
    assert mensajes == [('warning', 'No puedes eliminarte a ti mismo.')]


def test_crear_empleado_y_no_eliminar_su_usuario(app, admin_client, crear_usuario, mensajes):
    uid = crear_usuario('ana')
    for _ in range(2):
        post(admin_client, f'/auth/admin/crear-empleado/{uid}')
    post(admin_client, f'/auth/admin/user/{uid}/delete')
    with app.app_context():
        assert db.session.query(Empleado).filter_by(user_id=uid).count() == 1
    assert leer(app, uid) is not None
    assert [c for c, _ in mensajes] == ['success', 'info', 'warning']


def test_crear_empleado_exige_un_rol_que_exista(app, admin_client, crear_usuario, mensajes):
    uid = crear_usuario('ana', role='perdido')
    post(admin_client, f'/auth/admin/crear-empleado/{uid}')
    assert mensajes == [('warning', 'Solo se pueden crear empleados para usuarios con un rol válido.')]


@pytest.mark.parametrize('accion', ['reset-password', 'delete', 'update-email'])
def test_usuario_ldap_no_se_toca_desde_la_web(app, admin_client, crear_usuario, mensajes, accion):
    uid = crear_usuario('de_ad', ldap_dn='CN=de_ad', email='a@x.test')
    post(admin_client, f'/auth/admin/user/{uid}/{accion}',
         email='b@x.test', new_password='654321', confirm_password='654321')
    u = leer(app, uid)
    assert u.email == 'a@x.test' and u.check_password('Clave-Test-123')
    assert mensajes[0][0] == 'warning'


@pytest.mark.parametrize('accion', [
    'user/999/role', 'user/999/toggle', 'user/999/reset-password', 'user/999/delete',
    'user/999/update-email', 'crear-empleado/999'])
def test_usuario_que_no_existe_da_404(admin_client, accion):
    assert admin_client.post(f'/auth/admin/{accion}').status_code == 404


# ---------- perfil propio ----------

def perfil(cliente, **datos):
    r = cliente.post('/auth/update-profile', data=datos)
    assert (r.status_code, r.headers['Location']) == (302, '/auth/profile')


def test_perfil_cambia_todo(app, operario_client, mensajes):
    perfil(operario_client, username=' nuevo ', email=' n@x.test ', current_password=OPERARIO[1],
           new_password='654321', confirm_password='654321')
    assert mensajes == [('success', 'Nombre de usuario actualizado.'), ('success', 'Email actualizado.'),
                        ('success', 'Contraseña actualizada correctamente.')]
    assert por_nombre(app, 'nuevo').email == 'n@x.test'
    assert login(app.test_client(), ('nuevo', '654321')).status_code == 302


@pytest.mark.parametrize('datos,mensaje', [
    ({'username': ADMIN[0]}, 'El nombre de usuario ya está en uso.'),
    ({'email': 'eva@x.test'}, 'El email ya está en uso por otro usuario.'),
    ({'new_password': '654321'}, 'Debes ingresar tu contraseña actual para cambiarla.'),
    ({'new_password': '654321', 'current_password': 'mala'}, 'Contraseña actual incorrecta.'),
    ({'new_password': '654321', 'current_password': OPERARIO[1]}, 'Las contraseñas nuevas no coinciden.'),
    ({'new_password': '123', 'confirm_password': '123', 'current_password': OPERARIO[1]},
     'La nueva contraseña debe tener al menos 6 caracteres.'),
])
def test_perfil_rechazado(app, operario_client, crear_usuario, mensajes, datos, mensaje):
    crear_usuario('eva', email='eva@x.test')
    perfil(operario_client, **datos)
    assert mensajes == [('danger', mensaje)]
    assert login(app.test_client(), OPERARIO).status_code == 302


def test_perfil_vacio_no_borra_nada(app, client, crear_usuario, mensajes):
    crear_usuario('ana', email='a@x.test')
    login(client, ('ana', 'Clave-Test-123'))
    mensajes.clear()
    perfil(client, username='', email='')
    assert mensajes == []
    assert por_nombre(app, 'ana').email == 'a@x.test'


@pytest.mark.parametrize('datos,mensaje', [
    ({'new_password': '654321', 'current_password': 'mala'}, 'Contraseña actual incorrecta.'),
    ({'email': 'eva@x.test'}, 'El email ya está en uso por otro usuario.'),
])
def test_perfil_con_un_error_no_guarda_ni_dice_que_guarda(
        app, operario_client, crear_usuario, mensajes, datos, mensaje):
    crear_usuario('eva', email='eva@x.test')
    perfil(operario_client, username='nuevo', **datos)
    assert mensajes == [('danger', mensaje)]
    assert por_nombre(app, 'nuevo') is None


def test_perfil_ldap_no_se_modifica(app, client, crear_usuario, mensajes):
    crear_usuario('de_ad', ldap_dn='CN=de_ad')
    login(client, ('de_ad', 'Clave-Test-123'))
    mensajes.clear()
    perfil(client, username='nuevo')
    assert mensajes == [('warning', 'No puedes modificar el perfil de un usuario LDAP.')]
    assert por_nombre(app, 'nuevo') is None


def test_un_gestor_no_puede_crear_el_empleado_de_un_admin(app, gestor, admin_user, mensajes):
    post(gestor, f'/auth/admin/crear-empleado/{admin_user}')
    assert mensajes == [('danger', 'Solo un administrador puede modificar a otro administrador.')]
    with app.app_context():
        assert db.session.query(Empleado).filter_by(user_id=admin_user).count() == 0

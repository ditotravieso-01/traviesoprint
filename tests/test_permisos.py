"""Acceso sin sesión y sin permiso."""
import pytest

from app import db
from app.models import Order, Permiso, Rol
from tests.conftest import login


@pytest.mark.parametrize('ruta', ['/ordenes/', '/clientes/', '/inventario/', '/workflow/'])
def test_sin_sesion_redirige_al_login(client, ruta):
    r = client.get(ruta)
    assert r.status_code == 302
    assert '/auth/login' in r.headers['Location']


@pytest.mark.parametrize('ruta', ['/clientes/', '/inventario/', '/ordenes/crear'])
def test_operario_sin_permiso_es_redirigido(operario_client, ruta):
    # El operario solo tiene workflow, etiquetas y carteles.
    r = operario_client.get(ruta)
    assert r.status_code == 302
    assert '/auth/login' not in r.headers['Location']


def test_operario_sin_permiso_en_ajax_recibe_403(app, operario_client, cliente):
    with app.app_context():
        from datetime import date
        o = Order(date=date.today(), client_id=cliente, column='pendiente')
        db.session.add(o)
        db.session.commit()
        order_id = o.id
    # Eliminar desde el workflow exige ordenes/edit.
    r = operario_client.post(f'/workflow/eliminar/{order_id}')
    assert r.status_code == 403
    with app.app_context():
        assert db.session.get(Order, order_id) is not None


def test_operario_puede_ver_workflow(operario_client):
    assert operario_client.get('/workflow/').status_code == 200


def test_solo_el_admin_cambia_los_permisos_de_los_roles(app, client, admin_client, crear_usuario, mensajes):
    """Quien gestiona Configuración sigue con lo demás, pero no toca permisos, ni los de su rol."""
    with app.app_context():
        for permiso in ('view', 'edit'):
            Permiso.set_permission('comercial', 'configuracion', permiso, True)
        roles = {n: Rol.get_by_nombre(n).id for n in ('comercial', 'operario')}
        antes = {n: Rol.get_by_nombre(n).permisos_set() for n in roles}
    crear_usuario('ana', role='comercial')
    login(client, ('ana', 'Clave-Test-123'))

    def enviar(cliente, rol):
        mensajes.clear()
        r = cliente.post(f'/configuracion/roles/{roles[rol]}/permisos',
                         data={'permisos': ['usuarios:edit', 'configuracion:edit']})
        assert r.headers['Location'] == f'/configuracion?tab=roles&rol={roles[rol]}'
        with app.app_context():
            return Rol.get_by_nombre(rol).permisos_set()

    for rol in roles:
        assert enviar(client, rol) == antes[rol]
        assert mensajes == [('danger', 'Solo el administrador puede cambiar los permisos de los roles.')]
    client.post('/configuracion', data={'empresa_nombre': 'Mi taller'})
    client.post(f"/configuracion/roles/{roles['operario']}/editar", data={'etiqueta': 'Taller'})
    assert [c for c, _ in mensajes[1:]] == ['success', 'success']
    assert enviar(admin_client, 'operario') == {
        'usuarios:view', 'usuarios:edit', 'configuracion:view', 'configuracion:edit'}

"""Acceso sin sesión y sin permiso."""
import pytest

from app import db
from app.models import Order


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

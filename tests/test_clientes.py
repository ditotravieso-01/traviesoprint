"""Alta de clientes."""
from app import db
from app.models import Client


def test_crear_cliente(app, admin_client):
    r = admin_client.post('/clientes/crear', data={
        'nombre': 'Imprenta Ejemplo',
        'referencia': 'CLI-0001',
        'telefono': '555-0000',
        'email': 'cliente@example.com',
        'tipo_cliente': 'empresa',
    })
    assert r.status_code == 302
    with app.app_context():
        c = db.session.query(Client).filter_by(referencia='CLI-0001').one()
        assert c.nombre == 'Imprenta Ejemplo'
        assert c.tipo_cliente == 'empresa'
        assert c.created_by_id is not None


def test_crear_cliente_sin_nombre_no_guarda(app, admin_client):
    r = admin_client.post('/clientes/crear', data={'nombre': '', 'referencia': 'CLI-0002'})
    assert r.status_code == 200
    with app.app_context():
        assert db.session.query(Client).filter_by(referencia='CLI-0002').count() == 0


def test_referencia_duplicada_no_guarda(app, admin_client, cliente):
    r = admin_client.post('/clientes/crear', data={'nombre': 'Otro', 'referencia': 'CLI-TEST-1'})
    assert r.status_code == 200
    with app.app_context():
        assert db.session.query(Client).filter_by(referencia='CLI-TEST-1').count() == 1

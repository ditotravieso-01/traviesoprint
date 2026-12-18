"""Login, logout y límite de intentos."""
from tests.conftest import ADMIN, login


def test_login_correcto_redirige(client):
    r = login(client, ADMIN)
    assert r.status_code == 302
    # Ya con sesión, la página de login manda al inicio.
    assert client.get('/auth/login').status_code == 302


def test_login_incorrecto_muestra_error(client):
    r = login(client, (ADMIN[0], 'contraseña-mala'))
    assert r.status_code == 200
    assert 'incorrectos' in r.get_data(as_text=True)


def test_usuario_inexistente(client):
    r = login(client, ('no_existe', 'x'))
    assert r.status_code == 200


def test_limite_de_intentos_bloquea(client):
    for _ in range(5):
        assert login(client, (ADMIN[0], 'mala')).status_code == 200
    r = login(client, (ADMIN[0], 'mala'))
    assert r.status_code == 429
    assert 'Demasiados intentos' in r.get_data(as_text=True)


def test_logins_correctos_no_cuentan_para_el_limite(app):
    # Solo cuentan los fallidos: 6 logins correctos seguidos deben funcionar.
    for _ in range(6):
        c = app.test_client()
        assert login(c, ADMIN).status_code == 302


def test_logout(admin_client):
    r = admin_client.post('/auth/logout')
    assert r.status_code == 302
    assert '/auth/login' in admin_client.get('/ordenes/').headers['Location']

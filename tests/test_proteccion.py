"""Cookie segura, cabeceras y carpetas privadas, sin configurar el servidor."""
import os
import stat

import pytest

from app.proteccion import cerrar_carpetas_privadas
from tests.conftest import ADMIN


@pytest.mark.parametrize('proto,segura', [('https', True), ('http', False)])
def test_cookie_segura_segun_la_conexion(app, client, proto, segura):
    app.config['SESSION_COOKIE_SECURE'] = False
    with client.session_transaction() as s:
        s['x'] = 1
        s.permanent = True  # Flask reenvía la cookie en cada respuesta
    r = client.get('/auth/login', headers={'X-Forwarded-Proto': proto})
    cookie = r.headers['Set-Cookie']
    assert ('Secure' in cookie) is segura
    assert 'HttpOnly' in cookie and 'SameSite=Lax' in cookie


@pytest.mark.parametrize('proto,segura', [('https', True), ('http', False)])
def test_cookie_recordarme(app, client, proto, segura):
    app.config['SESSION_COOKIE_SECURE'] = app.config['REMEMBER_COOKIE_SECURE'] = False
    r = client.post('/auth/login', headers={'X-Forwarded-Proto': proto}, data={
        'username': ADMIN[0], 'password': ADMIN[1], 'remember': 'on'})
    cookies = r.headers.getlist('Set-Cookie')
    assert any(c.startswith('remember_token=') for c in cookies)
    for c in cookies:
        assert c.count('Secure') == (1 if segura else 0)


def test_cabeceras(app, client):
    https = {'X-Forwarded-Proto': 'https'}
    for url in ('/auth/login', '/no-existe', '/static/no-existe.css'):
        r = client.get(url, headers=https)
        assert r.headers.getlist('X-Content-Type-Options') == ['nosniff']
        assert r.headers.getlist('X-Frame-Options') == ['SAMEORIGIN']
        assert 'Strict-Transport-Security' not in r.headers
    app.config['HSTS_SECONDS'] = 86400
    assert client.get('/auth/login', headers=https).headers['Strict-Transport-Security'] == 'max-age=86400'
    assert 'Strict-Transport-Security' not in client.get('/auth/login').headers


def test_carpetas_de_subidas_cerradas(app):
    raiz = app.config['UPLOAD_FOLDER']
    logo = os.path.join(raiz, 'logo.png')
    open(logo, 'wb').close()
    os.chmod(logo, 0o644)
    for nombre in ('favoritos', 'ordenes', 'tmp'):
        os.makedirs(os.path.join(raiz, nombre), exist_ok=True)
        os.chmod(os.path.join(raiz, nombre), 0o775)
    antes = os.stat(raiz).st_mode
    cerrar_carpetas_privadas(app)
    for nombre in ('favoritos', 'ordenes', 'tmp'):
        assert stat.S_IMODE(os.stat(os.path.join(raiz, nombre)).st_mode) == 0o700
    assert stat.S_IMODE(os.stat(logo).st_mode) == 0o644
    assert os.stat(raiz).st_mode == antes

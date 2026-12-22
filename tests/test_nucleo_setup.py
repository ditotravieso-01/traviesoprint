"""Núcleo B1: asistente de instalación y su bloqueo una vez instalado."""
import base64
import io
import os
import zlib

import pytest
from PIL import Image

from app import db
from app.models import User
from app.modulos.configuracion.settings import get_setting, set_setting
from tests.conftest import login

EMPRESA = {'empresa_nombre': ' Taller ', 'empresa_subtitulo': 'Lema',
           'color_primario': '#AA0011', 'color_secundario': '#001122'}
JEFE = {'username': ' jefe ', 'email': 'jefe@x.test', 'password': 'Clave-9', 'confirm_password': 'Clave-9'}


@pytest.fixture
def nueva(app):
    """La aplicación recién instalada: sin completar y sin usuarios."""
    with app.app_context():
        set_setting('instalacion_completada', False)
        db.session.query(User).delete()
        db.session.commit()
    return app


def va_a(r, destino):
    assert (r.status_code, r.headers.get('Location')) == (302, destino)


def test_sin_instalar_todo_lleva_al_asistente(nueva, client):
    for url in ('/', '/auth/login', '/ordenes/', '/configuracion', '/no-existe'):
        va_a(client.get(url), '/setup/paso1')
    va_a(client.post('/auth/login', data={'username': 'x', 'password': 'x'}), '/setup/paso1')
    assert client.get('/static/css/base/style.css').status_code == 200


def test_sin_filas_de_configuracion_cuenta_como_no_instalada(nueva, client):
    from app.models import Configuracion
    with nueva.app_context():
        db.session.query(Configuracion).delete()
        db.session.commit()
    va_a(client.get('/'), '/setup/paso1')
    assert client.get('/setup/paso1').status_code == 200


def test_instalacion_completa(nueva, client, mensajes, plantillas):
    assert client.get('/setup/').status_code == 200
    assert plantillas[-1][0] == 'setup_paso1.html'
    assert plantillas[-1][1]['defaults']['empresa_nombre'] == 'TraviesoPrint'
    va_a(client.post('/setup/paso1', data=EMPRESA), '/setup/paso2')
    assert client.get('/setup/paso2').status_code == 200
    va_a(client.post('/setup/paso2', data=JEFE), '/setup/paso3')
    assert client.get('/setup/paso3').status_code == 200
    assert plantillas[-1][0] == 'setup_paso3.html'
    with nueva.app_context():                         # hasta el final no se guarda nada
        assert get_setting('empresa_nombre') == 'TraviesoPrint'
        assert db.session.query(User).count() == 0
    va_a(client.post('/setup/paso3'), '/auth/login')
    assert mensajes == [('success', '✅ Instalación completada con éxito. Ahora puedes iniciar sesión.')]
    with nueva.app_context():
        assert get_setting('instalacion_completada') is True
        assert get_setting('empresa_nombre') == 'Taller'
        assert get_setting('color_primario') == '#aa0011'
        assert get_setting('logo_url') == 'img/logo_default.png'
        u = db.session.query(User).one()
        assert (u.username, u.email, u.role, u.is_active) == ('jefe', 'jefe@x.test', 'admin', True)
    with client.session_transaction() as s:
        assert 'setup_admin' not in s and 'setup_empresa' not in s
    va_a(login(client, ('jefe', 'Clave-9')), '/')


def test_no_se_pueden_saltar_pasos(nueva, client):
    for url in ('/setup/paso2', '/setup/paso3'):
        va_a(client.get(url), '/setup/paso1')
        va_a(client.post(url, data=JEFE), '/setup/paso1')
    client.post('/setup/paso1', data=EMPRESA)
    va_a(client.post('/setup/paso3'), '/setup/paso1')


@pytest.mark.parametrize('datos,mensaje', [
    ({'empresa_nombre': ' '}, 'Empresa nombre: Este campo es obligatorio.'),
    ({'empresa_subtitulo': ''}, 'Empresa subtitulo: Este campo es obligatorio.'),
    ({'color_primario': 'rojo'},
     'Color primario: Usa un color hexadecimal válido, por ejemplo #1c71d8.'),
])
def test_paso1_rechazado(nueva, client, mensajes, plantillas, datos, mensaje):
    assert client.post('/setup/paso1', data={**EMPRESA, **datos}).status_code == 200
    assert mensajes == [('danger', mensaje)]
    assert plantillas[-1][0] == 'setup_paso1.html'
    va_a(client.get('/setup/paso2'), '/setup/paso1')


def test_paso1_con_logo(nueva, client, mensajes):
    archivo = io.BytesIO()
    Image.new('RGB', (30, 30)).save(archivo, format='PNG')
    archivo.seek(0)
    va_a(client.post('/setup/paso1', data={**EMPRESA, 'logo': (archivo, 'l.png')}), '/setup/paso2')
    assert os.listdir(nueva.config['UPLOAD_FOLDER']) == ['logo.png']
    with client.session_transaction() as s:
        assert s['setup_empresa']['logo_url'] == 'uploads/logo.png'
    r = client.post('/setup/paso1', data={**EMPRESA, 'login_bg': (io.BytesIO(b'no'), 'f.png')})
    assert r.status_code == 200
    assert mensajes[-1] == (
        'danger', 'Login bg: El fondo de inicio de sesión no es una imagen válida. Usa JPG, PNG o WEBP.')


@pytest.mark.parametrize('datos,mensaje', [
    ({'username': 'ab'}, 'El nombre de usuario debe tener al menos 3 caracteres.'),
    ({'username': 'repetido'}, 'El nombre de usuario ya existe.'),
    ({'email': 'r@x.test'}, 'El email ya está registrado.'),
    ({'password': '12345', 'confirm_password': '12345'}, 'La contraseña debe tener al menos 6 caracteres.'),
    ({'confirm_password': 'otra'}, 'Las contraseñas no coinciden.'),
])
def test_paso2_rechazado(nueva, client, crear_usuario, mensajes, datos, mensaje):
    crear_usuario('repetido', email='r@x.test')
    client.post('/setup/paso1', data=EMPRESA)
    assert client.post('/setup/paso2', data={**JEFE, **datos}).status_code == 200
    assert mensajes == [('danger', mensaje)]
    va_a(client.get('/setup/paso3'), '/setup/paso1')


def test_la_contrasena_del_admin_viaja_legible_en_la_cookie(nueva, client):
    """FALLO: entre el paso 2 y el 3 la contraseña va sin cifrar en la cookie (solo firmada)."""
    client.post('/setup/paso1', data=EMPRESA)
    client.post('/setup/paso2', data=JEFE)
    datos = client.get_cookie('session').value
    comprimida = datos.startswith('.')
    datos = datos.lstrip('.').split('.')[0]
    crudo = base64.urlsafe_b64decode(datos + '=' * (-len(datos) % 4))
    assert b'Clave-9' in (zlib.decompress(crudo) if comprimida else crudo)


def test_sin_email_se_guarda_vacio_y_no_nulo(nueva, client):
    """FALLO: queda '' en lugar de NULL, y el email es único."""
    client.post('/setup/paso1', data=EMPRESA)
    client.post('/setup/paso2', data={**JEFE, 'email': ''})
    client.post('/setup/paso3')
    with nueva.app_context():
        assert db.session.query(User).one().email == ''


# ---------- ya instalado ----------

@pytest.mark.parametrize('metodo', ['get', 'post'])
def test_instalado_el_asistente_queda_bloqueado(app, client, metodo):
    with client.session_transaction() as s:           # aunque quedara una sesión a medias
        s['setup_empresa'] = {'nombre': 'Intruso'}
        s['setup_admin'] = {'username': 'intruso', 'email': '', 'password': 'Clave-9'}
    for url in ('/setup/paso1', '/setup/paso2', '/setup/paso3'):
        va_a(getattr(client, metodo)(url), '/auth/login')
    va_a(client.get('/setup/'), '/auth/login')
    with app.app_context():
        assert db.session.query(User).filter_by(username='intruso').count() == 0
        assert get_setting('empresa_nombre') == 'TraviesoPrint'


def test_instalado_con_sesion_tambien_se_bloquea(admin_client):
    va_a(admin_client.get('/setup/paso1'), '/auth/login')

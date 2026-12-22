"""Núcleo B1: create_app, CSRF, orden de las comprobaciones previas y mapa de rutas.

tests/referencia/url_map.txt es el volcado de todas las rutas (regla, endpoint
y métodos). Para actualizarlo a propósito:

    ACTUALIZAR_REFERENCIAS=1 python -m pytest -q tests/test_nucleo_arranque.py
"""
import collections
import os
import stat

import pytest
from flask_login import login_user
from itsdangerous import URLSafeTimedSerializer

import app as paquete
from app import create_app, db, limiter
from app.models import Configuracion, Permiso, Rol, User
from app.modulos.configuracion.settings import get_setting, set_setting
from tests.conftest import ADMIN, OPERARIO
from tests.referencias import comparar_con_referencia

CADUCADO = 'La sesión de seguridad del formulario ha caducado o no es válida.'


# ---------- rutas ----------

def test_url_map_igual_que_la_referencia(app):
    lineas = sorted(f'{r.rule} | {r.endpoint} | {",".join(sorted(r.methods))}' for r in app.url_map.iter_rules())
    comparar_con_referencia('url_map.txt', ['# regla | endpoint | métodos', *lineas])


def test_ninguna_ruta_repetida(app):
    veces = collections.Counter((r.rule, m) for r in app.url_map.iter_rules() for m in r.methods - {'OPTIONS'})
    assert [k for k, n in veces.items() if n > 1] == []


# ---------- CSRF ----------

@pytest.fixture
def con_csrf(app, admin_client):
    """Activa el CSRF con el admin ya dentro (su login de prueba no lleva token)."""
    app.config['WTF_CSRF_ENABLED'] = True
    return app


def poner_token(app, cliente):
    """Token válido para la sesión del cliente, sin depender del HTML de las plantillas."""
    with cliente.session_transaction() as s:
        s['csrf_token'] = 'secreto-de-prueba'
    return URLSafeTimedSerializer(app.config['SECRET_KEY'], salt='wtf-csrf-token').dumps('secreto-de-prueba')


def test_ningun_post_sin_token_llega_a_su_ruta(con_csrf, client, admin_client, sin_actualizar):
    """Todas las rutas que escriben, con y sin sesión: ninguna está exenta."""
    metodos = {'POST', 'PUT', 'PATCH', 'DELETE'}
    adaptador = con_csrf.url_map.bind('localhost')
    probadas = 0
    for regla in con_csrf.url_map.iter_rules():
        valores = {a: 1 if a in regla._converters and 'Integer' in type(regla._converters[a]).__name__ else 'x'
                   for a in regla.arguments}
        for metodo in regla.methods & metodos:
            url = adaptador.build(regla.endpoint, valores, method=metodo)
            for c in (client, admin_client):
                r = c.open(url, method=metodo)
                assert r.status_code == 400 and CADUCADO in r.get_data(as_text=True), (metodo, url)
            probadas += 1
    assert probadas > 80
    assert sin_actualizar == []


def test_login_con_token(con_csrf, client):
    datos = {'username': ADMIN[0], 'password': ADMIN[1]}
    token = poner_token(con_csrf, client)
    assert client.post('/auth/login', data={**datos, 'csrf_token': 'falso'}).status_code == 400
    assert client.post('/auth/login', data={**datos, 'csrf_token': token}).status_code == 302


@pytest.mark.parametrize('cabecera', ['X-CSRFToken', 'X-CSRF-Token'])
def test_token_en_la_cabecera(con_csrf, admin_client, cabecera):
    token = poner_token(con_csrf, admin_client)
    r = admin_client.post('/configuracion', data={'empresa_nombre': 'X'}, headers={cabecera: token})
    assert r.status_code == 302
    with con_csrf.app_context():
        assert get_setting('empresa_nombre') == 'X'


def test_token_de_otra_sesion_no_vale(con_csrf, client, admin_client):
    with admin_client.session_transaction() as s:
        s['csrf_token'] = 'otro-secreto'
    token = poner_token(con_csrf, client)
    assert admin_client.post('/configuracion', data={'csrf_token': token}).status_code == 400


def test_el_token_no_caduca_por_tiempo(con_csrf, admin_client, avanzar_reloj):
    token = poner_token(con_csrf, admin_client)
    avanzar_reloj(10 * 24 * 3600)
    assert admin_client.post('/configuracion', data={'csrf_token': token}).status_code == 302


def test_por_https_se_exige_venir_de_la_misma_web(con_csrf, admin_client):
    token = poner_token(con_csrf, admin_client)

    def enviar(**cabeceras):
        return admin_client.post('/configuracion', data={'csrf_token': token},
                                 base_url='https://localhost', headers=cabeceras).status_code
    assert enviar() == 400
    assert enviar(Referer='https://malo.example/') == 400
    assert enviar(Referer='https://localhost/configuracion') == 302


@pytest.mark.parametrize('cabeceras', [
    {'X-Requested-With': 'XMLHttpRequest'}, {'X-CSRFToken': 'falso'}, {'Accept': 'application/json'}])
def test_rechazo_en_json(con_csrf, client, cabeceras):
    r = client.post('/auth/login', headers=cabeceras)
    assert r.status_code == 400
    datos = r.get_json()
    assert datos['ok'] is False and datos['success'] is False and datos['error'].startswith(CADUCADO)


def test_rechazo_en_html_escapa_el_enlace_de_volver(con_csrf, client):
    html = client.post('/auth/login', headers={'Referer': 'http://x/"><script>'}).get_data(as_text=True)
    assert '<h1>Solicitud no válida</h1>' in html and '<script>' not in html


def test_get_no_necesita_token(con_csrf, admin_client):
    assert admin_client.get('/configuracion').status_code == 200


# ---------- orden de las comprobaciones ----------

def test_sin_token_no_gasta_intentos_de_login(con_csrf, client):
    for _ in range(8):
        assert client.post('/auth/login', data={'username': 'x', 'password': 'x'}).status_code == 400
    token = poner_token(con_csrf, client)
    r = client.post('/auth/login', data={'username': ADMIN[0], 'password': ADMIN[1], 'csrf_token': token})
    assert r.status_code == 302


def test_el_csrf_va_antes_que_la_instalacion(con_csrf, client):
    with con_csrf.app_context():
        set_setting('instalacion_completada', False)
    assert client.post('/auth/login').status_code == 400
    assert client.post('/setup/paso1').status_code == 400
    assert client.get('/auth/login').headers['Location'] == '/setup/paso1'


def test_el_modulo_desactivado_va_antes_que_el_permiso(app, operario_client, mensajes):
    with app.app_context():
        set_setting('modulo_clientes_activo', False)
    operario_client.get('/clientes/')
    assert mensajes == [('warning', 'El módulo Clientes está desactivado.')]


# ---------- create_app ----------

def crear(tmp_path, **cambios):
    return create_app({'TESTING': True, 'SECRET_KEY': 'x', 'SQLALCHEMY_DATABASE_URI': 'sqlite://',
                       'LOG_FOLDER': str(tmp_path / 'otros-logs'), **cambios})


def test_sin_secret_key_no_arranca(tmp_path):
    with pytest.raises(RuntimeError, match='SECRET_KEY no está definida'):
        crear(tmp_path, SECRET_KEY=None, DEBUG=False)
    assert crear(tmp_path, SECRET_KEY=None, DEBUG=True).config['SECRET_KEY'] == 'dev-secret-key-solo-para-debug'


def test_configuracion_de_seguridad(app):
    c = app.config
    assert c['SESSION_COOKIE_HTTPONLY'] is True and c['REMEMBER_COOKIE_HTTPONLY'] is True
    assert c['SESSION_COOKIE_SAMESITE'] == c['REMEMBER_COOKIE_SAMESITE'] == 'Lax'
    assert c['WTF_CSRF_TIME_LIMIT'] is None
    assert c['MAX_CONTENT_LENGTH'] == 200 * 1024 * 1024
    assert type(app.session_interface).__name__ == 'SesionSegura'


def test_create_app_crea_y_cierra_las_carpetas_de_subidas(tmp_path, monkeypatch):
    raiz = tmp_path / 'uploads'
    original = os.path.join

    def join(*partes):                                # create_app fija la carpeta: se desvía aquí
        return str(raiz) if partes[-2:] == ('static', 'uploads') else original(*partes)
    monkeypatch.setattr(paquete.os.path, 'join', join)
    app = crear(tmp_path)
    assert app.config['UPLOAD_FOLDER'] == str(raiz)
    for nombre in ('favoritos', 'ordenes'):
        assert stat.S_IMODE(os.stat(raiz / nombre).st_mode) == 0o700


def test_nombres_que_usa_el_resto_de_la_aplicacion(app):
    for nombre in ('db', 'login_manager', 'csrf', 'limiter', 'create_app', 'SUBIDAS_PUBLICAS',
                   'SQLITE_BUSY_TIMEOUT_MS'):
        assert hasattr(paquete, nombre), nombre
    assert paquete.login_manager.login_view == 'auth.login'
    assert limiter.enabled
    assert {'init-db', 'sync-odoo', 'sync-odoo-orders', 'crear-empleado'} <= set(app.cli.commands)


def test_variables_comunes_de_las_plantillas(app):
    with app.test_request_context():
        login_user(User.query.filter_by(username=OPERARIO[0]).one())
        ctx = {}
        app.update_template_context(ctx)
        assert {'empresa_nombre', 'empresa_subtitulo', 'logo_url', 'login_bg_url', 'favicon_url',
                'color_primario', 'color_secundario'} <= set(ctx)
        assert ctx['version'] == app.config['VERSION']
        assert ctx['has_perm']('workflow', 'edit') is True
        assert ctx['has_perm']('ordenes') is False
        assert ctx['has_any_perm']([('ordenes', 'view'), ('workflow', 'view')]) is True
        assert ctx['module_enabled']('ordenes') is True
        assert ctx['role_label']('disenador') == 'Diseñador'
        assert (ctx['role_label']('inventado'), ctx['role_label'](None)) == ('inventado', '')


# ---------- flask init-db ----------

@pytest.fixture
def init_db(app, monkeypatch):
    """Ejecuta `flask init-db` sobre la BD temporal vacía, sin tocar las migraciones."""
    import flask_migrate
    marcas = []
    monkeypatch.setattr(flask_migrate, 'stamp', lambda *a, **k: marcas.append(1))

    def ejecutar():
        r = app.test_cli_runner().invoke(args=['init-db'])
        assert r.exit_code == 0, r.output
        assert marcas
        return r.output
    return ejecutar


def test_init_db_en_una_bd_vacia(app, init_db):
    with app.app_context():
        db.drop_all()
    salida = init_db()
    assert 'Configuración inicial creada.' in salida and 'Roles y permisos por defecto creados.' in salida
    with app.app_context():
        assert Configuracion.query.count() == 29
        assert (Rol.query.count(), Permiso.query.filter_by(rol='admin').count()) == (6, 0)
        assert User.query.count() == 0                # el admin lo crea el asistente
        assert get_setting('instalacion_completada') is False


def test_init_db_ya_instalada_no_crea_usuarios(app, init_db):
    assert 'create_admin.py' not in init_db()         # hay un admin, aunque no se llame «admin»
    with app.app_context():
        assert User.query.count() == 2
        User.query.filter_by(role='admin').one().is_active = False
        db.session.commit()
    assert 'python scripts/create_admin.py' in init_db()
    with app.app_context():
        assert User.query.count() == 2

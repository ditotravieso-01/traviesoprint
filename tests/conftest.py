"""Configuración común de las pruebas automáticas.

Cada prueba recibe una aplicación nueva con su propia BD SQLite temporal
(en tmp_path), así que las pruebas no tocan instance/traviesoprint.db ni
dependen unas de otras.

Ejecutar desde la raíz del proyecto:  venv/bin/pytest -q
"""
import time

import pytest
from flask import message_flashed, template_rendered

from app import create_app, db, limiter
from app.models import (
    Client, Permiso, Producto, User, init_configuracion,
)

ADMIN = ('admin_test', 'Admin-Pass-123')
OPERARIO = ('operario_test', 'Operario-Pass-123')


@pytest.fixture
def app(tmp_path):
    uploads = tmp_path / 'uploads'
    uploads.mkdir()
    app = create_app({
        'TESTING': True,
        'SECRET_KEY': 'clave-solo-para-pruebas',
        'SQLALCHEMY_DATABASE_URI': f"sqlite:///{tmp_path / 'test.db'}",
        'WTF_CSRF_ENABLED': False,
        'LOGIN_RATE_LIMIT': '5 per minute',
        'LDAP_ENABLED': False,
        'ODOO_ENABLED': False,
        'SERVER_NAME': 'localhost',
        'LOG_FOLDER': str(tmp_path / 'logs'),
        # Nombres por defecto aunque el .env local use otros (tp_session/tp_remember).
        'SESSION_COOKIE_NAME': 'session',
        'REMEMBER_COOKIE_NAME': 'remember_token',
    })
    # create_app fija UPLOAD_FOLDER dentro de app/static: en pruebas, carpeta temporal.
    app.config['UPLOAD_FOLDER'] = str(uploads)

    with app.app_context():
        db.create_all()
        init_configuracion()
        Permiso.init_default_permissions()

        from app.modulos.configuracion.settings import (
            SETTINGS, module_state_key, set_setting,
        )
        from app.permissions import MODULOS_IDS
        set_setting('instalacion_completada', True)
        for modulo_id in MODULOS_IDS:
            clave = module_state_key(modulo_id)
            if clave in SETTINGS:
                set_setting(clave, True)

        for (username, password), role in ((ADMIN, 'admin'), (OPERARIO, 'operario')):
            user = User(username=username, role=role, is_active=True)
            user.set_password(password)
            db.session.add(user)
        db.session.commit()

    # El contador de intentos de login vive en memoria y es global al proceso.
    limiter.reset()

    yield app

    with app.app_context():
        db.session.remove()
        db.engine.dispose()


@pytest.fixture
def client(app):
    return app.test_client()


def login(client, credenciales):
    username, password = credenciales
    return client.post('/auth/login', data={'username': username, 'password': password})


@pytest.fixture
def admin_client(app):
    c = app.test_client()
    assert login(c, ADMIN).status_code == 302
    return c


@pytest.fixture
def operario_client(app):
    c = app.test_client()
    assert login(c, OPERARIO).status_code == 302
    return c


@pytest.fixture
def admin_user(app):
    with app.app_context():
        return db.session.query(User).filter_by(username=ADMIN[0]).one().id


@pytest.fixture
def cliente(app, admin_user):
    with app.app_context():
        c = Client(referencia='CLI-TEST-1', nombre='Cliente de prueba', created_by_id=admin_user)
        db.session.add(c)
        db.session.commit()
        return c.id


@pytest.fixture
def producto_rollo(app):
    """Vinilo en rollo: 2 rollos de 50 m (100 m), 1,34 m de ancho."""
    with app.app_context():
        p = Producto(
            nombre='Vinilo prueba', formato='rollo', unidad='rollo',
            ancho_rollo=1.34, largo_rollo=50.0,
            stock=2.0, stock_metros=100.0, costo=10.0,
            es_material_impresion=True,
        )
        db.session.add(p)
        db.session.commit()
        return p.id


# ------------------------------------------------------------------
# Ayudas para las pruebas del núcleo (tests/test_nucleo_*.py). Leen los
# mensajes y las variables de las plantillas por señales, no del HTML, para
# que un cambio de diseño no las rompa.
# ------------------------------------------------------------------
@pytest.fixture
def mensajes(app):
    """Lista de avisos flash (categoría, texto) en el orden en que se emiten."""
    lista = []

    def guardar(sender, message, category, **extra):
        lista.append((category, message))

    message_flashed.connect(guardar, app)
    yield lista
    message_flashed.disconnect(guardar, app)


@pytest.fixture
def plantillas(app):
    """Lista de (nombre de plantilla, contexto) de cada página mostrada."""
    lista = []

    def guardar(sender, template, context, **extra):
        lista.append((template.name, context))

    template_rendered.connect(guardar, app)
    yield lista
    template_rendered.disconnect(guardar, app)


@pytest.fixture
def crear_usuario(app):
    """Crea un usuario y devuelve su id. Sin contraseña si `password` es None."""
    def crear(username, role='operario', password='Clave-Test-123', **campos):
        with app.app_context():
            user = User(username=username, role=role, **{'is_active': True, **campos})
            if password:
                user.set_password(password)
            db.session.add(user)
            db.session.commit()
            return user.id
    return crear


@pytest.fixture
def avanzar_reloj(monkeypatch):
    """Adelanta time.time() los segundos indicados (firmas de sesión y límite de login)."""
    real = time.time

    def avanzar(segundos):
        monkeypatch.setattr(time, 'time', lambda: real() + segundos)
    return avanzar


@pytest.fixture
def sin_actualizar(monkeypatch):
    """Impide que una prueba ejecute git o deploy.sh. Devuelve las llamadas que se intentaron."""
    from app.modulos.configuracion import updates
    llamadas = []

    def comprobar(canal='estable', fetch=True):
        llamadas.append(('comprobar', canal))
        return {'disponible': False, 'error': 'simulado', 'canal': canal, 'ramas': {},
                'objetivo': {'existe': False}, 'commits_nuevos': []}

    monkeypatch.setattr(updates, 'comprobar_actualizaciones', comprobar)
    monkeypatch.setattr(updates, 'leer_log', lambda limite=40: '')
    monkeypatch.setattr(updates, 'aplicar_actualizacion', lambda canal: llamadas.append(('aplicar', canal)))
    monkeypatch.setattr(updates, 'programar_recarga_gunicorn', lambda: False)
    return llamadas

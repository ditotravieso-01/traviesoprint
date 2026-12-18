"""Configuración común de las pruebas automáticas.

Cada prueba recibe una aplicación nueva con su propia BD SQLite temporal
(en tmp_path), así que las pruebas no tocan instance/traviesoprint.db ni
dependen unas de otras.

Ejecutar desde la raíz del proyecto:  venv/bin/pytest -q
"""
import pytest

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

# TraviesoPrint - Sistema de gestión para talleres de imprenta.
# Copyright (C) 2026 Eduardo (CairoStudio)
#
# Este programa es software libre: puedes redistribuirlo y/o modificarlo
# bajo los términos de la Licencia Pública General de GNU publicada por
# la Free Software Foundation, ya sea la versión 3 de la Licencia, o
# (a tu elección) cualquier versión posterior.
#
# Este programa se distribuye con la esperanza de que sea útil,
# pero SIN NINGUNA GARANTÍA; ni siquiera la garantía implícita
# de COMERCIABILIDAD o IDONEIDAD PARA UN PROPÓSITO PARTICULAR. 
# Consulta la Licencia Pública General de GNU para más detalles.
#
# Deberías haber recibido una copia de la Licencia Pública General de GNU
# junto con este programa. Si no es así, consulta <https://www.gnu.org/licenses/>.


import os
import posixpath
import re
import sqlite3
from dotenv import load_dotenv
load_dotenv()

from sqlalchemy import event
from sqlalchemy.engine import Engine

from flask import Flask, abort, redirect, url_for, request, session, flash, jsonify
from markupsafe import escape
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, current_user
from flask_wtf.csrf import CSRFProtect, CSRFError
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.middleware.proxy_fix import ProxyFix
from .config import Config

db = SQLAlchemy()
login_manager = LoginManager()
# Protección CSRF global: todo POST/PUT/PATCH/DELETE necesita el token
# (campo csrf_token en formularios o cabecera X-CSRFToken en fetch/XHR).
csrf = CSRFProtect()
# Límite de intentos (login). En memoria, sin Redis: cada worker de Gunicorn
# lleva su propio contador, así que el límite real es N x workers.
limiter = Limiter(key_func=get_remote_address, storage_uri='memory://', strategy='fixed-window')

# Únicos archivos de static/uploads/ que se ven sin iniciar sesión: los usa el login.
# El resto (favoritos/, ordenes/) solo se abre por rutas con sesión y permiso.
# install.sh aplica la misma lista en nginx: si cambia aquí, hay que cambiarla allí.
SUBIDAS_PUBLICAS = re.compile(r'uploads/(logo|login_bg|favicon)\.(png|jpg|jpeg|webp|ico)')

# ===== SQLite preparado para varios usuarios (Gunicorn con varios workers) =====
# Se aplica a cada conexión nueva, solo si el motor es SQLite (con otro motor no hace nada).
#  - journal_mode=WAL: lectores y escritor no se bloquean entre sí. Es persistente
#    en el archivo; crea traviesoprint.db-wal y traviesoprint.db-shm junto a la BD.
#  - busy_timeout: si otro proceso está escribiendo, espera hasta 10 s en lugar
#    de fallar al momento con "database is locked".
#  - synchronous=NORMAL: seguro con WAL (no corrompe) y bastante más rápido que FULL.
# foreign_keys queda DESACTIVADO a propósito: hay borrados (órdenes, usuarios) que
# dejan filas hijas (notificaciones, movimientos) y con la comprobación activa
# empezarían a fallar. Se activará cuando esos borrados estén resueltos.
SQLITE_BUSY_TIMEOUT_MS = 10000


@event.listens_for(Engine, 'connect')
def _configurar_sqlite(dbapi_connection, connection_record):
    if not isinstance(dbapi_connection, sqlite3.Connection):
        return
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute(f'PRAGMA busy_timeout={SQLITE_BUSY_TIMEOUT_MS}')
        cursor.execute('PRAGMA journal_mode=WAL')
        cursor.execute('PRAGMA synchronous=NORMAL')
    finally:
        cursor.close()


login_manager.login_view = 'auth.login'
login_manager.login_message = 'Por favor, inicia sesión para acceder.'
login_manager.login_message_category = 'warning'

def create_app(config_overrides=None):
    """Crea la aplicación.

    `config_overrides` (dict opcional) se aplica encima de Config; lo usan las
    pruebas automáticas (BD temporal, CSRF desactivado). En producción no se pasa.
    """
    app = Flask(__name__)
    app.config.from_object(Config)
    if config_overrides:
        app.config.update(config_overrides)

    # Logs a archivo y a journald (ver app/logging_setup.py).
    from .logging_setup import configurar_logs
    configurar_logs(app)

    if not app.config.get('SECRET_KEY'):
        if app.config.get('DEBUG'):
            app.config['SECRET_KEY'] = 'dev-secret-key-solo-para-debug'
            app.logger.warning('SECRET_KEY no definida: usando una clave de desarrollo (solo modo debug).')
        else:
            raise RuntimeError(
                'SECRET_KEY no está definida. Añádela al .env '
                '(por ejemplo: SECRET_KEY=$(openssl rand -hex 32)) antes de arrancar TraviesoPrint.'
            )

    # Configuración de carpeta de subida
    app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'static', 'uploads')
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    # Cookie segura, cabeceras y carpetas privadas (ver app/proteccion.py).
    from .proteccion import iniciar_proteccion
    iniciar_proteccion(app)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    # La app va detrás de nginx (socket unix): la IP real del cliente llega en
    # X-Forwarded-For. Se confía solo en el último proxy (x_for=1).
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)

    @app.errorhandler(429)
    def handle_rate_limit(e):
        if request.endpoint == 'auth.login':
            from flask import render_template
            flash('Demasiados intentos fallidos. Espera un minuto antes de volver a intentarlo.', 'danger')
            return render_template('login.html'), 429
        return jsonify({'ok': False, 'error': 'Demasiadas peticiones. Inténtalo más tarde.'}), 429

    @app.errorhandler(CSRFError)
    def handle_csrf_error(e):
        mensaje = ('La sesión de seguridad del formulario ha caducado o no es válida. '
                   'Recarga la página e inténtalo de nuevo.')
        acepta_json = (
            request.is_json
            or request.headers.get('X-Requested-With') == 'XMLHttpRequest'
            or request.headers.get('X-CSRFToken') is not None
            or request.accept_mimetypes['application/json'] > request.accept_mimetypes['text/html']
        )
        if acepta_json:
            return jsonify({'ok': False, 'success': False, 'error': mensaje}), 400
        volver = request.referrer or url_for('home.index')
        return (
            '<!DOCTYPE html><html lang="es"><head><meta charset="UTF-8">'
            '<title>Solicitud no válida</title></head>'
            '<body style="font-family:sans-serif;max-width:560px;margin:80px auto;padding:0 20px">'
            f'<h1>Solicitud no válida</h1><p>{mensaje}</p>'
            f'<p><a href="{escape(volver)}">Volver</a></p></body></html>',
            400,
        )

    # ===== Páginas de error (404, 403, 500) =====
    # Las peticiones AJAX/JSON reciben JSON; el resto, una página que extiende base.html.
    def _peticion_acepta_json():
        return (
            request.is_json
            or request.headers.get('X-Requested-With') == 'XMLHttpRequest'
            or request.headers.get('X-CSRFToken') is not None
            or request.accept_mimetypes['application/json'] > request.accept_mimetypes['text/html']
        )

    def _pagina_error(codigo, mensaje_json):
        if _peticion_acepta_json():
            return jsonify({'ok': False, 'success': False, 'error': mensaje_json}), codigo
        from flask import render_template
        try:
            return render_template(f'errors/{codigo}.html'), codigo
        except Exception:  # noqa: BLE001 - si falla la propia plantilla (p. ej. BD caída)
            app.logger.exception('No se pudo mostrar la página de error %s', codigo)
            return (
                '<!DOCTYPE html><html lang="es"><head><meta charset="UTF-8">'
                f'<title>Error {codigo}</title></head>'
                '<body style="font-family:sans-serif;max-width:560px;margin:80px auto;padding:0 20px">'
                f'<h1>Error {codigo}</h1><p>{escape(mensaje_json)}</p>'
                '<p><a href="/">Volver al inicio</a></p></body></html>',
                codigo,
            )

    @app.errorhandler(404)
    def handle_404(e):
        # Archivos estáticos que faltan (favicon, imágenes): respuesta simple,
        # sin renderizar base.html ni consultar la BD.
        if request.path.startswith('/static/'):
            return 'No encontrado', 404
        return _pagina_error(404, 'No encontrado.')

    @app.errorhandler(403)
    def handle_403(e):
        app.logger.warning('Acceso denegado (403)')
        return _pagina_error(403, 'No tienes permiso para realizar esta acción.')

    @app.errorhandler(500)
    def handle_500(e):
        # Flask ya ha registrado la excepción con su traceback en el log.
        # Se deshace la transacción a medias para no dejar la sesión rota.
        try:
            db.session.rollback()
        except Exception:  # noqa: BLE001
            app.logger.exception('Fallo al hacer rollback tras un error 500')
        return _pagina_error(500, 'Ha ocurrido un error interno. Inténtalo de nuevo.')

    # Registrar comandos CLI personalizados
    from app.cli import sync_odoo_command, sync_odoo_orders_command, crear_empleado_command
    app.cli.add_command(sync_odoo_command)
    app.cli.add_command(sync_odoo_orders_command)
    app.cli.add_command(crear_empleado_command)

    # ===== INTEGRAR FLASK-MIGRATE =====
    from flask_migrate import Migrate
    migrate = Migrate(app, db)

    # Importar modelos
    from . import models

    import click

    @app.cli.command('init-db')
    def init_db():
        """Crea las tablas y datos iniciales."""
        with app.app_context():
            db.create_all()
            from .models import init_configuracion, Configuracion, Permiso, Rol
            if not Configuracion.query.first():
                init_configuracion()
                click.echo('Configuración inicial creada.')
            if not Rol.query.first() or not Permiso.query.first():
                Permiso.init_default_permissions()
                click.echo('Roles y permisos por defecto creados.')
            from flask_migrate import stamp
            stamp()
            click.echo('Base de datos inicializada correctamente.')

        # Nunca se crea un admin con contraseña conocida: si falta, se avisa.
        from .modulos.configuracion.settings import get_setting
        instalado = get_setting('instalacion_completada')
        if instalado:
            admin = models.User.query.filter_by(role='admin', is_active=True).first()
            if not admin:
                click.echo('No hay ningún administrador activo. '
                           'Crea uno con: python scripts/create_admin.py')

    # Registrar blueprints
    from app.modulos.dashboard import dashboard_bp
    app.register_blueprint(dashboard_bp, url_prefix='/dashboard')
    
    from .auth import auth_bp
    app.register_blueprint(auth_bp, url_prefix='/auth')

    from .home import home_bp
    app.register_blueprint(home_bp)

    from .modulos.clientes import clientes_bp
    app.register_blueprint(clientes_bp)

    from .modulos.ordenes import ordenes_bp
    app.register_blueprint(ordenes_bp)

    from .modulos.workflow import workflow_bp
    app.register_blueprint(workflow_bp)

    from .modulos.etiquetas import etiquetas_bp
    app.register_blueprint(etiquetas_bp)

    from .modulos.carteles import carteles_bp
    app.register_blueprint(carteles_bp)

    from .modulos.notificaciones import notificaciones_bp
    app.register_blueprint(notificaciones_bp)

    from .modulos.inventario import inventario_bp
    app.register_blueprint(inventario_bp)

    from app.modulos.empleados import empleados_bp
    app.register_blueprint(empleados_bp)

    # ===== Blueprint de configuración =====
    from app.modulos.configuracion import configuracion_bp, configuracion_legacy_bp
    app.register_blueprint(configuracion_bp)
    app.register_blueprint(configuracion_legacy_bp)

    # ===== Blueprint de setup =====
    from app.modulos.setup import setup_bp
    app.register_blueprint(setup_bp, url_prefix='/setup')

    # ===== Blueprint de calendario =====
    from app.modulos.calendario import calendario_bp
    app.register_blueprint(calendario_bp)

    # ===== CONTEXTO GLOBAL =====
    @app.context_processor
    def inject_config():
        from .modulos.configuracion.settings import get_branding_settings
        branding = get_branding_settings()
        empresa_nombre = branding['empresa_nombre']
        empresa_subtitulo = branding['empresa_subtitulo']
        logo_url = branding['logo_url']
        login_bg_url = branding['login_bg_url']
        login_bg_estilo = branding['login_bg_estilo']
        favicon_url = branding['favicon_url']
        color_primario = branding['color_primario']
        color_secundario = branding['color_secundario']
        version = app.config.get('VERSION', 'v1.0 - TraviesoPrint')
        
        # Función auxiliar para permisos
        from .decorators import user_has_perm, user_has_any_perm
        from .modulos.configuracion.settings import is_module_enabled

        def has_perm(module, perm='view'):
            return user_has_perm(module, perm)

        def has_any_perm(requirements):
            return user_has_any_perm(requirements)

        def module_enabled(module_id):
            return is_module_enabled(module_id)

        def role_label(nombre):
            from .models import Rol
            rol = Rol.query.filter_by(nombre=nombre).first()
            return rol.etiqueta if rol else (nombre or '')

        return {
            'empresa_nombre': empresa_nombre,
            'empresa_subtitulo': empresa_subtitulo,
            'logo_url': logo_url,
            'login_bg_url': login_bg_url,
            'login_bg_estilo': login_bg_estilo,
            'favicon_url': favicon_url,
            'version': version,
            'color_primario': color_primario,
            'color_secundario': color_secundario,
            'has_perm': has_perm,
            'has_any_perm': has_any_perm,
            'module_enabled': module_enabled,
            'role_label': role_label,
        }

    # ===== ARCHIVOS SUBIDOS: sin acceso directo por /static/uploads/ =====
    @app.before_request
    def proteger_subidas():
        """Da 404 a todo /static/uploads/ salvo el logo, el fondo y el favicon."""
        if request.endpoint != 'static':
            return
        # Se normaliza para que 'css/../uploads/...' no se salte la comprobación.
        archivo = posixpath.normpath((request.view_args or {}).get('filename', ''))
        if archivo.split('/', 1)[0] == 'uploads' and not SUBIDAS_PUBLICAS.fullmatch(archivo):
            abort(404)

    # ===== DETECCIÓN DE INSTALACIÓN (CORREGIDO) =====
    @app.before_request
    def check_setup():
        # Excluir SOLO rutas de setup y archivos estáticos
        if request.endpoint and (
            request.endpoint.startswith('setup.') or
            request.endpoint == 'static'
        ):
            return
        
        # Para TODAS las demás rutas (incluyendo auth), verificar instalación
        from .modulos.configuracion.settings import get_setting
        if not get_setting('instalacion_completada'):
            return redirect(url_for('setup.paso1'))

    # ===== MÓDULOS ACTIVOS (bloqueo central de rutas) =====
    @app.before_request
    def check_module_enabled():
        """Bloquea las rutas de módulos desactivados en Configuración.

        Los endpoints de `auth` que gestionan usuarios dependen del módulo
        `usuarios`; login, perfil y cambio de contraseña siempre están
        disponibles. `setup` y los estáticos quedan fuera. `configuracion`
        nunca se desactiva para poder reactivar el resto.
        """
        endpoint = request.endpoint
        if not endpoint or endpoint == 'static' or endpoint.startswith('setup.'):
            return
        if not current_user.is_authenticated:
            return

        modulo_id = None
        if endpoint.startswith('auth.admin_'):
            modulo_id = 'usuarios'
        else:
            blueprint = endpoint.split('.', 1)[0]
            from .permissions import MODULOS_POR_ID
            if blueprint in MODULOS_POR_ID and blueprint != 'configuracion':
                modulo_id = blueprint

        if not modulo_id:
            return

        from .modulos.configuracion.settings import is_module_enabled
        if is_module_enabled(modulo_id):
            return

        from .permissions import MODULOS_POR_ID
        nombre = MODULOS_POR_ID.get(modulo_id, {}).get('nombre', modulo_id)
        mensaje = f'El módulo {nombre} está desactivado.'
        acepta_json = (
            request.is_json
            or request.headers.get('X-Requested-With') == 'XMLHttpRequest'
            or request.accept_mimetypes['application/json'] > request.accept_mimetypes['text/html']
        )
        if acepta_json:
            return jsonify({'ok': False, 'error': mensaje}), 403
        flash(mensaje, 'warning')
        return redirect(url_for('home.index'))

    # ============================================
    # LÍMITE DE TAMAÑO DE SUBIDA (importante para favoritos)
    # ============================================
    # El admin puede subir hasta 200 MB. Los usuarios normales
    # están limitados a 50 MB por la validación en clientes/__init__.py
    # (esto es solo la barrera global de Flask).
    app.config['MAX_CONTENT_LENGTH'] = 200 * 1024 * 1024  # 200 MB

    return app
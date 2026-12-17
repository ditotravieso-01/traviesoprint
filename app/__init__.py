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
from dotenv import load_dotenv
load_dotenv()

from flask import Flask, redirect, url_for, request, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, current_user
from .config import Config

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Por favor, inicia sesión para acceder.'
login_manager.login_message_category = 'warning'

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Configuración de carpeta de subida
    app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'static', 'uploads')
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)

    # Registrar comandos CLI personalizados
    from app.cli import sync_odoo_command, sync_odoo_orders_command
    app.cli.add_command(sync_odoo_command)
    app.cli.add_command(sync_odoo_orders_command)

    # ===== INTEGRAR FLASK-MIGRATE =====
    from flask_migrate import Migrate
    migrate = Migrate(app, db)

    # Importar modelos
    from . import models

    @app.cli.command('init-db')
    def init_db():
        """Crea las tablas y datos iniciales."""
        with app.app_context():
            db.create_all()
            from .models import init_configuracion, Configuracion, Permiso, Rol
            if not Configuracion.query.first():
                init_configuracion()
                print('Configuración inicial creada.')
            if not Rol.query.first() or not Permiso.query.first():
                Permiso.init_default_permissions()
                print('Roles y permisos por defecto creados.')
            from flask_migrate import stamp
            stamp()
            print('Base de datos inicializada correctamente.')

#    with app.app_context():
#        db.create_all()
        # Inicializar configuración si está vacía
#        from .models import init_configuracion, Configuracion
#        if not Configuracion.query.first():
#            init_configuracion()
#            print('Configuración inicial creada.')

        # Inicializar permisos por defecto si no existen
#        from .models import Permiso
#        if not Permiso.query.first():
            #Permiso.init_default_permissions()
#            print('Permisos por defecto creados.')

        # Crear usuario admin solo si ya está instalado
        from .modulos.configuracion.settings import get_setting
        instalado = get_setting('instalacion_completada')
        if instalado:
            from .services.auth_service import AuthService
            admin = models.User.query.filter_by(username='admin').first()
            if not admin:
                AuthService.create_local_admin('admin', 'admin')
                print('Usuario admin creado por defecto (admin/admin)')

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
        favicon_url = branding['favicon_url']
        color_primario = branding['color_primario']
        color_secundario = branding['color_secundario']
        version = app.config.get('VERSION', 'v1.0 - TraviesoPrint')
        
        # Función auxiliar para permisos
        from .decorators import user_has_perm, user_has_any_perm

        def has_perm(module, perm='view'):
            return user_has_perm(module, perm)

        def has_any_perm(requirements):
            return user_has_any_perm(requirements)

        def role_label(nombre):
            from .models import Rol
            rol = Rol.query.filter_by(nombre=nombre).first()
            return rol.etiqueta if rol else (nombre or '')

        return {
            'empresa_nombre': empresa_nombre,
            'empresa_subtitulo': empresa_subtitulo,
            'logo_url': logo_url,
            'login_bg_url': login_bg_url,
            'favicon_url': favicon_url,
            'version': version,
            'color_primario': color_primario,
            'color_secundario': color_secundario,
            'has_perm': has_perm,
            'has_any_perm': has_any_perm,
            'role_label': role_label,
        }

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

    # ============================================
    # LÍMITE DE TAMAÑO DE SUBIDA (importante para favoritos)
    # ============================================
    # El admin puede subir hasta 200 MB. Los usuarios normales
    # están limitados a 50 MB por la validación en clientes/__init__.py
    # (esto es solo la barrera global de Flask).
    app.config['MAX_CONTENT_LENGTH'] = 200 * 1024 * 1024  # 200 MB

    return app
import os


class Config:
    # ===== Básico =====
    # Sin valor por defecto: create_app() se niega a arrancar sin ella fuera de modo debug.
    SECRET_KEY = os.environ.get('SECRET_KEY')

    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'sqlite:///' + os.path.join(
        os.path.abspath(os.path.dirname(__file__)), '..', 'instance', 'traviesoprint.db'
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads')

    DEBUG = os.environ.get('FLASK_DEBUG', 'False').lower() in ('true', '1', 't', 'yes')

    # ===== Logs (ver app/logging_setup.py) =====
    # Carpeta del archivo traviesoprint.log; vacío = <proyecto>/logs.
    LOG_FOLDER = os.environ.get('LOG_FOLDER') or None
    # Vacío = INFO en producción y DEBUG en modo debug.
    LOG_LEVEL = os.environ.get('LOG_LEVEL', '')

    # ===== Cookies de sesión =====
    # Por HTTPS la cookie de sesión es Secure aunque esto sea False (app/proteccion.py).
    # True la hace Secure siempre: por http:// no se podría iniciar sesión.
    # Nombres de las cookies. Por defecto los de siempre (cambiarlos cierra todas las sesiones);
    # en local, el .env usa tp_session/tp_remember para no chocar con T-Flow en localhost:5001.
    SESSION_COOKIE_NAME = os.environ.get('SESSION_COOKIE_NAME', 'session')
    REMEMBER_COOKIE_NAME = os.environ.get('REMEMBER_COOKIE_NAME', 'remember_token')
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_SECURE = os.environ.get('SESSION_COOKIE_SECURE', 'False').lower() in ('true', '1', 't', 'yes')
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = 'Lax'
    REMEMBER_COOKIE_SECURE = SESSION_COOKIE_SECURE
    # Segundos que el navegador recuerda usar solo HTTPS (HSTS). 0 = no se envía.
    # Afecta a todos los puertos del dominio.
    HSTS_SECONDS = int(os.environ.get('HSTS_SECONDS') or 0)

    # ===== CSRF (Flask-WTF) =====
    # El token vale mientras dure la sesión: hay pantallas (workflow, dashboard)
    # que se quedan abiertas horas y con el límite por defecto (1 h) fallarían.
    WTF_CSRF_TIME_LIMIT = None

    # ===== Límite de intentos de login (Flask-Limiter) =====
    # Solo cuentan los intentos fallidos, por IP. Sintaxis de `limits`, p. ej. '5 per minute'.
    LOGIN_RATE_LIMIT = os.environ.get('LOGIN_RATE_LIMIT', '5 per minute')

    VERSION = 'v1.0 - TraviesoPrint'

    # ===== LDAP / Active Directory =====
    LDAP_ENABLED = os.environ.get('LDAP_ENABLED', 'False').lower() in ('true', '1', 't', 'yes')
    LDAP_SERVER = os.environ.get('LDAP_SERVER', 'dc1.cairostudio.cu')
    LDAP_PORT = int(os.environ.get('LDAP_PORT', '636'))
    LDAP_USE_SSL = os.environ.get('LDAP_USE_SSL', 'True').lower() in ('true', '1', 't', 'yes')
    LDAP_BASE_DN = os.environ.get('LDAP_BASE_DN', 'DC=cairostudio,DC=cu')
    LDAP_DOMAIN = os.environ.get('LDAP_DOMAIN', 'cairostudio.cu')
    LDAP_SERVICE_USER = os.environ.get('LDAP_SERVICE_USER', '')
    LDAP_SERVICE_PASSWORD = os.environ.get('LDAP_SERVICE_PASSWORD', '')
    LDAP_TIMEOUT = int(os.environ.get('LDAP_TIMEOUT', '5'))
    LDAP_CA_CERTS = os.environ.get('LDAP_CA_CERTS', '/etc/ssl/certs/ca-certificates.crt')

        # ===== Odoo API =====
    # Integración con Odoo ERP vía XML-RPC.
    # Solo se activa si ODOO_ENABLED=True.
    # Las credenciales vienen siempre del .env, nunca hardcodeadas aquí.
    ODOO_ENABLED = os.environ.get('ODOO_ENABLED', 'False').lower() in ('true', '1', 't', 'yes')
    ODOO_URL = os.environ.get('ODOO_URL', '')
    ODOO_DB = os.environ.get('ODOO_DB', '')
    ODOO_USER = os.environ.get('ODOO_USER', '')
    ODOO_PASSWORD = os.environ.get('ODOO_PASSWORD', '')

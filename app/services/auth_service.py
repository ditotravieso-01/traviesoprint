from flask import current_app
from app.models import User
from app import db
from app.services import auth_ldap


class AuthService:
    """Punto único de acceso: decide si la cuenta se comprueba en LDAP o en la base local.

    Con LDAP_ENABLED activo se prueba primero el directorio (LDAP_SERVER) y, si no entra,
    la cuenta local, para que el admin local pueda entrar aunque el directorio no responda.
    Con LDAP_ENABLED apagado solo cuentan las cuentas locales.
    """

    # =========================================================
    # PÚBLICO
    # =========================================================
    @staticmethod
    def authenticate(username, password):
        """Intenta LDAP primero; si falla, cae a auth local."""
        if not username or not password:
            return None

        if current_app.config.get('LDAP_ENABLED', False):
            user = AuthService.authenticate_ldap(username, password)
            if user:
                return user

        return AuthService.authenticate_local(username, password)

    # =========================================================
    # LOCAL
    # =========================================================
    @staticmethod
    def authenticate_local(username, password):
        """Comprueba la contraseña guardada en la base de datos; None si no entra."""
        user = User.query.filter_by(username=username).first()
        # Solo usuarios que tengan password local (evita que un user AD sin pass matchee)
        if not user or not user.password_hash:
            return None
        if user.check_password(password) and user.is_active:
            return user
        return None

    # =========================================================
    # LDAP / LDAPS
    # =========================================================
    @staticmethod
    def _clean_sam(username):
        """Nombre de usuario sin dominio, como lo guarda AD. Ver auth_ldap."""
        return auth_ldap._clean_sam(username)

    @staticmethod
    def authenticate_ldap(username, password):
        """Comprueba la cuenta en el directorio. Ver auth_ldap."""
        return auth_ldap.authenticate_ldap(username, password)

    # =========================================================
    # UTILIDAD
    # =========================================================
    @staticmethod
    def create_local_admin(username, password):
        """Crea un admin con contraseña local, que no depende del directorio para entrar."""
        if User.query.filter_by(username=username).first():
            raise ValueError(f'El usuario {username} ya existe')
        user = User(username=username, role='admin')
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        return user

"""Acceso con cuentas de Active Directory por LDAP/LDAPS.

Lo llama AuthService (auth_service.py) solo si LDAP_ENABLED está activo. Está aparte para
que ldap3 se importe únicamente aquí y una instalación sin directorio pueda prescindir de él.
"""
import ssl
import ldap3
from ldap3.utils.conv import escape_filter_chars
from flask import current_app
from app.models import User
from app import db


def _clean_sam(username):
    """Normaliza el username a sAMAccountName puro.
    'CAIROSTUDIO\\eduardo'    -> 'eduardo'
    'eduardo@cairostudio.cu'  -> 'eduardo'
    'EDUARDO'                 -> 'eduardo'
    """
    u = (username or '').strip()
    if '\\' in u:
        u = u.split('\\', 1)[1]
    if '@' in u:
        u = u.split('@', 1)[0]
    return u.lower()


def authenticate_ldap(username, password):
    """Devuelve el User si el directorio acepta la contraseña; si no, o si LDAP falla, None.

    Los fallos del directorio se registran y también devuelven None: así AuthService prueba
    la cuenta local y una caída de AD no deja fuera a quien tiene contraseña local. Antes se
    hace rollback, porque con la sesión rota esa segunda comprobación también fallaría.
    """
    cfg = current_app.config
    ldap_server = cfg.get('LDAP_SERVER')
    ldap_port = cfg.get('LDAP_PORT', 636)
    ldap_use_ssl = cfg.get('LDAP_USE_SSL', True)
    ldap_base_dn = cfg.get('LDAP_BASE_DN')
    ldap_domain = cfg.get('LDAP_DOMAIN')
    ldap_timeout = cfg.get('LDAP_TIMEOUT', 5)
    ca_certs = cfg.get('LDAP_CA_CERTS')
    service_user = cfg.get('LDAP_SERVICE_USER')
    service_password = cfg.get('LDAP_SERVICE_PASSWORD')

    sam = _clean_sam(username)
    if not sam or not password:
        return None

    # Dos conexiones: una con el usuario (valida password), otra como servicio (lee atributos)
    # AD permite buscar con el propio bind del usuario, así que usamos solo una.
    user_principal = f'{sam}@{ldap_domain}'

    try:
        tls = ldap3.Tls(
            validate=ssl.CERT_REQUIRED,
            ca_certs_file=ca_certs,
            version=ssl.PROTOCOL_TLS_CLIENT,
        )
        server = ldap3.Server(
            ldap_server,
            port=ldap_port,
            use_ssl=ldap_use_ssl,
            tls=tls,
            get_info=ldap3.NONE,
            connect_timeout=ldap_timeout,
        )

        conn = ldap3.Connection(
            server,
            user=user_principal,
            password=password,
            auto_bind=True,
            raise_exceptions=False,
            receive_timeout=ldap_timeout,
        )

        if not conn.bound:
            current_app.logger.info(f'LDAP bind fallido para {sam}: {conn.result}')
            return None

        try:
            conn.search(
                search_base=ldap_base_dn,
                search_filter=f'(sAMAccountName={escape_filter_chars(sam)})',
                attributes=['displayName', 'mail', 'distinguishedName', 'memberOf'],
            )

            if not conn.entries:
                current_app.logger.warning(f'LDAP bind OK pero sin entrada para {sam}')
                return None

            entry = conn.entries[0]

            # Buscar o crear User local
            user = User.query.filter_by(username=sam).first()
            if not user:
                user = User(username=sam, role='operario', is_active=True)
                db.session.add(user)
            elif not user.is_active:
                # Desactivado desde la web: AD no lo reactiva.
                current_app.logger.warning(f'LDAP: la cuenta {sam} está desactivada')
                return None

            elif user.password_hash and not user.is_ldap_user():
                # Cuenta local con el mismo nombre: puede ser de otra persona.
                current_app.logger.warning(f'LDAP: {sam} ya existe como cuenta local; no se vincula')
                return None

            # Refrescar datos desde AD
            if entry.mail:
                correo = entry.mail.value
                # users.email es único: copiar uno ocupado haría fallar el commit y el login.
                if User.query.filter(User.email == correo, User.id != user.id).first():
                    current_app.logger.warning(
                        f'LDAP: el correo de {sam} ya lo usa otra cuenta; no se actualiza')
                else:
                    user.email = correo
            if entry.distinguishedName:
                user.ldap_dn = entry.distinguishedName.value

            db.session.commit()
            return user

        finally:
            conn.unbind()

    except ldap3.core.exceptions.LDAPSocketOpenError as e:
        db.session.rollback()
        current_app.logger.error(f'No se pudo conectar a LDAPS {ldap_server}:{ldap_port}: {e}')
        return None
    except ldap3.core.exceptions.LDAPException as e:
        db.session.rollback()
        current_app.logger.error(f'Error LDAP: {e}')
        return None
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f'Error inesperado en LDAP: {e}', exc_info=True)
        return None

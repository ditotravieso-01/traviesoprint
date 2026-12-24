"""Reglas de seguridad de las cuentas: quién puede modificar a quién y qué rol puede asignar.

Las usan las rutas de app/auth/__init__.py (login, perfil propio y administración de usuarios).
"""
from urllib.parse import urlparse
from flask import request, flash, current_app
from flask_login import login_user, current_user
from app.models import Permiso, User
from app.decorators import user_has_perm


def _quedaria_sin_admin(user):
    """True si quitar/desactivar/eliminar a `user` dejaría el sistema sin admin activo."""
    if user.role != 'admin':
        return False
    otros = User.query.filter(
        User.role == 'admin',
        User.id != user.id,
        User.is_active == True,  # noqa: E712
    ).count()
    return otros == 0


def _tiene_permisos_que_me_faltan(role):
    """True si `role` tiene algún permiso que no tiene el usuario actual (el admin los tiene todos)."""
    return not all(user_has_perm(p.modulo, p.permiso) for p in Permiso.query.filter_by(rol=role))


def _rechaza_tocar_cuenta(user):
    """True (y avisa) si la cuenta es de un admin o tiene más permisos que quien la modifica."""
    if current_user.role == 'admin':
        return False
    if user.role == 'admin':
        flash('Solo un administrador puede modificar a otro administrador.', 'danger')
        return True
    if _tiene_permisos_que_me_faltan(user.role):
        flash('No puedes modificar a un usuario con más permisos que tú.', 'danger')
        return True
    return False


def _rechaza_dar_admin(role):
    """True (y avisa) si quien no es admin intenta asignar el rol admin."""
    if role != 'admin' or current_user.role == 'admin':
        return False
    flash('Solo un administrador puede asignar el rol admin.', 'danger')
    return True


def _rechaza_dar_mas_permisos(role):
    """True (y avisa) si `role` tiene algún permiso que no tiene quien lo asigna."""
    if not _tiene_permisos_que_me_faltan(role):
        return False
    flash('No puedes asignar un rol con más permisos que el tuyo.', 'danger')
    return True


def _renovar_sesion():
    """Tras cambiar la contraseña propia, mantiene abierta solo la sesión actual."""
    login_user(current_user._get_current_object(), remember=current_app.config.get('REMEMBER_COOKIE_NAME', 'remember_token') in request.cookies)


def _next_seguro(next_page):
    """Devuelve `next_page` solo si es una ruta interna; si no, None."""
    if not next_page or '\\' in next_page:
        return None
    if not next_page.startswith('/') or next_page.startswith('//'):
        return None
    parsed = urlparse(next_page)
    if parsed.scheme or parsed.netloc:
        return None
    return next_page

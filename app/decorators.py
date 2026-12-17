from functools import wraps
from flask import flash, redirect, url_for, jsonify, request
from flask_login import current_user
from app.models import Permiso


def user_has_perm(module, perm='view', user=None):
    """Comprueba si un usuario tiene un permiso concreto.

    `admin` siempre tiene todos los permisos. Cualquier otro rol (de sistema o
    personalizado) se consulta contra la tabla `permisos`.
    """
    if user is None:
        user = current_user
    if not user or not getattr(user, 'is_authenticated', False):
        return False
    if user.role == 'admin':
        return True
    return Permiso.has_permission(user.role, module, perm)


def user_has_any_perm(requirements, user=None):
    """Devuelve True si el usuario tiene al menos uno de los permisos dados.

    `requirements` es una lista de tuplas (modulo, permiso).
    """
    return any(user_has_perm(modulo, permiso, user) for modulo, permiso in requirements)


def permission_required(module, perm='view'):
    """Decorador para verificar permisos en rutas HTML."""
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if not current_user.is_authenticated:
                flash('Debes iniciar sesión.', 'warning')
                return redirect(url_for('auth.login'))
            if not user_has_perm(module, perm):
                flash('No tienes permiso para acceder a esta sección.', 'danger')
                return redirect(url_for('home.index'))
            return f(*args, **kwargs)
        return decorated
    return decorator


def permission_required_json(module, perm='view'):
    """Decorador para rutas AJAX/JSON: devuelve 403 en lugar de redirigir."""
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if not user_has_perm(module, perm):
                return jsonify({'ok': False, 'error': 'No tienes permiso'}), 403
            return f(*args, **kwargs)
        return decorated
    return decorator


def permission_required_any(requirements, json_response=False):
    """Decorador para rutas compartidas entre varios módulos."""
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if not current_user.is_authenticated:
                if json_response:
                    return jsonify({'ok': False, 'error': 'Debes iniciar sesión'}), 401
                flash('Debes iniciar sesión.', 'warning')
                return redirect(url_for('auth.login'))
            if not user_has_any_perm(requirements):
                if json_response or request.is_json or request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return jsonify({'ok': False, 'error': 'No tienes permiso'}), 403
                flash('No tienes permiso para acceder a esta sección.', 'danger')
                return redirect(url_for('home.index'))
            return f(*args, **kwargs)
        return decorated
    return decorator

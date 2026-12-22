"""Entrada y salida de la aplicación: rutas de login (con límite de intentos) y logout.

Se registran sobre el blueprint auth_bp de app/auth/__init__.py. Pantalla: login.html.
"""
from flask import render_template, request, redirect, url_for, flash, current_app
from flask_login import login_user, logout_user, login_required, current_user
from app.services.auth_service import AuthService
from app import limiter
from . import auth_bp
from .reglas import _next_seguro


# ==========================================
# LOGIN / LOGOUT
# ==========================================
@auth_bp.route('/login', methods=['GET', 'POST'])
@limiter.limit(
    lambda: current_app.config.get('LOGIN_RATE_LIMIT', '5 per minute'),
    methods=['POST'],
    # Solo cuenta los intentos fallidos: un login correcto responde con redirección.
    deduct_when=lambda response: response.status_code != 302,
)
def login():
    if current_user.is_authenticated:
        return redirect(url_for('home.index'))

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        remember = request.form.get('remember') == 'on'

        user = AuthService.authenticate(username, password)

        if user and user.is_active:
            login_user(user, remember=remember)
            next_page = _next_seguro(request.args.get('next'))
            flash(f'Bienvenido {user.username}', 'success')
            return redirect(next_page or url_for('home.index'))
        else:
            flash('Usuario o contraseña incorrectos, o cuenta desactivada.', 'danger')

    return render_template('login.html')


@auth_bp.route('/logout', methods=['GET', 'POST'])
@login_required
def logout():
    """Cierra la sesión. Acepta POST (con token CSRF) y también GET, por los enlaces antiguos.

    Un GET que llega desde otra web no cierra la sesión: solo lleva al inicio.
    """
    # El navegador indica de dónde viene la petición: un enlace o una imagen de otra
    # web no cierra la sesión. Los POST ya los protege el token CSRF.
    if request.method == 'GET' and request.headers.get('Sec-Fetch-Site') in ('cross-site', 'same-site'):
        return redirect(url_for('home.index'))
    username = current_user.username
    logout_user()
    flash(f'Sesión cerrada correctamente. Hasta luego, {username}.', 'success')
    return redirect(url_for('auth.login'))

from urllib.parse import urlparse
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import login_user, logout_user, login_required, current_user
from app.services.auth_service import AuthService
from app.models import Client, Empleado, EtiquetaFavorita, Notificacion, Order, Permiso, Rol, User
from app.decorators import permission_required, user_has_perm
from app import db, limiter

auth_bp = Blueprint('auth', __name__, url_prefix='/auth', template_folder='templates')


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
    login_user(current_user._get_current_object(), remember='remember_token' in request.cookies)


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


# ===== CAMBIO AQUÍ: se añaden métodos GET y POST =====
@auth_bp.route('/logout', methods=['GET', 'POST'])
@login_required
def logout():
    # El navegador indica de dónde viene la petición: un enlace o una imagen de otra
    # web no cierra la sesión. Los POST ya los protege el token CSRF.
    if request.method == 'GET' and request.headers.get('Sec-Fetch-Site') in ('cross-site', 'same-site'):
        return redirect(url_for('home.index'))
    username = current_user.username
    logout_user()
    flash(f'Sesión cerrada correctamente. Hasta luego, {username}.', 'success')
    return redirect(url_for('auth.login'))


# ==========================================
# ADMINISTRACIÓN DE USUARIOS (solo admin)
# ==========================================
@auth_bp.route('/admin/users')
@login_required
@permission_required('usuarios', 'view')
def admin_users():
    users = User.query.order_by(User.username).all()
    # Añadir atributo para saber si el usuario tiene empleado asociado
    for u in users:
        u.tiene_empleado = Empleado.query.filter_by(user_id=u.id).first() is not None

    return render_template(
        'admin/users.html',
        users=users,
        roles=Rol.opciones(),
        puede_editar=user_has_perm('usuarios', 'edit'),
    )


@auth_bp.route('/admin/user/<int:user_id>/role', methods=['POST'])
@login_required
@permission_required('usuarios', 'edit')
def admin_change_role(user_id):
    user = User.query.get_or_404(user_id)
    new_role = request.form.get('role')
    if _rechaza_tocar_cuenta(user) or _rechaza_dar_admin(new_role):
        return redirect(url_for('auth.admin_users'))
    if not Rol.query.filter_by(nombre=new_role).first():
        flash('Rol no válido.', 'danger')
        return redirect(url_for('auth.admin_users'))
    if user.id == current_user.id and current_user.role != 'admin':
        flash('No puedes cambiar tu propio rol.', 'danger')
        return redirect(url_for('auth.admin_users'))
    if _rechaza_dar_mas_permisos(new_role):
        return redirect(url_for('auth.admin_users'))
    if new_role != 'admin' and _quedaria_sin_admin(user):
        flash('No se puede quitar el rol admin al último administrador activo.', 'warning')
        return redirect(url_for('auth.admin_users'))
    user.role = new_role
    db.session.commit()
    flash(f'Rol de {user.username} actualizado a {new_role}.', 'success')
    return redirect(url_for('auth.admin_users'))


@auth_bp.route('/admin/user/<int:user_id>/toggle', methods=['POST'])
@login_required
@permission_required('usuarios', 'edit')
def admin_toggle_user(user_id):
    user = User.query.get_or_404(user_id)
    if _rechaza_tocar_cuenta(user):
        return redirect(url_for('auth.admin_users'))
    if user.id == current_user.id:
        flash('No puedes desactivarte a ti mismo.', 'warning')
    elif user.is_active and _quedaria_sin_admin(user):
        flash('No se puede desactivar al último administrador activo.', 'warning')
    else:
        user.is_active = not user.is_active
        db.session.commit()
        flash(f'Usuario {user.username} {"activado" if user.is_active else "desactivado"}.', 'success')
    return redirect(url_for('auth.admin_users'))


# ==========================================
# PERFIL DE USUARIO
# ==========================================
@auth_bp.route('/profile')
@login_required
def profile():
    return render_template('profile.html')


# ==========================================
# CAMBIAR CONTRASEÑA (solo usuarios locales)
# ==========================================
@auth_bp.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    if current_user.is_ldap_user():
        flash('Tu cuenta está gestionada por Active Directory. No puedes cambiar la contraseña aquí.', 'info')
        return redirect(url_for('auth.profile'))

    if request.method == 'POST':
        current_password = request.form.get('current_password', '')
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')

        if not current_user.check_password(current_password):
            flash('Contraseña actual incorrecta.', 'danger')
            return render_template('change_password.html')

        if new_password != confirm_password:
            flash('Las contraseñas no coinciden.', 'danger')
            return render_template('change_password.html')

        if len(new_password) < 6:
            flash('La contraseña debe tener al menos 6 caracteres.', 'danger')
            return render_template('change_password.html')

        current_user.set_password(new_password)
        db.session.commit()
        _renovar_sesion()
        flash('Contraseña actualizada correctamente.', 'success')
        return redirect(url_for('auth.profile'))

    return render_template('change_password.html')


# ==========================================
# RESETEAR CONTRASEÑA DE OTRO USUARIO (solo admin)
# ==========================================
@auth_bp.route('/admin/user/<int:user_id>/reset-password', methods=['GET', 'POST'])
@login_required
@permission_required('usuarios', 'edit')
def admin_reset_password(user_id):
    user = User.query.get_or_404(user_id)
    if _rechaza_tocar_cuenta(user):
        return redirect(url_for('auth.admin_users'))
    if user.is_ldap_user():
        flash('No se puede resetear la contraseña de un usuario LDAP.', 'warning')
        return redirect(url_for('auth.admin_users'))

    if request.method == 'POST':
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')

        if new_password != confirm_password:
            flash('Las contraseñas no coinciden.', 'danger')
            return render_template('admin/reset_password.html', user=user)

        if len(new_password) < 6:
            flash('La contraseña debe tener al menos 6 caracteres.', 'danger')
            return render_template('admin/reset_password.html', user=user)

        user.set_password(new_password)
        db.session.commit()
        if user.id == current_user.id:
            _renovar_sesion()
        flash(f'Contraseña de {user.username} reseteada correctamente.', 'success')
        return redirect(url_for('auth.admin_users'))

    return render_template('admin/reset_password.html', user=user)


# ==========================================
# CREAR USUARIO LOCAL (solo admin)
# ==========================================
@auth_bp.route('/admin/create-user', methods=['POST'])
@login_required
@permission_required('usuarios', 'edit')
def admin_create_user():
    username = request.form.get('username')
    email = request.form.get('email')
    password = request.form.get('password')
    role = request.form.get('role', 'operario')

    if _rechaza_dar_admin(role):
        return redirect(url_for('auth.admin_users'))

    if not Rol.query.filter_by(nombre=role).first():
        flash('Rol no válido.', 'danger')
        return redirect(url_for('auth.admin_users'))

    if _rechaza_dar_mas_permisos(role):
        return redirect(url_for('auth.admin_users'))

    if not username or not password:
        flash('Usuario y contraseña son obligatorios.', 'danger')
        return redirect(url_for('auth.admin_users'))

    if len(password) < 6:
        flash('La contraseña debe tener al menos 6 caracteres.', 'danger')
        return redirect(url_for('auth.admin_users'))

    if User.query.filter_by(username=username).first():
        flash('El usuario ya existe.', 'danger')
        return redirect(url_for('auth.admin_users'))

    if email and User.query.filter_by(email=email).first():
        flash('El email ya está en uso por otro usuario.', 'danger')
        return redirect(url_for('auth.admin_users'))

    # Crear usuario local
    user = User(username=username, email=email or None, role=role)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    flash(f'Usuario local {username} creado correctamente.', 'success')
    return redirect(url_for('auth.admin_users'))


# ==========================================
# ELIMINAR USUARIO LOCAL (solo admin)
# ==========================================
@auth_bp.route('/admin/user/<int:user_id>/delete', methods=['POST'])
@login_required
@permission_required('usuarios', 'edit')
def admin_delete_user(user_id):
    user = User.query.get_or_404(user_id)

    if _rechaza_tocar_cuenta(user):
        return redirect(url_for('auth.admin_users'))

    if user.is_ldap_user():
        flash('No se puede eliminar un usuario LDAP.', 'warning')
        return redirect(url_for('auth.admin_users'))

    if user.id == current_user.id:
        flash('No puedes eliminarte a ti mismo.', 'warning')
        return redirect(url_for('auth.admin_users'))

    if user.is_active and _quedaria_sin_admin(user):
        flash('No se puede eliminar al último administrador activo.', 'warning')
        return redirect(url_for('auth.admin_users'))

    if user.empleado:  # es una lista (vacía si no tiene empleado)
        flash(
            'Este usuario tiene un empleado asociado. '
            'Ve a Empleados → Administración para desmarcarlo o eliminarlo primero.',
            'warning'
        )
        return redirect(url_for('auth.admin_users'))

    username = user.username
    # Lo que creó se conserva sin autor y sus avisos se borran. Si no, como SQLite
    # reutiliza los ids, pasarían al siguiente usuario que se cree. Movimientos,
    # conteos y eventos ya los deja sin usuario la propia relación.
    for modelo in (Order, Client, EtiquetaFavorita):
        modelo.query.filter_by(created_by_id=user.id).update(
            {'created_by_id': None, 'updated_at': modelo.updated_at}, synchronize_session=False)
    Notificacion.query.filter_by(usuario_id=user.id).delete(synchronize_session=False)
    db.session.delete(user)
    db.session.commit()
    flash(f'Usuario {username} eliminado correctamente.', 'success')
    return redirect(url_for('auth.admin_users'))


@auth_bp.route('/update-profile', methods=['POST'])
@login_required
def update_profile():
    if current_user.is_ldap_user():
        flash('No puedes modificar el perfil de un usuario LDAP.', 'warning')
        return redirect(url_for('auth.profile'))

    # Obtener datos del formulario
    new_username = request.form.get('username', '').strip()
    new_email = request.form.get('email', '').strip()
    current_password = request.form.get('current_password', '')
    new_password = request.form.get('new_password', '')
    confirm_password = request.form.get('confirm_password', '')

    # Se avisa al final: si algo falla, no se guarda nada.
    avisos = []

    # Validar y actualizar username
    if new_username and new_username != current_user.username:
        existing = User.query.filter(User.username == new_username, User.id != current_user.id).first()
        if existing:
            flash('El nombre de usuario ya está en uso.', 'danger')
            return redirect(url_for('auth.profile'))
        current_user.username = new_username
        avisos.append('Nombre de usuario actualizado.')

    # Validar y actualizar email (opcional)
    if new_email and new_email != current_user.email:
        existing = User.query.filter(User.email == new_email, User.id != current_user.id).first()
        if existing:
            flash('El email ya está en uso por otro usuario.', 'danger')
            return redirect(url_for('auth.profile'))
        current_user.email = new_email
        avisos.append('Email actualizado.')

    # Cambiar contraseña (solo si se proporciona)
    if new_password:
        if not current_password:
            flash('Debes ingresar tu contraseña actual para cambiarla.', 'danger')
            return redirect(url_for('auth.profile'))
        if not current_user.check_password(current_password):
            flash('Contraseña actual incorrecta.', 'danger')
            return redirect(url_for('auth.profile'))
        if new_password != confirm_password:
            flash('Las contraseñas nuevas no coinciden.', 'danger')
            return redirect(url_for('auth.profile'))
        if len(new_password) < 6:
            flash('La nueva contraseña debe tener al menos 6 caracteres.', 'danger')
            return redirect(url_for('auth.profile'))
        current_user.set_password(new_password)
        avisos.append('Contraseña actualizada correctamente.')

    db.session.commit()
    for aviso in avisos:
        flash(aviso, 'success')
    if new_password:
        _renovar_sesion()
    return redirect(url_for('auth.profile'))


@auth_bp.route('/admin/user/<int:user_id>/update-email', methods=['POST'])
@login_required
@permission_required('usuarios', 'edit')
def admin_update_email(user_id):
    user = User.query.get_or_404(user_id)
    if _rechaza_tocar_cuenta(user):
        return redirect(url_for('auth.admin_users'))
    if user.is_ldap_user():
        flash('No se puede modificar el email de un usuario LDAP.', 'warning')
        return redirect(url_for('auth.admin_users'))

    email = request.form.get('email')
    if email:
        # Verificar que no esté en uso
        existing = User.query.filter(User.email == email, User.id != user.id).first()
        if existing:
            flash('El email ya está en uso por otro usuario.', 'danger')
            return redirect(url_for('auth.admin_users'))
        user.email = email
        db.session.commit()
        flash(f'Email de {user.username} actualizado.', 'success')
    else:
        flash('El email no puede estar vacío.', 'danger')
    return redirect(url_for('auth.admin_users'))


# ==========================================
# CREAR EMPLEADO DESDE ADMIN (solo admin) - CORREGIDO
# ==========================================
@auth_bp.route('/admin/crear-empleado/<int:user_id>', methods=['POST'])
@login_required
@permission_required('usuarios', 'edit')
def admin_crear_empleado(user_id):
    user = User.query.get_or_404(user_id)

    if not Rol.query.filter_by(nombre=user.role).first():
        flash('Solo se pueden crear empleados para usuarios con un rol válido.', 'warning')
        return redirect(url_for('auth.admin_users'))

    # Verificar si ya tiene empleado asociado
    empleado_existente = Empleado.query.filter_by(user_id=user.id).first()
    if empleado_existente:
        flash(f'El usuario {user.username} ya es un empleado.', 'info')
        return redirect(url_for('auth.admin_users'))

    # Crear empleado
    nuevo_empleado = Empleado(user_id=user.id)
    db.session.add(nuevo_empleado)
    db.session.commit()
    
    flash(f'✅ Empleado {user.username} creado correctamente.', 'success')
    return redirect(url_for('auth.admin_users'))
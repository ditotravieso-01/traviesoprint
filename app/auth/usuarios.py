"""Administración de usuarios: listado, alta, baja, rol, estado, contraseña, email y empleado.

Se registran sobre el blueprint auth_bp de app/auth/__init__.py.
Pantallas: admin/users.html y admin/reset_password.html.
"""
from flask import render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from app.models import Client, Empleado, EtiquetaFavorita, Notificacion, Order, Rol, User
from app.decorators import permission_required, user_has_perm
from app import db
from . import auth_bp
from .reglas import (
    _quedaria_sin_admin, _rechaza_dar_admin, _rechaza_dar_mas_permisos,
    _rechaza_tocar_cuenta, _renovar_sesion,
)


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
# CREAR EMPLEADO DESDE ADMIN (solo admin)
# ==========================================
@auth_bp.route('/admin/crear-empleado/<int:user_id>', methods=['POST'])
@login_required
@permission_required('usuarios', 'edit')
def admin_crear_empleado(user_id):
    user = User.query.get_or_404(user_id)
    # Como el resto de acciones sobre cuentas ajenas: un no admin no toca a un admin
    # ni a alguien con más permisos que él.
    if _rechaza_tocar_cuenta(user):
        return redirect(url_for('auth.admin_users'))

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

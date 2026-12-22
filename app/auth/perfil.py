"""Perfil propio: lo que cada usuario ve y cambia de su cuenta (datos y contraseña).

Se registran sobre el blueprint auth_bp de app/auth/__init__.py.
Pantallas: profile.html y change_password.html.
"""
from flask import render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from app.models import User
from app import db
from . import auth_bp
from .reglas import _renovar_sesion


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

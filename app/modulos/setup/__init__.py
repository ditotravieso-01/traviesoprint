from flask import Blueprint, render_template, request, redirect, url_for, flash, session, current_app
from werkzeug.security import generate_password_hash
from app.models import User, db
from app.modulos.configuracion import uploads
from app.modulos.configuracion.settings import (
    SettingValidationError,
    get_default_settings,
    get_setting,
    set_setting,
    set_settings,
    validate_settings,
)

setup_bp = Blueprint('setup', __name__, url_prefix='/setup', template_folder='templates')


def is_installed():
    return bool(get_setting('instalacion_completada'))


def _defaults_setup():
    return get_default_settings((
        'empresa_nombre',
        'empresa_subtitulo',
        'color_primario',
        'color_secundario',
        'logo_url',
        'login_bg_url',
    ))


@setup_bp.before_request
def check_setup():
    if is_installed():
        return redirect(url_for('auth.login'))


# ==========================================
# PASO 1: Datos de la empresa
# ==========================================
@setup_bp.route('/')
@setup_bp.route('/paso1', methods=['GET', 'POST'])
def paso1():
    if is_installed():
        return redirect(url_for('auth.login'))

    defaults = _defaults_setup()

    if request.method == 'POST':
        valores = {
            'empresa_nombre': (request.form.get('empresa_nombre') or '').strip(),
            'empresa_subtitulo': (request.form.get('empresa_subtitulo') or '').strip(),
            'color_primario': (request.form.get('color_primario') or '').strip(),
            'color_secundario': (request.form.get('color_secundario') or '').strip(),
        }

        # Validar datos de texto y colores con el núcleo común.
        _, errores = validate_settings(valores)
        if errores:
            for campo, mensaje in errores.items():
                flash(f'{campo.replace("_", " ").capitalize()}: {mensaje}', 'danger')
            return render_template('setup_paso1.html', step=1, valores=valores, defaults=defaults)

        logo_url = defaults['logo_url']
        login_bg_url = defaults['login_bg_url']

        # Logo y fondo de login: misma validación/normalización que Configuración.
        for campo, setting_key in (('logo', 'logo_url'), ('login_bg', 'login_bg_url')):
            file = request.files.get(campo)
            if file and file.filename:
                try:
                    preparado = uploads.preparar_upload(campo, file)
                    ruta = uploads.guardar_upload(preparado, current_app.config['UPLOAD_FOLDER'])
                except uploads.UploadError as exc:
                    errores[campo] = str(exc)
                    continue
                except OSError:
                    errores[campo] = 'No se pudo guardar la imagen en el servidor.'
                    continue
                if setting_key == 'logo_url':
                    logo_url = ruta
                else:
                    login_bg_url = ruta

        originales = {
            'empresa_nombre': request.form.get('empresa_nombre', ''),
            'empresa_subtitulo': request.form.get('empresa_subtitulo', ''),
            'color_primario': request.form.get('color_primario', ''),
            'color_secundario': request.form.get('color_secundario', ''),
        }
        if errores:
            for campo, mensaje in errores.items():
                flash(f'{campo.replace("_", " ").capitalize()}: {mensaje}', 'danger')
            return render_template('setup_paso1.html', step=1, valores=originales, defaults=defaults)

        session['setup_empresa'] = {
            'nombre': valores['empresa_nombre'],
            'subtitulo': valores['empresa_subtitulo'],
            'color_primario': valores['color_primario'],
            'color_secundario': valores['color_secundario'],
            'logo_url': logo_url,
            'login_bg_url': login_bg_url,
        }
        return redirect(url_for('setup.paso2'))

    return render_template('setup_paso1.html', step=1, valores={}, defaults=defaults)


# ==========================================
# PASO 2: Usuario administrador
# ==========================================
@setup_bp.route('/paso2', methods=['GET', 'POST'])
def paso2():
    if is_installed():
        return redirect(url_for('auth.login'))

    if 'setup_empresa' not in session:
        return redirect(url_for('setup.paso1'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')

        errors = []
        if len(username) < 3:
            errors.append('El nombre de usuario debe tener al menos 3 caracteres.')
        if User.query.filter_by(username=username).first():
            errors.append('El nombre de usuario ya existe.')
        if email and User.query.filter_by(email=email).first():
            errors.append('El email ya está registrado.')
        if len(password) < 6:
            errors.append('La contraseña debe tener al menos 6 caracteres.')
        if password != confirm:
            errors.append('Las contraseñas no coinciden.')

        if errors:
            for error in errors:
                flash(error, 'danger')
            return render_template('setup_paso2.html', step=2, username=username, email=email)

        session['setup_admin'] = {
            'username': username,
            'email': email,
            # La cookie de sesión se puede leer: solo guarda el hash.
            'password_hash': generate_password_hash(password)
        }
        return redirect(url_for('setup.paso3'))

    return render_template('setup_paso2.html', step=2)


# ==========================================
# PASO 3: Resumen y finalización
# ==========================================
@setup_bp.route('/paso3', methods=['GET', 'POST'])
def paso3():
    if is_installed():
        return redirect(url_for('auth.login'))

    if 'setup_empresa' not in session or 'setup_admin' not in session:
        return redirect(url_for('setup.paso1'))

    if request.method == 'POST':
        empresa = session['setup_empresa']
        admin = session['setup_admin']

        # Guardar configuración a través del núcleo común (validación + transacción).
        try:
            set_settings({
                'empresa_nombre': empresa['nombre'],
                'empresa_subtitulo': empresa['subtitulo'],
                'color_primario': empresa['color_primario'],
                'color_secundario': empresa['color_secundario'],
                'logo_url': empresa['logo_url'],
                'login_bg_url': empresa['login_bg_url'],
            })
        except SettingValidationError as exc:
            for campo, mensaje in exc.errors.items():
                flash(f'{campo.replace("_", " ").capitalize()}: {mensaje}', 'danger')
            return redirect(url_for('setup.paso1'))

        # Crear usuario admin
        existing = User.query.filter_by(username=admin['username']).first()
        if existing:
            existing.password_hash = admin['password_hash']
            existing.role = 'admin'
            existing.email = admin['email'] or None
        else:
            new_admin = User(
                username=admin['username'],
                email=admin['email'] or None,
                role='admin',
                is_active=True
            )
            new_admin.password_hash = admin['password_hash']
            db.session.add(new_admin)
        db.session.commit()

        # Marcar instalación completada
        set_setting('instalacion_completada', True)

        # Limpiar session
        session.pop('setup_empresa', None)
        session.pop('setup_admin', None)

        flash('✅ Instalación completada con éxito. Ahora puedes iniciar sesión.', 'success')
        return redirect(url_for('auth.login'))

    empresa = session['setup_empresa']
    admin = session['setup_admin']
    return render_template('setup_paso3.html', step=3, empresa=empresa, admin=admin)

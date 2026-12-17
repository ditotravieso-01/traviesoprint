import json
import os
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import login_required, current_user
from app.models import Configuracion, Permiso, Rol, User, db
from app.decorators import permission_required, user_has_perm
from app.permissions import MODULOS, PERMISOS, MODULOS_POR_ID, PERMISOS_IDS, permiso_valido
from .settings import (
    SettingValidationError,
    get_branding_settings,
    get_setting,
    get_setting_definition,
    set_settings,
    validate_settings,
)
from . import updates

configuracion_bp = Blueprint('configuracion', __name__, template_folder='templates')
configuracion_legacy_bp = Blueprint('configuracion_legacy', __name__)

# Módulos que ya exponen una pantalla de ajustes propia. El hub general solo
# enlaza a ellas; los formularios seguirán viviendo dentro de cada módulo.
AJUSTES_MODULOS = {
    'workflow': {
        'endpoint': 'workflow.admin_panel',
        'descripcion': 'Columnas del tablero, permisos de movimiento y notificaciones.',
    },
    'clientes': {
        'endpoint': 'clientes.admin_panel',
        'descripcion': 'Niveles de cliente, columnas visibles, dashboard y favoritos.',
    },
    'inventario': {
        'endpoint': 'inventario.admin_panel',
        'descripcion': 'Catálogo, áreas, ubicaciones, tipos, unidades y atributos.',
    },
    'empleados': {
        'endpoint': 'empleados.admin_empleados',
        'descripcion': 'Empleados, tarifas y parámetros del panel económico.',
    },
}


def _redirect_legacy(endpoint, **values):
    """Redirige las URLs antiguas (/admin/...) a las nuevas (/configuracion/...)."""
    destino = url_for(endpoint, **values)
    if request.query_string:
        destino = f'{destino}?{request.query_string.decode()}'
    # 307 conserva el método HTTP y el cuerpo, útil para formularios POST antiguos.
    return redirect(destino, code=307)


def _contexto_roles(selected_id=None):
    roles = Rol.opciones()
    permisos_por_rol = {r.nombre: set() for r in roles}
    for p in Permiso.query.all():
        if p.rol in permisos_por_rol:
            permisos_por_rol[p.rol].add(f'{p.modulo}:{p.permiso}')
    for r in roles:
        if r.nombre == 'admin':
            permisos_por_rol[r.nombre] = {
                f'{m["id"]}:{p}' for m in MODULOS for p in PERMISOS_IDS
            }

    selected = None
    if selected_id:
        selected = db.session.get(Rol, selected_id)
    if not selected:
        selected = Rol.query.filter_by(nombre='operario').first() or next(
            (r for r in roles if r.nombre != 'admin'), roles[0] if roles else None
        )

    usuarios_por_rol = {r.nombre: r.usuarios_count() for r in roles}
    return {
        'roles': roles,
        'permisos_por_rol': permisos_por_rol,
        'usuarios_por_rol': usuarios_por_rol,
        'selected_role': selected,
        'selected_perms': permisos_por_rol.get(selected.nombre, set()) if selected else set(),
    }


def _renombrar_rol_en_workflow(viejo, nuevo):
    """Actualiza las referencias al rol dentro de la configuración de workflow."""
    entry = Configuracion.query.filter_by(clave='workflow_config').first()
    if not entry:
        return
    try:
        data = json.loads(entry.valor)
    except Exception:
        return
    if not isinstance(data, dict):
        return
    permisos = data.get('permisos_mover')
    if isinstance(permisos, dict) and viejo in permisos:
        permisos[nuevo] = permisos.pop(viejo)
    notif = data.get('movimiento_notificaciones')
    if isinstance(notif, dict):
        for clave, roles in list(notif.items()):
            if isinstance(roles, list) and viejo in roles:
                notif[clave] = [nuevo if r == viejo else r for r in roles]
    entry.valor = json.dumps(data)


def _eliminar_rol_de_workflow(nombre):
    entry = Configuracion.query.filter_by(clave='workflow_config').first()
    if not entry:
        return
    try:
        data = json.loads(entry.valor)
    except Exception:
        return
    if not isinstance(data, dict):
        return
    permisos = data.get('permisos_mover')
    if isinstance(permisos, dict):
        permisos.pop(nombre, None)
    notif = data.get('movimiento_notificaciones')
    if isinstance(notif, dict):
        for clave, roles in list(notif.items()):
            if isinstance(roles, list):
                notif[clave] = [r for r in roles if r != nombre]
    entry.valor = json.dumps(data)


# ============================================================
# CONFIGURACIÓN (APARIENCIA + ROLES Y PERMISOS)
# ============================================================
@configuracion_bp.route('/configuracion', methods=['GET'])
@login_required
@permission_required('configuracion', 'view')
def index():
    branding = get_branding_settings()
    es_admin = current_user.role == 'admin'

    tabs_validas = ['general', 'apariencia', 'roles', 'modulos']
    if es_admin:
        tabs_validas.append('actualizaciones')
    tab = request.args.get('tab', 'general')
    if tab not in tabs_validas:
        tab = 'general'
    selected_id = request.args.get('rol', type=int)

    ctx = {
        **branding,
        'modulos': MODULOS,
        'ajustes_modulos': AJUSTES_MODULOS,
        'roles_count': Rol.query.count(),
        'permisos_acciones': PERMISOS,
        'tab': tab,
        'es_admin': es_admin,
        'puede_editar': user_has_perm('configuracion', 'edit'),
    }
    if tab == 'roles':
        ctx.update(_contexto_roles(selected_id))
    elif tab == 'actualizaciones':
        canal = updates.normalizar_canal(get_setting('actualizacion_canal'))
        ctx.update({
            'actualizacion_canal': canal,
            'actualizaciones': updates.comprobar_actualizaciones(canal),
            'log_actualizaciones': updates.leer_log(),
            'canales': updates.RAMA_POR_CANAL,
            'etiquetas_canal': updates.ETIQUETAS_CANAL,
        })
    return render_template('configuracion/index.html', **ctx)


@configuracion_bp.route('/configuracion', methods=['POST'])
@login_required
@permission_required('configuracion', 'edit')
def guardar_configuracion():
    destino_tab = 'general' if request.form.get('origen') == 'general' else 'apariencia'
    valores = {}
    for clave in ('empresa_nombre', 'empresa_subtitulo', 'color_primario', 'color_secundario'):
        if clave in request.form:
            valores[clave] = request.form.get(clave, '')

    _, errores = validate_settings(valores)
    if errores:
        for clave, mensaje in errores.items():
            definicion = get_setting_definition(clave)
            etiqueta = definicion.label if definicion else clave
            flash(f'{etiqueta}: {mensaje}', 'danger')
        return redirect(url_for('configuracion.index', tab=destino_tab))

    # Logo
    if 'logo' in request.files:
        file = request.files['logo']
        if file and file.filename:
            logo_path = os.path.join(current_app.config['UPLOAD_FOLDER'], 'logo.png')
            file.save(logo_path)
            valores['logo_url'] = 'uploads/logo.png'

    # Fondo login
    if 'login_bg' in request.files:
        file = request.files['login_bg']
        if file and file.filename:
            bg_path = os.path.join(current_app.config['UPLOAD_FOLDER'], 'login_bg.jpg')
            file.save(bg_path)
            valores['login_bg_url'] = 'uploads/login_bg.jpg'

    # Favicon
    if 'favicon' in request.files:
        file = request.files['favicon']
        if file and file.filename:
            ext = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else 'ico'
            favicon_path = os.path.join(current_app.config['UPLOAD_FOLDER'], f'favicon.{ext}')
            file.save(favicon_path)
            valores['favicon_url'] = f'uploads/favicon.{ext}'

    try:
        set_settings(valores)
    except SettingValidationError as exc:
        for clave, mensaje in exc.errors.items():
            definicion = get_setting_definition(clave)
            etiqueta = definicion.label if definicion else clave
            flash(f'{etiqueta}: {mensaje}', 'danger')
        return redirect(url_for('configuracion.index', tab=destino_tab))

    flash('Configuración actualizada correctamente.', 'success')
    return redirect(url_for('configuracion.index', tab=destino_tab))


# ============================================================
# GESTIÓN DE ROLES
# ============================================================
@configuracion_bp.route('/configuracion/roles/crear', methods=['POST'])
@login_required
@permission_required('configuracion', 'edit')
def crear_rol():
    nombre = (request.form.get('nombre') or '').strip().lower()
    etiqueta = (request.form.get('etiqueta') or '').strip()
    descripcion = (request.form.get('descripcion') or '').strip()
    copiar_de = (request.form.get('copiar_de') or '').strip()

    if not Rol.validar_nombre(nombre):
        flash('Nombre de rol no válido. Usa minúsculas, números, guion o guion bajo (2 a 20 caracteres, empezando por letra).', 'danger')
        return redirect(url_for('configuracion.index', tab='roles'))
    if Rol.query.filter_by(nombre=nombre).first():
        flash(f'Ya existe un rol con el nombre "{nombre}".', 'danger')
        return redirect(url_for('configuracion.index', tab='roles'))

    rol = Rol(
        nombre=nombre,
        etiqueta=(etiqueta or nombre.replace('_', ' ').replace('-', ' ').title())[:60],
        descripcion=(descripcion or None),
        es_sistema=False,
    )
    db.session.add(rol)
    db.session.flush()

    origen = Rol.query.filter_by(nombre=copiar_de).first() if copiar_de else None
    if origen:
        if origen.nombre == 'admin':
            for m in MODULOS:
                for p in PERMISOS_IDS:
                    db.session.add(Permiso(rol=rol.nombre, modulo=m['id'], permiso=p))
        else:
            for p in Permiso.query.filter_by(rol=origen.nombre).all():
                if permiso_valido(p.modulo, p.permiso):
                    db.session.add(Permiso(rol=rol.nombre, modulo=p.modulo, permiso=p.permiso))

    db.session.commit()
    flash(f'Rol "{rol.etiqueta}" creado correctamente. Ahora puedes ajustar sus permisos.', 'success')
    return redirect(url_for('configuracion.index', tab='roles', rol=rol.id))


@configuracion_bp.route('/configuracion/roles/<int:rol_id>/editar', methods=['POST'])
@login_required
@permission_required('configuracion', 'edit')
def editar_rol(rol_id):
    rol = Rol.query.get_or_404(rol_id)
    if rol.nombre == 'admin':
        flash('El rol Administrador es protegido y no se puede modificar.', 'warning')
        return redirect(url_for('configuracion.index', tab='roles', rol=rol.id))

    etiqueta = (request.form.get('etiqueta') or '').strip()
    descripcion = (request.form.get('descripcion') or '').strip()
    nuevo_nombre = (request.form.get('nombre') or '').strip().lower()

    if not etiqueta:
        flash('La etiqueta del rol es obligatoria.', 'danger')
        return redirect(url_for('configuracion.index', tab='roles', rol=rol.id))
    if len(etiqueta) > 60:
        etiqueta = etiqueta[:60]

    viejo_nombre = rol.nombre
    if not rol.es_sistema and nuevo_nombre and nuevo_nombre != viejo_nombre:
        if not Rol.validar_nombre(nuevo_nombre):
            flash('Nombre de rol no válido. Usa minúsculas, números, guion o guion bajo (2 a 20 caracteres, empezando por letra).', 'danger')
            return redirect(url_for('configuracion.index', tab='roles', rol=rol.id))
        if Rol.query.filter_by(nombre=nuevo_nombre).first():
            flash(f'Ya existe un rol con el nombre "{nuevo_nombre}".', 'danger')
            return redirect(url_for('configuracion.index', tab='roles', rol=rol.id))

        Permiso.query.filter_by(rol=viejo_nombre).update({'rol': nuevo_nombre})
        User.query.filter_by(role=viejo_nombre).update({'role': nuevo_nombre})
        _renombrar_rol_en_workflow(viejo_nombre, nuevo_nombre)
        rol.nombre = nuevo_nombre

    rol.etiqueta = etiqueta
    rol.descripcion = descripcion or None
    db.session.commit()
    flash('Rol actualizado correctamente.', 'success')
    return redirect(url_for('configuracion.index', tab='roles', rol=rol.id))


@configuracion_bp.route('/configuracion/roles/<int:rol_id>/permisos', methods=['POST'])
@login_required
@permission_required('configuracion', 'edit')
def guardar_permisos_rol(rol_id):
    rol = Rol.query.get_or_404(rol_id)
    if rol.nombre == 'admin':
        flash('El rol Administrador tiene todos los permisos de forma inherente y no se pueden editar.', 'warning')
        return redirect(url_for('configuracion.index', tab='roles', rol=rol.id))

    seleccionados = set()
    for raw in request.form.getlist('permisos'):
        if ':' not in raw:
            continue
        modulo, permiso = raw.split(':', 1)
        if permiso_valido(modulo, permiso):
            seleccionados.add((modulo, permiso))

    # Editar implica poder ver
    for modulo, permiso in list(seleccionados):
        if permiso == 'edit':
            seleccionados.add((modulo, 'view'))
        if modulo not in MODULOS_POR_ID:
            seleccionados.discard((modulo, permiso))

    if current_user.role == rol.nombre and ('configuracion', 'edit') not in seleccionados:
        flash('No puedes quitarte a ti mismo el permiso de editar Configuración; otro administrador debe hacerlo.', 'danger')
        return redirect(url_for('configuracion.index', tab='roles', rol=rol.id))

    Permiso.reemplazar_permisos(rol.nombre, seleccionados)
    db.session.commit()
    flash(f'Permisos de "{rol.etiqueta}" guardados correctamente.', 'success')
    return redirect(url_for('configuracion.index', tab='roles', rol=rol.id))


@configuracion_bp.route('/configuracion/roles/<int:rol_id>/eliminar', methods=['POST'])
@login_required
@permission_required('configuracion', 'edit')
def eliminar_rol(rol_id):
    rol = Rol.query.get_or_404(rol_id)
    if rol.es_sistema:
        flash('Los roles de sistema no se pueden eliminar.', 'warning')
        return redirect(url_for('configuracion.index', tab='roles', rol=rol.id))

    asignados = rol.usuarios_count()
    if asignados > 0:
        flash(f'No se puede eliminar el rol "{rol.etiqueta}" porque tiene {asignados} usuario(s) asignado(s). Reasígnalos primero.', 'warning')
        return redirect(url_for('configuracion.index', tab='roles', rol=rol.id))

    nombre = rol.nombre
    etiqueta = rol.etiqueta
    Permiso.query.filter_by(rol=nombre).delete()
    _eliminar_rol_de_workflow(nombre)
    db.session.delete(rol)
    db.session.commit()
    flash(f'Rol "{etiqueta}" eliminado correctamente.', 'success')
    return redirect(url_for('configuracion.index', tab='roles'))


# ============================================================
# ACTUALIZACIONES (solo rol administrador)
# ============================================================
@configuracion_bp.route('/configuracion/actualizaciones/canal', methods=['POST'])
@login_required
@permission_required('configuracion', 'edit')
def guardar_canal_actualizacion():
    if current_user.role != 'admin':
        flash('Solo el administrador puede configurar las actualizaciones.', 'danger')
        return redirect(url_for('configuracion.index', tab='general'))

    canal = updates.normalizar_canal(request.form.get('actualizacion_canal'))
    try:
        set_settings({'actualizacion_canal': canal})
    except SettingValidationError as exc:
        flash('No se pudo guardar el canal de actualizaciones.', 'danger')
    else:
        flash(f'Canal de actualizaciones guardado: {updates.ETIQUETAS_CANAL[canal]}.', 'success')
    return redirect(url_for('configuracion.index', tab='actualizaciones'))


@configuracion_bp.route('/configuracion/actualizaciones/aplicar', methods=['POST'])
@login_required
@permission_required('configuracion', 'edit')
def aplicar_actualizacion():
    if current_user.role != 'admin':
        flash('Solo el administrador puede aplicar actualizaciones.', 'danger')
        return redirect(url_for('configuracion.index', tab='general'))

    canal = updates.normalizar_canal(get_setting('actualizacion_canal'))
    try:
        updates.aplicar_actualizacion(canal)
    except updates.UpdateError as exc:
        flash(f'No se pudo actualizar: {exc}', 'danger')
        return redirect(url_for('configuracion.index', tab='actualizaciones'))

    recargando = updates.programar_recarga_gunicorn()
    etiqueta = updates.ETIQUETAS_CANAL[canal]
    if recargando:
        flash(
            f'Actualización a {etiqueta} completada. Gunicorn se recargará en unos '
            'segundos; recarga la página para ver la nueva versión.',
            'success',
        )
    else:
        flash(
            f'Actualización a {etiqueta} completada. Reinicia el servidor '
            'Flask/Gunicorn para aplicar los cambios.',
            'success',
        )
    return redirect(url_for('configuracion.index', tab='actualizaciones'))


# ============================================================
# COMPATIBILIDAD CON URLs ANTIGUAS (/admin/...)
# ============================================================
@configuracion_legacy_bp.route('/admin/configuracion', methods=['GET', 'POST'])
def index():
    return _redirect_legacy('configuracion.index')


@configuracion_legacy_bp.route('/admin/roles/crear', methods=['POST'])
def crear_rol():
    return _redirect_legacy('configuracion.crear_rol')


@configuracion_legacy_bp.route('/admin/roles/<int:rol_id>/editar', methods=['POST'])
def editar_rol(rol_id):
    return _redirect_legacy('configuracion.editar_rol', rol_id=rol_id)


@configuracion_legacy_bp.route('/admin/roles/<int:rol_id>/permisos', methods=['POST'])
def guardar_permisos_rol(rol_id):
    return _redirect_legacy('configuracion.guardar_permisos_rol', rol_id=rol_id)


@configuracion_legacy_bp.route('/admin/roles/<int:rol_id>/eliminar', methods=['POST'])
def eliminar_rol(rol_id):
    return _redirect_legacy('configuracion.eliminar_rol', rol_id=rol_id)

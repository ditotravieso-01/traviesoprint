from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app, session, abort
from flask_login import login_required, current_user
from app.models import Rol
from app.decorators import permission_required, user_has_perm
from app.permissions import MODULOS, MODULOS_POR_ID, PERMISOS
from .settings import (
    SettingValidationError,
    APARIENCIA_KEYS,
    GENERAL_KEYS,
    MODULOS_NO_DESACTIVABLES,
    get_branding_settings,
    get_default_settings,
    get_module_states,
    get_setting,
    get_setting_definition,
    module_state_key,
    set_setting,
    set_settings,
    validate_settings,
)
from . import roles_service, updates, uploads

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


def _guardar_estado_formulario(errores, valores):
    """Guarda errores y valores para mostrarlos tras el redirect (patrón PRG)."""
    session['cfg_form_errors'] = errores
    session['cfg_form_values'] = valores


def _guardar_estado_rol(modal, rol_id, valores, errores):
    """Guarda el estado de un modal de rol con errores para reabrirlo."""
    session['cfg_role_state'] = {
        'modal': modal,
        'rol_id': rol_id,
        'valores': valores,
        'errores': errores,
    }


# ============================================================
# CONFIGURACIÓN (APARIENCIA + ROLES Y PERMISOS)
# ============================================================
@configuracion_bp.route('/configuracion', methods=['GET'])
@login_required
@permission_required('configuracion', 'view')
def index():
    branding = get_branding_settings()
    es_admin = current_user.role == 'admin'
    errores = session.pop('cfg_form_errors', {}) or {}
    valores_form = session.pop('cfg_form_values', {}) or {}
    role_state = session.pop('cfg_role_state', None)

    tabs_validas = ['general', 'apariencia', 'roles', 'modulos']
    if es_admin:
        tabs_validas.append('actualizaciones')
    tab = request.args.get('tab', 'general')
    if tab not in tabs_validas:
        tab = 'general'
    selected_id = request.args.get('rol', type=int)

    modulos_visibles = [m for m in MODULOS if m['id'] != 'configuracion']
    modulos_estado = get_module_states()
    modulos_activos = sum(1 for m in modulos_visibles if modulos_estado.get(m['id'], True))

    ctx = {
        **branding,
        'modulos': MODULOS,
        'modulos_estado': modulos_estado,
        'modulos_no_desactivables': MODULOS_NO_DESACTIVABLES,
        'modulos_total': len(modulos_visibles),
        'modulos_activos': modulos_activos,
        'modulos_inactivos': len(modulos_visibles) - modulos_activos,
        'modulos_con_ajustes': sum(1 for m in modulos_visibles if m['id'] in AJUSTES_MODULOS),
        'ajustes_modulos': AJUSTES_MODULOS,
        'roles_count': Rol.query.count(),
        'permisos_acciones': PERMISOS,
        'tab': tab,
        'es_admin': es_admin,
        'puede_editar': user_has_perm('configuracion', 'edit'),
        'errores': errores,
        'valores_form': valores_form,
        'role_state': role_state,
    }
    if tab == 'roles':
        ctx.update(roles_service.contexto_roles(selected_id))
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
    for clave in ('empresa_nombre', 'empresa_subtitulo', 'color_primario', 'color_secundario', 'login_bg_estilo'):
        if clave in request.form:
            valores[clave] = request.form.get(clave, '')

    valores_form = dict(valores)
    _, errores = validate_settings(valores)

    # Preparar y validar las imágenes antes de guardar nada en disco o BD.
    preparados = []
    for campo in ('logo', 'login_bg', 'favicon'):
        file = request.files.get(campo)
        if file and file.filename:
            try:
                preparados.append(uploads.preparar_upload(campo, file))
            except uploads.UploadError as exc:
                errores[campo] = str(exc)

    if errores:
        _guardar_estado_formulario(errores, valores_form)
        cantidad = len(errores)
        if cantidad == 1:
            flash('No se guardaron los cambios. Revisa el campo marcado.', 'danger')
        else:
            flash(f'No se guardaron los cambios. Revisa los {cantidad} campos marcados.', 'danger')
        return redirect(url_for('configuracion.index', tab=destino_tab))

    for preparado in preparados:
        try:
            valores[preparado.setting_key] = uploads.guardar_upload(
                preparado, current_app.config['UPLOAD_FOLDER']
            )
        except OSError:
            current_app.logger.exception('No se pudo guardar la imagen %s', preparado.campo)
            _guardar_estado_formulario(
                {preparado.campo: 'No se pudo guardar la imagen en el servidor.'},
                valores_form,
            )
            flash('No se guardaron los cambios. No se pudo escribir la imagen.', 'danger')
            return redirect(url_for('configuracion.index', tab=destino_tab))

    try:
        set_settings(valores)
    except SettingValidationError as exc:
        _guardar_estado_formulario(exc.errors, valores_form)
        for clave, mensaje in exc.errors.items():
            definicion = get_setting_definition(clave)
            etiqueta = definicion.label if definicion else clave
            flash(f'{etiqueta}: {mensaje}', 'danger')
        return redirect(url_for('configuracion.index', tab=destino_tab))

    flash('Configuración actualizada correctamente.', 'success')
    return redirect(url_for('configuracion.index', tab=destino_tab))


@configuracion_bp.route('/configuracion/restaurar', methods=['POST'])
@login_required
@permission_required('configuracion', 'edit')
def restaurar_defaults():
    origen = 'general' if request.form.get('origen') == 'general' else 'apariencia'
    claves = GENERAL_KEYS if origen == 'general' else APARIENCIA_KEYS
    try:
        set_settings(get_default_settings(claves))
    except SettingValidationError:
        flash('No se pudieron restaurar los valores por defecto.', 'danger')
        return redirect(url_for('configuracion.index', tab=origen))

    etiqueta = 'identidad' if origen == 'general' else 'apariencia'
    flash(f'Valores por defecto de {etiqueta} restaurados.', 'success')
    return redirect(url_for('configuracion.index', tab=origen))


# ============================================================
# ACTIVACIÓN / DESACTIVACIÓN DE MÓDULOS
# ============================================================
@configuracion_bp.route('/configuracion/modulos/<modulo_id>/estado', methods=['POST'])
@login_required
@permission_required('configuracion', 'edit')
def cambiar_estado_modulo(modulo_id):
    modulo = MODULOS_POR_ID.get(modulo_id)
    if modulo is None or modulo_id in MODULOS_NO_DESACTIVABLES:
        abort(404)

    activo = (request.form.get('activo') or '').strip().lower() in ('1', 'true', 'on', 'si', 'sí')
    try:
        set_setting(module_state_key(modulo_id), activo)
    except SettingValidationError:
        flash('No se pudo cambiar el estado del módulo.', 'danger')
        return redirect(url_for('configuracion.index', tab='modulos'))

    if activo:
        flash(f'Módulo "{modulo["nombre"]}" activado correctamente.', 'success')
    else:
        flash(
            f'Módulo "{modulo["nombre"]}" desactivado. Ya no aparece en el menú '
            'ni es accesible hasta que lo vuelvas a activar.',
            'success',
        )
    return redirect(url_for('configuracion.index', tab='modulos'))


# ============================================================
# GESTIÓN DE ROLES
# ============================================================
@configuracion_bp.route('/configuracion/roles/crear', methods=['POST'])
@login_required
@permission_required('configuracion', 'edit')
def crear_rol():
    datos = {
        'nombre': (request.form.get('nombre') or '').strip(),
        'etiqueta': (request.form.get('etiqueta') or '').strip(),
        'descripcion': (request.form.get('descripcion') or '').strip(),
        'copiar_de': (request.form.get('copiar_de') or '').strip(),
    }
    try:
        rol = roles_service.crear_rol(**datos)
    except roles_service.RoleServiceError as exc:
        _guardar_estado_rol('crear', None, datos, exc.errores)
        flash(exc.mensaje, exc.categoria)
        return redirect(url_for('configuracion.index', tab='roles'))

    flash(f'Rol "{rol.etiqueta}" creado correctamente. Ahora puedes ajustar sus permisos.', 'success')
    return redirect(url_for('configuracion.index', tab='roles', rol=rol.id))


@configuracion_bp.route('/configuracion/roles/<int:rol_id>/editar', methods=['POST'])
@login_required
@permission_required('configuracion', 'edit')
def editar_rol(rol_id):
    rol = Rol.query.get_or_404(rol_id)
    datos = {
        'etiqueta': (request.form.get('etiqueta') or '').strip(),
        'descripcion': (request.form.get('descripcion') or '').strip(),
        'nuevo_nombre': (request.form.get('nombre') or '').strip().lower(),
    }
    try:
        roles_service.actualizar_rol(rol, **datos)
    except roles_service.RoleServiceError as exc:
        if exc.errores:
            _guardar_estado_rol('editar', rol.id, datos, exc.errores)
        flash(exc.mensaje, exc.categoria)
        return redirect(url_for('configuracion.index', tab='roles', rol=rol.id))

    flash('Rol actualizado correctamente.', 'success')
    return redirect(url_for('configuracion.index', tab='roles', rol=rol.id))


@configuracion_bp.route('/configuracion/roles/<int:rol_id>/permisos', methods=['POST'])
@login_required
@permission_required('configuracion', 'edit')
def guardar_permisos_rol(rol_id):
    rol = Rol.query.get_or_404(rol_id)
    if current_user.role != 'admin':
        flash('Solo el administrador puede cambiar los permisos de los roles.', 'danger')
        return redirect(url_for('configuracion.index', tab='roles', rol=rol.id))
    try:
        roles_service.guardar_permisos_rol(rol, request.form.getlist('permisos'), current_user)
    except roles_service.RoleServiceError as exc:
        flash(exc.mensaje, exc.categoria)
        return redirect(url_for('configuracion.index', tab='roles', rol=rol.id))

    flash(f'Permisos de "{rol.etiqueta}" guardados correctamente.', 'success')
    return redirect(url_for('configuracion.index', tab='roles', rol=rol.id))


@configuracion_bp.route('/configuracion/roles/<int:rol_id>/eliminar', methods=['POST'])
@login_required
@permission_required('configuracion', 'edit')
def eliminar_rol(rol_id):
    rol = Rol.query.get_or_404(rol_id)
    try:
        etiqueta = roles_service.eliminar_rol(rol)
    except roles_service.RoleServiceError as exc:
        flash(exc.mensaje, exc.categoria)
        return redirect(url_for('configuracion.index', tab='roles', rol=rol.id))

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
    estado = updates.comprobar_actualizaciones(canal, fetch=False)
    if estado.get('disponible') and not estado.get('actualizacion_disponible'):
        flash('No hay nada que actualizar: la instalación no va por detrás del repositorio.', 'info')
        return redirect(url_for('configuracion.index', tab='actualizaciones'))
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

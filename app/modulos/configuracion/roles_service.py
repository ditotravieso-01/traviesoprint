"""Servicio de roles, permisos y cascadas de renombrado/eliminación."""

from __future__ import annotations

import logging

from app.models import Permiso, Rol, User, db
from app.permissions import MODULOS, MODULOS_POR_ID, PERMISOS_IDS, permiso_valido
from .settings import get_json_setting, set_setting

logger = logging.getLogger(__name__)


class RoleServiceError(Exception):
    """Error de negocio del servicio de roles con mensaje y errores por campo."""

    def __init__(self, mensaje: str, *, errores: dict[str, str] | None = None, categoria: str = 'danger'):
        self.mensaje = mensaje
        self.errores = dict(errores or {})
        self.categoria = categoria
        super().__init__(mensaje)


MENSAJE_NOMBRE_INVALIDO = (
    'Nombre de rol no válido. Usa minúsculas, números, guion o guion bajo '
    '(2 a 20 caracteres, empezando por letra).'
)
MENSAJE_NOMBRE_DUPLICADO = 'Ya existe un rol con el nombre "{nombre}".'


def contexto_roles(selected_id=None):
    """Contexto necesario para pintar la pestaña de roles y permisos."""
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

    selected = db.session.get(Rol, selected_id) if selected_id else None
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


def _cargar_workflow_config():
    data = get_json_setting('workflow_config', None)
    if not isinstance(data, dict):
        return None
    return data


def _guardar_workflow_config(data: dict) -> None:
    """Guarda la configuración de Workflow en la transacción actual."""
    set_setting('workflow_config', data, commit=False)


def _renombrar_rol_en_workflow(viejo: str, nuevo: str) -> None:
    """Actualiza las referencias al rol dentro de la configuración de workflow."""
    data = _cargar_workflow_config()
    if data is None:
        return
    permisos = data.get('permisos_mover')
    if isinstance(permisos, dict) and viejo in permisos:
        permisos[nuevo] = permisos.pop(viejo)
    notif = data.get('movimiento_notificaciones')
    if isinstance(notif, dict):
        for clave, roles in list(notif.items()):
            if isinstance(roles, list) and viejo in roles:
                notif[clave] = [nuevo if r == viejo else r for r in roles]
    _guardar_workflow_config(data)


def _eliminar_rol_de_workflow(nombre: str) -> None:
    """Quita las referencias al rol eliminado de la configuración de workflow."""
    data = _cargar_workflow_config()
    if data is None:
        return
    permisos = data.get('permisos_mover')
    if isinstance(permisos, dict):
        permisos.pop(nombre, None)
    notif = data.get('movimiento_notificaciones')
    if isinstance(notif, dict):
        for clave, roles in list(notif.items()):
            if isinstance(roles, list):
                notif[clave] = [r for r in roles if r != nombre]
    _guardar_workflow_config(data)

def _commit_o_error(mensaje: str):
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        logger.exception('Error al guardar roles o permisos')
        raise RoleServiceError(mensaje, categoria='danger')


def crear_rol(
    nombre: str,
    etiqueta: str = '',
    descripcion: str = '',
    copiar_de: str = '',
) -> Rol:
    """Crea un rol personalizado validando los datos y copiando permisos opcionales."""
    nombre = (nombre or '').strip().lower()
    etiqueta = (etiqueta or '').strip()
    descripcion = (descripcion or '').strip()
    copiar_de = (copiar_de or '').strip()

    errores: dict[str, str] = {}
    if not Rol.validar_nombre(nombre):
        errores['nombre'] = MENSAJE_NOMBRE_INVALIDO
    elif Rol.query.filter_by(nombre=nombre).first():
        errores['nombre'] = MENSAJE_NOMBRE_DUPLICADO.format(nombre=nombre)
    if len(etiqueta) > 60:
        errores['etiqueta'] = 'No puede superar 60 caracteres.'
    if len(descripcion) > 255:
        errores['descripcion'] = 'No puede superar 255 caracteres.'

    origen = None
    if copiar_de:
        origen = Rol.query.filter_by(nombre=copiar_de).first()
        if not origen:
            errores['copiar_de'] = 'El rol de origen seleccionado no existe.'

    if errores:
        raise RoleServiceError('Revisa los datos del rol.', errores=errores)

    rol = Rol(
        nombre=nombre,
        etiqueta=(etiqueta or nombre.replace('_', ' ').replace('-', ' ').title())[:60],
        descripcion=(descripcion or None),
        es_sistema=False,
    )
    db.session.add(rol)
    try:
        db.session.flush()
        if origen:
            if origen.nombre == 'admin':
                for m in MODULOS:
                    for p in PERMISOS_IDS:
                        db.session.add(Permiso(rol=rol.nombre, modulo=m['id'], permiso=p))
            else:
                for p in Permiso.query.filter_by(rol=origen.nombre).all():
                    if permiso_valido(p.modulo, p.permiso):
                        db.session.add(Permiso(rol=rol.nombre, modulo=p.modulo, permiso=p.permiso))
    except Exception:
        db.session.rollback()
        logger.exception('Error al guardar roles o permisos')
        raise RoleServiceError('No se pudo crear el rol.', categoria='danger')

    _commit_o_error('No se pudo crear el rol.')
    return rol


def actualizar_rol(rol: Rol, etiqueta: str, descripcion: str, nuevo_nombre: str = '') -> Rol:
    """Actualiza etiqueta/descripción y, para roles personalizados, renombra con cascadas."""
    if rol.nombre == 'admin':
        raise RoleServiceError(
            'El rol Administrador es protegido y no se puede modificar.',
            categoria='warning',
        )

    etiqueta = (etiqueta or '').strip()
    descripcion = (descripcion or '').strip()
    nuevo_nombre = (nuevo_nombre or '').strip().lower()

    errores: dict[str, str] = {}
    if not etiqueta:
        errores['etiqueta'] = 'La etiqueta del rol es obligatoria.'
    elif len(etiqueta) > 60:
        errores['etiqueta'] = 'No puede superar 60 caracteres.'
    if len(descripcion) > 255:
        errores['descripcion'] = 'No puede superar 255 caracteres.'

    viejo_nombre = rol.nombre
    renombrar = not rol.es_sistema and nuevo_nombre and nuevo_nombre != viejo_nombre
    if renombrar:
        if not Rol.validar_nombre(nuevo_nombre):
            errores['nombre'] = MENSAJE_NOMBRE_INVALIDO
        elif Rol.query.filter_by(nombre=nuevo_nombre).first():
            errores['nombre'] = MENSAJE_NOMBRE_DUPLICADO.format(nombre=nuevo_nombre)

    if errores:
        raise RoleServiceError('Revisa los datos del rol.', errores=errores)

    try:
        if renombrar:
            Permiso.query.filter_by(rol=viejo_nombre).update({'rol': nuevo_nombre})
            User.query.filter_by(role=viejo_nombre).update({'role': nuevo_nombre})
            _renombrar_rol_en_workflow(viejo_nombre, nuevo_nombre)
            rol.nombre = nuevo_nombre
        rol.etiqueta = etiqueta
        rol.descripcion = descripcion or None
    except Exception:
        db.session.rollback()
        logger.exception('Error al guardar roles o permisos')
        raise RoleServiceError('No se pudo actualizar el rol.', categoria='danger')

    _commit_o_error('No se pudo actualizar el rol.')
    return rol


def guardar_permisos_rol(rol: Rol, permisos_raw, usuario_actual) -> set[tuple[str, str]]:
    """Valida y sustituye los permisos de un rol."""
    if rol.nombre == 'admin':
        raise RoleServiceError(
            'El rol Administrador tiene todos los permisos de forma inherente y no se pueden editar.',
            categoria='warning',
        )

    seleccionados: set[tuple[str, str]] = set()
    for raw in permisos_raw or []:
        if not isinstance(raw, str) or ':' not in raw:
            continue
        modulo, permiso = raw.split(':', 1)
        if permiso_valido(modulo, permiso):
            seleccionados.add((modulo, permiso))

    # «Gestionar» implica poder ver; los módulos inexistentes se descartan.
    for modulo, permiso in list(seleccionados):
        if modulo not in MODULOS_POR_ID:
            seleccionados.discard((modulo, permiso))
        elif permiso == 'edit':
            seleccionados.add((modulo, 'view'))

    if usuario_actual.role == rol.nombre and ('configuracion', 'edit') not in seleccionados:
        raise RoleServiceError(
            'No puedes quitarte a ti mismo el permiso «Gestionar» en Configuración; '
            'otro administrador debe hacerlo.',
            categoria='danger',
        )

    try:
        Permiso.reemplazar_permisos(rol.nombre, seleccionados)
    except Exception:
        db.session.rollback()
        logger.exception('Error al guardar roles o permisos')
        raise RoleServiceError('No se pudieron guardar los permisos.', categoria='danger')

    _commit_o_error('No se pudieron guardar los permisos.')
    return seleccionados


def eliminar_rol(rol: Rol) -> str:
    """Elimina un rol personalizado sin usuarios asignados y limpia sus cascadas."""
    if rol.es_sistema:
        raise RoleServiceError(
            'Los roles de sistema no se pueden eliminar.',
            categoria='warning',
        )

    asignados = rol.usuarios_count()
    if asignados > 0:
        raise RoleServiceError(
            f'No se puede eliminar el rol "{rol.etiqueta}" porque tiene {asignados} '
            'usuario(s) asignado(s). Reasígnalos primero.',
            categoria='warning',
        )

    nombre = rol.nombre
    etiqueta = rol.etiqueta
    try:
        Permiso.query.filter_by(rol=nombre).delete()
        _eliminar_rol_de_workflow(nombre)
        db.session.delete(rol)
    except Exception:
        db.session.rollback()
        logger.exception('Error al guardar roles o permisos')
        raise RoleServiceError('No se pudo eliminar el rol.', categoria='danger')

    _commit_o_error('No se pudo eliminar el rol.')
    return etiqueta

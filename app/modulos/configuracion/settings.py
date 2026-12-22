"""Núcleo de ajustes compartido de TraviesoPrint.

Este módulo es la puerta de entrada común para leer y guardar ajustes de la
aplicación en la tabla ``configuracion``. Cada ajuste se declara una sola vez
en el registro ``SETTINGS`` con su tipo, valor por defecto y validaciones.

Reglas principales:
- ``get_setting(clave)`` devuelve el valor ya convertido a su tipo Python.
- ``set_settings({...})`` valida todo antes de tocar la BD y guarda en una
  única transacción (commit atómico).
- Las claves actuales se mantienen sin renombrar para conservar compatibilidad
  con los datos y módulos existentes.
- Los ajustes no registrados pueden seguir leyéndose como texto mediante
  ``get_setting(clave, default)``, pero para escribirlos con el núcleo deben
  registrarse primero.
- La caché es por petición HTTP: se carga toda la tabla una sola vez por
  request y se invalida al guardar. Así los cambios se ven inmediatamente en
  la siguiente petición sin depender de procesos externos.
"""

from __future__ import annotations

import copy
import json
import math
import re
from dataclasses import dataclass
from typing import Any, Mapping

from flask import g, has_request_context

from app.models import Configuracion, db


class SettingValidationError(ValueError):
    """Error de validación con el detalle por clave."""

    def __init__(self, errors: Mapping[str, str]):
        self.errors = dict(errors)
        detalle = '; '.join(f'{clave}: {mensaje}' for clave, mensaje in self.errors.items())
        super().__init__(detalle or 'Ajuste inválido')


@dataclass(frozen=True)
class SettingDefinition:
    """Definición declarativa de un ajuste editable."""

    key: str
    type: str = 'text'
    default: Any = ''
    label: str = ''
    description: str = ''
    group: str = 'general'
    required: bool = False
    choices: tuple = ()
    min_value: float | None = None
    max_value: float | None = None
    max_length: int | None = None
    pattern: str | None = None
    pattern_message: str = ''


ALLOWED_TYPES = {
    'text',
    'textarea',
    'bool',
    'int',
    'float',
    'color',
    'json',
    'select',
    'image',
}

_COLOR_RE = re.compile(r'^#[0-9a-fA-F]{6}$')
_TRUE_VALUES = {'true', '1', 'on', 'yes', 'si', 'sí'}
_FALSE_VALUES = {'false', '0', 'off', 'no', ''}
_UNSET = object()

# Registro de ajustes conocidos por la aplicación. Las claves actuales se
# conservan tal cual para no romper datos ya guardados.
SETTINGS: dict[str, SettingDefinition] = {}


def register_setting(definition: SettingDefinition | Mapping[str, Any], *, replace: bool = False) -> SettingDefinition:
    """Registra una definición de ajuste en el catálogo central."""
    if isinstance(definition, Mapping):
        definition = SettingDefinition(**definition)
    if not isinstance(definition, SettingDefinition):
        raise TypeError('La definición debe ser SettingDefinition o un mapping.')
    if not definition.key:
        raise ValueError('La definición debe incluir una clave.')
    if definition.type not in ALLOWED_TYPES:
        raise ValueError(f'Tipo de ajuste no soportado: {definition.type}')
    if definition.key in SETTINGS and not replace:
        raise ValueError(f'El ajuste "{definition.key}" ya está registrado.')
    SETTINGS[definition.key] = definition
    return definition


def register_settings(definitions, *, replace: bool = False) -> None:
    """Registra varias definiciones de ajuste."""
    for definition in definitions:
        register_setting(definition, replace=replace)


def get_setting_definition(key: str) -> SettingDefinition | None:
    return SETTINGS.get(key)


def get_setting_definitions(group: str | None = None) -> list[SettingDefinition]:
    definiciones = list(SETTINGS.values())
    if group is not None:
        definiciones = [d for d in definiciones if d.group == group]
    return definiciones


def _get_raw_from_cache(key: str) -> str | None:
    if has_request_context():
        datos = getattr(g, '_traviesoprint_settings_cache', None)
        if datos is None:
            datos = {c.clave: c.valor for c in Configuracion.query.all()}
            g._traviesoprint_settings_cache = datos
        return datos.get(key)
    registro = Configuracion.query.filter_by(clave=key).first()
    return registro.valor if registro else None


def get_setting_updated_at(key: str):
    """Devuelve la fecha de última escritura de un ajuste (o None)."""
    registro = Configuracion.query.filter_by(clave=key).first()
    return registro.updated_at if registro else None


def clear_cache() -> None:
    """Invalida la caché de ajustes de la petición actual."""
    if has_request_context():
        try:
            delattr(g, '_traviesoprint_settings_cache')
        except AttributeError:
            pass


def _deserialize(definicion: SettingDefinition, raw: str | None) -> Any:
    if raw is None:
        return copy.deepcopy(definicion.default)
    if definicion.type == 'bool':
        if isinstance(raw, bool):
            return raw
        return str(raw).strip().lower() in _TRUE_VALUES
    if definicion.type == 'int':
        try:
            return int(str(raw).strip())
        except (TypeError, ValueError):
            return copy.deepcopy(definicion.default)
    if definicion.type == 'float':
        try:
            valor = float(str(raw).strip())
            if math.isnan(valor) or math.isinf(valor):
                return copy.deepcopy(definicion.default)
            return valor
        except (TypeError, ValueError):
            return copy.deepcopy(definicion.default)
    if definicion.type == 'json':
        try:
            return json.loads(raw)
        except (TypeError, ValueError):
            return copy.deepcopy(definicion.default)
    return raw


def _normalize(definicion: SettingDefinition, value: Any) -> Any:
    """Convierte y valida un valor. Lanza ValueError con mensaje en español."""
    if definicion.type in ('text', 'textarea', 'image', 'select'):
        texto = '' if value is None else str(value).strip()
        if definicion.required and not texto:
            raise ValueError('Este campo es obligatorio.')
        if definicion.max_length is not None and len(texto) > definicion.max_length:
            raise ValueError(f'No puede superar {definicion.max_length} caracteres.')
        if definicion.pattern and texto and not re.match(definicion.pattern, texto):
            raise ValueError(definicion.pattern_message or 'El formato no es válido.')
        if definicion.type == 'select' and texto:
            valores = [c[0] if isinstance(c, (tuple, list)) else c for c in definicion.choices]
            if texto not in valores:
                raise ValueError('El valor seleccionado no es válido.')
        return texto

    if definicion.type == 'bool':
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            texto = value.strip().lower()
            if texto in _TRUE_VALUES:
                return True
            if texto in _FALSE_VALUES:
                return False
            raise ValueError('Debe ser verdadero o falso.')
        if isinstance(value, (int, float)) and value in (0, 1):
            return bool(value)
        raise ValueError('Debe ser verdadero o falso.')

    if definicion.type == 'int':
        if isinstance(value, bool):
            raise ValueError('Debe ser un número entero.')
        try:
            if isinstance(value, float) and not value.is_integer():
                raise ValueError
            numero = int(value) if isinstance(value, (int, float)) else int(str(value).strip())
        except (TypeError, ValueError):
            raise ValueError('Debe ser un número entero.')
        _validar_rango(definicion, numero)
        return numero

    if definicion.type == 'float':
        if isinstance(value, bool):
            raise ValueError('Debe ser un número.')
        try:
            numero = float(str(value).strip()) if not isinstance(value, (int, float)) else float(value)
        except (TypeError, ValueError):
            raise ValueError('Debe ser un número.')
        if math.isnan(numero) or math.isinf(numero):
            raise ValueError('Debe ser un número válido.')
        _validar_rango(definicion, numero)
        return numero

    if definicion.type == 'color':
        texto = '' if value is None else str(value).strip().lower()
        if definicion.required and not texto:
            raise ValueError('Este campo es obligatorio.')
        if not _COLOR_RE.match(texto):
            raise ValueError('Usa un color hexadecimal válido, por ejemplo #1c71d8.')
        return texto

    if definicion.type == 'json':
        if isinstance(value, str):
            try:
                return json.loads(value)
            except (TypeError, ValueError):
                raise ValueError('El JSON no es válido.')
        if value is None:
            return copy.deepcopy(definicion.default)
        try:
            json.dumps(value, ensure_ascii=False)
        except (TypeError, ValueError):
            raise ValueError('El valor no se puede guardar como JSON.')
        return copy.deepcopy(value)

    raise ValueError(f'Tipo de ajuste no soportado: {definicion.type}')


def _validar_rango(definicion: SettingDefinition, valor: float) -> None:
    if definicion.min_value is not None and valor < definicion.min_value:
        raise ValueError(f'Debe ser mayor o igual que {definicion.min_value}.')
    if definicion.max_value is not None and valor > definicion.max_value:
        raise ValueError(f'Debe ser menor o igual que {definicion.max_value}.')


def _serialize(definicion: SettingDefinition, value: Any) -> str:
    if definicion.type == 'bool':
        return 'true' if value else 'false'
    if definicion.type == 'json':
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def get_setting(key: str, default: Any = _UNSET) -> Any:
    """Devuelve el valor tipado de un ajuste.

    Si la clave está registrada se convierte al tipo declarado y, si no existe
    en BD, se usa su valor por defecto. Si no está registrada se devuelve el
    texto almacenado (compatibilidad con claves heredadas) o ``default``.
    """
    definicion = SETTINGS.get(key)
    raw = _get_raw_from_cache(key)
    if definicion is not None:
        if raw is None:
            if default is not _UNSET:
                return default
            return copy.deepcopy(definicion.default)
        return _deserialize(definicion, raw)
    if raw is None:
        return None if default is _UNSET else default
    return raw


def get_settings(keys) -> dict[str, Any]:
    """Devuelve varios ajustes tipados en un diccionario."""
    return {key: get_setting(key) for key in keys}


def get_json_setting(key: str, default: Any = None) -> Any:
    """Lee un ajuste JSON (registrado como tipo json o texto JSON heredado)."""
    definicion = SETTINGS.get(key)
    if definicion is not None and definicion.type == 'json':
        return get_setting(key)
    raw = _get_raw_from_cache(key)
    if raw is None:
        return copy.deepcopy(default)
    if isinstance(raw, (dict, list)):
        return raw
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return copy.deepcopy(default)


def get_default_settings(keys=None) -> dict[str, Any]:
    """Devuelve los valores por defecto (tipados) del catálogo."""
    claves = list(keys) if keys is not None else list(SETTINGS.keys())
    resultado = {}
    for key in claves:
        definicion = SETTINGS.get(key)
        if definicion is not None:
            resultado[key] = copy.deepcopy(definicion.default)
    return resultado


def get_default_raw_settings(keys=None) -> dict[str, str]:
    """Defaults en formato texto, listos para sembrar la tabla configuracion."""
    claves = list(keys) if keys is not None else list(SETTINGS.keys())
    resultado = {}
    for key in claves:
        definicion = SETTINGS.get(key)
        if definicion is not None:
            resultado[key] = _serialize(definicion, copy.deepcopy(definicion.default))
    return resultado


def validate_settings(values: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    """Valida y normaliza un conjunto de ajustes sin escribir en la BD.

    Devuelve ``(valores_normalizados, errores_por_clave)``.
    """
    normalizados: dict[str, Any] = {}
    errores: dict[str, str] = {}
    for key, value in values.items():
        definicion = SETTINGS.get(key)
        if definicion is None:
            errores[key] = 'Ajuste no registrado.'
            continue
        try:
            normalizados[key] = _normalize(definicion, value)
        except ValueError as exc:
            errores[key] = str(exc)
    return normalizados, errores


def set_settings(values: Mapping[str, Any], *, commit: bool = True) -> dict[str, Any]:
    """Valida y guarda varios ajustes de forma atómica.

    Si algún valor no es válido no se modifica nada y se lanza
    ``SettingValidationError`` con el detalle por clave.
    """
    if not values:
        return {}

    normalizados, errores = validate_settings(values)
    if errores:
        raise SettingValidationError(errores)

    claves = list(normalizados.keys())
    existentes = {
        registro.clave: registro
        for registro in Configuracion.query.filter(Configuracion.clave.in_(claves)).all()
    }
    try:
        for key, valor in normalizados.items():
            definicion = SETTINGS[key]
            raw = _serialize(definicion, valor)
            registro = existentes.get(key)
            if registro is None:
                db.session.add(Configuracion(
                    clave=key,
                    valor=raw,
                    descripcion=(definicion.description or definicion.label or None),
                ))
            else:
                registro.valor = raw
        if commit:
            db.session.commit()
        else:
            db.session.flush()
    except Exception:
        if commit:
            db.session.rollback()
        raise
    clear_cache()
    return normalizados


def set_setting(key: str, value: Any, *, commit: bool = True) -> Any:
    """Atajo para guardar un único ajuste."""
    return set_settings({key: value}, commit=commit)[key]


# ============================================================
# CATÁLOGO BASE DEL MÓDULO CONFIGURACIÓN
# ============================================================
GENERAL_KEYS = (
    'empresa_nombre',
    'empresa_subtitulo',
)

APARIENCIA_KEYS = (
    'logo_url',
    'login_bg_url',
    'login_bg_estilo',
    'favicon_url',
    'color_primario',
    'color_secundario',
)

BRANDING_KEYS = GENERAL_KEYS + APARIENCIA_KEYS


register_settings([
    SettingDefinition(
        key='empresa_nombre',
        type='text',
        default='TraviesoPrint',
        label='Nombre de la empresa',
        description='Nombre visible en la cabecera, login y títulos de la aplicación.',
        group='apariencia',
        required=True,
        max_length=120,
    ),
    SettingDefinition(
        key='empresa_subtitulo',
        type='text',
        default='Gestión para talleres de impresión',
        label='Subtítulo',
        description='Texto que acompaña al nombre en la pantalla de inicio de sesión.',
        group='apariencia',
        required=True,
        max_length=200,
    ),
    SettingDefinition(
        key='logo_url',
        type='image',
        default='img/logo_default.png',
        label='Logo',
        description='Ruta del logo mostrado en la barra lateral y en el login.',
        group='apariencia',
        required=True,
        max_length=255,
    ),
    SettingDefinition(
        key='login_bg_url',
        type='image',
        default='img/login_bg_default.jpg',
        label='Fondo de inicio de sesión',
        description='Imagen de fondo de la pantalla de inicio de sesión.',
        group='apariencia',
        required=True,
        max_length=255,
    ),
    SettingDefinition(
        key='login_bg_estilo',
        type='select',
        default='normal',
        label='Estilo del fondo',
        description='Cómo se muestra el fondo del inicio de sesión: tal cual, con degradado del color principal o desenfocado.',
        group='apariencia',
        required=True,
        choices=(('normal', 'Normal'), ('degradado', 'Con degradado'), ('borroso', 'Borroso')),
    ),
    SettingDefinition(
        key='favicon_url',
        type='image',
        default='img/favicon_default.ico',
        label='Favicon',
        description='Icono de la pestaña del navegador.',
        group='apariencia',
        required=True,
        max_length=255,
    ),
    SettingDefinition(
        key='color_primario',
        type='color',
        default='#1c71d8',
        label='Color primario',
        description='Color principal de botones, enlaces y acentos.',
        group='apariencia',
        required=True,
    ),
    SettingDefinition(
        key='color_secundario',
        type='color',
        default='#62a0ea',
        label='Color secundario',
        description='Color de detalles, bordes y elementos decorativos.',
        group='apariencia',
        required=True,
    ),
    SettingDefinition(
        key='instalacion_completada',
        type='bool',
        default=False,
        label='Instalación completada',
        description='Indica si el asistente inicial ya se completó.',
        group='sistema',
    ),
    SettingDefinition(
        key='actualizacion_canal',
        type='select',
        default='estable',
        label='Canal de actualizaciones',
        description='Estable recibe versiones probadas (rama main); Beta recibe las últimas novedades (rama beta).',
        group='sistema',
        required=True,
        choices=(('estable', 'Estable (main)'), ('beta', 'Beta')),
    ),
])



# ============================================================
# AJUSTES DE MÓDULOS (registrados en el núcleo común)
# ============================================================
DEFAULT_WORKFLOW_COLUMNAS = [
    {'id': 'pendiente', 'nombre': 'Pendiente', 'icono': 'fa-clock'},
    {'id': 'por-preparar', 'nombre': 'Por preparar', 'icono': 'fa-tools'},
    {'id': 'preparados', 'nombre': 'Preparados', 'icono': 'fa-check-circle'},
    {'id': 'imprimir-hoy', 'nombre': 'Imprimir hoy', 'icono': 'fa-print'},
    {'id': 'impreso-corte', 'nombre': 'Impreso y corte', 'icono': 'fa-cut'},
    {'id': 'produccion', 'nombre': 'Producción', 'icono': 'fa-industry'},
    {'id': 'listo', 'nombre': 'Listo', 'icono': 'fa-box'},
    {'id': 'entregados', 'nombre': 'Entregados', 'icono': 'fa-truck'},
]

DEFAULT_WORKFLOW_PERMISOS_MOVER = {
    'admin': ['pendiente', 'por-preparar', 'preparados', 'imprimir-hoy',
              'impreso-corte', 'produccion', 'listo', 'entregados'],
    'manager': ['pendiente', 'por-preparar', 'preparados', 'imprimir-hoy',
                'impreso-corte', 'produccion', 'listo', 'entregados'],
    'comercial': ['pendiente', 'preparados', 'listo'],
    'disenador': ['por-preparar'],
    'operario': ['preparados', 'imprimir-hoy', 'impreso-corte', 'produccion'],
    'economico': [],
}

DEFAULT_WORKFLOW_MOVIMIENTO_NOTIFICACIONES = {
    'pendiente->por-preparar': ['disenador'],
    'por-preparar->preparados': ['operario', 'comercial'],
    'preparados->imprimir-hoy': ['operario', 'comercial'],
    'imprimir-hoy->impreso-corte': ['operario', 'comercial'],
    'impreso-corte->produccion': ['operario', 'comercial'],
    'impreso-corte->listo': ['operario', 'comercial', 'economico'],
    'produccion->listo': ['operario', 'comercial', 'economico'],
    'preparados->produccion': ['operario', 'comercial'],
}

DEFAULT_WORKFLOW_CONFIG = {
    'columnas': DEFAULT_WORKFLOW_COLUMNAS,
    'permisos_mover': DEFAULT_WORKFLOW_PERMISOS_MOVER,
    'movimiento_notificaciones': DEFAULT_WORKFLOW_MOVIMIENTO_NOTIFICACIONES,
}

DEFAULT_CLIENTES_COLORES_NIVELES = {
    'black': '#1a1a1a',
    'golden': '#d4a574',
    'standard': '#8e8e93',
}

DEFAULT_CLIENTES_NOMBRES_NIVELES = {
    'black': 'Black',
    'golden': 'Golden',
    'standard': 'Standard',
}

DEFAULT_CLIENTES_COLUMNAS_VISIBLES = [
    'referencia', 'nombre', 'telefono', 'email', 'pedidos', 'metros', 'nivel', 'acciones',
]

DEFAULT_CLIENTES_DASHBOARD_CONFIG = {
    'graficos': {
        'nuevos_clientes': True,
        'niveles': True,
        'tipo_nuevos': 'bar',
        'tipo_niveles': 'doughnut',
    },
    'widgets': {
        'nuevos_mes': True,
        'retencion': True,
        'top_clientes': True,
        'recientes': True,
    },
    'colores': {
        'grafico_nuevos': '#a8854f',
        'grafico_niveles': ['#1a1a1a', '#d4a574', '#8e8e93'],
    },
    'orden': ['kpis', 'graficos', 'widgets', 'recientes', 'niveles', 'acciones'],
    'estilo': {
        'altura_graficos': 80,
        'mostrar_leyenda_niveles': True,
        'mostrar_etiquetas': True,
    },
}


register_settings([
    SettingDefinition(
        key='workflow_config',
        type='json',
        default=DEFAULT_WORKFLOW_CONFIG,
        label='Configuración de Workflow',
        description='Columnas del tablero, permisos de movimiento por rol y notificaciones entre columnas.',
        group='workflow',
    ),
    SettingDefinition(
        key='clientes_top_black_pct',
        type='float',
        default=5.0,
        label='Porcentaje de clientes Black',
        description='Porcentaje superior de clientes con actividad que se clasifica como Black.',
        group='clientes',
        min_value=0.1,
        max_value=100.0,
    ),
    SettingDefinition(
        key='clientes_top_golden_pct',
        type='float',
        default=20.0,
        label='Porcentaje de clientes Golden',
        description='Porcentaje acumulado de clientes con actividad que se clasifica como Golden.',
        group='clientes',
        min_value=0.1,
        max_value=100.0,
    ),
    SettingDefinition(
        key='clientes_columnas_visibles',
        type='json',
        default=DEFAULT_CLIENTES_COLUMNAS_VISIBLES,
        label='Columnas visibles de clientes',
        description='Columnas que se muestran en el listado de clientes.',
        group='clientes',
    ),
    SettingDefinition(
        key='clientes_colores_niveles',
        type='json',
        default=DEFAULT_CLIENTES_COLORES_NIVELES,
        label='Colores de niveles de cliente',
        description='Colores asociados a los niveles Black, Golden y Standard.',
        group='clientes',
    ),
    SettingDefinition(
        key='clientes_nombres_niveles',
        type='json',
        default=DEFAULT_CLIENTES_NOMBRES_NIVELES,
        label='Nombres de niveles de cliente',
        description='Etiquetas visibles de los niveles Black, Golden y Standard.',
        group='clientes',
    ),
    SettingDefinition(
        key='clientes_clasificacion_automatica',
        type='bool',
        default=True,
        label='Clasificación automática de clientes',
        description='Clasifica automáticamente a los clientes por actividad económica.',
        group='clientes',
    ),
    SettingDefinition(
        key='clientes_dashboard_config',
        type='json',
        default=DEFAULT_CLIENTES_DASHBOARD_CONFIG,
        label='Configuración del dashboard de clientes',
        description='Gráficos, widgets, colores y orden del dashboard de clientes.',
        group='clientes',
    ),
    SettingDefinition(
        key='clientes_favoritos_max_mb',
        type='float',
        default=50.0,
        label='Tamaño máximo de favoritos de cliente',
        description='Tamaño máximo en MB de cada archivo favorito de cliente.',
        group='clientes',
        min_value=1.0,
    ),
    SettingDefinition(
        key='odoo_orders_sync_enabled',
        type='bool',
        default=False,
        label='Sincronización de órdenes de Odoo',
        description='Activa la importación periódica de ventas confirmadas de Odoo.',
        group='integraciones',
    ),
    SettingDefinition(
        key='odoo_orders_sync_since',
        type='text',
        default='',
        label='Marca de agua de sincronización Odoo',
        description='Última fecha ISO procesada al importar órdenes desde Odoo.',
        group='integraciones',
        max_length=40,
    ),
])


# ============================================================
# ACTIVACIÓN / DESACTIVACIÓN DE MÓDULOS (bloque 6)
# ============================================================
MODULE_STATE_PREFIX = 'modulo_'
MODULE_STATE_SUFFIX = '_activo'
# El módulo Configuración nunca se puede desactivar: es donde se reactivan
# los demás. El resto se controla mediante un ajuste booleano por módulo.
MODULOS_NO_DESACTIVABLES = frozenset({'configuracion'})


def module_state_key(module_id: str) -> str:
    """Clave del ajuste que indica si un módulo está activo."""
    return f'{MODULE_STATE_PREFIX}{module_id}{MODULE_STATE_SUFFIX}'


def _register_module_state_settings() -> None:
    from app.permissions import MODULOS

    definiciones = []
    for modulo in MODULOS:
        if modulo['id'] in MODULOS_NO_DESACTIVABLES:
            continue
        definiciones.append(SettingDefinition(
            key=module_state_key(modulo['id']),
            type='bool',
            default=True,
            label=f'Módulo {modulo["nombre"]} activo',
            description=f'Activa o desactiva el módulo {modulo["nombre"]} en toda la instalación.',
            group='modulos',
        ))
    register_settings(definiciones)


_register_module_state_settings()


def is_module_enabled(module_id: str) -> bool:
    """Devuelve True si el módulo está activo (o si no se puede desactivar)."""
    if not module_id or module_id in MODULOS_NO_DESACTIVABLES:
        return True
    clave = module_state_key(module_id)
    if clave not in SETTINGS:
        return True
    return bool(get_setting(clave))


def get_module_states() -> dict[str, bool]:
    """Estado activo/inactivo de todos los módulos del sistema."""
    from app.permissions import MODULOS_IDS

    return {module_id: is_module_enabled(module_id) for module_id in MODULOS_IDS}


def get_branding_settings() -> dict[str, Any]:
    """Ajustes de identidad/apariencia usados por el contexto global."""
    return get_settings(BRANDING_KEYS)

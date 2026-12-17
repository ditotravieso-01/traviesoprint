"""Registro central de módulos y permisos de TraviesoPrint.

Este archivo es la única fuente de verdad para:
- Los módulos que se muestran en la matriz de permisos.
- Las acciones disponibles (ver / gestionar).
- Los roles y permisos por defecto que se siembran en la base de datos.

Los módulos nuevos solo necesitan añadirse aquí y usar `permission_required`
(o `has_perm` en plantillas) en sus rutas para integrarse con el sistema.
"""

# Acciones disponibles en la matriz de permisos.
PERMISOS = [
    {
        'id': 'view',
        'nombre': 'Ver',
        'descripcion': 'Acceso de lectura a la sección.',
    },
    {
        'id': 'edit',
        'nombre': 'Gestionar',
        'descripcion': 'Crear, modificar, eliminar y operar dentro de la sección. Incluye «Ver».',
    },
]

PERMISOS_IDS = [p['id'] for p in PERMISOS]
PERMISOS_LABELS = {p['id']: p['nombre'] for p in PERMISOS}

# Módulos del sistema. El orden es el que se muestra en la interfaz.
MODULOS = [
    {
        'id': 'ordenes',
        'nombre': 'Órdenes',
        'descripcion': 'Listado, detalle, creación y edición de órdenes de trabajo, líneas, entrada y revisión.',
        'icono': '<path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><rect x="8" y="2" width="8" height="4" rx="1"/><line x1="9" y1="12" x2="15" y2="12"/><line x1="9" y1="16" x2="15" y2="16"/>',
    },
    {
        'id': 'workflow',
        'nombre': 'Workflow',
        'descripcion': 'Tablero de producción, movimiento de columnas, prioridades y tipo de proyecto.',
        'icono': '<rect x="3" y="3" width="18" height="18" rx="2"/><line x1="12" y1="3" x2="12" y2="21"/>',
    },
    {
        'id': 'clientes',
        'nombre': 'Clientes',
        'descripcion': 'Fichas de clientes, archivos favoritos, exportación e importación.',
        'icono': '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    },
    {
        'id': 'inventario',
        'nombre': 'Inventario',
        'descripcion': 'Productos, stock, movimientos, proveedores, conteos y catálogo del inventario.',
        'icono': '<path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/>',
    },
    {
        'id': 'etiquetas',
        'nombre': 'Etiquetas',
        'descripcion': 'Calculadora y generación de etiquetas.',
        'icono': '<path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z"/><line x1="7" y1="7" x2="7.01" y2="7"/>',
    },
    {
        'id': 'carteles',
        'nombre': 'Carteles',
        'descripcion': 'Calculadora de distribución de carteles, historial y favoritos.',
        'icono': '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><polyline points="21 15 16 10 5 21"/>',
    },
    {
        'id': 'empleados',
        'nombre': 'Empleados',
        'descripcion': 'Fichajes, panel económico, nóminas y administración de empleados.',
        'icono': '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
    },
    {
        'id': 'calendario',
        'nombre': 'Calendario',
        'descripcion': 'Eventos, entregas y planificación.',
        'icono': '<rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>',
    },
    {
        'id': 'usuarios',
        'nombre': 'Usuarios',
        'descripcion': 'Alta, edición, activación y asignación de roles a usuarios.',
        'icono': '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    },
    {
        'id': 'configuracion',
        'nombre': 'Configuración',
        'descripcion': 'Apariencia de la instalación, gestión de roles y asignación de permisos.',
        'icono': '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
    },
]

MODULOS_IDS = [m['id'] for m in MODULOS]
MODULOS_POR_ID = {m['id']: m for m in MODULOS}

# Roles de sistema. `admin` es el único protegido por completo (siempre todo).
DEFAULT_ROLES = [
    {
        'nombre': 'admin',
        'etiqueta': 'Administrador',
        'descripcion': 'Acceso total al sistema. No se puede renombrar, eliminar ni editar sus permisos.',
        'es_sistema': True,
    },
    {
        'nombre': 'manager',
        'etiqueta': 'Manager',
        'descripcion': 'Gestión operativa: órdenes, workflow, clientes, inventario, etiquetas y carteles.',
        'es_sistema': True,
    },
    {
        'nombre': 'operario',
        'etiqueta': 'Operario',
        'descripcion': 'Trabajo diario en workflow, etiquetas y carteles.',
        'es_sistema': True,
    },
    {
        'nombre': 'disenador',
        'etiqueta': 'Diseñador',
        'descripcion': 'Diseño y preparación de órdenes, workflow, etiquetas y carteles.',
        'es_sistema': True,
    },
    {
        'nombre': 'comercial',
        'etiqueta': 'Comercial',
        'descripcion': 'Atención a clientes, creación y seguimiento de órdenes.',
        'es_sistema': True,
    },
    {
        'nombre': 'economico',
        'etiqueta': 'Económico',
        'descripcion': 'Inventario, proveedores, nóminas y control económico.',
        'es_sistema': True,
    },
]

# Permisos por defecto de los roles de sistema (admin no se guarda: es implícito).
DEFAULT_PERMISOS_POR_ROL = {
    'manager': {
        'ordenes': ['view', 'edit'],
        'workflow': ['view', 'edit'],
        'clientes': ['view', 'edit'],
        'inventario': ['view', 'edit'],
        'etiquetas': ['view', 'edit'],
        'carteles': ['view', 'edit'],
    },
    'operario': {
        'workflow': ['view', 'edit'],
        'etiquetas': ['view'],
        'carteles': ['view'],
    },
    'disenador': {
        'ordenes': ['view'],
        'workflow': ['view', 'edit'],
        'etiquetas': ['view', 'edit'],
        'carteles': ['view', 'edit'],
    },
    'comercial': {
        'ordenes': ['view', 'edit'],
        'workflow': ['view', 'edit'],
        'clientes': ['view', 'edit'],
        'etiquetas': ['view'],
        'carteles': ['view'],
    },
    'economico': {
        'ordenes': ['view'],
        'workflow': ['view'],
        'clientes': ['view'],
        'inventario': ['view', 'edit'],
        'etiquetas': ['view'],
        'carteles': ['view'],
        'empleados': ['view', 'edit'],
    },
}

# Permisos que existían antes de la gestión web (usados por la migración al revertir).
LEGACY_PERMISOS_POR_ROL = {
    'manager': {
        'ordenes': ['view', 'edit'],
        'workflow': ['view', 'edit'],
        'clientes': ['view', 'edit'],
        'inventario': ['view', 'edit'],
        'etiquetas': ['view', 'edit'],
        'carteles': ['view', 'edit'],
    },
    'operario': {
        'ordenes': ['view', 'edit'],
        'workflow': ['view'],
        'clientes': ['view'],
        'inventario': ['view'],
        'etiquetas': ['view'],
        'carteles': ['view'],
    },
    'disenador': {
        'ordenes': ['view', 'edit'],
        'workflow': ['view', 'edit'],
        'clientes': ['view'],
        'inventario': ['view'],
        'etiquetas': ['view', 'edit'],
        'carteles': ['view', 'edit'],
    },
    'comercial': {
        'ordenes': ['view', 'edit'],
        'workflow': ['view'],
        'clientes': ['view', 'edit'],
        'inventario': ['view'],
        'etiquetas': ['view'],
        'carteles': ['view'],
    },
    'economico': {
        'ordenes': ['view'],
        'workflow': ['view'],
        'clientes': ['view'],
        'inventario': ['view', 'edit'],
        'etiquetas': ['view'],
        'carteles': ['view'],
        'empleados': ['view'],
    },
}


def permiso_valido(modulo, permiso):
    return modulo in MODULOS_POR_ID and permiso in PERMISOS_IDS

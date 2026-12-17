from flask import Blueprint, render_template, request, jsonify, flash, redirect, url_for
from flask_login import login_required, current_user
from app.models import Order, User, Client, Configuracion, Rol
from app import db
from app.decorators import (
    permission_required, permission_required_json,
    permission_required_any, user_has_perm,
)
from datetime import datetime, timedelta
from app.services.notification_service import notificar_usuarios
import json
import traceback

workflow_bp = Blueprint('workflow', __name__, url_prefix='/workflow', template_folder='templates')

# ============================================================
# DECORADORES DE PERMISOS
# ============================================================
admin_required = permission_required('configuracion', 'edit')

# ============================================================
# COLUMNAS POR DEFECTO
# ============================================================
DEFAULT_COLUMNAS = [
    {'id': 'pendiente',      'icono': 'fa-clock',        'nombre': 'Pendiente'},
    {'id': 'por-preparar',   'icono': 'fa-tools',        'nombre': 'Por preparar'},
    {'id': 'preparados',     'icono': 'fa-check-circle', 'nombre': 'Preparados'},
    {'id': 'imprimir-hoy',   'icono': 'fa-print',        'nombre': 'Imprimir hoy'},
    {'id': 'impreso-corte',  'icono': 'fa-cut',          'nombre': 'Impreso y corte'},
    {'id': 'produccion',     'icono': 'fa-industry',     'nombre': 'Producción'},
    {'id': 'listo',          'icono': 'fa-box',          'nombre': 'Listo'},
    {'id': 'entregados',     'icono': 'fa-truck',        'nombre': 'Entregados'}
]

# ============================================================
# RUTAS POR TIPO DE PROYECTO — fuente de verdad del workflow
# ============================================================
RUTAS_POR_TIPO = {
    'grafica':    ['pendiente', 'por-preparar', 'preparados', 'imprimir-hoy', 'impreso-corte', 'listo', 'entregados'],
    'produccion': ['pendiente', 'por-preparar', 'preparados', 'produccion', 'listo', 'entregados'],
    'mixto':      ['pendiente', 'por-preparar', 'preparados', 'imprimir-hoy', 'impreso-corte', 'produccion', 'listo', 'entregados'],
    'otro':       ['pendiente', 'entregados'],
}

TIPO_PROYECTO_DEFAULT = 'grafica'

TIPO_PROYECTO_LABELS = {
    'grafica':    'Gráfica',
    'produccion': 'Producción',
    'mixto':      'Mixto',
    'otro':       'Otro',
}

# Alias legacy — no usar en código nuevo.
DEFAULT_RUTAS = RUTAS_POR_TIPO


def _normalizar_tipo_proyecto(valor):
    """Devuelve un tipo válido o el default 'grafica'."""
    if valor in RUTAS_POR_TIPO:
        return valor
    return TIPO_PROYECTO_DEFAULT


def _ruta_para_tipo(tipo_proyecto):
    """Devuelve la lista de columnas para un tipo de proyecto."""
    return RUTAS_POR_TIPO.get(
        _normalizar_tipo_proyecto(tipo_proyecto),
        RUTAS_POR_TIPO[TIPO_PROYECTO_DEFAULT]
    )


def _calcular_columna_segura(columna_actual, tipo_viejo, tipo_nuevo):
    """
    Si la columna actual NO existe en la ruta nueva, devuelve la columna
    más avanzada en la ruta vieja (<= posición actual) que también exista
    en la ruta nueva. Es el "punto de bifurcación" (p.ej. `preparados`).

    Si la columna actual YA existe en la nueva ruta, devuelve None (no mover).
    """
    ruta_vieja = _ruta_para_tipo(tipo_viejo)
    ruta_nueva = _ruta_para_tipo(tipo_nuevo)

    if columna_actual in ruta_nueva:
        return None  # nada que hacer

    if columna_actual in ruta_vieja:
        pos_actual = ruta_vieja.index(columna_actual)
    else:
        pos_actual = len(ruta_vieja) - 1

    candidatas = [c for c in ruta_vieja[:pos_actual + 1] if c in ruta_nueva]

    if not candidatas:
        return ruta_nueva[0] if ruta_nueva else 'pendiente'

    return candidatas[-1]


# ============================================================
# PERMISOS POR DEFECTO
# ============================================================
DEFAULT_PERMISOS_MOVER = {
    'comercial':  ['pendiente', 'preparados', 'listo'],
    'disenador':  ['por-preparar'],
    'operario':   ['preparados', 'imprimir-hoy', 'impreso-corte', 'produccion'],
    'manager':    ['pendiente', 'por-preparar', 'preparados', 'imprimir-hoy',
                   'impreso-corte', 'produccion', 'listo', 'entregados'],
    'admin':      ['pendiente', 'por-preparar', 'preparados', 'imprimir-hoy',
                   'impreso-corte', 'produccion', 'listo', 'entregados']
}

DEFAULT_MOVIMIENTO_NOTIFICACIONES = {
    ('pendiente', 'por-preparar'):      ['disenador'],
    ('por-preparar', 'preparados'):     ['operario', 'comercial'],
    ('preparados', 'imprimir-hoy'):     ['operario', 'comercial'],
    ('imprimir-hoy', 'impreso-corte'):  ['operario', 'comercial'],
    ('impreso-corte', 'produccion'):    ['operario', 'comercial'],
    ('impreso-corte', 'listo'):         ['operario', 'comercial', 'economico'],
    ('produccion', 'listo'):            ['operario', 'comercial', 'economico'],
    ('preparados', 'produccion'):       ['operario', 'comercial'],
}


# ============================================================
# CONFIG (SIN `rutas` — se elimina del JSON guardado)
# ============================================================
def get_workflow_config():
    config_entry = Configuracion.query.filter_by(clave='workflow_config').first()
    if config_entry:
        try:
            data = json.loads(config_entry.valor)
            if not isinstance(data, dict):
                data = {}
            data.setdefault('columnas', DEFAULT_COLUMNAS)
            data.setdefault('permisos_mover', DEFAULT_PERMISOS_MOVER)
            data.setdefault('movimiento_notificaciones', DEFAULT_MOVIMIENTO_NOTIFICACIONES)
            # Normalizar roles legacy de diseñador (disennador/diseñador) a 'disenador'
            permisos = data.get('permisos_mover')
            if isinstance(permisos, dict):
                if 'disenador' not in permisos:
                    for variante in ('disennador', 'diseñador'):
                        if variante in permisos:
                            permisos['disenador'] = permisos[variante]
                            break
                permisos.pop('disennador', None)
                permisos.pop('diseñador', None)
                permisos.setdefault('manager', list(DEFAULT_PERMISOS_MOVER['manager']))
                data['permisos_mover'] = permisos
            notif = data.get('movimiento_notificaciones')
            if isinstance(notif, dict):
                for clave, roles in list(notif.items()):
                    if isinstance(roles, list):
                        normalizados = []
                        for r in roles:
                            rn = 'disenador' if r in ('disennador', 'diseñador') else r
                            if rn not in normalizados:
                                normalizados.append(rn)
                        notif[clave] = normalizados
            # Compatibilidad: si quedó un `rutas` de versiones viejas, lo ignoramos
            data.pop('rutas', None)
            return data
        except Exception as e:
            print(f"❌ Error al cargar configuración: {e}")
    return {
        'columnas': DEFAULT_COLUMNAS,
        'permisos_mover': DEFAULT_PERMISOS_MOVER,
        'movimiento_notificaciones': DEFAULT_MOVIMIENTO_NOTIFICACIONES,
    }


def save_workflow_config(config):
    # Limpieza: nunca guardamos `rutas` en el config (hardcodeada ahora)
    if isinstance(config, dict):
        config.pop('rutas', None)
    config_entry = Configuracion.query.filter_by(clave='workflow_config').first()
    if config_entry:
        config_entry.valor = json.dumps(config)
    else:
        config_entry = Configuracion(clave='workflow_config', valor=json.dumps(config))
        db.session.add(config_entry)
    db.session.commit()


def get_columnas():
    return get_workflow_config().get('columnas', DEFAULT_COLUMNAS)


def get_rutas():
    """Legacy — devuelve el mapa fijo. Ya no se lee de config."""
    return RUTAS_POR_TIPO


def get_permisos_mover():
    return get_workflow_config().get('permisos_mover', DEFAULT_PERMISOS_MOVER)


def get_movimiento_notificaciones():
    raw = get_workflow_config().get('movimiento_notificaciones', DEFAULT_MOVIMIENTO_NOTIFICACIONES)
    result = {}
    for key, value in raw.items():
        if isinstance(key, str):
            if '->' not in key:
                continue
            from_key, to_key = key.split('->')
            result[(from_key, to_key)] = value
        else:
            result[key] = value
    return result


def obtener_permisos_mover(rol):
    permisos = get_permisos_mover()
    if rol == 'admin':
        return [c['id'] for c in get_columnas()]
    if rol in ('disennador', 'diseñador'):
        rol = 'disenador'
    if rol in permisos:
        return permisos[rol]
    rol_lower = rol.lower().replace('á', 'a').replace('é', 'e').replace('í', 'i').replace('ó', 'o').replace('ú', 'u')
    if 'disen' in rol_lower:
        return permisos.get('disenador', [])
    # Roles personalizados con permiso de edición de workflow: pueden mover desde cualquier columna
    from app.models import Permiso
    if Permiso.has_permission(rol, 'workflow', 'edit'):
        return [c['id'] for c in get_columnas()]
    return []


def _order_to_dict(order):
    tipo = _normalizar_tipo_proyecto(getattr(order, 'tipo_proyecto', None))
    
    # ===== Workflow por líneas (Parte 35) =====
    lineas = []
    for a in order.archivos:
        params = a.get_parametros_etiqueta() or {}
        if params.get('tipo') == 'cartel':
            area = float(params.get('area_piezas_m2', 0) or 0)
        else:
            area = float(params.get('area_m2', 0) or 0)
        lineas.append({
            'id': a.id,
            'nombre': a.nombre_visible,
            'estado': a.get_estado_linea(),
            'nota': a.nota_linea or '',
            'prioridad': a.prioridad_linea or 'normal',
            'manual': bool(a.es_manual),
            'tipo': params.get('tipo', 'etiqueta'),
            'area_m2': area,
            'estado_linea': a.get_estado_linea(),
            'nota_linea': a.nota_linea or '',
            'prioridad_linea': a.prioridad_linea or 'normal',
            'es_manual': bool(a.es_manual),
        })
    total = len(lineas)
    done = sum(1 for l in lineas if l['estado'] == 'listo')
    pct = round(done / total * 100) if total else 0
    # ============================================
    
    return {
        'id': order.id,
        'order_num': order.order_num,
        'lineas': lineas,
        'progreso': {'total': total, 'done': done, 'pct': pct},
        'client': {
            'id': order.client.id if order.client else None,
            'nombre': order.client.nombre if order.client else 'Sin cliente'
        } if order.client else None,
        'priority': order.priority,
        'column': order.column,
        'tipo_proyecto': tipo,
        'ruta': tipo,
        'entrada_ok': order.entrada_ok,
        'requiere_revision': getattr(order, 'requiere_revision', False),
        'fecha_entregado': order.fecha_entregado.isoformat() if order.fecha_entregado else None,
        'created_at': order.created_at.isoformat() if order.created_at else None,
        'proyecto': order.proyecto,
        'descripcion': order.descripcion,
        'servicios': order.get_servicios() if hasattr(order, 'get_servicios') else [],
        'historial': order.get_history() if hasattr(order, 'get_history') else []
    }

def reponer_materiales(orden_id):
    """Revierte el consumo de materiales cuando una orden se mueve hacia atrás."""
    from app.models import Producto, OrdenProducto, Movimiento
    order = Order.query.get(orden_id)
    if not order:
        return False, "Orden no encontrada"

    op_items = OrdenProducto.query.filter_by(orden_id=orden_id).all()
    if not op_items:
        return True, "No hay materiales asociados"

    repuestos = 0
    for item in op_items:
        # Solo reponer si ESTE item consumió realmente (evita reponer reservas sin consumo)
        if not item.cantidad_real or item.cantidad_real <= 0:
            continue
        producto = Producto.query.get(item.producto_id)
        if not producto:
            continue

        cantidad_consumida = float(item.cantidad_real)
        es_hoja = getattr(producto, 'formato', None) == 'hoja'
        es_rollo = (not es_hoja) and producto.largo_rollo and producto.largo_rollo > 0

        # Metros lineales de ESTE item (cantidad_estimada guarda los metros en rollo,
        # igual que consumir_materiales). NO buscar el movimiento con .first().
        consumo_metros = float(item.cantidad_estimada or 0.0) if es_rollo else 0.0

        producto.stock = producto.stock or 0.0
        producto.stock_metros = producto.stock_metros or 0.0
        producto.stock_comprometido = producto.stock_comprometido or 0.0
        producto.stock_comprometido_metros = producto.stock_comprometido_metros or 0.0

        # ===== REPOSICIÓN SIMÉTRICA AL CONSUMO =====
        if es_hoja:
            producto.stock += cantidad_consumida
            producto.stock_comprometido += cantidad_consumida
        elif es_rollo:
            producto.stock_metros += consumo_metros
            producto.stock_comprometido_metros += consumo_metros
            producto.stock += cantidad_consumida
            producto.stock_comprometido += cantidad_consumida
        else:
            producto.stock += cantidad_consumida
            producto.stock_comprometido += cantidad_consumida

        db.session.add(Movimiento(
            producto_id=producto.id,
            tipo='reposicion',
            cantidad=cantidad_consumida,
            cantidad_metros=consumo_metros,
            comentario=f'Reposición por movimiento atrás en orden {order.order_num or "sin número"}',
            orden_id=order.id,
            usuario_id=current_user.id if hasattr(current_user, 'id') else None
        ))
        item.cantidad_real = 0.0
        repuestos += 1

    db.session.commit()
    return True, f"Materiales repuestos: {repuestos} línea(s)"

# ============================================================
# RUTA PRINCIPAL
# ============================================================
@workflow_bp.route('/')
@login_required
@permission_required('workflow', 'view')
def board():
    orders = Order.query.all()
    orders_dict = [_order_to_dict(o) for o in orders]
    columnas_info = get_columnas()
    columnas = {col['id']: [] for col in columnas_info}
    for o in orders_dict:
        col = o['column'] if o['column'] in columnas else 'pendiente'
        columnas[col].append(o)

    ahora = datetime.now()
    usuarios = User.query.filter_by(is_active=True).order_by(User.username).all()
    puede_editar_workflow = user_has_perm('workflow', 'edit')
    puede_cambiar_prioridad = puede_editar_workflow
    columnas_permitidas = obtener_permisos_mover(current_user.role) if puede_editar_workflow else []
    puede_eliminar = user_has_perm('ordenes', 'edit')
    puede_editar_orden = user_has_perm('ordenes', 'edit')

    total_activas    = sum(1 for o in orders_dict if o['column'] != 'entregados')
    total_entregadas = sum(1 for o in orders_dict if o['column'] == 'entregados')
    pendientes       = sum(1 for o in orders_dict if o['column'] in ['pendiente', 'por-preparar'])
    en_proceso       = sum(1 for o in orders_dict if o['column'] in ['preparados', 'imprimir-hoy', 'impreso-corte', 'produccion'])
    listas           = sum(1 for o in orders_dict if o['column'] == 'listo')

    chart_labels = [col['nombre'] for col in columnas_info]
    chart_data   = [len(columnas[col['id']]) for col in columnas_info]

    return render_template(
        'board.html',
        columnas=columnas,
        columnas_info=columnas_info,
        usuarios=usuarios,
        ahora=ahora,
        puede_cambiar_prioridad=puede_cambiar_prioridad,
        columnas_permitidas=columnas_permitidas,
        puede_eliminar=puede_eliminar,
        puede_editar_orden=puede_editar_orden,
        puede_editar_workflow=puede_editar_workflow,
        total_activas=total_activas,
        total_entregadas=total_entregadas,
        pendientes=pendientes,
        en_proceso=en_proceso,
        listas=listas,
        chart_labels=chart_labels,
        chart_data=chart_data,
        rutas_por_tipo=RUTAS_POR_TIPO,
        tipo_labels=TIPO_PROYECTO_LABELS,
    )


# ============================================================
# MOVER ORDEN — usa tipo_proyecto como fuente de verdad
# ============================================================
@workflow_bp.route('/mover/<int:order_id>', methods=['POST'])
@login_required
@permission_required_json('workflow', 'edit')
def mover_ajax(order_id):
    try:
        try:
            data = request.get_json(force=True)
        except Exception as e:
            return jsonify({'error': f'Formato JSON inválido: {str(e)}'}), 400

        nueva_columna = data.get('columna') if data else None
        if not nueva_columna:
            return jsonify({'error': 'Falta el campo "columna"'}), 400

        order = Order.query.get_or_404(order_id)
        columnas_info = get_columnas()
        columnas_validas = [c['id'] for c in columnas_info]
        if nueva_columna not in columnas_validas:
            return jsonify({'error': 'Columna inválida'}), 400

        columnas_permitidas = obtener_permisos_mover(current_user.role)
        if order.column not in columnas_permitidas:
            return jsonify({
                'error': f'No tienes permiso para mover desde "{order.column}". '
                         f'Solo puedes mover desde: {", ".join(columnas_permitidas)}'
            }), 403

        tipo_proyecto = _normalizar_tipo_proyecto(getattr(order, 'tipo_proyecto', None))
        ruta_orden = _ruta_para_tipo(tipo_proyecto)

        if nueva_columna not in ruta_orden:
            return jsonify({
                'error': f'❌ Esta orden es de tipo "{TIPO_PROYECTO_LABELS[tipo_proyecto]}" '
                         f'y no permite mover a "{nueva_columna}".\n\n'
                         f'Ruta permitida: {" → ".join(ruta_orden)}'
            }), 400

        if not order.entrada_ok and nueva_columna != 'pendiente':
            return jsonify({
                'error': '⚠️ Esta orden no tiene entrada al sistema. Debes marcarla como "Entrada" primero.\n\n'
                         'Por favor, ve a la lista de órdenes y asígnale el número de Odoo para poder avanzarla.'
            }), 400

        if order.requiere_revision and nueva_columna != order.column:
            return jsonify({
                'error': '⚠️ Esta orden fue importada desde Odoo y todavía no ha sido revisada.\n\n'
                         'Debes abrirla, añadir al menos una línea de trabajo y guardar, '
                         'o pulsar "Marcar como revisada" en el detalle.'
            }), 403

        columna_anterior = order.column
        
        # Detectar si es movimiento hacia atrás
        ruta = _ruta_para_tipo(tipo_proyecto)
        es_hacia_atras = False
        if nueva_columna in ruta and columna_anterior in ruta:
            es_hacia_atras = ruta.index(nueva_columna) < ruta.index(columna_anterior)
        
        # ¿El material ya fue consumido? (columnas donde ya pasó el consumo)
        ya_consumido = columna_anterior in ['impreso-corte', 'produccion', 'listo', 'entregados']
        
        # Si estaba consumido y se mueve atrás → REponer
        if ya_consumido and es_hacia_atras:
            success, msg = reponer_materiales(order.id)
            if not success:
                return jsonify({'error': f'Error al reponer materiales: {msg}'}), 400
            order.add_history({
                'mensaje': f'Materiales repuestos: {msg}',
                'usuario': current_user.username,
                'fecha': datetime.now().isoformat()
            })
        
        # Si avanza a impreso-corte y NO estaba consumido → Consumir
        if nueva_columna == 'impreso-corte' and not ya_consumido and order.entrada_ok:
            from app.modulos.ordenes import consumir_materiales
            success, msg = consumir_materiales(order.id)
            if not success:
                return jsonify({'error': f'Error al consumir materiales: {msg}'}), 400
        
        # ===== Auto-marcar líneas como listas al llegar a listo/entregados =====
        if nueva_columna in ('listo', 'entregados'):
            from app.models import ArchivoAdjunto
            for arch in order.archivos:
                if arch.get_estado_linea() != 'listo':
                    arch.estado_linea = 'listo'
            order.add_history({
                'mensaje': f'Líneas marcadas como listas automáticamente al pasar a "{nueva_columna}"',
                'usuario': current_user.username,
                'fecha': datetime.now().isoformat()
            })
        # =====================================================================
        
        # ===== Auto-marcar líneas como listas al llegar a listo/entregados =====
        if nueva_columna in ('listo', 'entregados'):
            for arch in order.archivos:
                if arch.get_estado_linea() != 'listo':
                    arch.estado_linea = 'listo'
            order.add_history({
                'mensaje': f'Todas las líneas marcadas como listas (orden pasó a "{nueva_columna}")',
                'usuario': current_user.username,
                'fecha': datetime.now().isoformat()
            })
        # =====================================================================
        order.column = nueva_columna
        if nueva_columna == 'entregados':
            order.fecha_entregado = datetime.now()
        else:
            order.fecha_entregado = None

        order.add_history({
            'mensaje': f'Movida a {nueva_columna}',
            'columna': nueva_columna,
            'usuario': current_user.username,
            'fecha': datetime.now().isoformat()
        })
        db.session.commit()

        mov_notif = get_movimiento_notificaciones()
        if nueva_columna == 'entregados':
            roles_a_notificar = ['comercial', 'economico']
        else:
            roles_a_notificar = mov_notif.get((columna_anterior, nueva_columna), [])

        if roles_a_notificar:
            usuarios = User.query.filter(
                User.is_active == True,
                User.role.in_(roles_a_notificar)
            ).all()
            usuario_ids = [u.id for u in usuarios if u.id != current_user.id]
            if usuario_ids:
                mensaje = f"Orden {order.order_num} movida de '{columna_anterior}' a '{nueva_columna}' por {current_user.username}"
                enlace = url_for('workflow.board', _external=True)
                notificar_usuarios(
                    usuario_ids=usuario_ids,
                    mensaje=mensaje,
                    tipo='orden_movida',
                    order_id=order.id,
                    enlace=enlace
                )

        # ===== Devolver progreso de líneas para sync en tiempo real =====
        total_lineas = len(order.archivos)
        done_lineas = sum(1 for a in order.archivos if a.get_estado_linea() == 'listo')
        pct_lineas = round(done_lineas / total_lineas * 100) if total_lineas else 0
        return jsonify({
            'success': True,
            'mensaje': f'Movida a {nueva_columna}',
            'progreso': {'total': total_lineas, 'done': done_lineas, 'pct': pct_lineas}
        })

    except Exception as e:
        db.session.rollback()
        print(f"❌ Error en mover_ajax: {traceback.format_exc()}")
        return jsonify({'error': f'Error interno: {str(e)}. Ver logs del servidor.'}), 500


# ============================================================
# CAMBIAR TIPO DE PROYECTO (reemplaza cambiar_ruta)
# Si la columna actual no existe en la nueva ruta → auto-mover
# a la columna segura (punto de bifurcación) + historial.
# ============================================================
@workflow_bp.route('/cambiar-ruta/<int:order_id>', methods=['POST'])
@workflow_bp.route('/cambiar-tipo/<int:order_id>', methods=['POST'])
@login_required
@permission_required_json('ordenes', 'edit')
def cambiar_tipo_proyecto(order_id):
    data = request.get_json(silent=True) or {}
    # Aceptamos payload nuevo (tipo_proyecto) y viejo (ruta) por compatibilidad
    nuevo_tipo = data.get('tipo_proyecto') or data.get('ruta')
    if not nuevo_tipo:
        return jsonify({'error': 'Falta tipo_proyecto'}), 400
    nuevo_tipo = _normalizar_tipo_proyecto(nuevo_tipo)

    order = Order.query.get_or_404(order_id)
    tipo_viejo = _normalizar_tipo_proyecto(getattr(order, 'tipo_proyecto', None))

    columna_anterior = order.column
    columna_segura = _calcular_columna_segura(columna_anterior, tipo_viejo, nuevo_tipo)
    columna_movida = False

    order.tipo_proyecto = nuevo_tipo
    order.ruta = nuevo_tipo  # legacy sync

    if columna_segura and columna_segura != columna_anterior:
        order.column = columna_segura
        columna_movida = True
        order.add_history(
            f'Tipo de proyecto cambiado a "{TIPO_PROYECTO_LABELS[nuevo_tipo]}". '
            f'Columna "{columna_anterior}" no existe en la nueva ruta → '
            f'movida a "{columna_segura}".'
        )
    else:
        order.add_history(
            f'Tipo de proyecto cambiado a "{TIPO_PROYECTO_LABELS[nuevo_tipo]}".'
        )

    db.session.commit()
    return jsonify({
        'success': True,
        'tipo_proyecto': nuevo_tipo,
        'tipo_label': TIPO_PROYECTO_LABELS[nuevo_tipo],
        'columna': order.column,
        'columna_anterior': columna_anterior,
        'columna_movida': columna_movida,
        'mensaje': (
            f'Tipo cambiado a {TIPO_PROYECTO_LABELS[nuevo_tipo]}. '
            + (f'Columna movida a {columna_segura}.' if columna_movida else '')
        ).strip()
    })


# ============================================================
# ELIMINAR ORDEN
# ============================================================
@workflow_bp.route('/eliminar/<int:order_id>', methods=['POST'])
@login_required
@permission_required_json('ordenes', 'edit')
def eliminar_orden(order_id):
    order = Order.query.get_or_404(order_id)
    db.session.delete(order)
    db.session.commit()
    return jsonify({'success': True})


# ============================================================
# OBTENER COLUMNA
# ============================================================
@workflow_bp.route('/columna/<columna_id>')
@login_required
@permission_required_json('workflow', 'view')
def obtener_columna(columna_id):
    columnas_validas = [c['id'] for c in get_columnas()]
    if columna_id not in columnas_validas:
        return jsonify({'error': 'Columna inválida'}), 400
    orders = Order.query.filter_by(column=columna_id).all()
    data = [{
        'id': o.id,
        'num': o.order_num,
        'cliente': o.client.nombre if o.client else 'Sin cliente',
        'prioridad': o.priority,
        'fecha_entregado': o.fecha_entregado.strftime('%d/%m/%Y %H:%M') if o.fecha_entregado else None
    } for o in orders]
    return jsonify(data)


# ============================================================
# DATOS PARA DASHBOARD (POLLING)
# ============================================================
@workflow_bp.route('/dashboard-data')
@login_required
@permission_required_json('workflow', 'view')
def dashboard_data():
    orders = Order.query.all()
    orders_dict = [_order_to_dict(o) for o in orders]
    columnas_info = get_columnas()

    column_counts = {col['id']: 0 for col in columnas_info}
    for o in orders_dict:
        col = o['column'] if o['column'] in column_counts else 'pendiente'
        column_counts[col] += 1

    total_activas    = sum(1 for o in orders_dict if o['column'] != 'entregados')
    total_entregadas = sum(1 for o in orders_dict if o['column'] == 'entregados')
    pendientes       = sum(1 for o in orders_dict if o['column'] in ['pendiente', 'por-preparar'])
    en_proceso       = sum(1 for o in orders_dict if o['column'] in ['preparados', 'imprimir-hoy', 'impreso-corte', 'produccion'])
    listas           = sum(1 for o in orders_dict if o['column'] == 'listo')

    chart_labels = [col['nombre'] for col in columnas_info]
    chart_data   = [column_counts[col['id']] for col in columnas_info]

    return jsonify({
        'column_counts': column_counts,
        'total_activas': total_activas,
        'total_entregadas': total_entregadas,
        'pendientes': pendientes,
        'en_proceso': en_proceso,
        'listas': listas,
        'chart_labels': chart_labels,
        'chart_data': chart_data
    })


# ============================================================
# ADMINISTRACIÓN DEL WORKFLOW
# ============================================================
@workflow_bp.route('/admin')
@login_required
@admin_required
def admin_panel():
    config = get_workflow_config()
    columnas = config.get('columnas', DEFAULT_COLUMNAS)
    permisos = config.get('permisos_mover', DEFAULT_PERMISOS_MOVER)
    notificaciones_raw = config.get('movimiento_notificaciones', DEFAULT_MOVIMIENTO_NOTIFICACIONES)
    notif_list = []
    for k, v in notificaciones_raw.items():
        if isinstance(k, tuple):
            origen, destino = k
        else:
            if '->' not in k:
                continue
            origen, destino = k.split('->')
        notif_list.append({'origen': origen, 'destino': destino, 'roles': v})

    todos_roles = [r.nombre for r in Rol.opciones()]
    roles_list = sorted(set(todos_roles + list(permisos.keys())))
    columnas_ids = [c['id'] for c in columnas]

    return render_template(
        'workflow_admin.html',
        columnas=columnas,
        permisos=permisos,
        notificaciones=notif_list,
        todos_roles=todos_roles,
        roles_list=roles_list,
        columnas_ids=columnas_ids,
    )


@workflow_bp.route('/admin/guardar', methods=['POST'])
@login_required
@permission_required_json('configuracion', 'edit')
def admin_guardar():
    data = request.get_json()
    if not data or 'columnas' not in data or 'permisos_mover' not in data \
       or 'movimiento_notificaciones' not in data:
        return jsonify({'error': 'Faltan campos requeridos'}), 400

    notif_dict = {}
    for item in data['movimiento_notificaciones']:
        key = f"{item['origen']}->{item['destino']}"
        notif_dict[key] = item['roles']

    config_final = {
        'columnas': data['columnas'],
        'permisos_mover': data['permisos_mover'],
        'movimiento_notificaciones': notif_dict,
    }
    save_workflow_config(config_final)
    return jsonify({'success': True})



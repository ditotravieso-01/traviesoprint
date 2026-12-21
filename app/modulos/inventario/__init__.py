from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, send_file, current_app
from flask_login import login_required, current_user
from app.models import Producto, Movimiento, Order, OrdenProducto, Categoria, Area, Ubicacion, TipoProducto, Unidad, GrupoAtributos, Atributo, Client, Proveedor, User, ArchivoAdjunto, Permiso
from app import db
from app.decorators import permission_required
from datetime import datetime, timedelta, date
from sqlalchemy import func
from sqlalchemy.orm import joinedload
from collections import defaultdict
from openpyxl.styles import Font, Alignment, PatternFill
import io
import openpyxl
import json

from app.services.notification_service import notificar_usuarios

inventario_bp = Blueprint('inventario', __name__, url_prefix='/inventario', template_folder='templates')

# ==========================================
# DECORADORES DE PERMISOS
# ==========================================
economico_or_admin_required = permission_required('inventario', 'edit')
admin_required = permission_required('inventario', 'edit')

# Funciones auxiliares (services.py), reexportadas para las rutas de este
# archivo y para quien las importe desde app.modulos.inventario.
from .services import (  # noqa: E402,F401
    verificar_y_notificar_stock_bajo,
    get_categoria_options,
    get_all_subcategory_ids,
    get_grupo_atributos_para_categoria,
    get_productos_consumibles_para_conteo,
    calcular_merma_estimada_producto,
    exportar_movimientos_excel,
    generar_datos_graficos_movimientos,
    _calcular_merma_operativa_semana,
)

# ==========================================
# REPORTE DE MERMA
# ==========================================
@inventario_bp.route('/merma')
@login_required
@permission_required('inventario', 'view')
def merma():
    periodo = request.args.get('periodo', 'month')
    fecha_inicio_str = request.args.get('fecha_inicio')
    fecha_fin_str = request.args.get('fecha_fin')
    agrupar_por = request.args.get('agrupar_por', 'producto')
    tipo_merma = request.args.get('tipo_merma', 'real')
    page = request.args.get('page', 1, type=int)
    per_page = 20
    sort = request.args.get('sort', 'merma')
    order = request.args.get('order', 'desc')

    hoy = datetime.now()
    fin_de_hoy = hoy.replace(hour=23, minute=59, second=59, microsecond=999999)
    inicio_de_hoy = hoy.replace(hour=0, minute=0, second=0, microsecond=0)

    if fecha_inicio_str and fecha_fin_str:
        try:
            fecha_inicio = datetime.strptime(fecha_inicio_str, '%Y-%m-%d')
            fecha_fin = datetime.strptime(fecha_fin_str, '%Y-%m-%d') + timedelta(days=1) - timedelta(seconds=1)
        except (ValueError, TypeError):
            fecha_inicio = hoy.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            fecha_fin = fin_de_hoy
    else:
        if periodo == 'day':
            fecha_inicio = inicio_de_hoy
            fecha_fin = fin_de_hoy
        elif periodo == 'week':
            inicio_semana = hoy - timedelta(days=hoy.weekday())
            fecha_inicio = inicio_semana.replace(hour=0, minute=0, second=0, microsecond=0)
            fecha_fin = fin_de_hoy
        elif periodo == 'month':
            fecha_inicio = hoy.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            fecha_fin = fin_de_hoy
        else:
            fecha_inicio = hoy.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
            fecha_fin = fin_de_hoy

    datos_lista = []
    labels = []
    merma_values = []
    pie_labels = []
    pie_values = []

    if tipo_merma == 'estimada':
        archivos = ArchivoAdjunto.query.filter(
            ArchivoAdjunto.parametros_etiqueta.isnot(None)
        ).join(Order, ArchivoAdjunto.orden_id == Order.id).filter(
            Order.date >= fecha_inicio.date(),
            Order.date <= fecha_fin.date()
        ).all()

        def _get_params_merma(params):
            area = float(params.get('area_m2', 0) or 0)
            material = float(params.get('material_consumido_m2', 0) or 0)
            m_op = float(params.get('merma_operativa_m2', params.get('merma_estimada_m2', 0)) or 0)
            return area, material, m_op

        if agrupar_por == 'categoria':
            grupos = {}
            for a in archivos:
                try:
                    params = json.loads(a.parametros_etiqueta) if a.parametros_etiqueta else {}
                except (ValueError, TypeError):
                    continue
                if 'merma_operativa_m2' not in params and 'merma_estimada_m2' not in params:
                    continue
                prod = a.producto
                cat = prod.categoria.nombre if prod and prod.categoria else 'Sin categoría'
                if cat not in grupos:
                    grupos[cat] = {'area_m2': 0, 'material_m2': 0, 'merma_m2': 0, 'lineas': 0}
                area, material, m_op = _get_params_merma(params)
                grupos[cat]['area_m2'] += area
                grupos[cat]['material_m2'] += material
                grupos[cat]['merma_m2'] += m_op
                grupos[cat]['lineas'] += 1
            for cat, vals in grupos.items():
                pct = (vals['merma_m2'] / vals['area_m2'] * 100) if vals['area_m2'] > 0 else 0
                datos_lista.append({
                    'nombre': cat, 'categoria': '—',
                    'area_facturada_m2': round(vals['area_m2'], 2),
                    'material_consumido_m2': round(vals['material_m2'], 2),
                    'merma_operativa_m2': round(vals['merma_m2'], 2),
                    'merma_operativa_pct': round(pct, 2),
                    'lineas': vals['lineas'],
                })

        elif agrupar_por == 'linea':
            for a in archivos:
                try:
                    params = json.loads(a.parametros_etiqueta) if a.parametros_etiqueta else {}
                except (ValueError, TypeError):
                    continue
                if 'merma_operativa_m2' not in params and 'merma_estimada_m2' not in params:
                    continue
                prod = a.producto
                cat = prod.categoria.nombre if prod and prod.categoria else 'Sin categoría'
                orden_num = a.orden.order_num if a.orden else '—'
                cliente = a.orden.client.nombre if a.orden and a.orden.client else '—'
                area, material, m_op = _get_params_merma(params)
                pct = (m_op / area * 100) if area > 0 else 0
                datos_lista.append({
                    'nombre': a.nombre_visible or '—',
                    'categoria': cat,
                    'orden_num': orden_num,
                    'cliente': cliente,
                    'area_facturada_m2': round(area, 2),
                    'material_consumido_m2': round(material, 2),
                    'merma_operativa_m2': round(m_op, 2),
                    'merma_operativa_pct': round(pct, 2),
                    'lineas': 1,
                })

        else:
            grupos = {}
            for a in archivos:
                try:
                    params = json.loads(a.parametros_etiqueta) if a.parametros_etiqueta else {}
                except (ValueError, TypeError):
                    continue
                if 'merma_operativa_m2' not in params and 'merma_estimada_m2' not in params:
                    continue
                prod = a.producto
                nombre = prod.nombre if prod else 'Sin producto'
                cat = prod.categoria.nombre if prod and prod.categoria else 'Sin categoría'
                key = prod.id if prod else 0
                if key not in grupos:
                    grupos[key] = {'nombre': nombre, 'categoria': cat, 'area_m2': 0, 'material_m2': 0, 'merma_m2': 0, 'lineas': 0}
                area, material, m_op = _get_params_merma(params)
                grupos[key]['area_m2'] += area
                grupos[key]['material_m2'] += material
                grupos[key]['merma_m2'] += m_op
                grupos[key]['lineas'] += 1
            for key, vals in grupos.items():
                pct = (vals['merma_m2'] / vals['area_m2'] * 100) if vals['area_m2'] > 0 else 0
                datos_lista.append({
                    'nombre': vals['nombre'],
                    'categoria': vals['categoria'],
                    'area_facturada_m2': round(vals['area_m2'], 2),
                    'material_consumido_m2': round(vals['material_m2'], 2),
                    'merma_operativa_m2': round(vals['merma_m2'], 2),
                    'merma_operativa_pct': round(pct, 2),
                    'lineas': vals['lineas'],
                })

    else:
        movimientos = Movimiento.query.filter(
            Movimiento.fecha >= fecha_inicio,
            Movimiento.fecha <= fecha_fin,
            Movimiento.tipo.notin_(['correccion_baja', 'correccion_alta'])
        ).all()

        if agrupar_por == 'categoria':
            datos = {}
            for m in movimientos:
                producto = m.producto
                if not producto:
                    continue
                cat = producto.categoria
                cat_nombre = cat.nombre if cat else 'Sin categoría'
                if cat_nombre not in datos:
                    datos[cat_nombre] = {'entradas': 0, 'consumos': 0, 'merma': 0}
                if m.tipo == 'entrada':
                    datos[cat_nombre]['entradas'] += m.cantidad
                elif m.tipo == 'consumo':
                    datos[cat_nombre]['consumos'] += m.cantidad
                elif m.tipo == 'merma':
                    datos[cat_nombre]['merma'] += m.cantidad
                elif m.tipo == 'sobrante':
                    datos[cat_nombre]['merma'] -= m.cantidad
            for cat, vals in datos.items():
                merma_val = vals['merma']
                pct = (merma_val / (vals['entradas'] + vals['consumos']) * 100) if (vals['entradas'] + vals['consumos']) > 0 else 0
                datos_lista.append({
                    'nombre': cat, 'categoria': '—',
                    'entradas': round(vals['entradas'], 2),
                    'consumos': round(vals['consumos'], 2),
                    'merma': round(merma_val, 2),
                    'porcentaje': round(pct, 2),
                })

        else:
            datos = {}
            for m in movimientos:
                producto = m.producto
                if not producto:
                    continue
                key = producto.id
                if key not in datos:
                    datos[key] = {
                        'nombre': producto.nombre,
                        'categoria': producto.categoria.nombre if producto.categoria else 'Sin categoría',
                        'entradas': 0, 'consumos': 0, 'merma': 0
                    }
                if m.tipo == 'entrada':
                    datos[key]['entradas'] += m.cantidad
                elif m.tipo == 'consumo':
                    datos[key]['consumos'] += m.cantidad
                elif m.tipo == 'merma':
                    datos[key]['merma'] += m.cantidad
                elif m.tipo == 'sobrante':
                    datos[key]['merma'] -= m.cantidad
            for key, vals in datos.items():
                merma_val = vals['merma']
                pct = (merma_val / (vals['entradas'] + vals['consumos']) * 100) if (vals['entradas'] + vals['consumos']) > 0 else 0
                datos_lista.append({
                    'nombre': vals['nombre'],
                    'categoria': vals['categoria'],
                    'entradas': round(vals['entradas'], 2),
                    'consumos': round(vals['consumos'], 2),
                    'merma': round(merma_val, 2),
                    'porcentaje': round(pct, 2),
                })

    def _get_sort_key(item):
        if sort == 'nombre':
            return (item.get('nombre') or '').lower()
        if sort == 'categoria':
            return (item.get('categoria') or '').lower()
        if sort == 'entradas':
            return item.get('entradas', 0)
        if sort == 'consumos':
            return item.get('consumos', 0)
        if sort == 'merma':
            return item.get('merma', item.get('merma_operativa_m2', 0))
        if sort == 'porcentaje':
            return item.get('porcentaje', item.get('merma_operativa_pct', 0))
        if sort == 'area_facturada':
            return item.get('area_facturada_m2', 0)
        if sort == 'material_consumido':
            return item.get('material_consumido_m2', 0)
        if sort == 'orden':
            return (item.get('orden_num') or '').lower()
        if sort == 'cliente':
            return (item.get('cliente') or '').lower()
        return item.get('merma', item.get('merma_operativa_m2', 0))

    datos_lista.sort(key=_get_sort_key, reverse=(order == 'desc'))

    if tipo_merma == 'estimada':
        top = sorted(datos_lista, key=lambda x: x['merma_operativa_m2'], reverse=True)[:10]
        labels = [d['nombre'][:25] for d in top]
        merma_values = [d['merma_operativa_m2'] for d in top]
    else:
        top = sorted(datos_lista, key=lambda x: abs(x['merma']), reverse=True)[:10]
        labels = [d['nombre'][:20] for d in top]
        merma_values = [round(d['merma'], 2) for d in top]
    pie_labels = labels
    pie_values = merma_values

    total_registros = len(datos_lista)
    total_pages = max(1, (total_registros + per_page - 1) // per_page)
    page = max(1, min(page, total_pages))
    offset = (page - 1) * per_page
    datos_paginados = datos_lista[offset:offset + per_page]

    return render_template('merma.html',
                           datos=datos_paginados,
                           total_registros=total_registros,
                           page=page,
                           total_pages=total_pages,
                           per_page=per_page,
                           periodo=periodo,
                           fecha_inicio=fecha_inicio.strftime('%Y-%m-%d'),
                           fecha_fin=fecha_fin.strftime('%Y-%m-%d'),
                           agrupar_por=agrupar_por,
                           tipo_merma=tipo_merma,
                           sort=sort,
                           order=order,
                           labels=labels,
                           merma_values=merma_values,
                           pie_labels=pie_labels,
                           pie_values=pie_values)

# ==========================================
# DESGLOSE DETALLADO DE MERMA POR PRODUCTO
# ==========================================
@inventario_bp.route('/producto/<int:producto_id>/desglose-merma')
@login_required
@permission_required('inventario', 'view')
def desglose_merma_producto(producto_id):
    producto = Producto.query.get_or_404(producto_id)
    
    archivos = ArchivoAdjunto.query.filter(
        ArchivoAdjunto.producto_id == producto_id,
        ArchivoAdjunto.parametros_etiqueta.isnot(None)
    ).order_by(ArchivoAdjunto.orden_id.desc()).all()
    
    lineas = []
    for a in archivos:
        try:
            params = json.loads(a.parametros_etiqueta) if a.parametros_etiqueta else {}
        except Exception:
            continue
        
        if 'merma_operativa_m2' not in params and 'merma_estimada_m2' not in params:
            continue
        
        orden = a.orden
        area = float(params.get('area_m2', 0) or 0)
        material = float(params.get('material_consumido_m2', 0) or 0)
        merma_op = float(params.get('merma_operativa_m2', params.get('merma_estimada_m2', 0)) or 0)
        merma_pct = (merma_op / area * 100) if area > 0 else 0
        
        lineas.append({
            'archivo_id': a.id,
            'orden_id': orden.id if orden else None,
            'orden_num': orden.order_num if orden else '—',
            'cliente': orden.client.nombre if orden and orden.client else '—',
            'fecha': orden.date if orden else None,
            'nombre_linea': a.nombre_visible,
            'cantidad': a.cantidad,
            'unidad': a.unidad,
            'ancho_cm': params.get('ancho', '—'),
            'alto_cm': params.get('alto', '—'),
            'n_paños': params.get('n_paños', 1),
            'filas': params.get('filas', 0),
            'columnas': params.get('columnas', 0),
            'area_facturada_m2': area,
            'material_consumido_m2': material,
            'largo_total_m': params.get('largo_total_m', 0),
            'merma_operativa_m2': merma_op,
            'merma_operativa_pct': merma_pct,
            'gap_usado_cm': params.get('gap_usado_cm', 6.5),
            'desglose_paños': params.get('desglose_paños', []),
        })
    
    total_area = sum(l['area_facturada_m2'] for l in lineas)
    total_material = sum(l['material_consumido_m2'] for l in lineas)
    total_merma = sum(l['merma_operativa_m2'] for l in lineas)
    total_pct = (total_merma / total_area * 100) if total_area > 0 else 0
    
    totales = {
        'area_facturada_m2': round(total_area, 2),
        'material_consumido_m2': round(total_material, 2),
        'merma_operativa_m2': round(total_merma, 2),
        'merma_operativa_pct': round(total_pct, 2),
        'total_lineas': len(lineas),
    }
    
    return render_template('desglose_merma_producto.html',
                           producto=producto,
                           lineas=lineas,
                           totales=totales)

# ==========================================
# MERMA DETALLADA POR ORDEN (vista del económico)
# ==========================================
@inventario_bp.route('/merma-por-orden')
@login_required
@permission_required('inventario', 'view')
def merma_por_orden():
    fecha_inicio_str = request.args.get('fecha_inicio')
    fecha_fin_str = request.args.get('fecha_fin')
    order_num = request.args.get('order_num', '').strip()
    producto_id = request.args.get('producto_id', type=int)

    hoy = datetime.utcnow()
    if fecha_inicio_str:
        try:
            fecha_inicio = datetime.strptime(fecha_inicio_str, '%Y-%m-%d')
        except Exception:
            fecha_inicio = hoy - timedelta(days=30)
    else:
        fecha_inicio = hoy - timedelta(days=30)

    if fecha_fin_str:
        try:
            fecha_fin = datetime.strptime(fecha_fin_str, '%Y-%m-%d') + timedelta(days=1)
        except Exception:
            fecha_fin = hoy + timedelta(days=1)
    else:
        fecha_fin = hoy + timedelta(days=1)

    query = ArchivoAdjunto.query.join(Order, ArchivoAdjunto.orden_id == Order.id).filter(
        Order.date >= fecha_inicio.date(),
        Order.date < fecha_fin.date(),
        ArchivoAdjunto.parametros_etiqueta.isnot(None)
    )

    if order_num:
        query = query.filter(Order.order_num.ilike(f'%{order_num}%'))
    if producto_id:
        query = query.filter(ArchivoAdjunto.producto_id == producto_id)

    archivos = query.all()

    ordenes = {}
    for a in archivos:
        try:
            params = json.loads(a.parametros_etiqueta) if a.parametros_etiqueta else {}
        except Exception:
            continue
        if 'merma_operativa_m2' not in params:
            continue
        orden = a.orden
        if not orden:
            continue
        key = orden.id
        if key not in ordenes:
            ordenes[key] = {
                'orden_id': orden.id,
                'orden_num': orden.order_num or 'Sin número',
                'cliente': orden.client.nombre if orden.client else 'Sin cliente',
                'fecha': orden.date,
                'estado': orden.column,
                'lineas': [],
                'total_area_m2': 0.0,
                'total_material_m2': 0.0,
                'total_merma_m2': 0.0,
            }
        ordenes[key]['lineas'].append({
            'archivo_id': a.id,
            'nombre': a.nombre_visible,
            'producto': a.producto.nombre if a.producto else '—',
            'producto_id': a.producto_id,
            'area_m2': float(params.get('area_m2', 0) or 0),
            'material_m2': float(params.get('material_consumido_m2', 0) or 0),
            'merma_m2': float(params.get('merma_operativa_m2', 0) or 0),
            'merma_pct': float(params.get('merma_operativa_pct', 0) or 0),
            'ancho_cm': params.get('ancho', '—'),
            'alto_cm': params.get('alto', '—'),
            'n_paños': params.get('n_paños', 1),
            'filas': params.get('filas', 0),
            'columnas': params.get('columnas', 0),
            'largo_total_m': float(params.get('largo_total_m', 0) or 0),
            'largo_etiquetas_m': float(params.get('largo_etiquetas_m', 0) or 0),
            'largo_gaps_m': float(params.get('largo_gaps_m', 0) or 0),
            'largo_cut_m': float(params.get('largo_cut_m', 0) or 0),
            'gap_usado_cm': params.get('gap_usado_cm', 6.5),
            'desglose_paños': params.get('desglose_paños', []),
        })
        ordenes[key]['total_area_m2'] += float(params.get('area_m2', 0) or 0)
        ordenes[key]['total_material_m2'] += float(params.get('material_consumido_m2', 0) or 0)
        ordenes[key]['total_merma_m2'] += float(params.get('merma_operativa_m2', 0) or 0)

    ordenes_lista = sorted(ordenes.values(), key=lambda x: x['fecha'] or datetime.min, reverse=True)

    total_area = sum(o['total_area_m2'] for o in ordenes_lista)
    total_material = sum(o['total_material_m2'] for o in ordenes_lista)
    total_merma = sum(o['total_merma_m2'] for o in ordenes_lista)
    pct_global = (total_merma / total_area * 100) if total_area > 0 else 0

    productos = Producto.query.filter(
        Producto.es_material_impresion == True
    ).order_by(Producto.nombre).all()

    return render_template('merma_por_orden.html',
                           ordenes=ordenes_lista,
                           productos=productos,
                           producto_seleccionado=producto_id,
                           order_num=order_num,
                           fecha_inicio=fecha_inicio.strftime('%Y-%m-%d'),
                           fecha_fin=(fecha_fin - timedelta(days=1)).strftime('%Y-%m-%d'),
                           total_area=round(total_area, 2),
                           total_material=round(total_material, 2),
                           total_merma=round(total_merma, 2),
                           pct_global=round(pct_global, 2))


# Rutas por área: se importan al final para que ya exista inventario_bp.
from . import routes_catalogos, routes_productos, routes_excel, routes_stock, routes_conteos  # noqa: E402,F401

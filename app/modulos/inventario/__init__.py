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
# ACCIONES ADMIN
# ==========================================
@inventario_bp.route('/producto/<int:producto_id>/borrar-historial', methods=['POST'])
@login_required
@admin_required
def borrar_historial(producto_id):
    producto = Producto.query.get_or_404(producto_id)
    Movimiento.query.filter_by(producto_id=producto.id).delete()
    producto.stock_comprometido = 0
    producto.stock_comprometido_metros = 0
    db.session.commit()
    flash(f'Historial de "{producto.nombre}" eliminado.', 'success')
    return redirect(url_for('inventario.detalle_producto', producto_id=producto.id))

@inventario_bp.route('/producto/<int:producto_id>/resetear-comprometido', methods=['POST'])
@login_required
@admin_required
def resetear_comprometido(producto_id):
    producto = Producto.query.get_or_404(producto_id)
    producto.stock_comprometido = 0
    producto.stock_comprometido_metros = 0
    db.session.commit()
    flash(f'Stock comprometido de "{producto.nombre}" reseteado a 0.', 'success')
    return redirect(url_for('inventario.detalle_producto', producto_id=producto.id))

@inventario_bp.route('/area/<int:area_id>/resetear-comprometido', methods=['POST'])
@login_required
@admin_required
def resetear_comprometido_area(area_id):
    area = Area.query.get_or_404(area_id)
    productos = Producto.query.filter_by(area_id=area.id).all()
    for p in productos:
        p.stock_comprometido = 0
        p.stock_comprometido_metros = 0
    db.session.commit()
    flash(f'Stock comprometido reseteado.', 'success')
    return redirect(url_for('inventario.index'))

# ==========================================
# COMPRAR
# ==========================================
@inventario_bp.route('/comprar', methods=['POST'])
@login_required
@economico_or_admin_required
def comprar():
    producto_id = request.form.get('producto_id', type=int)
    cantidad = request.form.get('cantidad', type=float)
    cantidad_metros = request.form.get('cantidad_metros', type=float)
    costo_unitario = request.form.get('costo', type=float, default=0.0)
    comentario = request.form.get('comentario', '').strip()
    proveedor_id = request.form.get('proveedor_id', type=int)

    if not producto_id or not cantidad or cantidad <= 0:
        flash('Datos inválidos.', 'danger')
        return redirect(url_for('inventario.index'))

    producto = Producto.query.get(producto_id)
    if not producto:
        flash('Producto no encontrado.', 'danger')
        return redirect(url_for('inventario.index'))

    producto.stock += cantidad
    if producto.largo_rollo and producto.largo_rollo > 0:
        metros_agregados = cantidad * producto.largo_rollo
        producto.stock_metros += metros_agregados
    elif producto.formato == 'hoja':
        metros_agregados = 0.0
    else:
        metros_agregados = cantidad_metros if cantidad_metros else cantidad
        producto.stock_metros += metros_agregados

    if costo_unitario > 0:
        producto.costo = costo_unitario
    else:
        costo_unitario = producto.costo

    costo_total = cantidad * costo_unitario
    producto.inversion_total += costo_total

    movimiento = Movimiento(
        producto_id=producto.id,
        tipo='entrada',
        cantidad=cantidad,
        cantidad_metros=metros_agregados,
        costo_unitario=costo_unitario,
        costo_total=costo_total,
        comentario=comentario or 'Compra',
        usuario_id=current_user.id,
        proveedor_id=proveedor_id if proveedor_id else None
    )
    db.session.add(movimiento)
    db.session.commit()

    verificar_y_notificar_stock_bajo(producto)
    flash(f'Compra registrada.', 'success')
    return redirect(url_for('inventario.detalle_producto', producto_id=producto.id))

# ==========================================
# AJUSTAR (solo correcciones de captura)
# ==========================================
@inventario_bp.route('/ajustar', methods=['POST'])
@login_required
@economico_or_admin_required
def ajustar():
    producto_id = request.form.get('producto_id', type=int)
    stock_real = request.form.get('stock_real', type=float)
    comentario = request.form.get('comentario', '').strip()

    if not producto_id or stock_real is None or stock_real < 0:
        flash('Datos inválidos.', 'danger')
        return redirect(url_for('inventario.index'))

    producto = Producto.query.get(producto_id)
    if not producto:
        flash('Producto no encontrado.', 'danger')
        return redirect(url_for('inventario.index'))

    diferencia = producto.stock - stock_real
    if diferencia == 0:
        flash('El stock ya coincide con el valor ingresado.', 'info')
        return redirect(url_for('inventario.detalle_producto', producto_id=producto.id))

    if stock_real < (producto.stock_comprometido or 0):
        flash(f'⚠️ Advertencia: El stock ingresado ({stock_real}) es menor que el comprometido en órdenes activas ({producto.stock_comprometido}). El stock disponible aparecerá en negativo.', 'warning')

    tipo = 'correccion_baja' if diferencia > 0 else 'correccion_alta'
    cantidad = abs(diferencia)

    producto.stock = stock_real
    producto.stock_metros = 0.0 if producto.formato == 'hoja' else stock_real * (producto.largo_rollo or 1)

    movimiento = Movimiento(
        producto_id=producto.id,
        tipo=tipo,
        cantidad=cantidad,
        cantidad_metros=cantidad * (producto.largo_rollo or 1),
        comentario=comentario or f'Corrección de captura ({tipo.replace("correccion_", "")})',
        usuario_id=current_user.id,
        tipo_ajuste='correccion'
    )
    db.session.add(movimiento)
    db.session.commit()

    verificar_y_notificar_stock_bajo(producto)
    flash('Corrección registrada. Para conteos físicos usa "Conteos semanales".', 'success')
    return redirect(url_for('inventario.detalle_producto', producto_id=producto.id))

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
# MOVIMIENTOS
# ==========================================
@inventario_bp.route('/movimientos-json/<int:producto_id>')
@login_required
@permission_required('inventario', 'view')
def movimientos_json(producto_id):
    producto = Producto.query.get_or_404(producto_id)
    movs = Movimiento.query.filter_by(producto_id=producto_id).order_by(Movimiento.fecha.desc()).limit(30).all()
    data = [{
        'id': m.id,
        'tipo': m.tipo,
        'cantidad': round(m.cantidad, 2),
        'cantidad_metros': round(m.cantidad_metros, 2) if m.cantidad_metros else None,
        'costo_unitario': round(m.costo_unitario, 2) if m.costo_unitario else None,
        'costo_total': round(m.costo_total, 2) if m.costo_total else None,
        'fecha': m.fecha.strftime('%d/%m/%Y %H:%M'),
        'comentario': m.comentario,
        'orden': m.orden.order_num if m.orden else None
    } for m in movs]
    return jsonify(data)

@inventario_bp.route('/movimientos', methods=['GET'])
@login_required
@permission_required('inventario', 'view')
def movimientos():
    producto_id = request.args.get('producto_id', type=int)
    categoria_id = request.args.get('categoria_id', type=int)
    tipo = request.args.get('tipo', '').strip()
    fecha_inicio_str = request.args.get('fecha_inicio')
    fecha_fin_str = request.args.get('fecha_fin')
    cliente_id = request.args.get('cliente_id', type=int)
    order_num = request.args.get('order_num', '').strip()
    export = request.args.get('export', '0') == '1'
    sort = request.args.get('sort', 'fecha')
    order = request.args.get('order', 'desc')
    page = request.args.get('page', 1, type=int)
    per_page = 20

    query = Movimiento.query.join(Producto, Movimiento.producto_id == Producto.id)

    if categoria_id:
        cat_ids = get_all_subcategory_ids(categoria_id)
        if cat_ids:
            query = query.filter(Producto.categoria_id.in_(cat_ids))
    if producto_id:
        query = query.filter(Movimiento.producto_id == producto_id)
    if tipo:
        query = query.filter(Movimiento.tipo == tipo)
    if fecha_inicio_str:
        try:
            fecha_inicio = datetime.strptime(fecha_inicio_str, '%Y-%m-%d')
            query = query.filter(Movimiento.fecha >= fecha_inicio)
        except (ValueError, TypeError):
            pass
    if fecha_fin_str:
        try:
            fecha_fin = datetime.strptime(fecha_fin_str, '%Y-%m-%d') + timedelta(days=1) - timedelta(seconds=1)
            query = query.filter(Movimiento.fecha <= fecha_fin)
        except (ValueError, TypeError):
            pass

    if cliente_id or order_num:
        query = query.join(Order, Movimiento.orden_id == Order.id)
        if cliente_id:
            query = query.filter(Order.client_id == cliente_id)
        if order_num:
            query = query.filter(Order.order_num.ilike(f'%{order_num}%'))

    # Consulta con todos los filtros aplicados, sin orden ni paginación: la usan
    # los gráficos para resumir todos los movimientos filtrados.
    query_filtrada = query

    if sort == 'fecha':
        sort_col = Movimiento.fecha
    elif sort == 'producto':
        sort_col = Producto.nombre
    elif sort == 'tipo':
        sort_col = Movimiento.tipo
    elif sort == 'cantidad':
        sort_col = Movimiento.cantidad
    elif sort == 'costo':
        sort_col = Movimiento.costo_total
    elif sort == 'categoria':
        sort_col = Producto.categoria_id
    else:
        sort_col = Movimiento.fecha

    if order == 'asc':
        query = query.order_by(sort_col.asc())
    else:
        query = query.order_by(sort_col.desc())

    query = query.options(
        joinedload(Movimiento.producto),
        joinedload(Movimiento.orden).joinedload(Order.client)
    )

    def _calcular_m2(lista):
        for m in lista:
            if m.producto and m.producto.es_material_impresion and m.producto.ancho_rollo and m.producto.ancho_rollo > 0:
                m.cantidad_metros_m2 = (m.cantidad_metros or 0) * m.producto.ancho_rollo
            else:
                m.cantidad_metros_m2 = None

    if export:
        # La exportación incluye todos los movimientos que cumplen los filtros,
        # no solo los de la página que se está viendo.
        todos = query.all()
        _calcular_m2(todos)
        return exportar_movimientos_excel(todos)

    paginated = query.paginate(page=page, per_page=per_page, error_out=False)
    movimientos = paginated.items
    total_movimientos = paginated.total
    total_pages = paginated.pages
    _calcular_m2(movimientos)

    chart_data = generar_datos_graficos_movimientos(query_filtrada)

    productos = Producto.query.order_by(Producto.nombre).all()
    categorias = Categoria.query.order_by(Categoria.nombre).all()
    clientes = Client.query.order_by(Client.nombre).all()
    tipos_lista = ['entrada', 'consumo', 'reserva', 'merma', 'sobrante', 'correccion_baja', 'correccion_alta']
    fecha_inicio_defecto = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
    fecha_fin_defecto = datetime.now().strftime('%Y-%m-%d')

    return render_template('movimientos.html',
                           movimientos=movimientos,
                           productos=productos,
                           categorias=categorias,
                           clientes=clientes,
                           cliente_seleccionado=cliente_id,
                           order_num=order_num,
                           tipos=tipos_lista,
                           producto_seleccionado=producto_id,
                           categoria_seleccionada=categoria_id,
                           tipo_seleccionado=tipo,
                           fecha_inicio=fecha_inicio_str or fecha_inicio_defecto,
                           fecha_fin=fecha_fin_str or fecha_fin_defecto,
                           chart_data=chart_data,
                           sort=sort,
                           order=order,
                           total_movimientos=total_movimientos,
                           page=page,
                           total_pages=total_pages,
                           per_page=per_page)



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
# CONTEO SEMANAL DEL ECONÓMICO
# ==========================================



@inventario_bp.route('/conteos-semanales')
@login_required
@permission_required('inventario', 'view')
def listar_conteos():
    from app.models import ConteoSemanal
    semana = request.args.get('semana', '').strip()
    producto_id = request.args.get('producto_id', type=int)

    query = ConteoSemanal.query
    if semana:
        query = query.filter(ConteoSemanal.semana == semana)
    if producto_id:
        query = query.filter(ConteoSemanal.producto_id == producto_id)

    conteos = query.order_by(ConteoSemanal.fecha.desc()).all()

    semanas_resumen = {}
    for c in conteos:
        if c.semana not in semanas_resumen:
            semanas_resumen[c.semana] = {
                'semana': c.semana,
                'total_conteos': 0,
                'total_merma_imprevista_m2': 0.0,
                'total_merma_operativa_m2': 0.0,
                'fecha_primera': c.fecha,
            }
        semanas_resumen[c.semana]['total_conteos'] += 1
        semanas_resumen[c.semana]['total_merma_imprevista_m2'] += c.merma_imprevista_m2 or 0
        semanas_resumen[c.semana]['total_merma_operativa_m2'] += c.merma_operativa_semana_m2 or 0

    semanas_lista = sorted(semanas_resumen.values(), key=lambda x: x['semana'], reverse=True)

    # Productos contables: rollos + tintas/consumibles (por producto o por categoría)
    productos = get_productos_consumibles_para_conteo()

    return render_template('conteos_semanales.html',
                           conteos=conteos,
                           semanas_lista=semanas_lista,
                           productos=productos,
                           semana_seleccionada=semana,
                           producto_seleccionado=producto_id)


@inventario_bp.route('/conteos-semanales/nuevo', methods=['GET', 'POST'])
@login_required
@economico_or_admin_required
def nuevo_conteo():
    from app.models import ConteoSemanal

    if request.method == 'POST':
        producto_id = request.form.get('producto_id', type=int)
        stock_fisico_unidades = request.form.get('stock_fisico_unidades', type=float)
        comentario = request.form.get('comentario', '').strip()
        fecha_str = request.form.get('fecha', '').strip()

        if not producto_id or stock_fisico_unidades is None or stock_fisico_unidades < 0:
            flash('Datos inválidos. Verifica producto y unidades.', 'danger')
            return redirect(url_for('inventario.nuevo_conteo'))

        producto = Producto.query.get(producto_id)
        if not producto:
            flash('Producto no encontrado.', 'danger')
            return redirect(url_for('inventario.nuevo_conteo'))

        if fecha_str:
            try:
                fecha_conteo = datetime.strptime(fecha_str, '%Y-%m-%d')
            except Exception:
                fecha_conteo = datetime.utcnow()
        else:
            fecha_conteo = datetime.utcnow()

        semana = ConteoSemanal.semana_iso(fecha_conteo)

        # ¿Es un rollo (tiene largo_rollo) o una unidad tipo tinta?
        es_rollo = bool(producto.largo_rollo and producto.largo_rollo > 0)

        stock_sistema_unidades = producto.stock or 0.0
        diferencia_unidades = stock_sistema_unidades - stock_fisico_unidades

        if es_rollo:
            # ---- Producto tipo ROLLO ----
            largo_rollo = producto.largo_rollo
            ancho_rollo = producto.ancho_rollo or 1.34

            stock_sistema_metros = producto.stock_metros or 0.0
            stock_fisico_metros = stock_fisico_unidades * largo_rollo
            stock_fisico_m2 = stock_fisico_metros * ancho_rollo
            stock_sistema_m2 = stock_sistema_metros * ancho_rollo

            diferencia_metros = stock_sistema_metros - stock_fisico_metros
            diferencia_m2 = stock_sistema_m2 - stock_fisico_m2

            merma_operativa_m2 = _calcular_merma_operativa_semana(semana)
            merma_imprevista_m2 = diferencia_m2 - merma_operativa_m2
            merma_imprevista_metros = merma_imprevista_m2 / ancho_rollo if ancho_rollo > 0 else 0
        else:
            # ---- Producto tipo UNIDAD (tintas, solventes, etc.) ----
            # No hay conversión a metros/m². La pérdida es directamente en unidades.
            stock_sistema_metros = 0.0
            stock_fisico_metros = 0.0
            diferencia_metros = 0.0
            diferencia_m2 = 0.0
            merma_operativa_m2 = 0.0
            merma_imprevista_m2 = 0.0
            merma_imprevista_metros = 0.0

        conteo = ConteoSemanal(
            producto_id=producto.id,
            usuario_id=current_user.id,
            fecha=fecha_conteo,
            semana=semana,
            stock_sistema_unidades=stock_sistema_unidades,
            stock_sistema_metros=stock_sistema_metros,
            stock_fisico_unidades=stock_fisico_unidades,
            stock_fisico_metros=stock_fisico_metros,
            diferencia_unidades=diferencia_unidades,
            diferencia_metros=diferencia_metros,
            merma_operativa_semana_m2=merma_operativa_m2,
            merma_imprevista_metros=merma_imprevista_metros,
            merma_imprevista_m2=merma_imprevista_m2,
            comentario=comentario
        )
        db.session.add(conteo)

        if abs(diferencia_unidades) > 0.001:
            tipo = 'merma' if diferencia_unidades > 0 else 'sobrante'
            producto.stock = stock_fisico_unidades
            if es_rollo:
                producto.stock_metros = stock_fisico_metros
            mov = Movimiento(
                producto_id=producto.id,
                tipo=tipo,
                cantidad=abs(diferencia_unidades),
                cantidad_metros=abs(diferencia_metros) if es_rollo else None,
                comentario=f'Conteo semanal {semana}: {comentario or "ajuste por conteo"}',
                usuario_id=current_user.id,
                tipo_ajuste='conteo'
            )
            db.session.add(mov)

        db.session.commit()

        flash(f'Conteo registrado para la semana {semana}.', 'success')
        return redirect(url_for('inventario.reporte_conteos', semana=semana))

    # Productos contables: rollos + tintas/consumibles (por producto o por categoría)
    productos = get_productos_consumibles_para_conteo()

    return render_template('form_conteo_semanal.html',
                           productos=productos,
                           hoy=datetime.utcnow().strftime('%Y-%m-%d'))


@inventario_bp.route('/conteos-semanales/editar/<int:conteo_id>', methods=['GET', 'POST'])
@login_required
@economico_or_admin_required
def editar_conteo(conteo_id):
    from app.models import ConteoSemanal
    conteo = ConteoSemanal.query.get_or_404(conteo_id)
    producto = conteo.producto
    es_rollo = bool(producto and producto.largo_rollo and producto.largo_rollo > 0)

    if request.method == 'POST':
        # ---- Revertir ajuste anterior ----
        if producto:
            mov = Movimiento.query.filter(
                Movimiento.producto_id == producto.id,
                Movimiento.tipo_ajuste == 'conteo',
                Movimiento.comentario.ilike(f'%{conteo.semana}%')
            ).order_by(Movimiento.fecha.desc()).first()
            if mov:
                producto.stock += conteo.diferencia_unidades
                if es_rollo:
                    producto.stock_metros += conteo.diferencia_metros
                db.session.delete(mov)

        nuevo_stock_fisico = request.form.get('stock_fisico_unidades', type=float)
        nuevo_comentario = request.form.get('comentario', '').strip()
        nueva_fecha_str = request.form.get('fecha', '').strip()

        if nuevo_stock_fisico is None or nuevo_stock_fisico < 0:
            flash('Stock físico inválido.', 'danger')
            return redirect(url_for('inventario.editar_conteo', conteo_id=conteo_id))

        stock_sistema_unidades = conteo.stock_sistema_unidades
        diferencia_unidades = stock_sistema_unidades - nuevo_stock_fisico

        if es_rollo:
            largo_rollo = producto.largo_rollo or 1
            ancho_rollo = producto.ancho_rollo or 1.34

            stock_sistema_metros = conteo.stock_sistema_metros
            stock_fisico_metros = nuevo_stock_fisico * largo_rollo
            stock_fisico_m2 = stock_fisico_metros * ancho_rollo
            stock_sistema_m2 = stock_sistema_metros * ancho_rollo

            diferencia_metros = stock_sistema_metros - stock_fisico_metros
            diferencia_m2 = stock_sistema_m2 - stock_fisico_m2

            merma_operativa_m2 = _calcular_merma_operativa_semana(conteo.semana)
            merma_imprevista_m2 = diferencia_m2 - merma_operativa_m2
            merma_imprevista_metros = merma_imprevista_m2 / ancho_rollo if ancho_rollo > 0 else 0
        else:
            stock_sistema_metros = 0.0
            stock_fisico_metros = 0.0
            diferencia_metros = 0.0
            diferencia_m2 = 0.0
            merma_operativa_m2 = 0.0
            merma_imprevista_m2 = 0.0
            merma_imprevista_metros = 0.0

        conteo.stock_fisico_unidades = nuevo_stock_fisico
        conteo.stock_fisico_metros = stock_fisico_metros
        conteo.diferencia_unidades = diferencia_unidades
        conteo.diferencia_metros = diferencia_metros
        conteo.merma_operativa_semana_m2 = merma_operativa_m2
        conteo.merma_imprevista_metros = merma_imprevista_metros
        conteo.merma_imprevista_m2 = merma_imprevista_m2
        conteo.comentario = nuevo_comentario
        if nueva_fecha_str:
            try:
                conteo.fecha = datetime.strptime(nueva_fecha_str, '%Y-%m-%d')
            except (ValueError, TypeError):
                pass

        if producto and abs(diferencia_unidades) > 0.001:
            tipo = 'merma' if diferencia_unidades > 0 else 'sobrante'
            producto.stock = nuevo_stock_fisico
            if es_rollo:
                producto.stock_metros = stock_fisico_metros
            mov = Movimiento(
                producto_id=producto.id,
                tipo=tipo,
                cantidad=abs(diferencia_unidades),
                cantidad_metros=abs(diferencia_metros) if es_rollo else None,
                comentario=f'Conteo semanal {conteo.semana}: {nuevo_comentario or "ajuste por conteo"}',
                usuario_id=current_user.id,
                tipo_ajuste='conteo'
            )
            db.session.add(mov)
        elif producto:
            producto.stock = nuevo_stock_fisico
            if es_rollo:
                producto.stock_metros = stock_fisico_metros

        db.session.commit()
        flash('Conteo actualizado correctamente.', 'success')
        return redirect(url_for('inventario.reporte_conteos', semana=conteo.semana))

    productos = get_productos_consumibles_para_conteo()

    return render_template('form_conteo_semanal.html',
                           productos=productos,
                           conteo=conteo,
                           hoy=conteo.fecha.strftime('%Y-%m-%d') if conteo.fecha else datetime.now().strftime('%Y-%m-%d'))


@inventario_bp.route('/conteos-semanales/eliminar/<int:conteo_id>', methods=['POST'])
@login_required
@economico_or_admin_required
def eliminar_conteo(conteo_id):
    from app.models import ConteoSemanal
    conteo = ConteoSemanal.query.get_or_404(conteo_id)
    producto = conteo.producto
    es_rollo = bool(producto and producto.largo_rollo and producto.largo_rollo > 0)

    # Revertir ajuste de stock
    if producto:
        mov = Movimiento.query.filter(
            Movimiento.producto_id == producto.id,
            Movimiento.tipo_ajuste == 'conteo',
            Movimiento.comentario.ilike(f'%{conteo.semana}%')
        ).order_by(Movimiento.fecha.desc()).first()
        if mov:
            producto.stock += conteo.diferencia_unidades
            if es_rollo:
                producto.stock_metros += conteo.diferencia_metros
            db.session.delete(mov)
    
    db.session.delete(conteo)
    db.session.commit()
    flash('Conteo eliminado y stock revertido.', 'success')
    return redirect(url_for('inventario.reporte_conteos', semana=conteo.semana))


@inventario_bp.route('/conteos-semanales/eliminar-semana/<semana>', methods=['POST'])
@login_required
@economico_or_admin_required
def eliminar_conteos_semana(semana):
    from app.models import ConteoSemanal
    conteos = ConteoSemanal.query.filter_by(semana=semana).all()
    
    for conteo in conteos:
        producto = conteo.producto
        es_rollo = bool(producto and producto.largo_rollo and producto.largo_rollo > 0)
        if producto:
            mov = Movimiento.query.filter(
                Movimiento.producto_id == producto.id,
                Movimiento.tipo_ajuste == 'conteo',
                Movimiento.comentario.ilike(f'%{semana}%')
            ).order_by(Movimiento.fecha.desc()).first()
            if mov:
                producto.stock += conteo.diferencia_unidades
                if es_rollo:
                    producto.stock_metros += conteo.diferencia_metros
                db.session.delete(mov)
        db.session.delete(conteo)
    
    db.session.commit()
    flash(f'Todos los conteos de la semana {semana} han sido eliminados y el stock revertido.', 'success')
    return redirect(url_for('inventario.listar_conteos'))


@inventario_bp.route('/conteos-semanales/reporte')
@login_required
@permission_required('inventario', 'view')
def reporte_conteos():
    from app.models import ConteoSemanal

    semana = request.args.get('semana', ConteoSemanal.semana_iso())

    # ============================================================
    # Convertir la semana ISO (ej. "2026-W40") a lenguaje natural
    # ============================================================
    semana_natural = semana
    try:
        year, week = semana.split('-W')
        year, week = int(year), int(week)
        lunes = datetime.fromisocalendar(year, week, 1)
        domingo = lunes + timedelta(days=6)

        meses = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio',
                 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']

        if lunes.month == domingo.month:
            rango = f"{lunes.day} al {domingo.day} de {meses[lunes.month - 1]} de {lunes.year}"
        elif lunes.year == domingo.year:
            rango = (f"{lunes.day} de {meses[lunes.month - 1]} "
                     f"al {domingo.day} de {meses[domingo.month - 1]} de {lunes.year}")
        else:
            rango = (f"{lunes.day} de {meses[lunes.month - 1]} de {lunes.year} "
                     f"al {domingo.day} de {meses[domingo.month - 1]} de {domingo.year}")

        semana_natural = f"Semana del {rango}"
    except Exception:
        pass

    conteos = ConteoSemanal.query.filter_by(semana=semana).order_by(ConteoSemanal.fecha.desc()).all()

    # ============================================================
    # Detectar tipos de conteo presentes en la semana
    # ============================================================
    tiene_rollos = False
    tiene_tintas = False
    total_faltante_unidades = 0.0   # tintas que faltan (sistema > físico)
    total_sobrante_unidades = 0.0   # tintas que sobran (físico > sistema)
    total_conteos_rollos = 0
    total_conteos_tintas = 0

    for c in conteos:
        p = c.producto
        es_rollo = bool(p and p.largo_rollo and p.largo_rollo > 0)
        if es_rollo:
            tiene_rollos = True
            total_conteos_rollos += 1
        else:
            tiene_tintas = True
            total_conteos_tintas += 1
            dif = c.diferencia_unidades or 0
            if dif > 0:
                total_faltante_unidades += dif
            elif dif < 0:
                total_sobrante_unidades += abs(dif)

    # ============================================================
    # Agrupar por producto (para compatibilidad hacia atrás)
    # ============================================================
    por_producto = {}
    for c in conteos:
        pid = c.producto_id
        if pid not in por_producto:
            por_producto[pid] = {
                'producto': c.producto,
                'conteos': [],
                'total_diferencia_m2': 0.0,
                'total_merma_operativa_m2': 0.0,
                'total_merma_imprevista_m2': 0.0,
            }
        por_producto[pid]['conteos'].append(c)
        por_producto[pid]['total_diferencia_m2'] += (c.diferencia_metros or 0) * (c.producto.ancho_rollo or 1.34)
        por_producto[pid]['total_merma_operativa_m2'] += c.merma_operativa_semana_m2 or 0
        por_producto[pid]['total_merma_imprevista_m2'] += c.merma_imprevista_m2 or 0

    total_diferencia_m2 = sum(v['total_diferencia_m2'] for v in por_producto.values())
    total_merma_operativa_m2 = sum(v['total_merma_operativa_m2'] for v in por_producto.values())
    total_merma_imprevista_m2 = sum(v['total_merma_imprevista_m2'] for v in por_producto.values())

    # ============================================================
    # Órdenes procesadas en la semana (solo si hay conteos de rollos)
    # ============================================================
    ordenes_lista = []
    if tiene_rollos:
        try:
            year, week = semana.split('-W')
            year, week = int(year), int(week)
            lunes = datetime.fromisocalendar(year, week, 1)
            domingo = lunes + timedelta(days=7)
        except Exception:
            lunes = datetime.utcnow()
            domingo = lunes + timedelta(days=7)

        archivos_semana = ArchivoAdjunto.query.join(Order, ArchivoAdjunto.orden_id == Order.id).filter(
            Order.date >= lunes.date(),
            Order.date < domingo.date(),
            ArchivoAdjunto.parametros_etiqueta.isnot(None)
        ).all()

        merma_por_orden = {}
        for a in archivos_semana:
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
            if key not in merma_por_orden:
                merma_por_orden[key] = {
                    'orden_id': orden.id,
                    'orden_num': orden.order_num or 'Sin número',
                    'cliente': orden.client.nombre if orden.client else 'Sin cliente',
                    'fecha': orden.date,
                    'lineas': [],
                    'total_area_m2': 0.0,
                    'total_material_m2': 0.0,
                    'total_merma_m2': 0.0,
                }
            merma_por_orden[key]['lineas'].append({
                'nombre': a.nombre_visible,
                'producto': a.producto.nombre if a.producto else '—',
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
                'gap_usado_cm': params.get('gap_usado_cm', 6.5),
                'desglose_paños': params.get('desglose_paños', []),
            })
            merma_por_orden[key]['total_area_m2'] += float(params.get('area_m2', 0) or 0)
            merma_por_orden[key]['total_material_m2'] += float(params.get('material_consumido_m2', 0) or 0)
            merma_por_orden[key]['total_merma_m2'] += float(params.get('merma_operativa_m2', 0) or 0)

        ordenes_lista = sorted(merma_por_orden.values(), key=lambda x: x['total_merma_m2'], reverse=True)

    semanas_disponibles = sorted(
        {c.semana for c in ConteoSemanal.query.all()},
        reverse=True
    )

    return render_template('reporte_conteos.html',
                           semana=semana,
                           semana_natural=semana_natural,
                           conteos=conteos,
                           por_producto=por_producto,
                           ordenes_lista=ordenes_lista,
                           total_diferencia_m2=round(total_diferencia_m2, 2),
                           total_merma_operativa_m2=round(total_merma_operativa_m2, 2),
                           total_merma_imprevista_m2=round(total_merma_imprevista_m2, 2),
                           semanas_disponibles=semanas_disponibles,
                           tiene_rollos=tiene_rollos,
                           tiene_tintas=tiene_tintas,
                           total_faltante_unidades=round(total_faltante_unidades, 2),
                           total_sobrante_unidades=round(total_sobrante_unidades, 2),
                           total_conteos_rollos=total_conteos_rollos,
                           total_conteos_tintas=total_conteos_tintas)


@inventario_bp.route('/conteos-semanales/eliminar/<int:conteo_id>', methods=['POST'])
@login_required
@admin_required
def eliminar_conteo_admin(conteo_id):
    """Ruta antigua mantenida por compatibilidad. Redirige a la nueva."""
    return redirect(url_for('inventario.eliminar_conteo', conteo_id=conteo_id))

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
from . import routes_catalogos, routes_productos, routes_excel  # noqa: E402,F401

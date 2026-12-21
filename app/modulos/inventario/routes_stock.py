"""Rutas que cambian o muestran el stock de inventario.

Comprar (entrada), ajustar (corrección de captura), borrar historial y poner
a cero lo comprometido (de un producto o de un área antigua), movimientos de
un producto en JSON y la pantalla de movimientos con filtros, gráficos y
exportación a Excel. Pantallas: detalle_producto (formularios de compra y
ajuste) y movimientos.

Se importa al final de __init__.py, después de crear el blueprint.
"""
from datetime import datetime, timedelta

from flask import render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from sqlalchemy.orm import joinedload

from app import db
from app.decorators import permission_required
from app.models import Area, Categoria, Client, Movimiento, Order, Producto

from . import inventario_bp, admin_required, economico_or_admin_required
from .services import (
    verificar_y_notificar_stock_bajo,
    get_all_subcategory_ids,
    exportar_movimientos_excel,
    generar_datos_graficos_movimientos,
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

    # Resumen (entradas, consumos, merma): suma todos los movimientos del
    # filtro, no solo los de la página visible.
    totales_por_tipo = dict(
        query_filtrada.with_entities(Movimiento.tipo, db.func.sum(Movimiento.cantidad))
        .group_by(Movimiento.tipo).all()
    )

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
                           totales_por_tipo=totales_por_tipo,
                           sort=sort,
                           order=order,
                           total_movimientos=total_movimientos,
                           page=page,
                           total_pages=total_pages,
                           per_page=per_page)

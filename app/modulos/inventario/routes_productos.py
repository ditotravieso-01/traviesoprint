"""Rutas de productos de inventario.

Panel principal (totales, gráfico de stock de 30 días y merma del mes),
listados (todos, por categoría, por área antigua), crear, editar, eliminar,
duplicar, detalle con su gráfico de saldo, y la API de atributos por
categoría que usa form_producto.js. Pantallas: inventario, todos_productos,
productos_por_categoria, form_producto y detalle_producto.

Se importa al final de __init__.py, después de crear el blueprint.
"""
from datetime import datetime, timedelta
import json

from flask import render_template, request, redirect, url_for, flash, jsonify, current_app
from flask_login import login_required, current_user
from sqlalchemy import func

from app import db
from app.decorators import permission_required
from app.models import (
    Area, ArchivoAdjunto, Atributo, Categoria, Movimiento, Order, OrdenProducto,
    Producto, Proveedor, TipoProducto, Ubicacion, Unidad,
)

from . import inventario_bp, economico_or_admin_required
from .services import (
    verificar_y_notificar_stock_bajo,
    get_categoria_options,
    get_all_subcategory_ids,
    get_grupo_atributos_para_categoria,
    calcular_merma_estimada_producto,
)


# ==========================================
# DASHBOARD
# ==========================================
@inventario_bp.route('/')
@login_required
@permission_required('inventario', 'view')
def index():
    total_productos = Producto.query.count()
    stock_total = db.session.query(func.sum(Producto.stock)).scalar() or 0
    stock_metros_total = db.session.query(func.sum(Producto.stock_metros)).scalar() or 0
    productos = Producto.query.all()
    stock_m2_total = 0
    for p in productos:
        if p.es_material_impresion and p.ancho_rollo and p.ancho_rollo > 0:
            stock_m2_total += (p.stock_metros or 0) * p.ancho_rollo
        else:
            stock_m2_total += (p.stock_metros or 0)
    stock_m2_total = round(stock_m2_total, 2)
    valor_total = db.session.query(func.sum(Producto.inversion_total)).scalar() or 0
    criticos = Producto.query.filter(
        Producto.stock > 0,
        Producto.stock_minimo.isnot(None),
        Producto.stock_minimo > 0,
        Producto.stock < Producto.stock_minimo
    ).count()

    ultimos_movimientos = Movimiento.query.order_by(Movimiento.fecha.desc()).limit(10).all()
    for m in ultimos_movimientos:
        if m.producto and m.producto.es_material_impresion and m.producto.ancho_rollo and m.producto.ancho_rollo > 0:
            metros = m.cantidad_metros if m.cantidad_metros else m.cantidad
            m.cantidad_m2 = metros * m.producto.ancho_rollo
        else:
            m.cantidad_m2 = None

    root_cats = Categoria.query.filter_by(parent_id=None).order_by(Categoria.nombre).all()
    categorias_data = []
    for cat in root_cats:
        cat_ids = get_all_subcategory_ids(cat.id)
        productos_cat = Producto.query.filter(Producto.categoria_id.in_(cat_ids)).all()
        categorias_data.append({
            'categoria': cat,
            'total_productos': len(productos_cat),
            'stock_total': sum(p.stock or 0 for p in productos_cat),
            'inversion_total': sum(p.inversion_total or 0 for p in productos_cat)
        })

    hoy = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    inicio = hoy - timedelta(days=30)
    movs_30d = Movimiento.query.filter(Movimiento.fecha >= inicio).order_by(Movimiento.fecha).all()

    TIPOS_SUMAN = ['entrada', 'entrada_ajuste', 'sobrante', 'correccion_alta']
    TIPOS_RESTAN = ['consumo', 'salida_ajuste', 'merma', 'correccion_baja']

    stock_actual_total = db.session.query(func.sum(Producto.stock)).scalar() or 0
    net_change = 0
    for m in movs_30d:
        if m.tipo in TIPOS_SUMAN:
            net_change += m.cantidad
        elif m.tipo in TIPOS_RESTAN:
            net_change -= m.cantidad

    saldo = stock_actual_total - net_change
    fechas = []
    valores = []

    for d in range(31):
        fecha = inicio + timedelta(days=d)
        fechas.append(fecha.strftime('%d/%m'))
        dia_movs = [m for m in movs_30d if m.fecha.date() == fecha.date()]
        for m in dia_movs:
            if m.tipo in TIPOS_SUMAN:
                saldo += m.cantidad
            elif m.tipo in TIPOS_RESTAN:
                saldo -= m.cantidad
        valores.append(round(saldo, 2))

    inicio_mes = datetime.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    archivos_mes = ArchivoAdjunto.query.filter(
        ArchivoAdjunto.parametros_etiqueta.isnot(None)
    ).join(Order, ArchivoAdjunto.orden_id == Order.id).filter(
        Order.date >= inicio_mes.date()
    ).all()

    merma_operativa_ordenes_m2 = 0.0
    area_facturada_mes_m2 = 0.0
    for a in archivos_mes:
        try:
            params = json.loads(a.parametros_etiqueta) if a.parametros_etiqueta else {}
        except Exception:
            continue
        if 'merma_operativa_m2' in params or 'merma_estimada_m2' in params:
            merma_operativa_ordenes_m2 += float(
                params.get('merma_operativa_m2', params.get('merma_estimada_m2', 0)) or 0
            )
            area_facturada_mes_m2 += float(params.get('area_m2', 0) or 0)

    try:
        from app.models import ConteoSemanal
        conteos_mes = ConteoSemanal.query.filter(
            ConteoSemanal.fecha >= inicio_mes
        ).all()
    except Exception:
        current_app.logger.exception('No se pudieron leer los conteos del mes')
        conteos_mes = []

    merma_bruta_conteos_m2 = 0.0
    merma_imprevista_conteos_m2 = 0.0
    merma_operativa_conteos_m2 = 0.0
    for c in conteos_mes:
        ancho = (c.producto.ancho_rollo if c.producto else None) or 1.34
        merma_bruta_conteos_m2 += (c.diferencia_metros or 0) * ancho
        merma_imprevista_conteos_m2 += (c.merma_imprevista_m2 or 0)
        merma_operativa_conteos_m2 += (c.merma_operativa_semana_m2 or 0)

    if conteos_mes:
        merma_mes_m2 = merma_bruta_conteos_m2
        merma_mes_origen = 'conteo'
    else:
        merma_mes_m2 = merma_operativa_ordenes_m2
        merma_mes_origen = 'órdenes'

    if area_facturada_mes_m2 > 0:
        area_base_m2 = area_facturada_mes_m2
    else:
        area_base_m2 = stock_m2_total if stock_m2_total > 0 else 1.0

    merma_mes_pct = (merma_mes_m2 / area_base_m2 * 100) if area_base_m2 > 0 else 0

    return render_template('inventario.html',
                           total_productos=total_productos,
                           stock_total=round(stock_total, 2),
                           stock_metros_total=round(stock_metros_total, 2),
                           stock_m2_total=stock_m2_total,
                           valor_total=round(valor_total, 2),
                           criticos=criticos,
                           ultimos_movimientos=ultimos_movimientos,
                           categorias_data=categorias_data,
                           merma_estimada_mes_m2=round(merma_mes_m2, 2),
                           merma_estimada_mes_pct=round(merma_mes_pct, 1),
                           merma_mes_origen=merma_mes_origen,
                           merma_operativa_ordenes_m2=round(merma_operativa_ordenes_m2, 2),
                           merma_bruta_conteos_m2=round(merma_bruta_conteos_m2, 2),
                           merma_imprevista_conteos_m2=round(merma_imprevista_conteos_m2, 2),
                           fechas_json=fechas,
                           valores_json=valores)

# ==========================================
# TODOS LOS PRODUCTOS
# ==========================================
@inventario_bp.route('/todos')
@login_required
@permission_required('inventario', 'view')
def todos_productos():
    categoria_id = request.args.get('categoria', type=int)
    search = request.args.get('search', '').strip()
    sort = request.args.get('sort', 'nombre')
    order = request.args.get('order', 'asc')
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    per_page = max(10, min(per_page, 500))

    query = Producto.query
    if categoria_id:
        cat_ids = get_all_subcategory_ids(categoria_id)
        if cat_ids:
            query = query.filter(Producto.categoria_id.in_(cat_ids))
    if search:
        query = query.filter(Producto.nombre.ilike(f'%{search}%'))

    if sort == 'nombre':
        col = Producto.nombre
    elif sort == 'stock':
        col = Producto.stock
    elif sort == 'disponible':
        col = (Producto.stock - Producto.stock_comprometido).label('disponible')
    elif sort == 'comprometido':
        col = Producto.stock_comprometido
    elif sort == 'costo':
        col = Producto.costo
    elif sort == 'categoria':
        col = Producto.categoria_id
    else:
        col = Producto.nombre

    if order == 'desc':
        query = query.order_by(col.desc())
    else:
        query = query.order_by(col.asc())

    paginated = query.paginate(page=page, per_page=per_page, error_out=False)
    productos = paginated.items
    total = paginated.total
    total_pages = paginated.pages

    for p in productos:
        p.disponible = (p.stock or 0) - (p.stock_comprometido or 0)
        p.disponible_metros = (p.stock_metros or 0) - (p.stock_comprometido_metros or 0)
        if p.es_material_impresion and p.ancho_rollo and p.ancho_rollo > 0:
            p.stock_metros_m2 = (p.stock_metros or 0) * p.ancho_rollo
            p.comprometido_metros_m2 = (p.stock_comprometido_metros or 0) * p.ancho_rollo
            p.disponible_metros_m2 = (p.disponible_metros or 0) * p.ancho_rollo
        else:
            p.stock_metros_m2 = p.stock_metros or 0
            p.comprometido_metros_m2 = p.stock_comprometido_metros or 0
            p.disponible_metros_m2 = p.disponible_metros or 0

    categorias = Categoria.query.order_by(Categoria.nombre).all()
    categoria_options = get_categoria_options()
    proveedores = Proveedor.query.order_by(Proveedor.nombre).all()

    return render_template('todos_productos.html',
                           productos=productos,
                           categorias=categorias,
                           categoria_options=categoria_options,
                           categoria_seleccionada=categoria_id,
                           search=search,
                           sort=sort,
                           order=order,
                           proveedores=proveedores,
                           page=page,
                           total=total,
                           total_pages=total_pages,
                           per_page=per_page)

# ==========================================
# PRODUCTOS POR CATEGORÍA
# ==========================================
@inventario_bp.route('/categoria/<int:categoria_id>')
@login_required
@permission_required('inventario', 'view')
def productos_por_categoria(categoria_id):
    cat = Categoria.query.get_or_404(categoria_id)
    subcategoria_id = request.args.get('subcategoria', type=int)
    search = request.args.get('search', '').strip()
    sort = request.args.get('sort', 'nombre')
    order = request.args.get('order', 'asc')
    page = request.args.get('page', 1, type=int)
    per_page = 20

    cat_ids = get_all_subcategory_ids(categoria_id)
    query = Producto.query.filter(Producto.categoria_id.in_(cat_ids))

    if subcategoria_id:
        sub_ids = get_all_subcategory_ids(subcategoria_id)
        if sub_ids:
            query = query.filter(Producto.categoria_id.in_(sub_ids))

    if search:
        query = query.filter(Producto.nombre.ilike(f'%{search}%'))

    if sort == 'nombre':
        col = Producto.nombre
    elif sort == 'stock':
        col = Producto.stock
    elif sort == 'disponible':
        col = (Producto.stock - Producto.stock_comprometido).label('disponible')
    elif sort == 'comprometido':
        col = Producto.stock_comprometido
    elif sort == 'costo':
        col = Producto.costo
    elif sort == 'categoria':
        col = Producto.categoria_id
    else:
        col = Producto.nombre

    if order == 'desc':
        query = query.order_by(col.desc())
    else:
        query = query.order_by(col.asc())

    paginated = query.paginate(page=page, per_page=per_page, error_out=False)
    productos = paginated.items
    total = paginated.total
    total_pages = paginated.pages

    for p in productos:
        p.disponible = (p.stock or 0) - (p.stock_comprometido or 0)
        p.disponible_metros = (p.stock_metros or 0) - (p.stock_comprometido_metros or 0)
        if p.es_material_impresion and p.ancho_rollo and p.ancho_rollo > 0:
            p.stock_metros_m2 = (p.stock_metros or 0) * p.ancho_rollo
            p.comprometido_metros_m2 = (p.stock_comprometido_metros or 0) * p.ancho_rollo
            p.disponible_metros_m2 = (p.disponible_metros or 0) * p.ancho_rollo
        else:
            p.stock_metros_m2 = p.stock_metros or 0
            p.comprometido_metros_m2 = p.stock_comprometido_metros or 0
            p.disponible_metros_m2 = p.disponible_metros or 0

    subcategorias = Categoria.query.filter_by(parent_id=cat.id).order_by(Categoria.nombre).all()
    categoria_options = get_categoria_options()
    proveedores = Proveedor.query.order_by(Proveedor.nombre).all()

    return render_template('productos_por_categoria.html',
                           categoria=cat,
                           productos=productos,
                           subcategorias=subcategorias,
                           subcategoria_seleccionada=subcategoria_id,
                           search=search,
                           sort=sort,
                           order=order,
                           categoria_options=categoria_options,
                           proveedores=proveedores,
                           page=page,
                           total=total,
                           total_pages=total_pages,
                           per_page=per_page)

# ==========================================
# CREAR PRODUCTO
# ==========================================
@inventario_bp.route('/crear', methods=['GET', 'POST'])
@login_required
@economico_or_admin_required
def crear_producto():
    categorias = Categoria.query.order_by(Categoria.nombre).all()
    areas = Area.query.order_by(Area.nombre).all()
    ubicaciones = Ubicacion.query.order_by(Ubicacion.nombre).all()
    tipos = TipoProducto.query.order_by(TipoProducto.nombre).all()
    unidades = Unidad.query.order_by(Unidad.nombre).all()
    categoria_options = get_categoria_options()

    if request.method == 'POST':
        nombre = request.form.get('nombre', '').strip()
        descripcion = request.form.get('descripcion', '').strip()
        costo = request.form.get('costo', type=float, default=0.0)
        stock = request.form.get('stock', type=float, default=0.0)
        stock_metros = request.form.get('stock_metros', type=float, default=0.0)
        stock_minimo = request.form.get('stock_minimo', type=float, default=0.0)
        categoria_id = request.form.get('categoria_id', type=int)
        area_id = request.form.get('area_id', type=int)
        ubicacion_id = request.form.get('ubicacion_id', type=int)
        tipo_producto_id = request.form.get('tipo_producto_id', type=int)
        unidad_id = request.form.get('unidad_id', type=int)
        ancho_rollo = request.form.get('ancho_rollo', type=float)
        gap_panno_cm = request.form.get('gap_panno_cm', type=float, default=6.5)
        merma_porcentaje = request.form.get('merma_porcentaje', type=float, default=0.0)
        largo_rollo = request.form.get('largo_rollo', type=float)
        fecha_vencimiento = request.form.get('fecha_vencimiento', '')
        es_material_impresion = request.form.get('es_material_impresion') == 'on'
        es_consumible = request.form.get('es_consumible') == 'on'

        # ===== NUEVO (Fase 2): formato de hoja =====
        formato = request.form.get('formato', 'rollo')
        area_por_hoja = request.form.get('area_por_hoja', type=float, default=0.0)
        ancho_util_hoja = request.form.get('ancho_util_hoja', type=float, default=0.0)
        # ===========================================

        atributos_extra = {}
        if categoria_id:
            grupo = get_grupo_atributos_para_categoria(categoria_id)
            if grupo:
                for attr in grupo.atributos.all():
                    val = request.form.get(f'attr_{attr.nombre}', '').strip()
                    if val:
                        if attr.tipo == 'numero':
                            try:
                                val = float(val)
                            except (ValueError, TypeError):
                                val = 0
                        elif attr.tipo == 'booleano':
                            val = val == '1' or val == 'on' or val == 'true'
                        atributos_extra[attr.nombre] = val

        if not nombre or not categoria_id:
            flash('Nombre y categoría son obligatorios.', 'danger')
            return render_template('form_producto.html', categorias=categorias, areas=areas,
                                   ubicaciones=ubicaciones, tipos=tipos, unidades=unidades,
                                   categoria_options=categoria_options)

        if Producto.query.filter_by(nombre=nombre).first():
            flash('Ya existe un producto con ese nombre.', 'danger')
            return render_template('form_producto.html', categorias=categorias, areas=areas,
                                   ubicaciones=ubicaciones, tipos=tipos, unidades=unidades,
                                   categoria_options=categoria_options)

        if largo_rollo and largo_rollo > 0 and stock > 0 and not stock_metros:
            stock_metros = stock * largo_rollo

        producto = Producto(
            nombre=nombre,
            descripcion=descripcion,
            costo=costo,
            stock=stock,
            stock_metros=stock_metros,
            stock_minimo=stock_minimo,
            categoria_id=categoria_id,
            area_id=area_id if area_id else None,
            ubicacion_id=ubicacion_id if ubicacion_id else None,
            tipo_producto_id=tipo_producto_id if tipo_producto_id else None,
            unidad_id=unidad_id if unidad_id else None,
            ancho_rollo=ancho_rollo,
            gap_panno_cm=gap_panno_cm if gap_panno_cm is not None else 6.5,
            merma_porcentaje=merma_porcentaje,
            largo_rollo=largo_rollo,
            inversion_total=0.0,
            es_material_impresion=es_material_impresion,
            es_consumible=es_consumible,
            formato=formato,
            area_por_hoja=area_por_hoja,
            ancho_util_hoja=ancho_util_hoja,
                atributos_extra=atributos_extra if atributos_extra else None
        )
        if fecha_vencimiento:
            try:
                producto.fecha_vencimiento = datetime.strptime(fecha_vencimiento, '%Y-%m-%d').date()
            except (ValueError, TypeError):
                pass

        db.session.add(producto)
        db.session.commit()

        if stock > 0:
            movimiento = Movimiento(
                producto_id=producto.id,
                tipo='entrada',
                cantidad=stock,
                cantidad_metros=stock_metros,
                comentario='Stock inicial',
                usuario_id=current_user.id
            )
            db.session.add(movimiento)
            db.session.commit()

        verificar_y_notificar_stock_bajo(producto)

        flash(f'Producto "{nombre}" creado correctamente.', 'success')
        return redirect(url_for('inventario.productos_por_categoria', categoria_id=producto.categoria_id))

    return render_template('form_producto.html', producto=None, categorias=categorias, areas=areas,
                           ubicaciones=ubicaciones, tipos=tipos, unidades=unidades,
                           categoria_options=categoria_options)

# ==========================================
# EDITAR PRODUCTO
# ==========================================
@inventario_bp.route('/editar/<int:producto_id>', methods=['GET', 'POST'])
@login_required
@economico_or_admin_required
def editar_producto(producto_id):
    producto = Producto.query.get_or_404(producto_id)
    categorias = Categoria.query.order_by(Categoria.nombre).all()
    areas = Area.query.order_by(Area.nombre).all()
    ubicaciones = Ubicacion.query.order_by(Ubicacion.nombre).all()
    tipos = TipoProducto.query.order_by(TipoProducto.nombre).all()
    unidades = Unidad.query.order_by(Unidad.nombre).all()
    categoria_options = get_categoria_options()

    if request.method == 'POST':
        producto.nombre = request.form.get('nombre', '').strip()
        producto.descripcion = request.form.get('descripcion', '').strip()
        producto.costo = request.form.get('costo', type=float, default=0.0)
        producto.stock_minimo = request.form.get('stock_minimo', type=float, default=0.0)
        producto.categoria_id = request.form.get('categoria_id', type=int) or None
        producto.area_id = request.form.get('area_id', type=int) or None
        producto.ubicacion_id = request.form.get('ubicacion_id', type=int) or None
        producto.tipo_producto_id = request.form.get('tipo_producto_id', type=int) or None
        producto.unidad_id = request.form.get('unidad_id', type=int) or None
        producto.ancho_rollo = request.form.get('ancho_rollo', type=float)
        producto.largo_rollo = request.form.get('largo_rollo', type=float)
        gap_panno_cm = request.form.get('gap_panno_cm', type=float)
        producto.gap_panno_cm = gap_panno_cm if gap_panno_cm is not None else 6.5
        producto.merma_porcentaje = request.form.get('merma_porcentaje', type=float, default=0.0)
        producto.es_material_impresion = request.form.get('es_material_impresion') == 'on'
        producto.es_consumible = request.form.get('es_consumible') == 'on'
        producto.formato = request.form.get('formato', 'rollo')
        producto.area_por_hoja = request.form.get('area_por_hoja', type=float, default=0.0)
        producto.ancho_util_hoja = request.form.get('ancho_util_hoja', type=float, default=0.0)
        fecha_vencimiento = request.form.get('fecha_vencimiento', '')
        stock_metros = request.form.get('stock_metros', type=float)
        if stock_metros is not None:
            producto.stock_metros = stock_metros

        atributos_extra = {}
        if producto.categoria_id:
            grupo = get_grupo_atributos_para_categoria(producto.categoria_id)
            if grupo:
                for attr in grupo.atributos.all():
                    val = request.form.get(f'attr_{attr.nombre}', '').strip()
                    if val:
                        if attr.tipo == 'numero':
                            try:
                                val = float(val)
                            except (ValueError, TypeError):
                                val = 0
                        elif attr.tipo == 'booleano':
                            val = val == '1' or val == 'on' or val == 'true'
                        atributos_extra[attr.nombre] = val

        producto.atributos_extra = atributos_extra if atributos_extra else None

        if fecha_vencimiento:
            try:
                producto.fecha_vencimiento = datetime.strptime(fecha_vencimiento, '%Y-%m-%d').date()
            except (ValueError, TypeError):
                producto.fecha_vencimiento = None
        else:
            producto.fecha_vencimiento = None

        db.session.commit()
        verificar_y_notificar_stock_bajo(producto)
        flash(f'Producto "{producto.nombre}" actualizado.', 'success')
        return redirect(url_for('inventario.detalle_producto', producto_id=producto.id))

    return render_template('form_producto.html', producto=producto, categorias=categorias, areas=areas,
                           ubicaciones=ubicaciones, tipos=tipos, unidades=unidades,
                           categoria_options=categoria_options)

# ==========================================
# ELIMINAR / DUPLICAR PRODUCTO
# ==========================================
@inventario_bp.route('/eliminar/<int:producto_id>', methods=['POST'])
@login_required
@economico_or_admin_required
def eliminar_producto(producto_id):
    producto = Producto.query.get_or_404(producto_id)
    if Movimiento.query.filter_by(producto_id=producto.id).first():
        flash('No se puede eliminar un producto con movimientos.', 'danger')
        return redirect(url_for('inventario.productos_por_categoria', categoria_id=producto.categoria_id or 0))
    if OrdenProducto.query.filter_by(producto_id=producto.id).first():
        flash('No se puede eliminar un producto asociado a órdenes.', 'danger')
        return redirect(url_for('inventario.productos_por_categoria', categoria_id=producto.categoria_id or 0))
    nombre = producto.nombre
    db.session.delete(producto)
    db.session.commit()
    flash(f'Producto "{nombre}" eliminado.', 'success')
    return redirect(url_for('inventario.index'))

@inventario_bp.route('/duplicar/<int:producto_id>', methods=['POST'])
@login_required
@economico_or_admin_required
def duplicar_producto(producto_id):
    original = Producto.query.get_or_404(producto_id)
    # El nombre es único: si la copia ya existe, "Copia de X (2)", "(3)"...
    nombre_copia = f"Copia de {original.nombre}"
    n = 2
    while Producto.query.filter_by(nombre=nombre_copia).first():
        nombre_copia = f"Copia de {original.nombre} ({n})"
        n += 1
    nueva = Producto(
        nombre=nombre_copia,
        descripcion=original.descripcion,
        costo=original.costo,
        stock=0,
        stock_metros=0,
        stock_minimo=original.stock_minimo,
        categoria_id=original.categoria_id,
        area_id=original.area_id,
        ubicacion_id=original.ubicacion_id,
        tipo_producto_id=original.tipo_producto_id,
        unidad_id=original.unidad_id,
        ancho_rollo=original.ancho_rollo,
        largo_rollo=original.largo_rollo,
        gap_panno_cm=original.gap_panno_cm,
        merma_porcentaje=original.merma_porcentaje,
        fecha_vencimiento=original.fecha_vencimiento,
        inversion_total=0.0,
        es_material_impresion=original.es_material_impresion,
        es_consumible=original.es_consumible,
        formato=original.formato,
        area_por_hoja=original.area_por_hoja,
        ancho_util_hoja=original.ancho_util_hoja,
        atributos_extra=original.atributos_extra
    )
    db.session.add(nueva)
    db.session.commit()
    flash(f'Producto "{original.nombre}" duplicado correctamente.', 'success')
    return redirect(url_for('inventario.editar_producto', producto_id=nueva.id))

# ==========================================
# DETALLE DE PRODUCTO
# ==========================================
@inventario_bp.route('/producto/<int:producto_id>')
@login_required
@permission_required('inventario', 'view')
def detalle_producto(producto_id):
    producto = Producto.query.get_or_404(producto_id)
    producto.disponible = producto.get_stock_unidades_disponible()
    producto.disponible_metros = producto.get_stock_metros_disponible()
    if producto.es_material_impresion and producto.ancho_rollo and producto.ancho_rollo > 0:
        producto.stock_m2 = (producto.stock_metros or 0) * producto.ancho_rollo
        producto.disponible_m2 = (producto.disponible_metros or 0) * producto.ancho_rollo
    else:
        producto.stock_m2 = producto.stock_metros or 0
        producto.disponible_m2 = producto.disponible_metros or 0

    movimientos = Movimiento.query.filter_by(producto_id=producto_id).order_by(Movimiento.fecha.asc()).all()
    saldo = 0
    saldo_metros = 0
    fechas = []
    saldos = []
    saldos_metros = []

    from datetime import timezone
    # Usa la zona horaria configurada en el Sistema Operativo (localhost)
    tz_local = datetime.now().astimezone().tzinfo

    TIPOS_SUMAN = ['entrada', 'entrada_ajuste', 'sobrante', 'correccion_alta']
    TIPOS_RESTAN = ['consumo', 'salida_ajuste', 'merma', 'correccion_baja']

    for m in movimientos:
        # AQUI ESTA EL ARREGLO DE LA HORA
        if m.fecha and m.fecha.tzinfo is None and tz_local:
            fecha_local = m.fecha.replace(tzinfo=timezone.utc).astimezone(tz_local)
        else:
            fecha_local = m.fecha 

        if m.tipo in TIPOS_SUMAN:
            saldo += m.cantidad
            saldo_metros += m.cantidad_metros if m.cantidad_metros is not None else m.cantidad
        elif m.tipo in TIPOS_RESTAN:
            saldo -= m.cantidad
            saldo_metros -= m.cantidad_metros or m.cantidad
            
        fechas.append(fecha_local.strftime('%Y-%m-%d %H:%M'))
        saldos.append(round(saldo, 2))
        saldos_metros.append(round(saldo_metros, 2))
        
    if not fechas:
        fechas.append(datetime.now().strftime('%Y-%m-%d %H:%M'))
        saldos.append(round(producto.stock, 2))
        saldos_metros.append(round(producto.stock_metros, 2))
        
    if len(fechas) > 50:
        fechas = fechas[-50:]
        saldos = saldos[-50:]
        saldos_metros = saldos_metros[-50:]

    movimientos_recientes = Movimiento.query.filter_by(producto_id=producto_id).order_by(Movimiento.fecha.desc()).limit(50).all()
    for m in movimientos_recientes:
        if m.fecha and m.fecha.tzinfo is None and tz_local:
            m.fecha_local = m.fecha.replace(tzinfo=timezone.utc).astimezone(tz_local)
        else:
            m.fecha_local = m.fecha
    proveedores = Proveedor.query.order_by(Proveedor.nombre).all()

    merma_estimada = calcular_merma_estimada_producto(producto_id)

    return render_template('detalle_producto.html',
                           producto=producto,
                           movimientos=movimientos_recientes,
                           proveedores=proveedores,
                           merma_estimada=merma_estimada,
                           fechas_json=fechas,
                           saldos_json=saldos,
                           saldos_metros_json=saldos_metros)

# ==========================================
# API ATRIBUTOS DINÁMICOS (con herencia)
# ==========================================
@inventario_bp.route('/api/atributos-por-categoria/<int:categoria_id>')
@login_required
@permission_required('inventario', 'view')
def api_atributos_por_categoria(categoria_id):
    cat = Categoria.query.get_or_404(categoria_id)
    grupo = get_grupo_atributos_para_categoria(categoria_id)
    atributos = []
    if grupo:
        atributos = [{
            'id': a.id,
            'nombre': a.nombre,
            'etiqueta': a.etiqueta,
            'tipo': a.tipo,
            'requerido': a.requerido,
            'opciones': a.opciones.split(',') if a.opciones else []
        } for a in grupo.atributos.order_by(Atributo.orden).all()]

    return jsonify({
        'atributos': atributos,
        'es_material_impresion': cat.es_material_impresion,
        'es_consumible': cat.es_consumible,
        'grupo_origen': grupo.nombre if grupo else None,
        'grupo_categoria': grupo.categoria.nombre if grupo and grupo.categoria else None
    })

# ==========================================
# LEGACY
# ==========================================
@inventario_bp.route('/area/<int:area_id>')
@login_required
@permission_required('inventario', 'view')
def productos_por_area(area_id):
    area = Area.query.get_or_404(area_id)
    cat = Categoria.query.filter_by(nombre=area.nombre).first()
    if cat:
        return redirect(url_for('inventario.productos_por_categoria', categoria_id=cat.id))
    productos = Producto.query.filter_by(area_id=area_id).first()
    if productos and productos.categoria_id:
        return redirect(url_for('inventario.productos_por_categoria', categoria_id=productos.categoria_id))
    flash('No se encontró una categoría equivalente para esta área.', 'warning')
    return redirect(url_for('inventario.index'))

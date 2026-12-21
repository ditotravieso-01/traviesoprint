"""Funciones auxiliares de inventario: cálculos y consultas sin petición HTTP.

- Aviso de stock bajo (notificación a quien puede editar inventario).
- Árbol de categorías, subcategorías y herencia de grupos de atributos.
- Productos que entran en el conteo semanal.
- Merma operativa estimada por producto y por semana (m², desde los
  parámetros de etiqueta guardados en cada ArchivoAdjunto).
- Excel y datos de gráficos de la pantalla de movimientos.

__init__.py las reexporta, así que `from app.modulos.inventario import X`
sigue funcionando.
"""
from datetime import datetime, timedelta
from collections import defaultdict
import io
import json

import openpyxl
from flask import send_file, url_for
from openpyxl.styles import Font, Alignment, PatternFill
from sqlalchemy import func

from app.models import (
    ArchivoAdjunto, Categoria, GrupoAtributos, Movimiento, Order, Permiso, Producto, User,
)
from app.services.notification_service import notificar_usuarios


# ==========================================
# NOTIFICAR STOCK BAJO
# ==========================================
def verificar_y_notificar_stock_bajo(producto):
    if not producto or producto.stock_minimo is None or producto.stock_minimo <= 0:
        return
    if producto.stock < producto.stock_minimo:
        roles_notificar = Permiso.roles_with_permission('inventario', 'edit')
        usuarios = User.query.filter(
            User.role.in_(list(roles_notificar)),
            User.is_active == True,  # noqa: E712
        ).all()
        if not usuarios:
            return
        mensaje = f"⚠️ Stock crítico: {producto.nombre} (stock: {producto.stock:.2f} {producto.unidad or 'u'}, mínimo: {producto.stock_minimo:.2f})"
        enlace = url_for('inventario.detalle_producto', producto_id=producto.id, _external=True)
        usuario_ids = [u.id for u in usuarios]
        notificar_usuarios(
            usuario_ids=usuario_ids,
            mensaje=mensaje,
            tipo='stock_bajo',
            order_id=None,
            enlace=enlace
        )

# ==========================================
# AUXILIARES DE CATEGORÍAS
# ==========================================
def get_categoria_options(cats=None, nivel=0):
    if cats is None:
        cats = Categoria.query.filter_by(parent_id=None).order_by(Categoria.nombre).all()
    options = []
    for cat in cats:
        if nivel == 0:
            display = cat.nombre
        else:
            display = ('　' * (nivel - 1)) + '└─ ' + cat.nombre
        options.append({
            'id': cat.id,
            'nombre': display,
            'nombre_puro': cat.nombre,
            'nivel': nivel,
        })
        children = Categoria.query.filter_by(parent_id=cat.id).order_by(Categoria.nombre).all()
        options.extend(get_categoria_options(children, nivel + 1))
    return options

def get_all_subcategory_ids(categoria_id):
    if not categoria_id:
        return []
    cat = Categoria.query.get(categoria_id)
    if not cat:
        return []
    ids = [cat.id]
    def get_child_ids(parent):
        children = Categoria.query.filter_by(parent_id=parent.id).all()
        for child in children:
            ids.append(child.id)
            get_child_ids(child)
    get_child_ids(cat)
    return ids

def get_grupo_atributos_para_categoria(categoria_id):
    if not categoria_id:
        return None
    cat = Categoria.query.get(categoria_id)
    while cat:
        grupo = GrupoAtributos.query.filter_by(categoria_id=cat.id).first()
        if grupo:
            return grupo
        cat = cat.parent
    return None

# ==========================================
# AUXILIAR: PRODUCTOS QUE SE PUEDEN CONTAR
# ==========================================
def get_productos_consumibles_para_conteo():
    """
    Devuelve los productos que se pueden contar semanalmente:
    - Productos con es_consumible=True marcado directo, O
    - Productos cuya categoría (o algún ancestro) sea es_consumible=True.

    Incluye rollos (material de impresión) y consumibles por unidad.
    """
    # 1. Los marcados directamente en el producto
    productos = list(Producto.query.filter(
        Producto.es_consumible == True
    ).all())

    ids_ya = {p.id for p in productos}

    # 2. Los que heredan de su categoría
    cat_ids_cons = set()
    for c in Categoria.query.filter_by(es_consumible=True).all():
        for cid in get_all_subcategory_ids(c.id):
            cat_ids_cons.add(cid)

    if cat_ids_cons:
        extra_query = Producto.query.filter(Producto.categoria_id.in_(cat_ids_cons))
        if ids_ya:
            extra_query = extra_query.filter(~Producto.id.in_(ids_ya))
        productos.extend(extra_query.all())

    # Ordenar alfabéticamente (case-insensitive)
    productos.sort(key=lambda x: (x.nombre or '').lower())
    return productos

# ==========================================
# MERMA OPERATIVA ACUMULADA POR PRODUCTO
# ==========================================
def calcular_merma_estimada_producto(producto_id):
    archivos = ArchivoAdjunto.query.filter(
        ArchivoAdjunto.producto_id == producto_id,
        ArchivoAdjunto.parametros_etiqueta.isnot(None)
    ).all()

    area_facturada = 0.0
    material_consumido = 0.0
    merma_operativa = 0.0
    merma_borde = 0.0
    merma_cut = 0.0
    merma_gap = 0.0
    merma_interna = 0.0
    total_lineas = 0
    ordenes_ids = set()

    for a in archivos:
        try:
            params = json.loads(a.parametros_etiqueta) if a.parametros_etiqueta else {}
        except Exception:
            continue
        if 'merma_operativa_m2' not in params and 'merma_estimada_m2' not in params:
            continue

        area_facturada += float(params.get('area_m2', 0) or 0)
        material_consumido += float(params.get('material_consumido_m2', 0) or 0)
        merma_operativa += float(params.get('merma_operativa_m2', params.get('merma_estimada_m2', 0)) or 0)
        merma_borde += float(params.get('merma_borde_rollo_m2', 0) or 0)
        merma_cut += float(params.get('merma_cut_marks_m2', 0) or 0)
        merma_gap += float(params.get('merma_gap_m2', 0) or 0)
        merma_interna += float(params.get('merma_interna_m2', 0) or 0)
        total_lineas += 1
        if a.orden_id:
            ordenes_ids.add(a.orden_id)

    if total_lineas == 0:
        return None

    merma_pct = (merma_operativa / area_facturada * 100) if area_facturada > 0 else 0

    return {
        'area_facturada_m2': round(area_facturada, 2),
        'material_consumido_m2': round(material_consumido, 2),
        'merma_operativa_m2': round(merma_operativa, 2),
        'merma_operativa_pct': round(merma_pct, 2),
        'merma_borde_rollo_m2': round(merma_borde, 2),
        'merma_cut_marks_m2': round(merma_cut, 2),
        'merma_gap_m2': round(merma_gap, 2),
        'merma_interna_m2': round(merma_interna, 2),
        'total_lineas': total_lineas,
        'total_ordenes': len(ordenes_ids),
    }

def exportar_movimientos_excel(movimientos):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Movimientos'
    headers = ['ID', 'Producto', 'Categoría', 'Tipo', 'Cantidad', 'Cantidad (m lineales)', 'Área (m²)', 'Costo', 'Fecha', 'Comentario', 'Orden']
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal='center')
        cell.fill = PatternFill(start_color='D3D3D3', end_color='D3D3D3', fill_type='solid')
    for row_idx, mov in enumerate(movimientos, 2):
        ws.cell(row=row_idx, column=1, value=mov.id)
        ws.cell(row=row_idx, column=2, value=mov.producto.nombre if mov.producto else '')
        ws.cell(row=row_idx, column=3, value=mov.producto.categoria.nombre if mov.producto and mov.producto.categoria else '')
        ws.cell(row=row_idx, column=4, value=mov.tipo)
        ws.cell(row=row_idx, column=5, value=round(mov.cantidad, 2))
        ws.cell(row=row_idx, column=6, value=round(mov.cantidad_metros, 2) if mov.cantidad_metros else '')
        if mov.producto and mov.producto.es_material_impresion and mov.producto.ancho_rollo:
            area = (mov.cantidad_metros or 0) * mov.producto.ancho_rollo
            ws.cell(row=row_idx, column=7, value=round(area, 2) if area else '')
        else:
            ws.cell(row=row_idx, column=7, value='')
        if mov.tipo == 'entrada' and mov.costo_total:
            ws.cell(row=row_idx, column=8, value=round(mov.costo_total, 2))
        else:
            ws.cell(row=row_idx, column=8, value='')
        ws.cell(row=row_idx, column=9, value=mov.fecha.strftime('%Y-%m-%d %H:%M') if mov.fecha else '')
        ws.cell(row=row_idx, column=10, value=mov.comentario or '')
        ws.cell(row=row_idx, column=11, value=mov.orden.order_num if mov.orden else '')
    for col in range(1, len(headers)+1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(col)].width = 18
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return send_file(output,
                     as_attachment=True,
                     download_name=f'movimientos_{datetime.now().strftime("%Y%m%d")}.xlsx',
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

def generar_datos_graficos_movimientos(query_filtrada):
    """Datos de los 3 gráficos de la pantalla de movimientos.

    Recibe la consulta de movimientos con los filtros de la pantalla ya
    aplicados (sin orden ni paginación) y resume TODOS los que la cumplen,
    no solo los de la página visible. Las sumas se hacen en la BD con GROUP BY,
    así que no carga los movimientos en memoria.

    Devuelve un dict con:
      - fechas / datasets: evolución diaria de la cantidad por tipo (línea).
      - pie_labels / pie_values: cantidad total por tipo (distribución).
      - top_labels / top_values: los 10 productos con más cantidad movida.
    """
    TIPOS_ORDEN = ['entrada', 'consumo', 'reserva', 'merma', 'sobrante', 'correccion_baja', 'correccion_alta']
    colores = {
        'entrada':          '#10b981',
        'consumo':          '#f59e0b',
        'reserva':          '#3b82f6',
        'merma':            '#dc2626',
        'sobrante':         '#0ea5e9',
        'correccion_baja':  '#92400e',
        'correccion_alta':  '#3730a3',
    }
    suma = func.sum(Movimiento.cantidad)

    # Evolución diaria: solo los tipos conocidos, una serie por tipo.
    dia = func.date(Movimiento.fecha)
    dict_diario = defaultdict(lambda: {t: 0 for t in TIPOS_ORDEN})
    filas_dia = query_filtrada.with_entities(dia, Movimiento.tipo, suma).group_by(dia, Movimiento.tipo).all()
    for fecha, tipo_mov, total in filas_dia:
        fecha_key = str(fecha)[:10]  # SQLite devuelve 'YYYY-MM-DD'; otros motores, date
        if tipo_mov in TIPOS_ORDEN:
            dict_diario[fecha_key][tipo_mov] += total or 0
    fechas_ordenadas = sorted(dict_diario.keys())
    datasets = []
    for t in TIPOS_ORDEN:
        data = [round(dict_diario[fecha].get(t, 0), 2) for fecha in fechas_ordenadas]
        if any(data):
            datasets.append({
                'label': t.replace('_', ' ').title(),
                'data': data,
                'borderColor': colores.get(t, '#888'),
                'backgroundColor': colores.get(t, '#888') + '40',
                'fill': False,
                'tension': 0.3
            })

    # Distribución por tipo (todos los tipos, en el orden habitual).
    totales_tipo = dict(query_filtrada.with_entities(Movimiento.tipo, suma).group_by(Movimiento.tipo).all())
    orden_tipos = [t for t in TIPOS_ORDEN if t in totales_tipo] + \
                  sorted(t for t in totales_tipo if t not in TIPOS_ORDEN)
    pie_labels = orden_tipos
    pie_values = [round(totales_tipo[t] or 0, 2) for t in orden_tipos]

    # Top 10 productos por cantidad movida (la consulta ya une con productos).
    filas_top = (query_filtrada
                 .with_entities(Producto.nombre, suma)
                 .group_by(Producto.id, Producto.nombre)
                 .order_by(suma.desc(), Producto.nombre)
                 .limit(10)
                 .all())
    top_labels = [nombre for nombre, _total in filas_top]
    top_values = [round(total or 0, 2) for _nombre, total in filas_top]

    return {
        'fechas': fechas_ordenadas,
        'datasets': datasets,
        'pie_labels': pie_labels,
        'pie_values': pie_values,
        'top_labels': top_labels,
        'top_values': top_values
    }

def _calcular_merma_operativa_semana(semana):
    try:
        year, week = semana.split('-W')
        year, week = int(year), int(week)
    except Exception:
        return 0.0

    lunes = datetime.fromisocalendar(year, week, 1)
    domingo = lunes + timedelta(days=7)

    archivos = ArchivoAdjunto.query.join(Order, ArchivoAdjunto.orden_id == Order.id).filter(
        Order.date >= lunes.date(),
        Order.date < domingo.date(),
        ArchivoAdjunto.parametros_etiqueta.isnot(None)
    ).all()

    total = 0.0
    for a in archivos:
        try:
            params = json.loads(a.parametros_etiqueta) if a.parametros_etiqueta else {}
        except Exception:
            continue
        total += float(params.get('merma_operativa_m2', params.get('merma_estimada_m2', 0)) or 0)
    return round(total, 4)

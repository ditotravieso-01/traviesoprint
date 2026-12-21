"""Rutas de exportar e importar productos en Excel (.xlsx).

Exportar: el usuario elige columnas y, si quiere, una categoría (incluye sus
subcategorías). Importar: lee la primera hoja, reconoce las columnas por el
texto de la cabecera y crea o actualiza productos por nombre; puede
sobrescribir stock y comprometido. Pantallas: exportar_productos e
importar_productos.

Se importa al final de __init__.py, después de crear el blueprint.
"""
from datetime import datetime, timedelta, date
import io
import json
import unicodedata

import openpyxl
from flask import render_template, request, redirect, url_for, flash, send_file, current_app
from flask_login import login_required, current_user
from openpyxl.styles import Font, Alignment, PatternFill

from app import db
from app.models import Area, Categoria, Movimiento, Producto, Unidad

from . import inventario_bp, economico_or_admin_required
from .services import get_categoria_options, get_all_subcategory_ids


# ==========================================
# EXPORTAR PRODUCTOS
# ==========================================
@inventario_bp.route('/exportar', methods=['GET', 'POST'])
@login_required
@economico_or_admin_required
def exportar_productos():
    if request.method == 'POST':
        columnas = request.form.getlist('columnas')
        if not columnas:
            flash('Selecciona al menos una columna.', 'danger')
            return redirect(url_for('inventario.exportar_productos'))

        categoria_id = request.form.get('categoria_id', type=int)
        query = Producto.query
        if categoria_id:
            cat_ids = get_all_subcategory_ids(categoria_id)
            if cat_ids:
                query = query.filter(Producto.categoria_id.in_(cat_ids))
        productos = query.order_by(Producto.nombre).all()

        mapa_columnas = {
            'id': 'id', 'nombre': 'nombre', 'descripcion': 'descripcion',
            'costo': 'costo', 'inversion_total': 'inversion_total',
            'stock': 'stock', 'stock_metros': 'stock_metros',
            'stock_minimo': 'stock_minimo',
            'stock_comprometido': 'stock_comprometido',
            'stock_comprometido_metros': 'stock_comprometido_metros',
            'fecha_vencimiento': 'fecha_vencimiento',
            'categoria': 'categoria.nombre', 'area': 'area.nombre',
            'ubicacion': 'ubicacion_rel.nombre', 'tipo_producto': 'tipo_rel.nombre',
            'unidad_medida': 'unidad_rel.nombre', 'simbolo_unidad': 'unidad_rel.simbolo',
            'ancho_rollo': 'ancho_rollo', 'largo_rollo': 'largo_rollo',
            'gap_panno_cm': 'gap_panno_cm',
            'es_material_impresion': 'es_material_impresion',
            'es_consumible': 'es_consumible',
            'atributos_extra': 'atributos_extra', 'created_at': 'created_at'
        }

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = 'Productos'
        for col_idx, col_name in enumerate(columnas, 1):
            cell = ws.cell(row=1, column=col_idx, value=col_name.replace('_', ' ').title())
            cell.font = Font(bold=True)
            cell.alignment = Alignment(horizontal='center')
            cell.fill = PatternFill(start_color='D3D3D3', end_color='D3D3D3', fill_type='solid')

        for row_idx, prod in enumerate(productos, 2):
            for col_idx, col_name in enumerate(columnas, 1):
                attr = mapa_columnas.get(col_name)
                valor = None
                if attr:
                    if '.' in attr:
                        parts = attr.split('.')
                        obj = prod
                        for part in parts:
                            if obj:
                                obj = getattr(obj, part, None)
                        valor = obj
                    else:
                        valor = getattr(prod, attr, None)
                    if isinstance(valor, datetime):
                        valor = valor.strftime('%Y-%m-%d %H:%M')
                    elif isinstance(valor, date):
                        valor = valor.strftime('%Y-%m-%d')
                    elif isinstance(valor, float):
                        valor = round(valor, 2)
                    elif isinstance(valor, bool):
                        valor = 'Sí' if valor else 'No'
                    elif isinstance(valor, (dict, list)):
                        valor = json.dumps(valor, ensure_ascii=False)
                ws.cell(row=row_idx, column=col_idx, value=valor)

        for col in range(1, len(columnas)+1):
            ws.column_dimensions[openpyxl.utils.get_column_letter(col)].width = 18
        output = io.BytesIO()
        wb.save(output)
        output.seek(0)
        return send_file(output,
                         as_attachment=True,
                         download_name=f'productos_{datetime.now().strftime("%Y%m%d")}.xlsx',
                         mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

    categoria_id = request.args.get('categoria_id', type=int)
    categorias = Categoria.query.order_by(Categoria.nombre).all()
    areas = Area.query.order_by(Area.nombre).all()
    categoria_options = get_categoria_options()

    columnas_disponibles = [
        {'id': 'id', 'label': 'ID'},
        {'id': 'nombre', 'label': 'Nombre'},
        {'id': 'descripcion', 'label': 'Descripción'},
        {'id': 'costo', 'label': 'Costo Unitario'},
        {'id': 'inversion_total', 'label': 'Inversión Total'},
        {'id': 'stock', 'label': 'Stock (unidades)'},
        {'id': 'stock_metros', 'label': 'Stock (metros lineales)'},
        {'id': 'stock_minimo', 'label': 'Stock Mínimo'},
        {'id': 'stock_comprometido', 'label': 'Comprometido (unidades)'},
        {'id': 'stock_comprometido_metros', 'label': 'Comprometido (metros lineales)'},
        {'id': 'fecha_vencimiento', 'label': 'Fecha Vencimiento'},
        {'id': 'categoria', 'label': 'Categoría'},
        {'id': 'area', 'label': 'Área'},
        {'id': 'ubicacion', 'label': 'Ubicación'},
        {'id': 'tipo_producto', 'label': 'Tipo de Producto'},
        {'id': 'unidad_medida', 'label': 'Unidad de Medida'},
        {'id': 'simbolo_unidad', 'label': 'Símbolo de Unidad'},
        {'id': 'ancho_rollo', 'label': 'Ancho Rollo (m)'},
        {'id': 'largo_rollo', 'label': 'Largo Rollo (m)'},
        {'id': 'gap_panno_cm', 'label': 'Gap entre Paños (cm)'},
        {'id': 'es_material_impresion', 'label': 'Material Impresión'},
        {'id': 'es_consumible', 'label': 'Consumible'},
        {'id': 'atributos_extra', 'label': 'Atributos Extra (JSON)'},
        {'id': 'created_at', 'label': 'Fecha Creación'}
    ]
    return render_template('exportar_productos.html',
                           columnas=columnas_disponibles,
                           categorias=categorias,
                           areas=areas,
                           categoria_options=categoria_options,
                           categoria_seleccionada=categoria_id)

# ==========================================
# IMPORTAR PRODUCTOS
# ==========================================
@inventario_bp.route('/importar', methods=['GET', 'POST'])
@login_required
@economico_or_admin_required
def importar_productos():
    if request.method == 'POST':
        if 'archivo' not in request.files:
            flash('No se seleccionó ningún archivo.', 'danger')
            return redirect(url_for('inventario.importar_productos'))
        archivo = request.files['archivo']
        if archivo.filename == '':
            flash('No se seleccionó ningún archivo.', 'danger')
            return redirect(url_for('inventario.importar_productos'))
        if not archivo.filename.endswith(('.xlsx', '.xls')):
            flash('Formato no soportado. Use .xlsx o .xls', 'danger')
            return redirect(url_for('inventario.importar_productos'))

        try:
            wb = openpyxl.load_workbook(archivo)
            ws = wb.active

            headers = [cell.value.strip() if cell.value else '' for cell in ws[1]]
            col_map = {}
            for idx, h in enumerate(headers):
                h_clean = h.lower().replace(' ', '_').replace('(', '').replace(')', '').replace('ñ', 'n')
                # Sin tildes: "Stock Mínimo" y "Stock Minimo" son la misma columna.
                h_clean = ''.join(c for c in unicodedata.normalize('NFKD', h_clean) if not unicodedata.combining(c))
                if 'nombre' in h_clean:
                    col_map['nombre'] = idx
                elif 'descripcion' in h_clean:
                    col_map['descripcion'] = idx
                elif h_clean == 'costo' or ('costo' in h_clean and 'unitario' in h_clean):
                    col_map['costo'] = idx
                elif 'inversion_total' in h_clean or 'inversion' in h_clean:
                    col_map['inversion_total'] = idx
                elif 'stock' in h_clean and 'minimo' not in h_clean and 'comprometido' not in h_clean and 'metros' not in h_clean:
                    col_map['stock'] = idx
                elif 'stock_metros' in h_clean or 'stock metros' in h_clean:
                    col_map['stock_metros'] = idx
                elif 'stock_minimo' in h_clean or 'minimo' in h_clean:
                    col_map['stock_minimo'] = idx
                elif 'stock_comprometido' in h_clean and 'metros' not in h_clean:
                    col_map['stock_comprometido'] = idx
                elif 'stock_comprometido_metros' in h_clean or 'comprometido metros' in h_clean:
                    col_map['stock_comprometido_metros'] = idx
                elif 'vencimiento' in h_clean:
                    col_map['fecha_vencimiento'] = idx
                elif 'categoria' in h_clean:
                    col_map['categoria'] = idx
                elif 'area' in h_clean:
                    col_map['area'] = idx
                elif 'gap' in h_clean or 'pano' in h_clean or 'paño' in h_clean:
                    col_map['gap_panno_cm'] = idx
                elif 'ancho_rollo' in h_clean or 'ancho' in h_clean:
                    col_map['ancho_rollo'] = idx
                elif 'largo_rollo' in h_clean or 'largo' in h_clean:
                    col_map['largo_rollo'] = idx
                elif 'material_impresion' in h_clean:
                    col_map['es_material_impresion'] = idx
                elif 'consumible' in h_clean:
                    col_map['es_consumible'] = idx
                elif 'unidad_medida' in h_clean or 'unidad de medida' in h_clean:
                    col_map['unidad_medida'] = idx
                elif 'simbolo_unidad' in h_clean or 'simbolo' in h_clean:
                    col_map['simbolo_unidad'] = idx
                elif 'atributos_extra' in h_clean or 'atributos' in h_clean:
                    col_map['atributos_extra'] = idx

            if 'nombre' not in col_map:
                flash('El archivo debe contener una columna "Nombre".', 'danger')
                return redirect(url_for('inventario.importar_productos'))

            contador = 0
            actualizados = 0

            for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                if not row or not any(row):
                    continue
                nombre = str(row[col_map['nombre']]).strip() if col_map.get('nombre') is not None and row[col_map['nombre']] else ''
                if not nombre:
                    continue

                producto = Producto.query.filter_by(nombre=nombre).first()
                if producto:
                    stock_antes, metros_antes = producto.stock or 0, producto.stock_metros or 0
                    if col_map.get('descripcion') is not None and row[col_map['descripcion']]:
                        producto.descripcion = str(row[col_map['descripcion']]).strip()
                    if col_map.get('costo') is not None and row[col_map['costo']] not in (None, ''):
                        try:
                            producto.costo = float(str(row[col_map['costo']]).replace(',', '.'))
                        except (ValueError, TypeError):
                            pass
                    if col_map.get('inversion_total') is not None and row[col_map['inversion_total']] not in (None, ''):
                        try:
                            producto.inversion_total = float(str(row[col_map['inversion_total']]).replace(',', '.'))
                        except (ValueError, TypeError):
                            pass
                    if col_map.get('stock') is not None and row[col_map['stock']] not in (None, ''):
                        try:
                            producto.stock = float(str(row[col_map['stock']]).replace(',', '.'))
                        except (ValueError, TypeError):
                            pass
                    if col_map.get('stock_metros') is not None and row[col_map['stock_metros']] not in (None, ''):
                        try:
                            producto.stock_metros = float(str(row[col_map['stock_metros']]).replace(',', '.'))
                        except (ValueError, TypeError):
                            pass
                    if col_map.get('stock_minimo') is not None and row[col_map['stock_minimo']] not in (None, ''):
                        try:
                            producto.stock_minimo = float(str(row[col_map['stock_minimo']]).replace(',', '.'))
                        except (ValueError, TypeError):
                            pass
                    if col_map.get('stock_comprometido') is not None and row[col_map['stock_comprometido']] not in (None, ''):
                        try:
                            producto.stock_comprometido = float(str(row[col_map['stock_comprometido']]).replace(',', '.'))
                        except (ValueError, TypeError):
                            pass
                    if col_map.get('stock_comprometido_metros') is not None and row[col_map['stock_comprometido_metros']] not in (None, ''):
                        try:
                            producto.stock_comprometido_metros = float(str(row[col_map['stock_comprometido_metros']]).replace(',', '.'))
                        except (ValueError, TypeError):
                            pass
                    if col_map.get('fecha_vencimiento') is not None and row[col_map['fecha_vencimiento']]:
                        try:
                            val = row[col_map['fecha_vencimiento']]
                            if isinstance(val, datetime):
                                producto.fecha_vencimiento = val.date()
                            elif isinstance(val, (int, float)):
                                producto.fecha_vencimiento = date(1899, 12, 30) + timedelta(days=int(val))
                            else:
                                producto.fecha_vencimiento = datetime.strptime(str(val), '%Y-%m-%d').date()
                        except (ValueError, TypeError, OverflowError):
                            pass
                    if col_map.get('ancho_rollo') is not None and row[col_map['ancho_rollo']] not in (None, ''):
                        try:
                            producto.ancho_rollo = float(str(row[col_map['ancho_rollo']]).replace(',', '.'))
                        except (ValueError, TypeError):
                            pass
                    if col_map.get('largo_rollo') is not None and row[col_map['largo_rollo']] not in (None, ''):
                        try:
                            producto.largo_rollo = float(str(row[col_map['largo_rollo']]).replace(',', '.'))
                        except (ValueError, TypeError):
                            pass
                    if col_map.get('gap_panno_cm') is not None and row[col_map['gap_panno_cm']] not in (None, ''):
                        try:
                            producto.gap_panno_cm = float(str(row[col_map['gap_panno_cm']]).replace(',', '.'))
                        except (ValueError, TypeError):
                            pass
                    if col_map.get('es_material_impresion') is not None and row[col_map['es_material_impresion']] not in (None, ''):
                        val = str(row[col_map['es_material_impresion']]).strip().lower()
                        producto.es_material_impresion = val in ['sí', 'si', 'yes', 'true', '1', 'x', 'on']
                    if col_map.get('es_consumible') is not None and row[col_map['es_consumible']] not in (None, ''):
                        val = str(row[col_map['es_consumible']]).strip().lower()
                        producto.es_consumible = val in ['sí', 'si', 'yes', 'true', '1', 'x', 'on']

                    if col_map.get('categoria') is not None and row[col_map['categoria']]:
                        cat_nombre = str(row[col_map['categoria']]).strip()
                        if cat_nombre:
                            cat = Categoria.query.filter_by(nombre=cat_nombre).first()
                            if not cat:
                                cat = Categoria(nombre=cat_nombre)
                                db.session.add(cat)
                                db.session.flush()
                            producto.categoria_id = cat.id
                    if col_map.get('area') is not None and row[col_map['area']]:
                        area_nombre = str(row[col_map['area']]).strip()
                        if area_nombre:
                            area = Area.query.filter_by(nombre=area_nombre).first()
                            if not area:
                                area = Area(nombre=area_nombre)
                                db.session.add(area)
                                db.session.flush()
                            producto.area_id = area.id
                    if col_map.get('unidad_medida') is not None and row[col_map['unidad_medida']]:
                        uni_nombre = str(row[col_map['unidad_medida']]).strip()
                        if uni_nombre:
                            uni = Unidad.query.filter_by(nombre=uni_nombre).first()
                            if not uni:
                                simbolo = str(row[col_map['simbolo_unidad']]).strip() if col_map.get('simbolo_unidad') is not None and row[col_map['simbolo_unidad']] else ''
                                uni = Unidad(nombre=uni_nombre, simbolo=simbolo)
                                db.session.add(uni)
                                db.session.flush()
                            producto.unidad_id = uni.id

                    if col_map.get('atributos_extra') is not None and row[col_map['atributos_extra']]:
                        try:
                            attr_val = row[col_map['atributos_extra']]
                            if isinstance(attr_val, str):
                                producto.atributos_extra = json.loads(attr_val)
                            elif isinstance(attr_val, dict):
                                producto.atributos_extra = attr_val
                        except (ValueError, TypeError):
                            pass

                    # Cambio de stock: queda un movimiento, como en un ajuste manual.
                    dif = (producto.stock or 0) - stock_antes
                    dif_metros = (producto.stock_metros or 0) - metros_antes
                    if dif != 0 or dif_metros != 0:
                        tipo = 'correccion_alta' if (dif if dif != 0 else dif_metros) > 0 else 'correccion_baja'
                        db.session.add(Movimiento(
                            producto_id=producto.id,
                            tipo=tipo,
                            cantidad=abs(dif),
                            cantidad_metros=abs(dif_metros),
                            comentario=f'Importación desde Excel ({tipo.replace("correccion_", "")})',
                            usuario_id=current_user.id,
                            tipo_ajuste='correccion'
                        ))

                    producto.updated_at = datetime.now()
                    actualizados += 1
                else:
                    nuevo = Producto(nombre=nombre)
                    if col_map.get('descripcion') is not None and row[col_map['descripcion']]:
                        nuevo.descripcion = str(row[col_map['descripcion']]).strip()
                    if col_map.get('costo') is not None and row[col_map['costo']] not in (None, ''):
                        try:
                            nuevo.costo = float(str(row[col_map['costo']]).replace(',', '.'))
                        except (ValueError, TypeError):
                            pass
                    if col_map.get('inversion_total') is not None and row[col_map['inversion_total']] not in (None, ''):
                        try:
                            nuevo.inversion_total = float(str(row[col_map['inversion_total']]).replace(',', '.'))
                        except (ValueError, TypeError):
                            pass
                    if col_map.get('stock') is not None and row[col_map['stock']] not in (None, ''):
                        try:
                            nuevo.stock = float(str(row[col_map['stock']]).replace(',', '.'))
                        except (ValueError, TypeError):
                            pass
                    if col_map.get('stock_metros') is not None and row[col_map['stock_metros']] not in (None, ''):
                        try:
                            nuevo.stock_metros = float(str(row[col_map['stock_metros']]).replace(',', '.'))
                        except (ValueError, TypeError):
                            pass
                    if col_map.get('stock_minimo') is not None and row[col_map['stock_minimo']] not in (None, ''):
                        try:
                            nuevo.stock_minimo = float(str(row[col_map['stock_minimo']]).replace(',', '.'))
                        except (ValueError, TypeError):
                            pass
                    if col_map.get('stock_comprometido') is not None and row[col_map['stock_comprometido']] not in (None, ''):
                        try:
                            nuevo.stock_comprometido = float(str(row[col_map['stock_comprometido']]).replace(',', '.'))
                        except (ValueError, TypeError):
                            pass
                    if col_map.get('stock_comprometido_metros') is not None and row[col_map['stock_comprometido_metros']] not in (None, ''):
                        try:
                            nuevo.stock_comprometido_metros = float(str(row[col_map['stock_comprometido_metros']]).replace(',', '.'))
                        except (ValueError, TypeError):
                            pass
                    if col_map.get('fecha_vencimiento') is not None and row[col_map['fecha_vencimiento']]:
                        try:
                            val = row[col_map['fecha_vencimiento']]
                            if isinstance(val, datetime):
                                nuevo.fecha_vencimiento = val.date()
                            elif isinstance(val, (int, float)):
                                nuevo.fecha_vencimiento = date(1899, 12, 30) + timedelta(days=int(val))
                            else:
                                nuevo.fecha_vencimiento = datetime.strptime(str(val), '%Y-%m-%d').date()
                        except (ValueError, TypeError, OverflowError):
                            pass
                    if col_map.get('ancho_rollo') is not None and row[col_map['ancho_rollo']] not in (None, ''):
                        try:
                            nuevo.ancho_rollo = float(str(row[col_map['ancho_rollo']]).replace(',', '.'))
                        except (ValueError, TypeError):
                            pass
                    if col_map.get('largo_rollo') is not None and row[col_map['largo_rollo']] not in (None, ''):
                        try:
                            nuevo.largo_rollo = float(str(row[col_map['largo_rollo']]).replace(',', '.'))
                        except (ValueError, TypeError):
                            pass
                    if col_map.get('gap_panno_cm') is not None and row[col_map['gap_panno_cm']] not in (None, ''):
                        try:
                            nuevo.gap_panno_cm = float(str(row[col_map['gap_panno_cm']]).replace(',', '.'))
                        except (ValueError, TypeError):
                            pass
                    if col_map.get('es_material_impresion') is not None and row[col_map['es_material_impresion']] not in (None, ''):
                        val = str(row[col_map['es_material_impresion']]).strip().lower()
                        nuevo.es_material_impresion = val in ['sí', 'si', 'yes', 'true', '1', 'x', 'on']
                    if col_map.get('es_consumible') is not None and row[col_map['es_consumible']] not in (None, ''):
                        val = str(row[col_map['es_consumible']]).strip().lower()
                        nuevo.es_consumible = val in ['sí', 'si', 'yes', 'true', '1', 'x', 'on']

                    if col_map.get('categoria') is not None and row[col_map['categoria']]:
                        cat_nombre = str(row[col_map['categoria']]).strip()
                        if cat_nombre:
                            cat = Categoria.query.filter_by(nombre=cat_nombre).first()
                            if not cat:
                                cat = Categoria(nombre=cat_nombre)
                                db.session.add(cat)
                                db.session.flush()
                            nuevo.categoria_id = cat.id
                    if col_map.get('area') is not None and row[col_map['area']]:
                        area_nombre = str(row[col_map['area']]).strip()
                        if area_nombre:
                            area = Area.query.filter_by(nombre=area_nombre).first()
                            if not area:
                                area = Area(nombre=area_nombre)
                                db.session.add(area)
                                db.session.flush()
                            nuevo.area_id = area.id
                    if col_map.get('unidad_medida') is not None and row[col_map['unidad_medida']]:
                        uni_nombre = str(row[col_map['unidad_medida']]).strip()
                        if uni_nombre:
                            simbolo = str(row[col_map['simbolo_unidad']]).strip() if col_map.get('simbolo_unidad') is not None and row[col_map['simbolo_unidad']] else ''
                            uni = Unidad.query.filter_by(nombre=uni_nombre).first()
                            if not uni:
                                uni = Unidad(nombre=uni_nombre, simbolo=simbolo)
                                db.session.add(uni)
                                db.session.flush()
                            nuevo.unidad_id = uni.id
                    if col_map.get('atributos_extra') is not None and row[col_map['atributos_extra']]:
                        try:
                            attr_val = row[col_map['atributos_extra']]
                            if isinstance(attr_val, str):
                                nuevo.atributos_extra = json.loads(attr_val)
                            elif isinstance(attr_val, dict):
                                nuevo.atributos_extra = attr_val
                        except (ValueError, TypeError):
                            pass

                    db.session.add(nuevo)
                    # Stock inicial: queda una entrada, como al crear el producto a mano.
                    if nuevo.stock:
                        db.session.flush()
                        db.session.add(Movimiento(
                            producto_id=nuevo.id,
                            tipo='entrada',
                            cantidad=nuevo.stock,
                            cantidad_metros=nuevo.stock_metros or 0,
                            comentario='Stock inicial (importación desde Excel)',
                            usuario_id=current_user.id
                        ))
                    contador += 1

            db.session.commit()
            flash(f'Importación completada: {contador} nuevos, {actualizados} actualizados.', 'success')
            return redirect(url_for('inventario.index'))
        except Exception as e:
            db.session.rollback()
            current_app.logger.exception('Error al importar productos')
            flash(f'Error al importar: {str(e)}', 'danger')
            return redirect(url_for('inventario.importar_productos'))

    return render_template('importar_productos.html')

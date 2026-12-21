"""Rutas del conteo semanal del económico.

Listado por semana, nuevo conteo, editar, eliminar (uno o la semana entera)
y reporte semanal con la merma por orden y por línea. Un conteo con
diferencia ajusta el stock y deja un movimiento 'merma' o 'sobrante'
(tipo_ajuste='conteo'); editar y eliminar lo revierten. Pantallas:
conteos_semanales, form_conteo_semanal y reporte_conteos.

eliminar_conteo y eliminar_conteo_admin comparten URL y método: responde
siempre eliminar_conteo, que se registra antes. Mantener las dos en este
archivo y en este orden.

Se importa al final de __init__.py, después de crear el blueprint.
"""
from datetime import datetime, timedelta
import json

from flask import render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user

from app import db
from app.decorators import permission_required
from app.models import ArchivoAdjunto, Movimiento, Order, Producto

from . import inventario_bp, admin_required, economico_or_admin_required
from .services import get_productos_consumibles_para_conteo, _calcular_merma_operativa_semana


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
                # El movimiento propio de este conteo: mismo comentario, tipo y cantidad.
                Movimiento.comentario == f'Conteo semanal {conteo.semana}: {conteo.comentario or "ajuste por conteo"}',
                Movimiento.tipo == ('merma' if (conteo.diferencia_unidades or 0) > 0 else 'sobrante'),
                Movimiento.cantidad == abs(conteo.diferencia_unidades or 0)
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
            # El movimiento propio de este conteo: mismo comentario, tipo y cantidad.
            Movimiento.comentario == f'Conteo semanal {conteo.semana}: {conteo.comentario or "ajuste por conteo"}',
            Movimiento.tipo == ('merma' if (conteo.diferencia_unidades or 0) > 0 else 'sobrante'),
            Movimiento.cantidad == abs(conteo.diferencia_unidades or 0)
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
                # El movimiento propio de este conteo: mismo comentario, tipo y cantidad.
                Movimiento.comentario == f'Conteo semanal {semana}: {conteo.comentario or "ajuste por conteo"}',
                Movimiento.tipo == ('merma' if (conteo.diferencia_unidades or 0) > 0 else 'sobrante'),
                Movimiento.cantidad == abs(conteo.diferencia_unidades or 0)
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
            if 'merma_operativa_m2' not in params and 'merma_estimada_m2' not in params:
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
                'merma_m2': float(params.get('merma_operativa_m2', params.get('merma_estimada_m2', 0)) or 0),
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
            merma_por_orden[key]['total_merma_m2'] += float(params.get('merma_operativa_m2', params.get('merma_estimada_m2', 0)) or 0)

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

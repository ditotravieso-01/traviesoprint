"""Rutas de los catálogos de inventario.

Panel de administración y ayuda, categorías, áreas antiguas (solo redirigen),
ubicaciones, unidades, grupos de atributos y sus atributos, proveedores y sus
estadísticas. Pantallas: admin_panel, admin_help, categorias, form_categoria,
ubicaciones, form_ubicacion, unidades, form_unidad, grupos_atributos,
form_grupo_atributos, atributos_list, form_atributo, proveedores,
form_proveedor y estadisticas_proveedores.

Se importa al final de __init__.py, después de crear el blueprint.
"""
from flask import render_template, request, redirect, url_for, flash
from flask_login import login_required
from sqlalchemy import func

from app import db
from app.decorators import permission_required
from app.models import (
    Area, Atributo, Categoria, GrupoAtributos, Movimiento, Producto, Proveedor,
    TipoProducto, Ubicacion, Unidad,
)

from . import inventario_bp, admin_required, economico_or_admin_required
from .services import get_categoria_options


# ==========================================
# PANEL DE ADMINISTRACIÓN
# ==========================================
@inventario_bp.route('/admin')
@login_required
@admin_required
def admin_panel():
    areas = Area.query.order_by(Area.nombre).all()
    categorias = Categoria.query.order_by(Categoria.nombre).all()
    ubicaciones = Ubicacion.query.order_by(Ubicacion.nombre).all()
    tipos = TipoProducto.query.order_by(TipoProducto.nombre).all()
    unidades = Unidad.query.order_by(Unidad.nombre).all()
    proveedores = Proveedor.query.order_by(Proveedor.nombre).all()
    grupos = GrupoAtributos.query.order_by(GrupoAtributos.nombre).all()
    return render_template('admin_panel.html',
                           areas=areas,
                           categorias=categorias,
                           ubicaciones=ubicaciones,
                           tipos=tipos,
                           unidades=unidades,
                           proveedores=proveedores,
                           grupos=grupos)

# ==========================================
# CATEGORÍAS
# ==========================================
@inventario_bp.route('/categorias')
@login_required
@admin_required
def listar_categorias():
    categorias = Categoria.query.order_by(Categoria.nombre).all()
    return render_template('categorias.html', categorias=categorias)

@inventario_bp.route('/categoria/crear', methods=['GET', 'POST'])
@login_required
@admin_required
def crear_categoria():
    if request.method == 'POST':
        nombre = request.form.get('nombre', '').strip()
        descripcion = request.form.get('descripcion', '').strip()
        parent_id = request.form.get('parent_id', type=int) or None
        es_material_impresion = request.form.get('es_material_impresion') == 'on'
        es_consumible = request.form.get('es_consumible') == 'on'
        if not nombre:
            flash('El nombre es obligatorio.', 'danger')
            return render_template('form_categoria.html')
        if Categoria.query.filter_by(nombre=nombre).first():
            flash('Ya existe una categoría con ese nombre.', 'danger')
            return render_template('form_categoria.html')
        cat = Categoria(nombre=nombre, descripcion=descripcion, parent_id=parent_id,
                        es_material_impresion=es_material_impresion, es_consumible=es_consumible)
        db.session.add(cat)
        db.session.commit()
        flash(f'Categoría "{nombre}" creada correctamente.', 'success')
        return redirect(url_for('inventario.listar_categorias'))
    categoria_options = get_categoria_options()
    return render_template('form_categoria.html', categoria_options=categoria_options)

@inventario_bp.route('/categoria/editar/<int:categoria_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def editar_categoria(categoria_id):
    cat = Categoria.query.get_or_404(categoria_id)
    if request.method == 'POST':
        nombre = request.form.get('nombre', '').strip()
        descripcion = request.form.get('descripcion', '').strip()
        parent_id = request.form.get('parent_id', type=int) or None
        es_material_impresion = request.form.get('es_material_impresion') == 'on'
        es_consumible = request.form.get('es_consumible') == 'on'
        if not nombre:
            flash('El nombre es obligatorio.', 'danger')
            return render_template('form_categoria.html', categoria=cat)
        if parent_id == cat.id:
            flash('No se puede asignar una categoría como su propio padre.', 'danger')
            return render_template('form_categoria.html', categoria=cat)
        existente = Categoria.query.filter(Categoria.nombre == nombre, Categoria.id != cat.id).first()
        if existente:
            flash('Ya existe otra categoría con ese nombre.', 'danger')
            return render_template('form_categoria.html', categoria=cat)
        cat.nombre = nombre
        cat.descripcion = descripcion
        cat.parent_id = parent_id
        cat.es_material_impresion = es_material_impresion
        cat.es_consumible = es_consumible
        db.session.commit()
        flash('Categoría actualizada.', 'success')
        return redirect(url_for('inventario.listar_categorias'))
    categoria_options = get_categoria_options()
    return render_template('form_categoria.html', categoria=cat, categoria_options=categoria_options)

@inventario_bp.route('/categoria/eliminar/<int:categoria_id>', methods=['POST'])
@login_required
@admin_required
def eliminar_categoria(categoria_id):
    cat = Categoria.query.get_or_404(categoria_id)
    if Producto.query.filter_by(categoria_id=cat.id).first():
        flash('No se puede eliminar una categoría con productos asociados.', 'danger')
        return redirect(url_for('inventario.listar_categorias'))
    children = Categoria.query.filter_by(parent_id=cat.id).all()
    for child in children:
        child.parent_id = cat.parent_id
    # Guardar antes de borrar: si no, la relación Categoria.children vuelve a
    # poner parent_id a NULL en las hijas al borrar la categoría.
    db.session.flush()
    db.session.delete(cat)
    db.session.commit()
    flash('Categoría eliminada.', 'success')
    return redirect(url_for('inventario.listar_categorias'))

# ==========================================
# ÁREAS (LEGACY)
# ==========================================
@inventario_bp.route('/areas')
@login_required
@admin_required
def gestion_areas():
    flash('Las áreas están obsoletas. Usa Categorías en su lugar.', 'info')
    return redirect(url_for('inventario.admin_panel'))

@inventario_bp.route('/area/crear', methods=['GET', 'POST'])
@login_required
@admin_required
def crear_area():
    flash('Las áreas están obsoletas. Usa Categorías en su lugar.', 'info')
    return redirect(url_for('inventario.crear_categoria'))

@inventario_bp.route('/area/editar/<int:area_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def editar_area(area_id):
    flash('Las áreas están obsoletas. Usa Categorías en su lugar.', 'info')
    return redirect(url_for('inventario.admin_panel'))

@inventario_bp.route('/area/eliminar/<int:area_id>', methods=['POST'])
@login_required
@admin_required
def eliminar_area(area_id):
    flash('Las áreas están obsoletas. Usa Categorías en su lugar.', 'info')
    return redirect(url_for('inventario.admin_panel'))

# ==========================================
# UBICACIONES
# ==========================================
@inventario_bp.route('/ubicaciones')
@login_required
@admin_required
def listar_ubicaciones():
    ubicaciones = Ubicacion.query.order_by(Ubicacion.nombre).all()
    return render_template('ubicaciones.html', ubicaciones=ubicaciones)

@inventario_bp.route('/ubicacion/crear', methods=['GET', 'POST'])
@login_required
@admin_required
def crear_ubicacion():
    if request.method == 'POST':
        nombre = request.form.get('nombre', '').strip()
        descripcion = request.form.get('descripcion', '').strip()
        if not nombre:
            flash('El nombre es obligatorio.', 'danger')
            return render_template('form_ubicacion.html')
        if Ubicacion.query.filter_by(nombre=nombre).first():
            flash('Ya existe una ubicación con ese nombre.', 'danger')
            return render_template('form_ubicacion.html')
        ubi = Ubicacion(nombre=nombre, descripcion=descripcion)
        db.session.add(ubi)
        db.session.commit()
        flash(f'Ubicación "{nombre}" creada correctamente.', 'success')
        return redirect(url_for('inventario.listar_ubicaciones'))
    return render_template('form_ubicacion.html')

@inventario_bp.route('/ubicacion/editar/<int:ubicacion_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def editar_ubicacion(ubicacion_id):
    ubi = Ubicacion.query.get_or_404(ubicacion_id)
    if request.method == 'POST':
        nombre = request.form.get('nombre', '').strip()
        descripcion = request.form.get('descripcion', '').strip()
        if not nombre:
            flash('El nombre es obligatorio.', 'danger')
            return render_template('form_ubicacion.html', ubicacion=ubi)
        existente = Ubicacion.query.filter(Ubicacion.nombre == nombre, Ubicacion.id != ubi.id).first()
        if existente:
            flash('Ya existe otra ubicación con ese nombre.', 'danger')
            return render_template('form_ubicacion.html', ubicacion=ubi)
        ubi.nombre = nombre
        ubi.descripcion = descripcion
        db.session.commit()
        flash('Ubicación actualizada.', 'success')
        return redirect(url_for('inventario.listar_ubicaciones'))
    return render_template('form_ubicacion.html', ubicacion=ubi)

@inventario_bp.route('/ubicacion/eliminar/<int:ubicacion_id>', methods=['POST'])
@login_required
@admin_required
def eliminar_ubicacion(ubicacion_id):
    ubi = Ubicacion.query.get_or_404(ubicacion_id)
    if Producto.query.filter_by(ubicacion_id=ubi.id).first():
        flash('No se puede eliminar una ubicación con productos asociados.', 'danger')
        return redirect(url_for('inventario.listar_ubicaciones'))
    db.session.delete(ubi)
    db.session.commit()
    flash('Ubicación eliminada.', 'success')
    return redirect(url_for('inventario.listar_ubicaciones'))

# ==========================================
# UNIDADES
# ==========================================
@inventario_bp.route('/unidades')
@login_required
@admin_required
def listar_unidades():
    unidades = Unidad.query.order_by(Unidad.nombre).all()
    return render_template('unidades.html', unidades=unidades)

@inventario_bp.route('/unidad/crear', methods=['GET', 'POST'])
@login_required
@admin_required
def crear_unidad():
    if request.method == 'POST':
        nombre = request.form.get('nombre', '').strip()
        simbolo = request.form.get('simbolo', '').strip()
        descripcion = request.form.get('descripcion', '').strip()
        if not nombre:
            flash('El nombre es obligatorio.', 'danger')
            return render_template('form_unidad.html')
        if Unidad.query.filter_by(nombre=nombre).first():
            flash('Ya existe una unidad con ese nombre.', 'danger')
            return render_template('form_unidad.html')
        uni = Unidad(nombre=nombre, simbolo=simbolo, descripcion=descripcion)
        db.session.add(uni)
        db.session.commit()
        flash(f'Unidad "{nombre}" creada correctamente.', 'success')
        return redirect(url_for('inventario.listar_unidades'))
    return render_template('form_unidad.html')

@inventario_bp.route('/unidad/editar/<int:unidad_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def editar_unidad(unidad_id):
    uni = Unidad.query.get_or_404(unidad_id)
    if request.method == 'POST':
        nombre = request.form.get('nombre', '').strip()
        simbolo = request.form.get('simbolo', '').strip()
        descripcion = request.form.get('descripcion', '').strip()
        if not nombre:
            flash('El nombre es obligatorio.', 'danger')
            return render_template('form_unidad.html', unidad=uni)
        existente = Unidad.query.filter(Unidad.nombre == nombre, Unidad.id != uni.id).first()
        if existente:
            flash('Ya existe otra unidad con ese nombre.', 'danger')
            return render_template('form_unidad.html', unidad=uni)
        uni.nombre = nombre
        uni.simbolo = simbolo
        uni.descripcion = descripcion
        db.session.commit()
        flash('Unidad actualizada.', 'success')
        return redirect(url_for('inventario.listar_unidades'))
    return render_template('form_unidad.html', unidad=uni)

@inventario_bp.route('/unidad/eliminar/<int:unidad_id>', methods=['POST'])
@login_required
@admin_required
def eliminar_unidad(unidad_id):
    uni = Unidad.query.get_or_404(unidad_id)
    if Producto.query.filter_by(unidad_id=uni.id).first():
        flash('No se puede eliminar una unidad con productos asociados.', 'danger')
        return redirect(url_for('inventario.listar_unidades'))
    db.session.delete(uni)
    db.session.commit()
    flash('Unidad eliminada.', 'success')
    return redirect(url_for('inventario.listar_unidades'))

# ==========================================
# GRUPOS DE ATRIBUTOS
# ==========================================
@inventario_bp.route('/grupos-atributos')
@login_required
@admin_required
def listar_grupos():
    grupos = GrupoAtributos.query.order_by(GrupoAtributos.nombre).all()
    return render_template('grupos_atributos.html', grupos=grupos)

@inventario_bp.route('/grupo-atributos/crear', methods=['GET', 'POST'])
@login_required
@admin_required
def crear_grupo():
    if request.method == 'POST':
        nombre = request.form.get('nombre', '').strip()
        descripcion = request.form.get('descripcion', '').strip()
        categoria_id = request.form.get('categoria_id', type=int) or None
        if not nombre:
            flash('El nombre es obligatorio.', 'danger')
            return render_template('form_grupo_atributos.html', categoria_options=get_categoria_options())
        if GrupoAtributos.query.filter_by(nombre=nombre).first():
            flash('Ya existe un grupo con ese nombre.', 'danger')
            return render_template('form_grupo_atributos.html', categoria_options=get_categoria_options())
        grupo = GrupoAtributos(nombre=nombre, descripcion=descripcion, categoria_id=categoria_id)
        db.session.add(grupo)
        db.session.commit()
        flash(f'Grupo "{nombre}" creado correctamente.', 'success')
        return redirect(url_for('inventario.listar_grupos'))
    categoria_options = get_categoria_options()
    return render_template('form_grupo_atributos.html', categoria_options=categoria_options)

@inventario_bp.route('/grupo-atributos/editar/<int:grupo_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def editar_grupo(grupo_id):
    grupo = GrupoAtributos.query.get_or_404(grupo_id)
    if request.method == 'POST':
        nombre = request.form.get('nombre', '').strip()
        descripcion = request.form.get('descripcion', '').strip()
        categoria_id = request.form.get('categoria_id', type=int) or None
        if not nombre:
            flash('El nombre es obligatorio.', 'danger')
            return render_template('form_grupo_atributos.html', grupo=grupo, categoria_options=get_categoria_options())
        existente = GrupoAtributos.query.filter(GrupoAtributos.nombre == nombre, GrupoAtributos.id != grupo.id).first()
        if existente:
            flash('Ya existe otro grupo con ese nombre.', 'danger')
            return render_template('form_grupo_atributos.html', grupo=grupo, categoria_options=get_categoria_options())
        grupo.nombre = nombre
        grupo.descripcion = descripcion
        grupo.categoria_id = categoria_id
        db.session.commit()
        flash('Grupo actualizado.', 'success')
        return redirect(url_for('inventario.listar_grupos'))
    categoria_options = get_categoria_options()
    return render_template('form_grupo_atributos.html', grupo=grupo, categoria_options=categoria_options)

@inventario_bp.route('/grupo-atributos/eliminar/<int:grupo_id>', methods=['POST'])
@login_required
@admin_required
def eliminar_grupo(grupo_id):
    grupo = GrupoAtributos.query.get_or_404(grupo_id)
    db.session.delete(grupo)
    db.session.commit()
    flash('Grupo eliminado.', 'success')
    return redirect(url_for('inventario.listar_grupos'))

@inventario_bp.route('/grupo-atributos/<int:grupo_id>/atributos')
@login_required
@admin_required
def listar_atributos(grupo_id):
    grupo = GrupoAtributos.query.get_or_404(grupo_id)
    atributos = grupo.atributos.order_by(Atributo.orden).all()
    return render_template('atributos_list.html', grupo=grupo, atributos=atributos)

@inventario_bp.route('/grupo-atributos/<int:grupo_id>/atributo/crear', methods=['GET', 'POST'])
@login_required
@admin_required
def crear_atributo(grupo_id):
    grupo = GrupoAtributos.query.get_or_404(grupo_id)
    if request.method == 'POST':
        nombre = request.form.get('nombre', '').strip()
        etiqueta = request.form.get('etiqueta', '').strip()
        tipo = request.form.get('tipo', '').strip()
        requerido = request.form.get('requerido') == 'on'
        opciones = request.form.get('opciones', '')
        orden = request.form.get('orden', type=int, default=0)
        if not nombre or not etiqueta or not tipo:
            flash('Nombre, etiqueta y tipo son obligatorios.', 'danger')
            return render_template('form_atributo.html', grupo=grupo)
        if Atributo.query.filter_by(grupo_id=grupo_id, nombre=nombre).first():
            flash('Ya existe un atributo con ese nombre en este grupo.', 'danger')
            return render_template('form_atributo.html', grupo=grupo)
        attr = Atributo(grupo_id=grupo_id, nombre=nombre, etiqueta=etiqueta, tipo=tipo, requerido=requerido, opciones=opciones, orden=orden)
        db.session.add(attr)
        db.session.commit()
        flash('Atributo creado correctamente.', 'success')
        return redirect(url_for('inventario.listar_atributos', grupo_id=grupo_id))
    return render_template('form_atributo.html', grupo=grupo)

@inventario_bp.route('/grupo-atributos/<int:grupo_id>/atributo/editar/<int:atributo_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def editar_atributo(grupo_id, atributo_id):
    grupo = GrupoAtributos.query.get_or_404(grupo_id)
    attr = Atributo.query.get_or_404(atributo_id)
    if request.method == 'POST':
        nombre = request.form.get('nombre', '').strip()
        etiqueta = request.form.get('etiqueta', '').strip()
        tipo = request.form.get('tipo', '').strip()
        requerido = request.form.get('requerido') == 'on'
        opciones = request.form.get('opciones', '')
        orden = request.form.get('orden', type=int, default=0)
        if not nombre or not etiqueta or not tipo:
            flash('Nombre, etiqueta y tipo son obligatorios.', 'danger')
            return render_template('form_atributo.html', grupo=grupo, atributo=attr)
        existente = Atributo.query.filter(Atributo.grupo_id == grupo_id, Atributo.nombre == nombre, Atributo.id != attr.id).first()
        if existente:
            flash('Ya existe otro atributo con ese nombre en este grupo.', 'danger')
            return render_template('form_atributo.html', grupo=grupo, atributo=attr)
        attr.nombre = nombre
        attr.etiqueta = etiqueta
        attr.tipo = tipo
        attr.requerido = requerido
        attr.opciones = opciones
        attr.orden = orden
        db.session.commit()
        flash('Atributo actualizado.', 'success')
        return redirect(url_for('inventario.listar_atributos', grupo_id=grupo_id))
    return render_template('form_atributo.html', grupo=grupo, atributo=attr)

@inventario_bp.route('/grupo-atributos/<int:grupo_id>/atributo/eliminar/<int:atributo_id>', methods=['POST'])
@login_required
@admin_required
def eliminar_atributo(grupo_id, atributo_id):
    attr = Atributo.query.get_or_404(atributo_id)
    db.session.delete(attr)
    db.session.commit()
    flash('Atributo eliminado.', 'success')
    return redirect(url_for('inventario.listar_atributos', grupo_id=grupo_id))

# ==========================================
# PROVEEDORES
# ==========================================
@inventario_bp.route('/proveedores')
@login_required
@permission_required('inventario', 'view')
def listar_proveedores():
    proveedores = Proveedor.query.order_by(Proveedor.nombre).all()
    return render_template('proveedores.html', proveedores=proveedores)

@inventario_bp.route('/proveedor/crear', methods=['GET', 'POST'])
@login_required
@economico_or_admin_required
def crear_proveedor():
    if request.method == 'POST':
        nombre = request.form.get('nombre', '').strip()
        if not nombre:
            flash('El nombre es obligatorio.', 'danger')
            return render_template('form_proveedor.html')
        proveedor = Proveedor(
            nombre=nombre,
            ruc=request.form.get('ruc', '').strip(),
            telefono=request.form.get('telefono', '').strip(),
            email=request.form.get('email', '').strip(),
            direccion=request.form.get('direccion', '').strip(),
            contacto=request.form.get('contacto', '').strip(),
            notas=request.form.get('notas', '').strip()
        )
        db.session.add(proveedor)
        db.session.commit()
        flash(f'Proveedor "{nombre}" creado correctamente.', 'success')
        return redirect(url_for('inventario.listar_proveedores'))
    return render_template('form_proveedor.html')

@inventario_bp.route('/proveedor/editar/<int:proveedor_id>', methods=['GET', 'POST'])
@login_required
@economico_or_admin_required
def editar_proveedor(proveedor_id):
    proveedor = Proveedor.query.get_or_404(proveedor_id)
    if request.method == 'POST':
        nombre = request.form.get('nombre', '').strip()
        if not nombre:
            flash('El nombre es obligatorio.', 'danger')
            return render_template('form_proveedor.html', proveedor=proveedor)
        proveedor.nombre = nombre
        proveedor.ruc = request.form.get('ruc', '').strip()
        proveedor.telefono = request.form.get('telefono', '').strip()
        proveedor.email = request.form.get('email', '').strip()
        proveedor.direccion = request.form.get('direccion', '').strip()
        proveedor.contacto = request.form.get('contacto', '').strip()
        proveedor.notas = request.form.get('notas', '').strip()
        db.session.commit()
        flash('Proveedor actualizado.', 'success')
        return redirect(url_for('inventario.listar_proveedores'))
    return render_template('form_proveedor.html', proveedor=proveedor)

@inventario_bp.route('/proveedor/eliminar/<int:proveedor_id>', methods=['POST'])
@login_required
@economico_or_admin_required
def eliminar_proveedor(proveedor_id):
    proveedor = Proveedor.query.get_or_404(proveedor_id)
    if Movimiento.query.filter_by(proveedor_id=proveedor.id).first():
        flash('No se puede eliminar un proveedor con movimientos asociados.', 'danger')
        return redirect(url_for('inventario.listar_proveedores'))
    db.session.delete(proveedor)
    db.session.commit()
    flash('Proveedor eliminado.', 'success')
    return redirect(url_for('inventario.listar_proveedores'))

# ==========================================
# ESTADÍSTICAS DE PROVEEDORES
# ==========================================
@inventario_bp.route('/proveedores/estadisticas')
@login_required
@permission_required('inventario', 'view')
def estadisticas_proveedores():
    stats = db.session.query(
        Proveedor.id,
        Proveedor.nombre,
        func.sum(Movimiento.cantidad).label('total_unidades'),
        func.sum(Movimiento.costo_total).label('total_inversion')
    ).join(Movimiento, Movimiento.proveedor_id == Proveedor.id)\
     .filter(Movimiento.tipo == 'entrada')\
     .group_by(Proveedor.id, Proveedor.nombre)\
     .order_by(func.sum(Movimiento.costo_total).desc()).all()
    return render_template('estadisticas_proveedores.html', stats=stats)

# ==========================================
# AYUDA
# ==========================================
@inventario_bp.route('/admin/help')
@login_required
@admin_required
def admin_help():
    return render_template('admin_help.html')

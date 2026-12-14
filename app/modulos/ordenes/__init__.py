from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file, current_app, jsonify
from flask_login import login_required, current_user
from app.models import Order, User, ArchivoAdjunto, Client, Producto, Movimiento, OrdenProducto, Categoria
from app import db
from weasyprint import HTML
import json
from datetime import datetime, timedelta
import tempfile
import os
import uuid
from werkzeug.utils import secure_filename
from app.services.notification_service import notificar_usuarios
import math

ordenes_bp = Blueprint('ordenes', __name__, url_prefix='/ordenes', template_folder='templates')

# ==========================================
# CONSTANTES DE COLUMNAS
# ==========================================
COLUMNAS_NOMBRES = {
    'pendiente': 'Pendiente',
    'por-preparar': 'Por preparar',
    'preparados': 'Preparados',
    'imprimir-hoy': 'Imprimir hoy',
    'impreso-corte': 'Impreso y corte',
    'listo': 'Listo',
    'entregados': 'Entregados'
}

# ==========================================
# CONSTANTES DE IMPRESIÓN
# ==========================================
MARGEN_MESA_M = 0.002
CUT_LARGO_M = 0.04
GAP_PAÑOS_DEFAULT_CM = 6.5
GAP_FINAL_IMPRESION_M = 0.065

MATERIALES_CARTEL = {
    'Vinilo':              {'impresion': 10.0, 'merma': 4.0},
    'Vinilo transparente': {'impresion': 14.0, 'merma': 5.0},
    'Vinilo backlit':      {'impresion': 15.0, 'merma': 5.0},
    'Lona':                {'impresion': 12.0, 'merma': 5.0},
    'Lienzo':              {'impresion': 20.0, 'merma': 5.0},
    'Papel fotográfico':   {'impresion': 16.0, 'merma': 5.0},
    'Wallpaper':           {'impresion': 12.0, 'merma': 5.0},
}

# ==========================================
# HELPERS DE VALIDACIÓN
# ==========================================
def _sanitize_order_num(value):
    """
    Normaliza el número de orden para evitar la cadena literal 'None'
    que rompe el UNIQUE constraint de orders.order_num.
    """
    if value is None:
        return None
    s = str(value).strip()
    if not s or s.lower() == 'none':
        return None
    return s

def _validar_lineas_trabajo(form, edit=False):
    """
    Valida líneas nuevas (nombres_visibles[]...) y existentes (nombre_visible_{id}...).
    Devuelve lista de tuplas (num_linea, [campos_faltantes]) — vacía si todo OK.
    """
    errores = []

    # ---------- Líneas NUEVAS ----------
    nombres = form.getlist('nombres_visibles[]')
    productos = form.getlist('productos_ids[]')
    cantidades = form.getlist('cantidades[]')
    unidades = form.getlist('unidades[]')
    proyectos = form.getlist('proyecto_linea[]')

    for i, nombre in enumerate(nombres):
        num = i + 1
        faltantes = []
        if not (nombre or '').strip():
            faltantes.append('Nombre visible')

        producto = productos[i].strip() if i < len(productos) else ''
        if not producto:
            faltantes.append('Material (Producto)')

        proyecto = (proyectos[i] if i < len(proyectos) else '').strip()
        if not proyecto:
            faltantes.append('Proyecto/Producto')

        if proyecto != 'cartel':
            cantidad = cantidades[i].strip() if i < len(cantidades) else ''
            if not cantidad:
                faltantes.append('Cantidad')
            else:
                try:
                    if float(cantidad) <= 0:
                        faltantes.append('Cantidad')
                except ValueError:
                    faltantes.append('Cantidad')

            unidad = unidades[i].strip() if i < len(unidades) else ''
            if not unidad:
                faltantes.append('Unidad')

        if faltantes:
            errores.append((num, faltantes))

    # ---------- Líneas EXISTENTES (solo en modo edit) ----------
    if edit:
        from app.models import ArchivoAdjunto as _AA
        archivo_ids = form.getlist('archivo_ids[]')
        ids_a_eliminar = set(form.getlist('eliminar_archivos[]'))
        offset = len(nombres)

        for i, archivo_id in enumerate(archivo_ids):
            if archivo_id in ids_a_eliminar:
                continue
            num = offset + i + 1
            faltantes = []

            nombre = form.get(f'nombre_visible_{archivo_id}', '').strip()
            if not nombre:
                faltantes.append('Nombre visible')

            producto = form.get(f'producto_{archivo_id}', '').strip()
            if not producto:
                faltantes.append('Material (Producto)')

            # Detectar si es cartel (esos no tienen cantidad/unidad editables)
            es_cartel = False
            try:
                archivo = _AA.query.get(int(archivo_id))
                if archivo:
                    params = archivo.get_parametros_etiqueta()
                    if params and params.get('tipo') == 'cartel':
                        es_cartel = True
            except (ValueError, TypeError):
                pass

            if not es_cartel:
                cantidad = form.get(f'cantidad_{archivo_id}', '').strip()
                if not cantidad:
                    faltantes.append('Cantidad')
                else:
                    try:
                        if float(cantidad) <= 0:
                            faltantes.append('Cantidad')
                    except ValueError:
                        faltantes.append('Cantidad')

                unidad = form.get(f'unidad_{archivo_id}', '').strip()
                if not unidad:
                    faltantes.append('Unidad')

            if faltantes:
                errores.append((num, faltantes))

    return errores

def _extraer_fav_id(form_data, key, default=None):
    """Helper defensivo para leer un fav_id del form."""
    raw = (form_data or '').strip() if isinstance(form_data, str) else ''
    if not raw:
        return default
    try:
        return int(raw)
    except (ValueError, TypeError):
        return default

# ==========================================
# DECORADORES DE PERMISOS
# ==========================================
def comercial_or_admin_required(func):
    from functools import wraps
    @wraps(func)
    def wrapper(*args, **kwargs):
        if current_user.role not in ['comercial', 'admin']:
            flash('No tienes permiso.', 'danger')
            return redirect(url_for('home.index'))
        return func(*args, **kwargs)
    return wrapper

def view_orders_or_admin_comercial_required(func):
    from functools import wraps
    @wraps(func)
    def wrapper(*args, **kwargs):
        if current_user.role not in ['comercial', 'admin', 'economico']:
            flash('No tienes permiso.', 'danger')
            return redirect(url_for('home.index'))
        return func(*args, **kwargs)
    return wrapper

# ==========================================
# CÁLCULO DE DISTRIBUCIÓN DE CARTELES
# ==========================================
def calcular_distribucion_carteles(ancho_cm, alto_cm, cantidad, ancho_util_cm, girar=False, modo_inteligente=True):
    if ancho_cm <= 0 or alto_cm <= 0 or cantidad < 1:
        return 1, 1, alto_cm, ancho_cm, alto_cm, 'normal'

    def _calcular_base(w, h):
        if w > ancho_util_cm:
            return 0, 0, 0, w, h, float('inf')
        cols = max(1, int(ancho_util_cm // w))
        if cols > cantidad:
            cols = cantidad
        filas = math.ceil(cantidad / cols)
        alto_imp = filas * h
        area_total = ancho_util_cm * (alto_imp + GAP_FINAL_IMPRESION_M * 100)
        return cols, filas, alto_imp, w, h, area_total

    if modo_inteligente:
        cols_n, filas_n, alto_imp_n, ancho_ef_n, alto_ef_n, area_n = _calcular_base(ancho_cm, alto_cm)
        cols_g, filas_g, alto_imp_g, ancho_ef_g, alto_ef_g, area_g = _calcular_base(alto_cm, ancho_cm)
        if area_g == float('inf') and area_n == float('inf'):
            return 0, 0, 0, ancho_cm, alto_cm, 'error'
        if area_g == float('inf'):
            return cols_n, filas_n, alto_imp_n, ancho_ef_n, alto_ef_n, 'normal'
        if area_n == float('inf'):
            return cols_g, filas_g, alto_imp_g, ancho_ef_g, alto_ef_g, 'girada'
        if area_g < area_n:
            return cols_g, filas_g, alto_imp_g, ancho_ef_g, alto_ef_g, 'girada'
        return cols_n, filas_n, alto_imp_n, ancho_ef_n, alto_ef_n, 'normal'
    else:
        if girar:
            cols, filas, alto_imp, ancho_ef, alto_ef, _ = _calcular_base(alto_cm, ancho_cm)
            return cols, filas, alto_imp, ancho_ef, alto_ef, 'girada'
        else:
            cols, filas, alto_imp, ancho_ef, alto_ef, _ = _calcular_base(ancho_cm, alto_cm)
            return cols, filas, alto_imp, ancho_ef, alto_ef, 'normal'

# ==========================================
# CÁLCULO DE MERMA OPERATIVA (ETIQUETAS)
# ==========================================
def calcular_merma_operativa(area_facturada, ancho_util_efectivo, ancho_real,
                              gap_panno_cm, alto_cell_m, ancho_cell_m, columnas,
                              filas_minimas=None):
    gap_m = (gap_panno_cm if gap_panno_cm is not None else GAP_PAÑOS_DEFAULT_CM) / 100.0
    ancho_util = ancho_util_efectivo if ancho_util_efectivo and ancho_util_efectivo > 0 else 1.30
    ancho_r = ancho_real or 1.34

    filas_por_paño_max = int((1.0 / ancho_util) / alto_cell_m) if alto_cell_m > 0 else 0
    if filas_por_paño_max <= 0:
        filas_por_paño_max = 1

    if filas_minimas is not None:
        modo = 'unidades'
        filas_minimas = max(1, int(filas_minimas))
        n_paños = max(1, math.ceil(filas_minimas / filas_por_paño_max))
        paños_completos = filas_minimas // filas_por_paño_max
        filas_restantes = filas_minimas % filas_por_paño_max
        area_facturada_calc = float(paños_completos)
        if filas_restantes > 0:
            area_ultimo = filas_restantes * alto_cell_m * ancho_util
            area_facturada_calc += area_ultimo
        area_facturada = area_facturada_calc
    else:
        modo = 'm2'
        n_paños = max(1, math.ceil(area_facturada))
        filas_minimas = None

    filas_totales = 0
    largo_etiquetas_total = 0.0
    material_total = 0.0
    area_restante = area_facturada
    area_facturada_real = 0.0
    sobrante_acumulado = 0.0
    desglose_paños = []

    for i in range(n_paños):
        if modo == 'unidades':
            filas_restantes_ahora = filas_minimas - filas_totales
            if filas_restantes_ahora <= 0:
                break
            if filas_restantes_ahora <= filas_por_paño_max:
                area_paño = filas_restantes_ahora * alto_cell_m * ancho_util
            else:
                area_paño = 1.0
        else:
            area_paño = min(1.0, area_restante)
            area_restante -= area_paño

        area_facturada_real += area_paño

        largo_nominal_paño = area_paño / ancho_util if ancho_util > 0 else 0
        if area_paño < 1.0 - 0.001:
            filas_paño = math.ceil(largo_nominal_paño / alto_cell_m) if alto_cell_m > 0 else 0
        else:
            filas_paño = int(largo_nominal_paño / alto_cell_m) if alto_cell_m > 0 else 0

        if modo == 'unidades':
            filas_restantes_antes = filas_minimas - filas_totales
            if filas_paño > filas_restantes_antes:
                filas_paño = filas_restantes_antes

        largo_etiq_paño = filas_paño * alto_cell_m
        aire_paño = max(0.0, largo_nominal_paño - largo_etiq_paño)
        aire_total_paño = aire_paño + sobrante_acumulado
        gap_efectivo_paño = max(0.0, gap_m - aire_total_paño)
        sobrante_acumulado = max(0.0, aire_total_paño - gap_m)
        largo_avance_paño = largo_etiq_paño + CUT_LARGO_M + gap_efectivo_paño
        material_paño = largo_avance_paño * ancho_r

        filas_totales += filas_paño
        largo_etiquetas_total += largo_etiq_paño
        material_total += material_paño

        desglose_paños.append({
            'n': i + 1, 'area_m2': round(area_paño, 4), 'filas': filas_paño,
            'largo_nominal_m': round(largo_nominal_paño, 4),
            'largo_etiquetas_m': round(largo_etiq_paño, 4),
            'aire_paño_mm': round(aire_paño * 1000, 1),
            'sobrante_entrada_mm': round((aire_total_paño - aire_paño) * 1000, 1),
            'aire_total_mm': round(aire_total_paño * 1000, 1),
            'gap_original_mm': round(gap_m * 1000, 1),
            'gap_efectivo_mm': round(gap_efectivo_paño * 1000, 1),
            'cut_mm': round(CUT_LARGO_M * 1000, 1),
            'largo_avance_m': round(largo_avance_paño, 4),
            'material_paño_m2': round(material_paño, 4),
            'sobrante_salida_mm': round(sobrante_acumulado * 1000, 1),
        })

        if modo == 'unidades' and filas_totales >= filas_minimas:
            break

    area_facturada_final = area_facturada_real if modo == 'unidades' else area_facturada
    largo_gaps_total = n_paños * gap_m
    largo_cut_total = n_paños * CUT_LARGO_M
    largo_total = material_total / ancho_r if ancho_r > 0 else 0
    largo_sin_aire = largo_etiquetas_total + largo_gaps_total + largo_cut_total

    area_util_rollo_m2 = ancho_util * largo_total
    area_etiquetas_m2 = filas_totales * alto_cell_m * columnas * ancho_cell_m
    merma_operativa_m2 = max(0.0, area_util_rollo_m2 - area_etiquetas_m2)
    merma_borde_rollo_m2 = max(0.0, (ancho_r - ancho_util) * largo_total)
    merma_total_m2 = merma_operativa_m2 + merma_borde_rollo_m2
    merma_pct = (merma_operativa_m2 / area_util_rollo_m2 * 100) if area_util_rollo_m2 > 0 else 0

    return {
        'modo': modo, 'gap_usado_cm': round(gap_m * 100, 2), 'gap_m': round(gap_m, 4),
        'cut_largo_m': CUT_LARGO_M, 'n_paños': len(desglose_paños),
        'largo_gaps_m': round(largo_gaps_total, 4), 'largo_cut_m': round(largo_cut_total, 4),
        'largo_sin_aire_m': round(largo_sin_aire, 4),
        'largo_nominal_m': round(area_facturada_final / ancho_util, 4),
        'filas': filas_totales, 'filas_por_paño_max': filas_por_paño_max,
        'columnas': columnas, 'n_etiquetas': filas_totales * columnas,
        'largo_etiquetas_m': round(largo_etiquetas_total, 4),
        'largo_total_m': round(largo_total, 4),
        'area_facturada_m2': round(area_facturada_final, 4),
        'material_consumido_m2': round(material_total, 4),
        'area_util_rollo_m2': round(area_util_rollo_m2, 4),
        'area_etiquetas_m2': round(area_etiquetas_m2, 4),
        'merma_operativa_m2': round(merma_operativa_m2, 4),
        'merma_operativa_pct': round(merma_pct, 2),
        'merma_borde_rollo_m2': round(merma_borde_rollo_m2, 4),
        'merma_total_m2': round(merma_total_m2, 4),
        'desglose_paños': desglose_paños,
    }

# ==========================================
# CONTEXTO DEL FORMULARIO
# ==========================================
def _get_form_context(form_data=None, edit=False, order=None):
    servicios_disponibles = ['Diseño', 'Rúter', 'Láser', 'Montaje', 'Herrería']
    clients_list = Client.query.order_by(Client.nombre).all()
    clients_data = [{'id': c.id, 'nombre': c.nombre, 'referencia': c.referencia, 'telefono': c.telefono} for c in clients_list]
    todos_usuarios = User.query.filter_by(is_active=True).order_by(User.username).all()
    productos = Producto.query.filter(
        Producto.stock > 0,
        Producto.es_material_impresion == True,
        db.or_(Producto.largo_rollo > 0, Producto.formato == 'hoja')
    ).order_by(Producto.nombre).all()
    productos_data = [
        {
            'id': p.id, 'nombre': p.nombre, 'unidad': p.unidad,
            'stock': round(p.stock, 2) if p.stock else 0,
            'stock_metros': round(p.stock_metros, 2) if p.stock_metros else 0,
            'ancho_rollo': p.ancho_rollo, 'largo_rollo': p.largo_rollo,
            'gap_panno_cm': p.gap_panno_cm if p.gap_panno_cm is not None else GAP_PAÑOS_DEFAULT_CM,
            'es_material_impresion': p.es_material_impresion,
            # ===== Campos para papel adhesivo UVJ =====
            'formato': getattr(p, 'formato', 'rollo'),
            'area_por_hoja': getattr(p, 'area_por_hoja', 0.0),
            'ancho_util_hoja': getattr(p, 'ancho_util_hoja', 0.0),
            # =================================================
        }
        for p in productos
    ]
    return {
        'servicios_disponibles': servicios_disponibles,
        'clients_list': clients_data,
        'todos_usuarios': todos_usuarios,
        'productos': productos_data,
        'materiales_cartel': MATERIALES_CARTEL,
        'edit': edit,
        'order': order,
        'form_data': form_data if form_data is not None else {}
    }

# ==========================================
# LISTAR ÓRDENES
# ==========================================
@ordenes_bp.route('/')
@login_required
@view_orders_or_admin_comercial_required
def list_orders():
    estado = request.args.get('estado', '').strip()
    search = request.args.get('search', '').strip()
    solo_revision = request.args.get('revision', '') == '1'

    # --- Filtro "mis órdenes" (default según rol) ---
    # Si el usuario pasa ?mias=0 explícitamente, respetamos eso.
    # Si no pasa nada, aplicamos default por rol.
    mias_raw = request.args.get('mias', '')
    if mias_raw == '':
        # Primera carga sin parámetro: default por rol
        ver_mias = (current_user.role == 'comercial')
    else:
        ver_mias = (mias_raw == '1')

    page = request.args.get('page', 1, type=int)
    per_page = 20

    # --- Query base ---
    base_query = Order.query
    if estado and estado in COLUMNAS_NOMBRES:
        base_query = base_query.filter_by(column=estado)
    if search:
        search_like = f'%{search}%'
        base_query = base_query.filter(
            db.or_(
                Order.order_num.ilike(search_like),
                Order.proyecto.ilike(search_like),
                Order.client.has(Client.nombre.ilike(search_like))
            )
        )
    if ver_mias:
        # Match por email (fiable) o, como fallback, por nombre normalizado.
        email_user = (current_user.email or '').strip().lower()
        username_norm = current_user.username.strip().lower().replace(' ', '')

        if email_user:
            base_query = base_query.filter(
                db.or_(
                    db.func.lower(Order.comercial_odoo_email) == email_user,
                    db.func.lower(db.func.replace(Order.comercial_odoo, ' ', '')) == username_norm,
                )
            )
        else:
            # Usuario sin email en DB — solo fallback por username
            base_query = base_query.filter(
                db.func.lower(db.func.replace(Order.comercial_odoo, ' ', '')) == username_norm
            )

    # --- Paginación ---
    query = base_query
    if solo_revision:
        query = query.filter_by(requiere_revision=True)

    paginated = query.order_by(Order.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    orders = paginated.items
    total = paginated.total
    total_pages = paginated.pages

    # --- KPIs sobre el conjunto filtrado ---
    all_orders = query.all()
    total_ordenes = len(all_orders)
    pendientes = sum(
        1 for o in all_orders
        if not o.entrada_ok or o.column in ['pendiente', 'por-preparar', 'preparados']
    )
    completadas = sum(1 for o in all_orders if o.column in ['entregados', 'listo'])
    facturacion_total = sum(getattr(o, 'total_facturado', 0) or 0 for o in all_orders)
    inicio_mes = datetime.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    nuevas_ordenes_mes = sum(
        1 for o in all_orders if o.created_at and o.created_at >= inicio_mes
    )

    # --- Contadores globales ---
    todos = Order.query.all()
    cnt_por_revisar = sum(1 for o in todos if o.requiere_revision)
    cnt_falta_entrada = sum(
        1 for o in todos if not o.requiere_revision and not o.entrada_ok
    )
    cnt_sin_lineas = sum(
        1 for o in todos if not o.requiere_revision and o.entrada_ok and len(o.archivos) == 0
    )
    cnt_listas = sum(
        1 for o in todos if not o.requiere_revision and o.entrada_ok and len(o.archivos) > 0
    )

    # --- Contador "mis órdenes" (siempre sobre el total, sin otros filtros) ---
    email_user = (current_user.email or '').strip().lower()
    username_norm = current_user.username.strip().lower().replace(' ', '')

    if email_user:
        cnt_mias = Order.query.filter(
            db.or_(
                db.func.lower(Order.comercial_odoo_email) == email_user,
                db.func.lower(db.func.replace(Order.comercial_odoo, ' ', '')) == username_norm,
            )
        ).count()
    else:
        cnt_mias = Order.query.filter(
            db.func.lower(db.func.replace(Order.comercial_odoo, ' ', '')) == username_norm
        ).count()

    return render_template(
        'list_ordenes.html',
        orders=orders,
        columnas_nombres=COLUMNAS_NOMBRES,
        total_ordenes=total_ordenes,
        pendientes=pendientes,
        completadas=completadas,
        facturacion_total=facturacion_total,
        nuevas_ordenes_mes=nuevas_ordenes_mes,
        page=page, per_page=per_page, total=total,
        total_pages=total_pages,
        search=search, estado=estado, solo_revision=solo_revision,
        ver_mias=ver_mias,
        cnt_mias=cnt_mias,
        cnt_por_revisar=cnt_por_revisar,
        cnt_falta_entrada=cnt_falta_entrada,
        cnt_sin_lineas=cnt_sin_lineas,
        cnt_listas=cnt_listas,
        odoo_base_url=current_app.config.get('ODOO_URL', ''),
    )

# ==========================================
# DETALLE DE ORDEN
# ==========================================
@ordenes_bp.route('/detalle/<int:order_id>')
@login_required
def detalle_order(order_id):
    order = Order.query.get_or_404(order_id)
    
    # Calcular totales en m²
    total_m2 = 0.0
    for a in order.archivos:
        params = a.get_parametros_etiqueta() or {}
        # Si es cartel, usamos el área de las piezas. Si es etiqueta, el área del paño.
        if params.get('tipo') == 'cartel':
            area = float(params.get('area_piezas_m2', 0) or 0)
        else:
            area = float(params.get('area_m2', 0) or 0)
        total_m2 += area

    return render_template(
        'detalle_orden.html',
        order=order,
        now=datetime.now(),
        columnas_nombres=COLUMNAS_NOMBRES,
        odoo_base_url=current_app.config.get('ODOO_URL', ''),
        total_m2=round(total_m2, 2)
    )

# ==========================================
# GUARDAR ARCHIVO
# ==========================================
def guardar_archivo(orden_id, archivo):
    upload_folder = current_app.config.get('UPLOAD_FOLDER', 'app/static/uploads')
    orden_folder = os.path.join(upload_folder, 'ordenes', str(orden_id))
    os.makedirs(orden_folder, exist_ok=True)
    nombre_original = secure_filename(archivo.filename)
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    uuid_part = str(uuid.uuid4())[:8]
    nombre_guardado = f"{timestamp}_{uuid_part}_{nombre_original}"
    ruta_relativa = os.path.join('ordenes', str(orden_id), nombre_guardado)
    ruta_absoluta = os.path.join(upload_folder, ruta_relativa)
    archivo.save(ruta_absoluta)
    return ruta_relativa

# ==========================================
# CONSUMIR MATERIALES
# ==========================================
def consumir_materiales(orden_id):
    order = Order.query.get(orden_id)
    if not order:
        return False, "Orden no encontrada"
    op_items = OrdenProducto.query.filter_by(orden_id=orden_id).all()
    if not op_items:
        return True, "No hay materiales asociados a esta orden"

    for item in op_items:
        producto = Producto.query.get(item.producto_id)
        if not producto:
            continue
        producto.stock = producto.stock or 0.0
        producto.stock_metros = producto.stock_metros or 0.0
        producto.stock_comprometido = producto.stock_comprometido or 0.0
        producto.stock_comprometido_metros = producto.stock_comprometido_metros or 0.0

        if getattr(producto, 'formato', None) == 'hoja':
            # Papel adhesivo UVJ: consumir en hojas
            consumo_hojas = item.cantidad_estimada or 0.0
            if consumo_hojas <= 0:
                return False, f"Consumo estimado cero para {producto.nombre}"
            if producto.stock < consumo_hojas:
                return False, f"Stock insuficiente de hojas para {producto.nombre}"
            producto.stock -= consumo_hojas
            producto.stock_comprometido = max(0.0, producto.stock_comprometido - consumo_hojas)
            consumo_metros = 0.0
            consumo_unidades = consumo_hojas
        elif producto.largo_rollo and producto.largo_rollo > 0:
            # Rollos: consumir en metros
            consumo_metros = item.cantidad_estimada or 0.0
            if consumo_metros <= 0:
                return False, f"Consumo estimado cero para {producto.nombre}"
            consumo_unidades = consumo_metros / producto.largo_rollo
            if producto.stock_metros < consumo_metros:
                return False, f"Stock insuficiente en metros para {producto.nombre}"
            producto.stock_metros -= consumo_metros
            producto.stock_comprometido_metros = max(0.0, producto.stock_comprometido_metros - consumo_metros)
            producto.stock -= consumo_unidades
            producto.stock_comprometido = max(0.0, producto.stock_comprometido - consumo_unidades)
        else:
            # Otros productos por unidades
            consumo_unidades = item.cantidad_estimada or 0.0
            if consumo_unidades <= 0:
                return False, f"Consumo estimado cero para {producto.nombre}"
            if producto.stock < consumo_unidades:
                return False, f"Stock insuficiente para {producto.nombre}"
            producto.stock -= consumo_unidades
            producto.stock_comprometido = max(0.0, producto.stock_comprometido - consumo_unidades)
            consumo_metros = 0.0

        movimiento = Movimiento(
            producto_id=producto.id, tipo='consumo',
            cantidad=consumo_unidades, cantidad_metros=consumo_metros,
            comentario=f'Consumo para orden {order.order_num or "sin número"}',
            orden_id=order.id,
            usuario_id=current_user.id if hasattr(current_user, 'id') else None
        )
        db.session.add(movimiento)
        item.cantidad_real = consumo_unidades

    db.session.commit()
    return True, "Materiales consumidos correctamente"

# ==========================================
# PROCESAR LÍNEA DE ETIQUETAS
# ==========================================
def _procesar_linea_etiqueta_uvj(
    order, producto, ancho_cm, alto_cm, precio, mesa, girar, auto_girar,
    unidad, cantidad_original, nombre_visible, order_num_para_comentario, fav_id
):
    """
    UVJ (papel adhesivo por hojas): cada paño ES una hoja.
    La orientación se elige con el MISMO criterio que la calculadora de
    etiquetas (capacidad por m² = columnas × filas_por_m²), y luego se
    calcula la distribución DENTRO de una hoja (ancho_util_hoja × largo_hoja).
    Regla de negocio: 1 m² facturado = 2 hojas (2 × area_por_hoja m² reales).
    """
    from app.services.calculadora_etiquetas import MARGEN_CORTE_MM, MARGEN_MESA_MM

    ancho_hoja = producto.ancho_util_hoja or 0.96
    area_hoja = producto.area_por_hoja or 0.44
    largo_hoja = area_hoja / ancho_hoja if ancho_hoja > 0 else 0.4583

    util_mm = ancho_hoja * 1000.0 - 2 * MARGEN_CORTE_MM
    largo_mm = largo_hoja * 1000.0
    largo_1m2_mm = 1000.0 / ancho_hoja if ancho_hoja > 0 else 1041.67
    add_mm = MARGEN_MESA_MM if mesa else 0.0

    if ancho_cm <= 0 or alto_cm <= 0:
        return None, None, None, 'Medidas de etiqueta inválidas.'
    if util_mm <= 0 or largo_mm <= 0:
        return None, None, None, 'La hoja no tiene área útil suficiente.'

    def _lay(w_cm, h_cm):
        cw = w_cm * 10.0 + add_mm
        ch = h_cm * 10.0 + add_mm
        return {
            'cols': int(util_mm // cw) if cw > 0 else 0,
            'filas': int(largo_mm // ch) if ch > 0 else 0,
            'filas_m2': int(largo_1m2_mm // ch) if ch > 0 else 0,
            'cw': cw, 'ch': ch,
        }

    lay_n = _lay(ancho_cm, alto_cm)
    lay_g = _lay(alto_cm, ancho_cm)

    if auto_girar:
        cap_n = lay_n['cols'] * lay_n['filas_m2']
        cap_g = lay_g['cols'] * lay_g['filas_m2']
        chosen, rot = (lay_g, True) if cap_g > cap_n else (lay_n, False)
    elif girar:
        chosen, rot = lay_g, True
    else:
        chosen, rot = lay_n, False

    cols = chosen['cols']
    filas = chosen['filas']
    cw = chosen['cw']
    ch = chosen['ch']

    etiq_por_hoja = cols * filas
    if etiq_por_hoja <= 0:
        return None, None, None, (
            f'La etiqueta {ancho_cm}x{alto_cm} cm no cabe en una hoja '
            f'de {ancho_hoja:.2f} x {largo_hoja:.2f} m.'
        )

    cant = float(cantidad_original or 0)
    if cant <= 0:
        return None, None, None, 'Cantidad inválida.'

    if unidad == 'unidades':
        hojas = max(1, math.ceil(cant / etiq_por_hoja))
        area_facturada = round(hojas * area_hoja, 4)
    else:
        hojas = max(1, math.ceil(cant * 2))
        area_facturada = round(cant, 4)

    n_etiquetas = etiq_por_hoja * hojas
    material_m2 = round(hojas * area_hoja, 4)
    largo_total = round(hojas * largo_hoja, 4)

    area_util = (util_mm / 1000.0) * largo_hoja * hojas
    area_etiq = cols * filas * (cw / 1000.0) * (ch / 1000.0) * hojas
    merma_op = max(0.0, area_util - area_etiq)
    merma_pct = (merma_op / area_util * 100) if area_util > 0 else 0.0
    merma_borde = max(0.0, (ancho_hoja - util_mm / 1000.0) * largo_hoja * hojas)
    costo = round(round(area_facturada, 1) * precio, 2)

    disponible = producto.get_stock_unidades_disponible()
    if hojas > disponible:
        return None, None, None, (
            f'Stock insuficiente de "{producto.nombre}". '
            f'Disponible: {disponible:.0f} hojas, requerido: {hojas}'
        )

    adjunto = ArchivoAdjunto(
        orden_id=order.id, nombre_original='',
        nombre_visible=nombre_visible or f'Etiquetas UVJ {ancho_cm}x{alto_cm} cm',
        material=producto.nombre, ruta=None,
        cantidad=cant, unidad=unidad, producto_id=producto.id,
        parametros_etiqueta=json.dumps({
            'tipo': 'etiqueta',
            'ancho': ancho_cm, 'alto': alto_cm, 'tipo_rollo': f'{ancho_hoja:.2f}m',
            'modo': unidad, 'cantidad': cant,
            'precio': precio, 'mesa': mesa, 'girar': girar, 'auto_girar': auto_girar,
            'es_rotado': rot, 'orientacion': 'girada' if rot else 'normal',
            'filas_minimas': None,
            'area_m2': area_facturada,
            'etiquetas_por_m2': etiq_por_hoja * 2,
            'costo_estimado': costo,
            'metros_completos': hojas, 'resto_etiquetas': 0,
            'columnas': cols, 'filas': filas,
            'n_etiquetas': n_etiquetas,
            'consumo_lineal': largo_total, 'consumo_base': largo_total,
            'ancho_util_usado': ancho_hoja, 'ancho_real_usado': ancho_hoja,
            'gap_usado_cm': 0, 'cut_largo_m': 0,
            'n_paños': hojas,
            'largo_gaps_m': 0, 'largo_cut_m': 0,
            'largo_etiquetas_m': round(filas * (ch / 1000.0) * hojas, 4),
            'largo_total_m': largo_total,
            'material_consumido_m2': material_m2,
            'merma_operativa_m2': round(merma_op, 4),
            'merma_operativa_pct': round(merma_pct, 2),
            'area_util_rollo_m2': round(area_util, 4),
            'area_etiquetas_m2': round(area_etiq, 4),
            'merma_borde_rollo_m2': round(merma_borde, 4),
            'merma_total_m2': round(merma_op + merma_borde, 4),
            'ancho_cell_usado_m': cw / 1000.0,
            'alto_cell_usado_m': ch / 1000.0,
            'impresion_tipo': 'uvj',
            'hojas_necesarias': hojas,
            'etiquetas_por_hoja': etiq_por_hoja,
            'area_por_hoja': area_hoja,
            'ancho_util_hoja': ancho_hoja,
            'largo_hoja_m': round(largo_hoja, 4),
            'fav_id': fav_id,
        })
    )

    producto.stock_comprometido = (producto.stock_comprometido or 0) + hojas
    op = OrdenProducto(orden_id=order.id, producto_id=producto.id, cantidad_estimada=hojas)
    mov = Movimiento(
        producto_id=producto.id, tipo='reserva',
        cantidad=hojas, cantidad_metros=0.0,
        comentario=(
            f'Reserva UVJ para {order_num_para_comentario or "sin número"} — '
            f'{hojas} hoja(s) × {etiq_por_hoja} etiq/hoja = {n_etiquetas} etiq · '
            f'{"girada" if rot else "normal"} {cols}×{filas} · '
            f'hoja {ancho_hoja:.2f}×{largo_hoja:.2f} m ({area_hoja} m²) · '
            f'{area_facturada:.2f} m² facturados · {material_m2:.2f} m² reales'
        ),
        orden_id=order.id, usuario_id=current_user.id
    )
    return adjunto, op, mov, None


def _procesar_linea_etiqueta(
    order, producto, ancho_cm, alto_cm, precio, mesa, girar, auto_girar,
    unidad, cantidad_original, ancho_util_override, nombre_visible,
    order_num_para_comentario, fav_id=None
):
    # ===== UVJ: cálculo por hoja individual, no por metro cuadrado continuo =====
    if getattr(producto, 'formato', None) == 'hoja':
        return _procesar_linea_etiqueta_uvj(
            order, producto, ancho_cm, alto_cm, precio, mesa, girar, auto_girar,
            unidad, cantidad_original, nombre_visible, order_num_para_comentario, fav_id
        )
    # ===========================================================================

    ancho_real = producto.ancho_rollo or 1.34
    ancho_util_efectivo = ancho_util_override if ancho_util_override else ancho_real
    if ancho_util_efectivo > ancho_real + 0.001:
        return None, None, None, (
            f'El ancho útil ({ancho_util_efectivo:.2f} m) no puede ser mayor '
            f'que el ancho real del rollo ({ancho_real:.2f} m).'
        )
    from app.modulos.etiquetas import calcular_datos
    if unidad == 'unidades':
        cantidad_str_calc = str(cantidad_original) if cantidad_original else '0'
        area_str_calc = ''
    else:
        area_str_calc = str(cantidad_original) if cantidad_original else ''
        cantidad_str_calc = ''
    calculo = calcular_datos(
        ancho_cm=ancho_cm, alto_cm=alto_cm, precio_m2=precio,
        mesa_activo=mesa, girar_activo=girar, auto_girar_activo=auto_girar,
        cantidad_str=cantidad_str_calc, area_str=area_str_calc,
        ancho_rollo_m=ancho_util_efectivo
    )
    if calculo['error']:
        return None, None, None, calculo['error']
    simData = calculo['simData']
    columnas = simData.get('columnas', 1)
    ancho_columna_efectivo = ancho_util_efectivo / columnas if columnas > 0 else 0
    ancho_col_m = ancho_cm / 100.0
    alto_col_m = alto_cm / 100.0
    if ancho_col_m > ancho_columna_efectivo:
        es_rotado = True
    elif alto_col_m > ancho_columna_efectivo:
        es_rotado = False
    else:
        diff_unrotado = abs(ancho_columna_efectivo - ancho_col_m)
        diff_rotado = abs(ancho_columna_efectivo - alto_col_m)
        es_rotado = diff_rotado < diff_unrotado
    if es_rotado:
        alto_cell_m = (ancho_cm / 100.0) + (MARGEN_MESA_M if mesa else 0)
        ancho_cell_m = (alto_cm / 100.0) + (MARGEN_MESA_M if mesa else 0)
    else:
        alto_cell_m = (alto_cm / 100.0) + (MARGEN_MESA_M if mesa else 0)
        ancho_cell_m = (ancho_cm / 100.0) + (MARGEN_MESA_M if mesa else 0)
    gap_cm = producto.gap_panno_cm if producto.gap_panno_cm is not None else GAP_PAÑOS_DEFAULT_CM
    filas_minimas = None
    if unidad == 'unidades' and cantidad_original and columnas > 0:
        filas_minimas = math.ceil(cantidad_original / columnas)
    area_total_inicial = simData['areaTotal']
    merma_data = calcular_merma_operativa(
        area_facturada=area_total_inicial,
        ancho_util_efectivo=ancho_util_efectivo,
        ancho_real=ancho_real,
        gap_panno_cm=gap_cm,
        alto_cell_m=alto_cell_m,
        ancho_cell_m=ancho_cell_m,
        columnas=columnas,
        filas_minimas=filas_minimas
    )
    area_total = merma_data['area_facturada_m2']
    consumo_reserva = merma_data['largo_total_m']
    if consumo_reserva <= 0:
        return None, None, None, 'El consumo estimado es cero.'
    disponible_metros = producto.get_stock_metros_disponible()
    if consumo_reserva > disponible_metros:
        return None, None, None, (
            f'Stock insuficiente para "{producto.nombre}". '
            f'Disponible: {disponible_metros:.2f} m lineales, requerido: {consumo_reserva:.2f} m'
        )
    etiquetas_por_m2 = columnas * merma_data['filas']
    metros_completos = 0
    resto_etiquetas = 0
    if unidad == 'unidades' and cantidad_original and etiquetas_por_m2 > 0:
        metros_completos = int(cantidad_original // etiquetas_por_m2)
        resto = cantidad_original % etiquetas_por_m2
        if resto > 0:
            filas_extra = math.ceil(resto / columnas)
            resto_etiquetas = int(filas_extra * columnas)
    if ancho_util_efectivo == int(ancho_util_efectivo):
        tipo_rollo = f'{int(ancho_util_efectivo)}m'
    else:
        tipo_rollo = f'{ancho_util_efectivo:.2f}'.rstrip('0').rstrip('.') + 'm'
    adjunto = ArchivoAdjunto(
        orden_id=order.id, nombre_original='',
        nombre_visible=nombre_visible or f'Etiquetas {ancho_cm}x{alto_cm} cm',
        material=producto.nombre, ruta=None,
        cantidad=cantidad_original if cantidad_original else 0,
        unidad=unidad, producto_id=producto.id,
        parametros_etiqueta=json.dumps({
            'tipo': 'etiqueta',
            'ancho': ancho_cm, 'alto': alto_cm, 'tipo_rollo': tipo_rollo,
            'modo': unidad, 'cantidad': cantidad_original,
            'precio': precio, 'mesa': mesa, 'girar': girar, 'auto_girar': auto_girar,
            'es_rotado': es_rotado, 'filas_minimas': filas_minimas,
            'area_m2': area_total, 'etiquetas_por_m2': etiquetas_por_m2,
            'costo_estimado': round(round(area_total, 1) * precio, 2),
            'metros_completos': metros_completos, 'resto_etiquetas': resto_etiquetas,
            'columnas': columnas, 'filas': merma_data['filas'],
            'n_etiquetas': merma_data['n_etiquetas'],
            'consumo_lineal': merma_data['largo_total_m'],
            'consumo_base': merma_data['largo_nominal_m'],
            'ancho_util_usado': ancho_util_efectivo,
            'ancho_real_usado': ancho_real,
            'gap_usado_cm': merma_data['gap_usado_cm'],
            'cut_largo_m': merma_data['cut_largo_m'],
            'n_paños': merma_data['n_paños'],
            'largo_gaps_m': merma_data['largo_gaps_m'],
            'largo_cut_m': merma_data['largo_cut_m'],
            'largo_etiquetas_m': merma_data['largo_etiquetas_m'],
            'largo_total_m': merma_data['largo_total_m'],
            'material_consumido_m2': merma_data['material_consumido_m2'],
            'merma_operativa_m2': merma_data['merma_operativa_m2'],
            'merma_operativa_pct': merma_data['merma_operativa_pct'],
            'area_util_rollo_m2': merma_data['area_util_rollo_m2'],
            'area_etiquetas_m2': merma_data['area_etiquetas_m2'],
            'merma_borde_rollo_m2': merma_data['merma_borde_rollo_m2'],
            'merma_total_m2': merma_data['merma_total_m2'],
            'ancho_cell_usado_m': ancho_cell_m,
            'alto_cell_usado_m': alto_cell_m,
            'impresion_tipo': 'normal',
            'fav_id': fav_id,
        })
    )
    producto.stock_comprometido_metros = (producto.stock_comprometido_metros or 0) + consumo_reserva
    if producto.largo_rollo and producto.largo_rollo > 0:
        unidades_a_reservar = consumo_reserva / producto.largo_rollo
    else:
        unidades_a_reservar = consumo_reserva
    producto.stock_comprometido = (producto.stock_comprometido or 0) + unidades_a_reservar
    op = OrdenProducto(orden_id=order.id, producto_id=producto.id, cantidad_estimada=consumo_reserva)
    mov = Movimiento(
        producto_id=producto.id, tipo='reserva',
        cantidad=unidades_a_reservar, cantidad_metros=consumo_reserva,
        comentario=(
            f'Reserva para {order_num_para_comentario or "sin número"} — '
            f'{merma_data["n_paños"]} paño(s) · {merma_data["filas"]} filas × {columnas} col '
            f'= {merma_data["n_etiquetas"]} etiq · '
            f'largo etiq {merma_data["largo_etiquetas_m"]:.2f}m + '
            f'{merma_data["n_paños"]} gaps × {merma_data["gap_usado_cm"]}cm '
            f'({merma_data["largo_gaps_m"]:.2f}m) + '
            f'{merma_data["n_paños"]} cuts × 4cm ({merma_data["largo_cut_m"]:.2f}m) '
            f'→ {merma_data["largo_total_m"]:.2f}m · ancho útil {ancho_util_efectivo}m'
        ),
        orden_id=order.id, usuario_id=current_user.id
    )
    return adjunto, op, mov, None

# ==========================================
# PROCESAR LÍNEA DE CARTEL
# ==========================================
def _procesar_linea_cartel(
    order, producto, ancho_cm, alto_cm, cantidad_piezas, girar, auto_girar, centrar,
    ancho_util_override, precio_impresion_m2, precio_merma_m2, tipo_material,
    nombre_visible, order_num_para_comentario, fav_id=None
):
    ancho_real = producto.ancho_rollo or 1.34
    ancho_util_efectivo = ancho_util_override if ancho_util_override else ancho_real

    if ancho_util_efectivo > ancho_real + 0.001:
        return None, None, None, (
            f'El ancho útil ({ancho_util_efectivo:.2f} m) no puede ser mayor '
            f'que el ancho real del rollo ({ancho_real:.2f} m).'
        )

    cols, filas, alto_impresion_cm, ancho_efectivo_cm, alto_efectivo_cm, orientacion = \
        calcular_distribucion_carteles(
            ancho_cm, alto_cm, cantidad_piezas, ancho_util_efectivo * 100,
            girar=girar, modo_inteligente=auto_girar
        )

    alto_impresion_m = alto_impresion_cm / 100.0
    if alto_impresion_m <= 0:
        return None, None, None, 'Las dimensiones del cartel no caben en el ancho del rollo.'

    area_piezas_m2 = (ancho_cm * alto_cm * cantidad_piezas) / 10000.0
    area_rollo_facturacion_m2 = ancho_real * alto_impresion_m
    alto_total_m = alto_impresion_m + GAP_FINAL_IMPRESION_M
    material_consumido_m2 = ancho_real * alto_total_m
    area_util_rollo_m2 = ancho_util_efectivo * alto_total_m
    merma_facturada_m2 = max(0.0, area_rollo_facturacion_m2 - area_piezas_m2)
    merma_operativa_m2 = ancho_real * GAP_FINAL_IMPRESION_M
    merma_operativa_pct = (merma_operativa_m2 / material_consumido_m2 * 100) if material_consumido_m2 > 0 else 0
    area_borde_rollo_m2 = max(0.0, (ancho_real - ancho_util_efectivo) * alto_total_m)

    # Redondear áreas a 1 decimal ANTES de calcular costos,
    # para que coincidan con lo que se muestra en la UI.
    area_piezas_red = round(area_piezas_m2, 1)
    merma_facturada_red = round(merma_facturada_m2, 1)
    costo_impresion = round(area_piezas_red * precio_impresion_m2, 2)
    costo_merma = round(merma_facturada_red * precio_merma_m2, 2)
    costo_total = round(costo_impresion + costo_merma, 2)

    consumo_reserva = alto_total_m
    disponible_metros = producto.get_stock_metros_disponible()
    if consumo_reserva > disponible_metros:
        return None, None, None, (
            f'Stock insuficiente para "{producto.nombre}". '
            f'Disponible: {disponible_metros:.2f} m lineales, requerido: {consumo_reserva:.2f} m'
        )

    if ancho_util_efectivo == int(ancho_util_efectivo):
        tipo_rollo = f'{int(ancho_util_efectivo)}m'
    else:
        tipo_rollo = f'{ancho_util_efectivo:.2f}'.rstrip('0').rstrip('.') + 'm'

    adjunto = ArchivoAdjunto(
        orden_id=order.id, nombre_original='',
        nombre_visible=nombre_visible or f'Cartel {ancho_cm}x{alto_cm} cm',
        material=producto.nombre, ruta=None,
        cantidad=cantidad_piezas, unidad='unidades', producto_id=producto.id,
        parametros_etiqueta=json.dumps({
            'tipo': 'cartel',
            'ancho': ancho_cm, 'alto': alto_cm, 'cantidad': cantidad_piezas,
            'girar': girar, 'auto_girar': auto_girar, 'centrar': centrar,
            'orientacion': orientacion,
            'ancho_efectivo_cm': round(ancho_efectivo_cm, 2),
            'alto_efectivo_cm': round(alto_efectivo_cm, 2),
            'cols': cols, 'filas': filas,
            'alto_impresion_cm': round(alto_impresion_cm, 2),
            'gap_final_cm': round(GAP_FINAL_IMPRESION_M * 100, 2),
            'alto_total_cm': round(alto_total_m * 100, 2),
            'ancho_util_usado': ancho_util_efectivo,
            'ancho_real_usado': ancho_real,
            'tipo_rollo': tipo_rollo,
            'tipo_material': tipo_material,
            'precio_impresion_m2': precio_impresion_m2,
            'precio_merma_m2': precio_merma_m2,
            'area_piezas_m2': round(area_piezas_m2, 4),
            'area_rollo_m2': round(material_consumido_m2, 4),
            'area_rollo_facturacion_m2': round(area_rollo_facturacion_m2, 4),
            'area_util_rollo_m2': round(area_util_rollo_m2, 4),
            'area_borde_rollo_m2': round(area_borde_rollo_m2, 4),
            'merma_facturada_m2': round(merma_facturada_m2, 4),
            'merma_operativa_m2': round(merma_operativa_m2, 4),
            'merma_operativa_pct': round(merma_operativa_pct, 2),
            'costo_impresion': round(costo_impresion, 2),
            'costo_merma': round(costo_merma, 2),
            'costo_estimado': round(costo_total, 2),
            'consumo_lineal': round(consumo_reserva, 4),
            'largo_total_m': round(consumo_reserva, 4),
            'material_consumido_m2': round(material_consumido_m2, 4),
            'n_paños': filas,
            'fav_id': fav_id,
        })
    )

    producto.stock_comprometido_metros = (producto.stock_comprometido_metros or 0) + consumo_reserva
    if producto.largo_rollo and producto.largo_rollo > 0:
        unidades_a_reservar = consumo_reserva / producto.largo_rollo
    else:
        unidades_a_reservar = consumo_reserva
    producto.stock_comprometido = (producto.stock_comprometido or 0) + unidades_a_reservar

    op = OrdenProducto(orden_id=order.id, producto_id=producto.id, cantidad_estimada=consumo_reserva)

    mov = Movimiento(
        producto_id=producto.id, tipo='reserva',
        cantidad=unidades_a_reservar, cantidad_metros=consumo_reserva,
        comentario=(
            f'Reserva para {order_num_para_comentario or "sin número"} — '
            f'Cartel {cantidad_piezas}×({ancho_cm}x{alto_cm}cm) · '
            f'{cols}×{filas} · alto impresión {alto_impresion_cm:.1f}cm + gap 6.5cm · '
            f'merma facturada {merma_facturada_m2:.2f}m² · ancho útil {ancho_util_efectivo}m'
        ),
        orden_id=order.id, usuario_id=current_user.id
    )

    return adjunto, op, mov, None

# ==========================================
# LIBERAR RESERVA
# ==========================================
def _liberar_reserva(producto, cantidad_metros):
    if not producto or not cantidad_metros:
        return
    if getattr(producto, 'formato', None) == 'hoja':
        # Para hojas, cantidad_metros en realidad son hojas (ver create_order/edit_order)
        producto.stock_comprometido = max(0, (producto.stock_comprometido or 0) - cantidad_metros)
    else:
        producto.stock_comprometido_metros = max(0, (producto.stock_comprometido_metros or 0) - cantidad_metros)
        if producto.largo_rollo and producto.largo_rollo > 0:
            unidades_a_liberar = cantidad_metros / producto.largo_rollo
        else:
            unidades_a_liberar = cantidad_metros
        producto.stock_comprometido = max(0, (producto.stock_comprometido or 0) - unidades_a_liberar)

# ==========================================
# ACTUALIZAR FAV_ID EN PARÁMETROS EXISTENTES
# (sin recalcular ni tocar stock)
# ==========================================
def _actualizar_fav_id_en_archivo(archivo, fav_id):
    """
    Actualiza SOLO el campo fav_id dentro de parametros_etiqueta,
    sin recalcular reservas ni stock. Se usa cuando una línea existente
    no cambió de dimensiones/material pero sí de etiqueta favorita.
    """
    if fav_id is None:
        return
    params = archivo.get_parametros_etiqueta()
    if params is None:
        return
    if params.get('fav_id') == fav_id:
        return
    params['fav_id'] = fav_id
    archivo.parametros_etiqueta = json.dumps(params)

# ==========================================
# CREAR ORDEN
# ==========================================
@ordenes_bp.route('/crear', methods=['GET', 'POST'])
@login_required
@comercial_or_admin_required
def create_order():
    if request.method == 'POST':
        order_num = _sanitize_order_num(request.form.get('order_num'))
        date = request.form.get('date')
        client_id = request.form.get('client_id')
        solicitado = request.form.get('solicitado')
        tipo_proyecto = request.form.get('tipo_proyecto')
        priority = request.form.get('priority')
        descripcion = request.form.get('descripcion')
        errores_lineas = _validar_lineas_trabajo(request.form)
        if errores_lineas:
            detalle = '; '.join(
                f"Línea {n}: {', '.join(c)}" for n, c in errores_lineas
            )
            flash(f'Faltan campos obligatorios en las líneas de trabajo — {detalle}', 'danger')
            context = _get_form_context(form_data=request.form, edit=False, order=None)
            return render_template('form_orden.html', **context)

        if not client_id or not date:
            flash('Cliente y Fecha son obligatorios.', 'danger')
            context = _get_form_context(form_data=request.form, edit=False, order=None)
            return render_template('form_orden.html', **context)
        client = Client.query.get(client_id)
        if not client:
            flash('Cliente no encontrado.', 'danger')
            context = _get_form_context(form_data=request.form, edit=False, order=None)
            return render_template('form_orden.html', **context)

        servicios = []
        for key in request.form:
            if key.startswith('serv_') and request.form.get(key) == 'on':
                servicios.append(key[5:])
        otros = request.form.get('servicios_otros', '').strip()
        if otros:
            # Evitar el duplicado: si el usuario marcó el check "Otros" y escribió
            # una especificación, solo guardamos la versión con spec.
            if 'Otros' in servicios:
                servicios.remove('Otros')
            servicios.append(f'Otros: {otros}')

        order = Order(
            order_num=order_num, date=datetime.strptime(date, '%Y-%m-%d'),
            client_id=client_id, solicitado=solicitado, proyecto='',
            tipo_proyecto=tipo_proyecto, priority=priority, descripcion=descripcion,
            column='pendiente', entrada_ok=False, created_by_id=current_user.id
        )
        order.set_servicios(servicios)
        # Sync legacy: ruta = tipo_proyecto (fuente de verdad)
        order.ruta = tipo_proyecto if tipo_proyecto in (
            'grafica', 'produccion', 'mixto', 'otro'
        ) else 'grafica'
        order.add_history(f'Creada por {current_user.username}')
        db.session.add(order)
        db.session.flush()

        nombres_visibles = request.form.getlist('nombres_visibles[]')
        productos_ids = request.form.getlist('productos_ids[]')
        cantidades = request.form.getlist('cantidades[]')
        unidades = request.form.getlist('unidades[]')
        proyectos_linea = request.form.getlist('proyecto_linea[]')
        fav_ids_new = request.form.getlist('fav_ids_new[]')

        # Etiquetas
        ancho_etiqueta_list = request.form.getlist('ancho_etiqueta[]')
        alto_etiqueta_list = request.form.getlist('alto_etiqueta[]')
        precio_etiqueta_list = request.form.getlist('precio_etiqueta[]')
        mesa_etiqueta_list = request.form.getlist('mesa_etiqueta[]')
        girar_etiqueta_list = request.form.getlist('girar_etiqueta[]')
        auto_girar_etiqueta_list = request.form.getlist('auto_girar_etiqueta[]')
        centrar_etiqueta_list = request.form.getlist('centrar_etiqueta[]')
        ancho_util_override_list = request.form.getlist('ancho_util_override[]')

        # Carteles
        ancho_cartel_list = request.form.getlist('ancho_cartel[]')
        alto_cartel_list = request.form.getlist('alto_cartel[]')
        cantidad_cartel_list = request.form.getlist('cantidad_cartel[]')
        girar_cartel_list = request.form.getlist('girar_cartel[]')
        auto_girar_cartel_list = request.form.getlist('auto_girar_cartel[]')
        centrar_cartel_list = request.form.getlist('centrar_cartel[]')
        ancho_util_cartel_list = request.form.getlist('ancho_util_override_cartel[]')
        precio_impresion_cartel_list = request.form.getlist('precio_impresion_cartel[]')
        precio_merma_cartel_list = request.form.getlist('precio_merma_cartel[]')
        tipo_material_cartel_list = request.form.getlist('tipo_material_cartel[]')

        for i, nombre_visible in enumerate(nombres_visibles):
            if not nombre_visible.strip():
                continue
            producto_id = int(productos_ids[i]) if i < len(productos_ids) and productos_ids[i] else None
            cantidad_str = cantidades[i] if i < len(cantidades) else ''
            unidad = unidades[i] if i < len(unidades) else 'm2'
            cantidad_original = None
            if cantidad_str.strip():
                try:
                    cantidad_original = float(cantidad_str)
                except ValueError:
                    cantidad_original = None
            proyecto_linea = proyectos_linea[i] if i < len(proyectos_linea) else 'otros'
            producto = Producto.query.get(producto_id) if producto_id else None

            # ⭐ Leer fav_id correspondiente a esta línea nueva
            fav_id = None
            if i < len(fav_ids_new) and fav_ids_new[i].strip():
                try:
                    fav_id = int(fav_ids_new[i].strip())
                except (ValueError, TypeError):
                    fav_id = None

            if proyecto_linea == 'etiquetas':
                ancho_util_override = None
                if i < len(ancho_util_override_list) and ancho_util_override_list[i].strip():
                    try:
                        ancho_util_override = float(ancho_util_override_list[i].strip())
                    except:
                        pass

                if not producto:
                    flash(f'Línea {i+1}: Debes seleccionar un producto del inventario.', 'danger')
                    db.session.rollback()
                    context = _get_form_context(form_data=request.form, edit=False, order=None)
                    return render_template('form_orden.html', **context)
                if getattr(producto, 'formato', None) != 'hoja' and (not producto.largo_rollo or producto.largo_rollo <= 0):
                    flash(f'Línea {i+1}: El producto "{producto.nombre}" no tiene largo de rollo definido.', 'danger')
                    db.session.rollback()
                    context = _get_form_context(form_data=request.form, edit=False, order=None)
                    return render_template('form_orden.html', **context)

                ancho_cm = float(ancho_etiqueta_list[i].replace(',', '.')) if i < len(ancho_etiqueta_list) and ancho_etiqueta_list[i] else 0
                alto_cm = float(alto_etiqueta_list[i].replace(',', '.')) if i < len(alto_etiqueta_list) and alto_etiqueta_list[i] else 0
                precio = float(precio_etiqueta_list[i].replace(',', '.')) if i < len(precio_etiqueta_list) and precio_etiqueta_list[i] else 10.0
                mesa = mesa_etiqueta_list[i] == '1' if i < len(mesa_etiqueta_list) else False
                girar = girar_etiqueta_list[i] == '1' if i < len(girar_etiqueta_list) else False
                auto_girar = auto_girar_etiqueta_list[i] == '1' if i < len(auto_girar_etiqueta_list) else False
                centrar = centrar_etiqueta_list[i] == '1' if i < len(centrar_etiqueta_list) else True

                adjunto, op, mov, error = _procesar_linea_etiqueta(
                    order=order, producto=producto, ancho_cm=ancho_cm, alto_cm=alto_cm,
                    precio=precio, mesa=mesa, girar=girar, auto_girar=auto_girar,
                    unidad=unidad, cantidad_original=cantidad_original,
                    ancho_util_override=ancho_util_override,
                    nombre_visible=nombre_visible,
                    order_num_para_comentario=order_num,
                    fav_id=fav_id
                )
                if error:
                    flash(f'Línea {i+1}: {error}', 'danger')
                    db.session.rollback()
                    context = _get_form_context(form_data=request.form, edit=False, order=None)
                    return render_template('form_orden.html', **context)
                db.session.add(adjunto)
                db.session.add(op)
                db.session.add(mov)

            elif proyecto_linea == 'cartel':
                if not producto:
                    flash(f'Línea {i+1}: Debes seleccionar un producto del inventario.', 'danger')
                    db.session.rollback()
                    context = _get_form_context(form_data=request.form, edit=False, order=None)
                    return render_template('form_orden.html', **context)
                if getattr(producto, 'formato', None) != 'hoja' and (not producto.largo_rollo or producto.largo_rollo <= 0):
                    flash(f'Línea {i+1}: El producto "{producto.nombre}" no tiene largo de rollo definido.', 'danger')
                    db.session.rollback()
                    context = _get_form_context(form_data=request.form, edit=False, order=None)
                    return render_template('form_orden.html', **context)

                ancho_cartel_cm = float(ancho_cartel_list[i].replace(',', '.')) if i < len(ancho_cartel_list) and ancho_cartel_list[i] else 0
                alto_cartel_cm = float(alto_cartel_list[i].replace(',', '.')) if i < len(alto_cartel_list) and alto_cartel_list[i] else 0
                cantidad_cartel_piezas = int(cantidad_cartel_list[i]) if i < len(cantidad_cartel_list) and cantidad_cartel_list[i] else 1
                girar_cartel = girar_cartel_list[i] == '1' if i < len(girar_cartel_list) else False
                auto_girar_cartel = auto_girar_cartel_list[i] == '1' if i < len(auto_girar_cartel_list) else True
                centrar_cartel = centrar_cartel_list[i] == '1' if i < len(centrar_cartel_list) else True
                ancho_util_cartel = None
                if i < len(ancho_util_cartel_list) and ancho_util_cartel_list[i].strip():
                    try:
                        ancho_util_cartel = float(ancho_util_cartel_list[i].strip())
                    except:
                        pass
                precio_impresion = float(precio_impresion_cartel_list[i].replace(',', '.')) if i < len(precio_impresion_cartel_list) and precio_impresion_cartel_list[i] else 10.0
                precio_merma = float(precio_merma_cartel_list[i].replace(',', '.')) if i < len(precio_merma_cartel_list) and precio_merma_cartel_list[i] else 5.0
                tipo_mat = tipo_material_cartel_list[i] if i < len(tipo_material_cartel_list) and tipo_material_cartel_list[i] else 'Vinilo'

                if ancho_cartel_cm <= 0 or alto_cartel_cm <= 0 or cantidad_cartel_piezas < 1:
                    flash(f'Línea {i+1}: Dimensiones o cantidad inválidas para cartel.', 'danger')
                    db.session.rollback()
                    context = _get_form_context(form_data=request.form, edit=False, order=None)
                    return render_template('form_orden.html', **context)

                adjunto, op, mov, error = _procesar_linea_cartel(
                    order=order, producto=producto,
                    ancho_cm=ancho_cartel_cm, alto_cm=alto_cartel_cm,
                    cantidad_piezas=cantidad_cartel_piezas, girar=girar_cartel,
                    auto_girar=auto_girar_cartel,
                    centrar=centrar_cartel,
                    ancho_util_override=ancho_util_cartel,
                    precio_impresion_m2=precio_impresion,
                    precio_merma_m2=precio_merma,
                    tipo_material=tipo_mat,
                    nombre_visible=nombre_visible,
                    order_num_para_comentario=order_num,
                    fav_id=fav_id
                )
                if error:
                    flash(f'Línea {i+1}: {error}', 'danger')
                    db.session.rollback()
                    context = _get_form_context(form_data=request.form, edit=False, order=None)
                    return render_template('form_orden.html', **context)
                db.session.add(adjunto)
                db.session.add(op)
                db.session.add(mov)

            else:
                adjunto = ArchivoAdjunto(
                    orden_id=order.id, nombre_original='',
                    nombre_visible=nombre_visible,
                    material=producto.nombre if producto else None,
                    ruta=None, cantidad=cantidad_original if cantidad_original else None,
                    unidad=unidad, producto_id=producto.id if producto else None
                )
                db.session.add(adjunto)

        usuarios_ids = []
        usuarios_notificar = request.form.getlist('usuarios_notificar[]')
        usuarios_ids = [int(id) for id in usuarios_notificar if id.isdigit()]
        if client.comercial:
            comercial_user = User.query.filter_by(username=client.comercial).first()
            if comercial_user:
                usuarios_ids.append(comercial_user.id)
        if current_user.id not in usuarios_ids:
            usuarios_ids.append(current_user.id)
        mensaje = f'Nueva orden {order.order_num or "sin número"} creada por {current_user.username}'
        enlace = url_for('ordenes.detalle_order', order_id=order.id, _external=True)
        if usuarios_ids:
            notificar_usuarios(usuarios_ids, mensaje, 'orden_creada', order.id, enlace)
        order.set_usuarios_notificados(usuarios_ids)

        db.session.commit()
        flash(f'Orden {order_num or "sin número"} creada correctamente.', 'success')
        return redirect(url_for('ordenes.edit_order', order_id=order.id))

    context = _get_form_context(form_data=None, edit=False, order=None)
    return render_template('form_orden.html', **context)

# ==========================================
# EDITAR ORDEN
# ==========================================
@ordenes_bp.route('/editar/<int:order_id>', methods=['GET', 'POST'])
@login_required
@comercial_or_admin_required
def edit_order(order_id):
    order = Order.query.get_or_404(order_id)
    if request.method == 'POST':
        nuevo_order_num = _sanitize_order_num(request.form.get('order_num'))
        if nuevo_order_num and nuevo_order_num != order.order_num:
            existente = Order.query.filter(
                Order.order_num == nuevo_order_num,
                Order.id != order.id
            ).first()
            if existente:
                flash(f'Ya existe otra orden con el número "{nuevo_order_num}".', 'danger')
                context = _get_form_context(form_data=request.form, edit=True, order=order)
                return render_template('form_orden.html', **context)

        # ✅ VALIDACIÓN SERVER-SIDE (una sola vez, antes de procesar)
        errores_lineas = _validar_lineas_trabajo(request.form, edit=True)
        if errores_lineas:
            detalle = '; '.join(
                f"Línea {n}: {', '.join(c)}" for n, c in errores_lineas
            )
            flash(f'Faltan campos obligatorios en las líneas de trabajo — {detalle}', 'danger')
            context = _get_form_context(form_data=request.form, edit=True, order=order)
            return render_template('form_orden.html', **context)
        
        order.order_num = nuevo_order_num

        order.date = datetime.strptime(request.form.get('date'), '%Y-%m-%d')
        client_id = request.form.get('client_id')
        if client_id:
            client = Client.query.get(client_id)
            if client:
                order.client_id = client_id
            else:
                flash('Cliente no encontrado.', 'danger')
        order.solicitado = request.form.get('solicitado')
        order.proyecto = ''

        # --- Cambio de tipo de proyecto con auto-movimiento seguro (E1-B) ---
        from app.modulos.workflow import (
            _normalizar_tipo_proyecto, _calcular_columna_segura, TIPO_PROYECTO_LABELS
        )
        tipo_anterior = _normalizar_tipo_proyecto(getattr(order, 'tipo_proyecto', None))
        tipo_nuevo = _normalizar_tipo_proyecto(request.form.get('tipo_proyecto'))

        order.tipo_proyecto = tipo_nuevo
        order.ruta = tipo_nuevo  # legacy sync

        if tipo_anterior != tipo_nuevo:
            columna_segura = _calcular_columna_segura(order.column, tipo_anterior, tipo_nuevo)
            if columna_segura and columna_segura != order.column:
                col_ant = order.column
                order.column = columna_segura
                order.add_history(
                    f'Tipo de proyecto cambiado a "{TIPO_PROYECTO_LABELS[tipo_nuevo]}". '
                    f'Columna "{col_ant}" no existe en la nueva ruta → '
                    f'movida a "{columna_segura}".'
                )
            else:
                order.add_history(
                    f'Tipo de proyecto cambiado a "{TIPO_PROYECTO_LABELS[tipo_nuevo]}"'
                )
        # --------------------------------------------------------------------

        order.priority = request.form.get('priority')
        order.descripcion = request.form.get('descripcion')

        servicios = []
        for key in request.form:
            if key.startswith('serv_') and request.form.get(key) == 'on':
                servicios.append(key[5:])
        otros = request.form.get('servicios_otros', '').strip()
        if otros:
            servicios.append(f'Otros: {otros}')
        order.set_servicios(servicios)

        existing_ids = request.form.getlist('archivo_ids[]')
        ids_a_eliminar = request.form.getlist('eliminar_archivos[]')
        ancho_util_override_edit = request.form.getlist('ancho_util_override_edit[]')
        ancho_util_override_cartel_edit = request.form.getlist('ancho_util_override_cartel_edit[]')

        precio_etiqueta_edit_list = request.form.getlist('precio_etiqueta_edit[]')
        precio_impresion_cartel_edit_list = request.form.getlist('precio_impresion_cartel_edit[]')
        precio_merma_cartel_edit_list = request.form.getlist('precio_merma_cartel_edit[]')

        for archivo_id in ids_a_eliminar:
            archivo = ArchivoAdjunto.query.get(int(archivo_id))
            if archivo and archivo.orden_id == order.id:
                if archivo.producto_id and archivo.cantidad:
                    op = OrdenProducto.query.filter_by(orden_id=order.id, producto_id=archivo.producto_id).first()
                    producto = Producto.query.get(archivo.producto_id)
                    if op:
                        _liberar_reserva(producto, op.cantidad_estimada)
                        db.session.delete(op)
                    elif producto:
                        _liberar_reserva(producto, archivo.cantidad)
                db.session.delete(archivo)

        override_etiq_idx = 0
        override_cartel_idx = 0
        for archivo_id in existing_ids:
            archivo = ArchivoAdjunto.query.get(int(archivo_id))
            if not archivo or archivo.orden_id != order.id:
                continue
            if str(archivo_id) in ids_a_eliminar:
                continue

            nombre_visible = request.form.get(f'nombre_visible_{archivo_id}', '').strip()
            cantidad_str = request.form.get(f'cantidad_{archivo_id}', '')
            unidad = request.form.get(f'unidad_{archivo_id}', 'm2')
            producto_id_nuevo = request.form.get(f'producto_{archivo_id}', type=int)
            producto_nuevo = Producto.query.get(producto_id_nuevo) if producto_id_nuevo else None
            cantidad_original = None
            if cantidad_str:
                try:
                    cantidad_original = float(cantidad_str)
                except ValueError:
                    cantidad_original = None

            fav_id_raw = request.form.get(f'fav_id_{archivo_id}', '').strip()
            fav_id_edit = None
            if fav_id_raw:
                try:
                    fav_id_edit = int(fav_id_raw)
                except (ValueError, TypeError):
                    fav_id_edit = None

            params = archivo.get_parametros_etiqueta()
            tipo_params = params.get('tipo') if params else None
            es_cartel = (tipo_params == 'cartel')
            es_etiqueta = (params is not None and not es_cartel)

            if es_etiqueta:
                ancho_util_override = None
                if override_etiq_idx < len(ancho_util_override_edit) and ancho_util_override_edit[override_etiq_idx].strip():
                    try: ancho_util_override = float(ancho_util_override_edit[override_etiq_idx].strip())
                    except: pass
                
                # Leer precio editado
                precio_editado = None
                if override_etiq_idx < len(precio_etiqueta_edit_list) and precio_etiqueta_edit_list[override_etiq_idx]:
                    try: precio_editado = float(precio_etiqueta_edit_list[override_etiq_idx].replace(',', '.'))
                    except: pass
                
                # ⭐ LEER LOS NUEVOS VALORES DEL FORMULARIO POR ID
                ancho_nuevo = request.form.get(f'ancho_etiqueta_edit_{archivo_id}', type=float, default=params.get('ancho', 10))
                alto_nuevo = request.form.get(f'alto_etiqueta_edit_{archivo_id}', type=float, default=params.get('alto', 10))
                mesa_nuevo = '1' in request.form.getlist(f'mesa_etiqueta_edit_{archivo_id}')
                girar_nuevo = '1' in request.form.getlist(f'girar_etiqueta_edit_{archivo_id}')
                auto_girar_nuevo = '1' in request.form.getlist(f'auto_girar_etiqueta_edit_{archivo_id}')
                centrar_nuevo = '1' in request.form.getlist(f'centrar_etiqueta_edit_{archivo_id}')
                
                override_etiq_idx += 1

                producto_anterior = archivo.producto
                producto_anterior_id = archivo.producto_id
                
                precio_anterior = params.get('precio', 10.0) if params else 10.0

                # ⭐ COMPARAR CON LOS VALORES ANTERIORES PARA VER SI HUBO CAMBIOS
                cambio_significativo = (
                    producto_id_nuevo != producto_anterior_id or 
                    cantidad_original != archivo.cantidad or
                    (precio_editado is not None and precio_editado != precio_anterior) or
                    ancho_nuevo != params.get('ancho', 10) or
                    alto_nuevo != params.get('alto', 10) or
                    mesa_nuevo != params.get('mesa', False) or
                    girar_nuevo != params.get('girar', False) or
                    auto_girar_nuevo != params.get('auto_girar', True) or
                    centrar_nuevo != params.get('centrar', True)
                )
                
                if cambio_significativo:
                    if producto_anterior and archivo.cantidad:
                        op_anterior = OrdenProducto.query.filter_by(orden_id=order.id, producto_id=producto_anterior_id).first()
                        if op_anterior:
                            _liberar_reserva(producto_anterior, op_anterior.cantidad_estimada)
                            db.session.delete(op_anterior)
                        else:
                            _liberar_reserva(producto_anterior, archivo.cantidad)
                    if not producto_nuevo:
                        db.session.delete(archivo)
                        continue

                    # ⭐ USAR LOS NUEVOS VALORES
                    precio = precio_editado if precio_editado is not None else params.get('precio', 10.0)

                    adjunto_tmp, op_nuevo, mov, error = _procesar_linea_etiqueta(
                        order=order, producto=producto_nuevo,
                        ancho_cm=ancho_nuevo, alto_cm=alto_nuevo,
                        precio=precio, mesa=mesa_nuevo, girar=girar_nuevo, auto_girar=auto_girar_nuevo,
                        unidad=unidad, cantidad_original=cantidad_original,
                        ancho_util_override=ancho_util_override,
                        nombre_visible=nombre_visible,
                        order_num_para_comentario=nuevo_order_num,
                        fav_id=fav_id_edit
                    )
                    if error:
                        flash(error, 'danger')
                        db.session.rollback()
                        context = _get_form_context(form_data=request.form, edit=True, order=order)
                        return render_template('form_orden.html', **context)

                    archivo.nombre_visible = nombre_visible or archivo.nombre_visible
                    archivo.producto_id = producto_nuevo.id
                    archivo.material = producto_nuevo.nombre
                    archivo.cantidad = cantidad_original if cantidad_original else 0
                    archivo.unidad = unidad
                    archivo.parametros_etiqueta = adjunto_tmp.parametros_etiqueta
                    db.session.add(op_nuevo)
                    db.session.add(mov)
                else:
                    if nombre_visible:
                        archivo.nombre_visible = nombre_visible
                    _actualizar_fav_id_en_archivo(archivo, fav_id_edit)

            elif es_cartel:
                ancho_util_override = None
                if override_cartel_idx < len(ancho_util_override_cartel_edit) and ancho_util_override_cartel_edit[override_cartel_idx].strip():
                    try: ancho_util_override = float(ancho_util_override_cartel_edit[override_cartel_idx].strip())
                    except: pass
                
                p_imp = None
                p_mer = None
                if override_cartel_idx < len(precio_impresion_cartel_edit_list) and precio_impresion_cartel_edit_list[override_cartel_idx]:
                    try: p_imp = float(precio_impresion_cartel_edit_list[override_cartel_idx].replace(',', '.'))
                    except: pass
                if override_cartel_idx < len(precio_merma_cartel_edit_list) and precio_merma_cartel_edit_list[override_cartel_idx]:
                    try: p_mer = float(precio_merma_cartel_edit_list[override_cartel_idx].replace(',', '.'))
                    except: pass
                
                override_cartel_idx += 1

                producto_anterior = archivo.producto
                producto_anterior_id = archivo.producto_id
                precio_imp_ant = params.get('precio_impresion_m2', 10.0) if params else 10.0
                precio_mer_ant = params.get('precio_merma_m2', 5.0) if params else 5.0

                cambio_significativo = (
                    producto_id_nuevo != producto_anterior_id or 
                    cantidad_original != archivo.cantidad or
                    (p_imp is not None and p_imp != precio_imp_ant) or
                    (p_mer is not None and p_mer != precio_mer_ant)
                )
                
                if cambio_significativo:
                    if producto_anterior and archivo.cantidad:
                        op_anterior = OrdenProducto.query.filter_by(orden_id=order.id, producto_id=producto_anterior_id).first()
                        if op_anterior:
                            _liberar_reserva(producto_anterior, op_anterior.cantidad_estimada)
                            db.session.delete(op_anterior)
                        else:
                            _liberar_reserva(producto_anterior, archivo.cantidad)
                    if not producto_nuevo:
                        db.session.delete(archivo)
                        continue

                    ancho_cm = params.get('ancho', 0)
                    alto_cm = params.get('alto', 0)
                    cantidad_piezas = int(params.get('cantidad', 1))
                    girar = params.get('girar', False)
                    auto_girar = params.get('auto_girar', True)
                    centrar = params.get('centrar', True)
                    tipo_material = params.get('tipo_material', 'Vinilo')
                    
                    precio_impresion = p_imp if p_imp is not None else params.get('precio_impresion_m2', 10.0)
                    precio_merma = p_mer if p_mer is not None else params.get('precio_merma_m2', 5.0)

                    adjunto_tmp, op_nuevo, mov, error = _procesar_linea_cartel(
                        order=order, producto=producto_nuevo,
                        ancho_cm=ancho_cm, alto_cm=alto_cm,
                        cantidad_piezas=cantidad_piezas, girar=girar,
                        auto_girar=auto_girar,
                        centrar=centrar,
                        ancho_util_override=ancho_util_override,
                        precio_impresion_m2=precio_impresion,
                        precio_merma_m2=precio_merma,
                        tipo_material=tipo_material,
                        nombre_visible=nombre_visible,
                        order_num_para_comentario=nuevo_order_num,
                        fav_id=fav_id_edit
                    )
                    if error:
                        flash(error, 'danger')
                        db.session.rollback()
                        context = _get_form_context(form_data=request.form, edit=True, order=order)
                        return render_template('form_orden.html', **context)

                    archivo.nombre_visible = nombre_visible or archivo.nombre_visible
                    archivo.producto_id = producto_nuevo.id
                    archivo.material = producto_nuevo.nombre
                    archivo.cantidad = cantidad_piezas
                    archivo.unidad = 'unidades'
                    archivo.parametros_etiqueta = adjunto_tmp.parametros_etiqueta
                    db.session.add(op_nuevo)
                    db.session.add(mov)
                else:
                    if nombre_visible:
                        archivo.nombre_visible = nombre_visible
                    _actualizar_fav_id_en_archivo(archivo, fav_id_edit)

            else:
                if nombre_visible:
                    archivo.nombre_visible = nombre_visible
                if cantidad_original is not None:
                    archivo.cantidad = cantidad_original
                if unidad:
                    archivo.unidad = unidad
                if producto_nuevo:
                    archivo.producto_id = producto_nuevo.id
                    archivo.material = producto_nuevo.nombre

        # NUEVAS LÍNEAS
        nombres_visibles = request.form.getlist('nombres_visibles[]')
        productos_ids = request.form.getlist('productos_ids[]')
        cantidades = request.form.getlist('cantidades[]')
        unidades = request.form.getlist('unidades[]')
        proyectos_linea = request.form.getlist('proyecto_linea[]')
        fav_ids_new = request.form.getlist('fav_ids_new[]')

        ancho_etiqueta_list = request.form.getlist('ancho_etiqueta[]')
        alto_etiqueta_list = request.form.getlist('alto_etiqueta[]')
        precio_etiqueta_list = request.form.getlist('precio_etiqueta[]')
        mesa_etiqueta_list = request.form.getlist('mesa_etiqueta[]')
        girar_etiqueta_list = request.form.getlist('girar_etiqueta[]')
        auto_girar_etiqueta_list = request.form.getlist('auto_girar_etiqueta[]')
        centrar_etiqueta_list = request.form.getlist('centrar_etiqueta[]')
        ancho_util_override_list = request.form.getlist('ancho_util_override[]')

        ancho_cartel_list = request.form.getlist('ancho_cartel[]')
        alto_cartel_list = request.form.getlist('alto_cartel[]')
        cantidad_cartel_list = request.form.getlist('cantidad_cartel[]')
        girar_cartel_list = request.form.getlist('girar_cartel[]')
        auto_girar_cartel_list = request.form.getlist('auto_girar_cartel[]')
        centrar_cartel_list = request.form.getlist('centrar_cartel[]')
        ancho_util_cartel_list = request.form.getlist('ancho_util_override_cartel[]')
        precio_impresion_cartel_list = request.form.getlist('precio_impresion_cartel[]')
        precio_merma_cartel_list = request.form.getlist('precio_merma_cartel[]')
        tipo_material_cartel_list = request.form.getlist('tipo_material_cartel[]')

        for i, nombre_visible in enumerate(nombres_visibles):
            if not nombre_visible.strip():
                continue
            producto_id = int(productos_ids[i]) if i < len(productos_ids) and productos_ids[i] else None
            cantidad_str = cantidades[i] if i < len(cantidades) else ''
            unidad = unidades[i] if i < len(unidades) else 'm2'
            cantidad_original = None
            if cantidad_str.strip():
                try:
                    cantidad_original = float(cantidad_str)
                except ValueError:
                    cantidad_original = None
            proyecto_linea = proyectos_linea[i] if i < len(proyectos_linea) else 'otros'
            producto = Producto.query.get(producto_id) if producto_id else None

            fav_id = None
            if i < len(fav_ids_new) and fav_ids_new[i].strip():
                try:
                    fav_id = int(fav_ids_new[i].strip())
                except (ValueError, TypeError):
                    fav_id = None

            if proyecto_linea == 'etiquetas':
                ancho_util_override = None
                if i < len(ancho_util_override_list) and ancho_util_override_list[i].strip():
                    try:
                        ancho_util_override = float(ancho_util_override_list[i].strip())
                    except:
                        pass
                if not producto:
                    flash(f'Línea {i+1}: Debes seleccionar un producto del inventario.', 'danger')
                    db.session.rollback()
                    context = _get_form_context(form_data=request.form, edit=True, order=order)
                    return render_template('form_orden.html', **context)
                if getattr(producto, 'formato', None) != 'hoja' and (not producto.largo_rollo or producto.largo_rollo <= 0):
                    flash(f'Línea {i+1}: El producto no tiene largo de rollo definido.', 'danger')
                    db.session.rollback()
                    context = _get_form_context(form_data=request.form, edit=True, order=order)
                    return render_template('form_orden.html', **context)

                ancho_cm = float(ancho_etiqueta_list[i].replace(',', '.')) if i < len(ancho_etiqueta_list) and ancho_etiqueta_list[i] else 0
                alto_cm = float(alto_etiqueta_list[i].replace(',', '.')) if i < len(alto_etiqueta_list) and alto_etiqueta_list[i] else 0
                precio = float(precio_etiqueta_list[i].replace(',', '.')) if i < len(precio_etiqueta_list) and precio_etiqueta_list[i] else 10.0
                mesa = mesa_etiqueta_list[i] == '1' if i < len(mesa_etiqueta_list) else False
                girar = girar_etiqueta_list[i] == '1' if i < len(girar_etiqueta_list) else False
                auto_girar = auto_girar_etiqueta_list[i] == '1' if i < len(auto_girar_etiqueta_list) else False
                centrar = centrar_etiqueta_list[i] == '1' if i < len(centrar_etiqueta_list) else True

                adjunto, op, mov, error = _procesar_linea_etiqueta(
                    order=order, producto=producto, ancho_cm=ancho_cm, alto_cm=alto_cm,
                    precio=precio, mesa=mesa, girar=girar, auto_girar=auto_girar,
                    unidad=unidad, cantidad_original=cantidad_original,
                    ancho_util_override=ancho_util_override,
                    nombre_visible=nombre_visible,
                    order_num_para_comentario=nuevo_order_num,
                    fav_id=fav_id
                )
                if error:
                    flash(f'Línea {i+1}: {error}', 'danger')
                    db.session.rollback()
                    context = _get_form_context(form_data=request.form, edit=True, order=order)
                    return render_template('form_orden.html', **context)
                db.session.add(adjunto)
                db.session.add(op)
                db.session.add(mov)

            elif proyecto_linea == 'cartel':
                if not producto:
                    flash(f'Línea {i+1}: Debes seleccionar un producto del inventario.', 'danger')
                    db.session.rollback()
                    context = _get_form_context(form_data=request.form, edit=True, order=order)
                    return render_template('form_orden.html', **context)
                if getattr(producto, 'formato', None) != 'hoja' and (not producto.largo_rollo or producto.largo_rollo <= 0):
                    flash(f'Línea {i+1}: El producto no tiene largo de rollo definido.', 'danger')
                    db.session.rollback()
                    context = _get_form_context(form_data=request.form, edit=True, order=order)
                    return render_template('form_orden.html', **context)

                ancho_cartel_cm = float(ancho_cartel_list[i].replace(',', '.')) if i < len(ancho_cartel_list) and ancho_cartel_list[i] else 0
                alto_cartel_cm = float(alto_cartel_list[i].replace(',', '.')) if i < len(alto_cartel_list) and alto_cartel_list[i] else 0
                cantidad_cartel_piezas = int(cantidad_cartel_list[i]) if i < len(cantidad_cartel_list) and cantidad_cartel_list[i] else 1
                girar_cartel = girar_cartel_list[i] == '1' if i < len(girar_cartel_list) else False
                auto_girar_cartel = auto_girar_cartel_list[i] == '1' if i < len(auto_girar_cartel_list) else True
                centrar_cartel = centrar_cartel_list[i] == '1' if i < len(centrar_cartel_list) else True
                ancho_util_cartel = None
                if i < len(ancho_util_cartel_list) and ancho_util_cartel_list[i].strip():
                    try:
                        ancho_util_cartel = float(ancho_util_cartel_list[i].strip())
                    except:
                        pass
                precio_impresion = float(precio_impresion_cartel_list[i].replace(',', '.')) if i < len(precio_impresion_cartel_list) and precio_impresion_cartel_list[i] else 10.0
                precio_merma = float(precio_merma_cartel_list[i].replace(',', '.')) if i < len(precio_merma_cartel_list) and precio_merma_cartel_list[i] else 5.0
                tipo_mat = tipo_material_cartel_list[i] if i < len(tipo_material_cartel_list) and tipo_material_cartel_list[i] else 'Vinilo'

                if ancho_cartel_cm <= 0 or alto_cartel_cm <= 0 or cantidad_cartel_piezas < 1:
                    flash(f'Línea {i+1}: Dimensiones o cantidad inválidas para cartel.', 'danger')
                    db.session.rollback()
                    context = _get_form_context(form_data=request.form, edit=True, order=order)
                    return render_template('form_orden.html', **context)

                adjunto, op, mov, error = _procesar_linea_cartel(
                    order=order, producto=producto,
                    ancho_cm=ancho_cartel_cm, alto_cm=alto_cartel_cm,
                    cantidad_piezas=cantidad_cartel_piezas, girar=girar_cartel,
                    auto_girar=auto_girar_cartel,
                    centrar=centrar_cartel,
                    ancho_util_override=ancho_util_cartel,
                    precio_impresion_m2=precio_impresion,
                    precio_merma_m2=precio_merma,
                    tipo_material=tipo_mat,
                    nombre_visible=nombre_visible,
                    order_num_para_comentario=nuevo_order_num,
                    fav_id=fav_id
                )
                if error:
                    flash(f'Línea {i+1}: {error}', 'danger')
                    db.session.rollback()
                    context = _get_form_context(form_data=request.form, edit=True, order=order)
                    return render_template('form_orden.html', **context)
                db.session.add(adjunto)
                db.session.add(op)
                db.session.add(mov)

            else:
                adjunto = ArchivoAdjunto(
                    orden_id=order.id, nombre_original='',
                    nombre_visible=nombre_visible,
                    material=producto.nombre if producto else None,
                    ruta=None, cantidad=cantidad_original if cantidad_original else None,
                    unidad=unidad, producto_id=producto.id if producto else None
                )
                db.session.add(adjunto)

        order.add_history(f'Editada por {current_user.username}')

        # ---- Limpieza de requiere_revision (Fase 4) ----
        # Si la orden tenía el flag y ya tiene al menos una línea de trabajo,
        # se considera revisada automáticamente al guardar.
        if order.requiere_revision and len(order.archivos) > 0:
            order.requiere_revision = False
            order.add_history('Revisión completada: la orden ya tiene líneas de trabajo')
        # ------------------------------------------------

        usuarios_ids = []
        usuarios_notificar = request.form.getlist('usuarios_notificar[]')
        usuarios_ids = [int(id) for id in usuarios_notificar if id.isdigit()]
        if order.client and order.client.comercial:
            comercial_user = User.query.filter_by(username=order.client.comercial).first()
            if comercial_user:
                usuarios_ids.append(comercial_user.id)
        if current_user.id not in usuarios_ids:
            usuarios_ids.append(current_user.id)
        mensaje = f'Orden {order.order_num or "sin número"} actualizada por {current_user.username}'
        enlace = url_for('ordenes.detalle_order', order_id=order.id, _external=True)
        if usuarios_ids:
            notificar_usuarios(usuarios_ids, mensaje, 'orden_editada', order.id, enlace)
        order.set_usuarios_notificados(usuarios_ids)

        db.session.commit()
        flash('Orden actualizada correctamente.', 'success')
        return redirect(url_for('ordenes.edit_order', order_id=order.id))

    form_data = {
        'order_num': order.order_num or '',
        'date': order.date.strftime('%Y-%m-%d') if order.date else '',
        'client_id': order.client_id or '',
        'client_nombre': order.client.nombre if order.client else '',
        'solicitado': order.solicitado,
        'tipo_proyecto': order.tipo_proyecto,
        'priority': order.priority,
        'descripcion': order.descripcion,
        'servicios': order.get_servicios(),
    }
    context = _get_form_context(form_data=form_data, edit=True, order=order)
    return render_template('form_orden.html', **context)

# ==========================================
# RESTO DE ENDPOINTS (sin cambios)
# ==========================================
@ordenes_bp.route('/crear-cliente-ajax', methods=['POST'])
@login_required
@comercial_or_admin_required
def crear_cliente_ajax():
    data = request.get_json()
    nombre = data.get('nombre', '').strip()
    if not nombre:
        return jsonify({'error': 'El nombre es obligatorio'}), 400
    referencia = f"CLI-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    cliente = Client(
        referencia=referencia, nombre=nombre,
        telefono=data.get('telefono', ''), email=data.get('email', ''),
        direccion=data.get('direccion', '')
    )
    db.session.add(cliente)
    db.session.commit()
    return jsonify({'id': cliente.id, 'nombre': cliente.nombre})

@ordenes_bp.route('/calcular-cartel-ajax', methods=['POST'])
@login_required
def calcular_cartel_ajax():
    try:
        ancho_cm = float(request.form.get('ancho', 0))
        alto_cm = float(request.form.get('alto', 0))
        cantidad = int(request.form.get('cantidad', 1))
        girar = request.form.get('girar') == '1'
        auto_girar = request.form.get('auto_girar') == '1'
        centrar = request.form.get('centrar') == '1'
        ancho_util = request.form.get('ancho_util', '').strip()
        ancho_util = float(ancho_util) if ancho_util else None
        precio_impresion = float(request.form.get('precio_impresion', 10))
        precio_merma = float(request.form.get('precio_merma', 5))
        tipo_material = request.form.get('tipo_material', 'Vinilo')
        producto_id = request.form.get('producto_id', type=int)

        if ancho_cm <= 0 or alto_cm <= 0 or cantidad < 1:
            return jsonify({'error': 'Dimensiones o cantidad inválidas.'})

        producto = Producto.query.get(producto_id) if producto_id else None
        if not producto:
            return jsonify({'error': 'Selecciona primero un producto.'})

        ancho_real = producto.ancho_rollo or 1.34
        ancho_util_efectivo = ancho_util if ancho_util else ancho_real
        if ancho_util_efectivo > ancho_real + 0.001:
            return jsonify({'error': f'El ancho útil no puede superar el ancho real ({ancho_real} m).'})

        cols, filas, alto_impresion_cm, ancho_efectivo_cm, alto_efectivo_cm, orientacion = \
            calcular_distribucion_carteles(
                ancho_cm, alto_cm, cantidad, ancho_util_efectivo * 100,
                girar=girar, modo_inteligente=auto_girar
            )

        alto_impresion_m = alto_impresion_cm / 100.0
        if alto_impresion_m <= 0:
            return jsonify({'error': 'Las dimensiones del cartel no caben en el ancho del rollo.'})

        area_piezas_m2 = (ancho_cm * alto_cm * cantidad) / 10000.0
        area_rollo_facturacion_m2 = ancho_real * alto_impresion_m
        alto_total_m = alto_impresion_m + GAP_FINAL_IMPRESION_M
        material_consumido_m2 = ancho_real * alto_total_m
        area_util_rollo_m2 = ancho_util_efectivo * alto_total_m
        merma_facturada_m2 = max(0.0, area_rollo_facturacion_m2 - area_piezas_m2)
        merma_operativa_m2 = ancho_real * GAP_FINAL_IMPRESION_M
        merma_operativa_pct = (merma_operativa_m2 / material_consumido_m2 * 100) if material_consumido_m2 > 0 else 0
        area_borde_rollo_m2 = max(0.0, (ancho_real - ancho_util_efectivo) * alto_total_m)

        costo_impresion = area_piezas_m2 * precio_impresion
        costo_merma = merma_facturada_m2 * precio_merma
        costo_total = costo_impresion + costo_merma

        return jsonify({
            'simData': {
                'ancho_cm': ancho_cm, 'alto_cm': alto_cm, 'cantidad': cantidad,
                'girar': girar, 'auto_girar': auto_girar, 'centrar': centrar, 'orientacion': orientacion,
                'cols': cols, 'filas': filas,
                'ancho_efectivo_cm': round(ancho_efectivo_cm, 2),
                'alto_efectivo_cm': round(alto_efectivo_cm, 2),
                'alto_impresion_cm': round(alto_impresion_cm, 2),
                'gap_final_cm': round(GAP_FINAL_IMPRESION_M * 100, 2),
                'alto_total_cm': round(alto_total_m * 100, 2),
                'ancho_util': ancho_util_efectivo, 'ancho_real': ancho_real,
                'area_piezas_m2': round(area_piezas_m2, 4),
                'area_rollo_m2': round(material_consumido_m2, 4),
                'area_rollo_facturacion_m2': round(area_rollo_facturacion_m2, 4),
                'area_util_rollo_m2': round(area_util_rollo_m2, 4),
                'area_borde_rollo_m2': round(area_borde_rollo_m2, 4),
                'merma_facturada_m2': round(merma_facturada_m2, 4),
                'merma_operativa_m2': round(merma_operativa_m2, 4),
                'merma_operativa_pct': round(merma_operativa_pct, 2),
                'costo_impresion': round(costo_impresion, 2),
                'costo_merma': round(costo_merma, 2),
                'costo_total': round(costo_total, 2),
                'largo_total_m': round(alto_total_m, 4),
                'tipo_material': tipo_material,
            }
        })
    except Exception as e:
        return jsonify({'error': str(e)})

@ordenes_bp.route('/marcar-entrada/<int:order_id>', methods=['POST'])
@login_required
def marcar_entrada(order_id):
    order = Order.query.get_or_404(order_id)
    if current_user.role not in ['comercial', 'odalys', 'admin', 'economico']:
        flash('No tienes permiso para marcar entrada.', 'danger')
        return redirect(url_for('ordenes.list_orders'))
    if order.entrada_ok:
        flash('Esta orden ya tiene entrada marcada.', 'info')
        return redirect(url_for('ordenes.list_orders'))
    odoo_order_num = _sanitize_order_num(request.form.get('odoo_order_num'))
    if not odoo_order_num:
        flash('Debes ingresar un número de orden válido (no puede estar vacío ni ser "None").', 'danger')
        return redirect(url_for('ordenes.list_orders'))
    existing = Order.query.filter(Order.order_num == odoo_order_num, Order.id != order_id).first()
    if existing:
        cliente_nombre = existing.client.nombre if existing.client else 'sin cliente'
        flash(f'El número "{odoo_order_num}" ya está asignado a la orden #{existing.id} (cliente: {cliente_nombre}).', 'danger')
        return redirect(url_for('ordenes.list_orders'))
    order.order_num = odoo_order_num
    order.entrada_ok = True
    order.add_history(f'Entrada al sistema marcada por {current_user.username} con número {odoo_order_num}')
    db.session.commit()

    movimientos_reserva = Movimiento.query.filter_by(orden_id=order.id, tipo='reserva').all()
    for mov in movimientos_reserva:
        if mov.comentario and 'sin número' in mov.comentario:
            mov.comentario = mov.comentario.replace('sin número', odoo_order_num)
    db.session.commit()
    flash(f'Orden {odoo_order_num} marcada como entrada al sistema.', 'success')
    return redirect(url_for('ordenes.list_orders'))

@ordenes_bp.route('/eliminar/<int:order_id>', methods=['POST'])
@login_required
def delete_order(order_id):
    if current_user.role != 'admin':
        flash('Solo administradores pueden eliminar órdenes.', 'danger')
        return redirect(url_for('ordenes.list_orders'))
    order = Order.query.get_or_404(order_id)
    for op in OrdenProducto.query.filter_by(orden_id=order.id).all():
        producto = Producto.query.get(op.producto_id)
        if producto:
            _liberar_reserva(producto, op.cantidad_estimada)
        db.session.delete(op)
    Movimiento.query.filter_by(orden_id=order.id).delete()
    for archivo in order.archivos:
        if archivo.ruta:
            upload_folder = current_app.config.get('UPLOAD_FOLDER', 'app/static/uploads')
            ruta_absoluta = os.path.join(upload_folder, archivo.ruta)
            if os.path.exists(ruta_absoluta):
                os.remove(ruta_absoluta)
    db.session.delete(order)
    db.session.commit()
    flash('Orden eliminada permanentemente.', 'success')
    return redirect(url_for('ordenes.list_orders'))

@ordenes_bp.route('/pdf/<int:order_id>')
@login_required
def generar_pdf(order_id):
    order = Order.query.get_or_404(order_id)
    now = datetime.now()
    
    total_m2 = 0.0
    for a in order.archivos:
        params = a.get_parametros_etiqueta() or {}
        # Si es cartel, usamos el área de las piezas. Si es etiqueta, el área del paño.
        if params.get('tipo') == 'cartel':
            area = float(params.get('area_piezas_m2', 0) or 0)
        else:
            area = float(params.get('area_m2', 0) or 0)
        total_m2 += area

    html_content = render_template('pdf_orden.html', order=order, now=now, total_m2=round(total_m2, 2))
    pdf_file = HTML(string=html_content).write_pdf()
    with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as f:
        f.write(pdf_file)
        temp_path = f.name
    return send_file(temp_path, as_attachment=True,
                     download_name=f'Orden_{order.order_num or "sin_numero"}.pdf',
                     mimetype='application/pdf')

@ordenes_bp.route('/detalle_json/<int:order_id>')
@login_required
def detalle_json(order_id):
    order = Order.query.get_or_404(order_id)
    
    total_m2 = 0.0
    lineas = []
    for a in order.archivos:
        params = a.get_parametros_etiqueta() or {}
        if params.get('tipo') == 'cartel':
            area = float(params.get('area_piezas_m2', 0) or 0)
        else:
            area = float(params.get('area_m2', 0) or 0)
        total_m2 += area
        
        lineas.append({
            'nombre': a.nombre_visible,
            'material': a.material,
            'cantidad': a.cantidad,
            'unidad': a.unidad,
            'n_etiquetas': params.get('n_etiquetas', 0),
            'metros_completos': params.get('metros_completos', 0),  # 👈 AGREGAR AQUÍ
            'resto_etiquetas': params.get('resto_etiquetas', 0),    # 👈 AGREGAR AQUÍ
            'area_m2': area,
            'area_piezas_m2': params.get('area_piezas_m2', 0),
            'largo_total_m': float(params.get('largo_total_m', 0) or 0),
            'filas': params.get('filas', 0),
            'columnas': params.get('columnas', 0),
            'alto_cell_usado_m': params.get('alto_cell_usado_m', 0.05),
            'ancho_util_usado': params.get('ancho_util_usado', 1.30),
            'tipo': params.get('tipo', 'otros'),
            'ruta': a.ruta
        })

    data = {
        'id': order.id, 'numero': order.order_num,
        'cliente': order.client.nombre if order.client else 'Sin cliente',
        'cliente_id': order.client.id if order.client else None,
        'telefono_cliente': order.client.telefono if order.client and order.client.telefono else '',
        'prioridad': order.priority, 'tipo': order.tipo_proyecto,
        'columna': order.column,
        'fecha_creacion': order.created_at.isoformat() if order.created_at else None,
        'historial': order.get_history(),
        'descripcion': order.descripcion,
        'servicios': order.get_servicios() if hasattr(order, 'get_servicios') else [],
        'archivos': lineas,
        'total_m2': round(total_m2, 2),
        'fecha_entregado': order.fecha_entregado.isoformat() if order.fecha_entregado else None,
        'entrada_ok': order.entrada_ok, 'proyecto': order.proyecto, 'solicitado': order.solicitado,
    }
    return jsonify(data)

@ordenes_bp.route('/detalle_modal/<int:order_id>')
@login_required
def detalle_modal(order_id):
    order = Order.query.get_or_404(order_id)
    data = {
        'order_num': order.order_num,
        'client': order.client.nombre if order.client else 'Sin cliente',
        'date': order.date.strftime('%d/%m/%Y') if order.date else '-',
        'proyecto': order.proyecto, 'priority': order.priority,
        'column': order.column, 'entrada_ok': order.entrada_ok,
        'servicios': order.get_servicios(), 'descripcion': order.descripcion,
        'lineas': [{'nombre_visible': a.nombre_visible, 'material': a.material,
                    'cantidad': a.cantidad, 'unidad': a.unidad} for a in order.archivos]
    }
    return jsonify(data)

@ordenes_bp.route('/api/favoritos-cliente/<int:client_id>')
@login_required
def api_favoritos_cliente(client_id):
    from app.models import EtiquetaFavorita
    Client.query.get_or_404(client_id)
    favs = EtiquetaFavorita.query.filter_by(
        client_id=client_id, activo=True
    ).order_by(
        EtiquetaFavorita.veces_usado.desc(),
        EtiquetaFavorita.nombre.asc()
    ).all()
    return jsonify({
        'favoritos': [{
            'id': f.id,
            'nombre': f.nombre,
            'ancho_cm': f.ancho_cm,
            'alto_cm': f.alto_cm,
            'notas': f.notas or '',
            'veces_usado': f.veces_usado or 0,
            'archivo_url': url_for('clientes.ver_archivo_favorito', fav_id=f.id) if f.archivo_ruta else None,
            'es_imagen': f.es_imagen(),
            'es_pdf': f.es_pdf(),
        } for f in favs]
    })

@ordenes_bp.route('/api/favorito/<int:fav_id>')
@login_required
def api_favorito(fav_id):
    """Devuelve UN favorito por ID (para precargar su imagen en edit)."""
    from app.models import EtiquetaFavorita
    fav = EtiquetaFavorita.query.get_or_404(fav_id)
    return jsonify({
        'id': fav.id,
        'nombre': fav.nombre,
        'ancho_cm': fav.ancho_cm,
        'alto_cm': fav.alto_cm,
        'notas': fav.notas or '',
        'archivo_url': url_for('clientes.ver_archivo_favorito', fav_id=fav.id) if fav.archivo_ruta else None,
        'es_imagen': fav.es_imagen(),
        'es_pdf': fav.es_pdf(),
    })

# ==========================================
# INCREMENTO DE USO DE FAVORITOS
# Solo se llama desde workflow cuando la orden pasa a 'listo' o 'entregados'.
# ==========================================
def incrementar_uso_favoritos_de_orden(order):
    """
    Recorre los archivos de la orden buscando params.fav_id.
    Si la orden está en 'listo' o 'entregado' y no se ha contado aún,
    incrementa veces_usado de cada favorito y marca la orden como contada.
    Idempotente: usa el historial de la orden para no contar dos veces.
    """
    if not order:
        return 0
    if order.column not in ('listo', 'entregados'):
        return 0

    historial = order.get_history()
    for h in historial:
        msg = h.get('mensaje', '') if isinstance(h, dict) else str(h)
        if 'Favoritos contados' in msg:
            return 0

    from app.models import EtiquetaFavorita
    from datetime import datetime as _dt

    contados = 0
    vistos = set()
    for a in order.archivos:
        params = a.get_parametros_etiqueta()
        if not params:
            continue
        fav_id = params.get('fav_id')
        if not fav_id or fav_id in vistos:
            continue
        vistos.add(fav_id)
        fav = EtiquetaFavorita.query.get(fav_id)
        if not fav:
            continue
        fav.veces_usado = (fav.veces_usado or 0) + 1
        fav.ultima_vez_usado = _dt.now()
        contados += 1

    if contados > 0:
        order.add_history(f'Favoritos contados: {contados} uso(s) registrado(s) al pasar a "{order.column}"')

    db.session.commit()
    return contados

# ==========================================
# SYNC ODOO — CONFIGURACIÓN WEB (solo admin)
# ==========================================

def _admin_required_json(func):
    """Decorador: solo admin. Responde JSON 403 si no."""
    from functools import wraps
    @wraps(func)
    def wrapper(*args, **kwargs):
        if current_user.role != 'admin':
            return jsonify({'ok': False, 'error': 'Solo administradores'}), 403
        return func(*args, **kwargs)
    return wrapper


@ordenes_bp.route('/odoo-sync/estado', methods=['GET'])
@login_required
@_admin_required_json
def odoo_sync_estado():
    """Estado actual del sync de órdenes Odoo."""
    from app.services.odoo_orders_sync import (
        is_enabled, get_since, CLAVE_SINCE
    )
    from app.models import Configuracion
    from datetime import datetime as _dt

    enabled = is_enabled()
    since = get_since()
    por_revisar = Order.query.filter_by(requiere_revision=True).count()

    last_update = None
    cfg = Configuracion.query.filter_by(clave=CLAVE_SINCE).first()
    if cfg and cfg.updated_at:
        last_update = cfg.updated_at.isoformat()

    return jsonify({
        'ok': True,
        'enabled': enabled,
        'since': since.isoformat(timespec='seconds') if since else None,
        'since_updated_at': last_update,
        'por_revisar': por_revisar,
        'now': _dt.utcnow().isoformat(timespec='seconds'),
    })


@ordenes_bp.route('/odoo-sync/toggle', methods=['POST'])
@login_required
@_admin_required_json
def odoo_sync_toggle():
    """Activa o desactiva el sync."""
    from app.services.odoo_orders_sync import set_enabled, is_enabled
    data = request.get_json(silent=True) or {}
    set_enabled(bool(data.get('enabled')))
    return jsonify({'ok': True, 'enabled': is_enabled()})


@ordenes_bp.route('/odoo-sync/since', methods=['POST'])
@login_required
@_admin_required_json
def odoo_sync_set_since():
    """Cambia la fecha desde la que se importan ventas."""
    from app.services.odoo_orders_sync import set_since, get_since
    from datetime import datetime as _dt

    data = request.get_json(silent=True) or {}
    raw = (data.get('since') or '').strip()
    if not raw:
        return jsonify({'ok': False, 'error': 'Falta el campo since'}), 400

    try:
        since_dt = _dt.fromisoformat(raw.replace(' ', 'T'))
    except ValueError:
        return jsonify({'ok': False, 'error': 'Formato de fecha inválido'}), 400

    if since_dt > _dt.utcnow():
        return jsonify({'ok': False, 'error': 'La fecha no puede ser futura'}), 400

    set_since(since_dt)
    return jsonify({'ok': True, 'since': get_since().isoformat(timespec='seconds')})


@ordenes_bp.route('/odoo-sync/run', methods=['POST'])
@login_required
@_admin_required_json
def odoo_sync_run():
    """Ejecuta el sync ahora (force=True ignora el toggle)."""
    from app.services.odoo_orders_sync import run_sync
    try:
        resultado = run_sync(force=True)
    except Exception as e:
        current_app.logger.error(f'odoo_sync_run error: {e}', exc_info=True)
        return jsonify({'ok': False, 'error': f'Error inesperado: {e}'}), 500
    return jsonify(resultado)

# ==========================================
# MARCAR ORDEN COMO REVISADA (Fase 4)
# ==========================================
@ordenes_bp.route('/<int:order_id>/marcar-revisada', methods=['POST'])
@login_required
def marcar_revisada(order_id):
    """
    Marca manualmente una orden como revisada (limpia requiere_revision).

    Permisos: comercial o admin.
    Se usa cuando la orden no necesita líneas de trabajo (casos raros)
    o como escape para el comercial.
    """
    if current_user.role not in ['comercial', 'admin']:
        if request.is_json or request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify({'ok': False, 'error': 'No tienes permiso'}), 403
        flash('No tienes permiso para marcar revisada.', 'danger')
        return redirect(url_for('ordenes.list_orders'))

    order = Order.query.get_or_404(order_id)

    if not order.requiere_revision:
        if request.is_json or request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify({'ok': True, 'ya_revisada': True, 'mensaje': 'La orden ya estaba revisada'})
        flash('Esta orden ya estaba marcada como revisada.', 'info')
        return redirect(url_for('ordenes.detalle_order', order_id=order.id))

    order.requiere_revision = False
    order.add_history(f'Marcada como revisada manualmente por {current_user.username}')
    db.session.commit()

    if request.is_json or request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({'ok': True, 'mensaje': 'Orden marcada como revisada'})

    flash('Orden marcada como revisada.', 'success')
    return redirect(url_for('ordenes.detalle_order', order_id=order.id))
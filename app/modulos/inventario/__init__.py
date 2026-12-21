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



# Rutas por área: se importan al final para que ya exista inventario_bp.
from . import routes_catalogos, routes_productos, routes_excel, routes_stock, routes_conteos, routes_merma  # noqa: E402,F401

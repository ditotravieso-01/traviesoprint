"""Módulo de inventario: blueprint, permisos y registro de las rutas.

Las rutas están repartidas por área (etapa 2c, doc 34):
  routes_productos.py   panel principal, listados, alta/edición, detalle
  routes_catalogos.py   categorías, ubicaciones, unidades, atributos, proveedores
  routes_excel.py       exportar e importar productos
  routes_stock.py       comprar, ajustar, movimientos
  routes_conteos.py     conteos semanales
  routes_merma.py       informes de merma
  services.py           cálculos y consultas sin petición HTTP
"""
from flask import Blueprint

from app.decorators import permission_required

inventario_bp = Blueprint('inventario', __name__, url_prefix='/inventario', template_folder='templates')

# ==========================================
# DECORADORES DE PERMISOS
# ==========================================
economico_or_admin_required = permission_required('inventario', 'edit')
admin_required = permission_required('inventario', 'edit')

# Funciones auxiliares (services.py), reexportadas para quien las importe
# desde app.modulos.inventario (p. ej. tests/test_inventario_servicios.py).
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

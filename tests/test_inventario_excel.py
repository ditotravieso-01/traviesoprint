"""Exportar e importar productos en Excel.

Fijan el comportamiento actual antes de pasar estas rutas a routes_excel.py
(etapa 2c), incluidas sus rarezas, apuntadas en la doc 34 sin corregir.
"""
import io
from datetime import date, datetime

import openpyxl
import pytest

from app import db
from app.models import Area, Categoria, Movimiento, Producto, Unidad


def _flashes(client):
    """Mensajes flash pendientes (sin el de bienvenida del login); los vacía."""
    with client.session_transaction() as s:
        return [m for m in s.pop('_flashes', []) if not m[1].startswith('Bienvenido')]


def _xlsx(filas):
    wb = openpyxl.Workbook()
    for fila in filas:
        wb.active.append(fila)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def _importar(client, filas, nombre='datos.xlsx'):
    return client.post('/inventario/importar', data={'archivo': (_xlsx(filas), nombre)},
                       content_type='multipart/form-data')


# ---------------------------------------------------------------- exportar

def test_exportar_productos_columnas_y_formato(app, admin_client):
    with app.app_context():
        a = Categoria(nombre='A'); c = Categoria(nombre='C')
        db.session.add_all([a, c]); db.session.flush()
        b = Categoria(nombre='B', parent_id=a.id); db.session.add(b); db.session.flush()
        db.session.add_all([
            Producto(nombre='Rollo', categoria_id=b.id, costo=10.456, fecha_vencimiento=date(2027, 1, 31),
                     es_material_impresion=True, atributos_extra={'acabado': 'mate ñ'}),
            Producto(nombre='Cinta', categoria_id=a.id, costo=2.0),
            Producto(nombre='Papel', categoria_id=c.id),          # fuera de la categoría A
        ])
        db.session.commit()
        cat_a = a.id
    columnas = ['nombre', 'costo', 'fecha_vencimiento', 'es_material_impresion', 'categoria',
                'atributos_extra', 'stock_comprometido', 'ubicacion']
    r = admin_client.post('/inventario/exportar', data={'columnas': columnas, 'categoria_id': cat_a})
    assert r.status_code == 200
    assert f'productos_{datetime.now().strftime("%Y%m%d")}.xlsx' in r.headers['Content-Disposition']
    filas = list(openpyxl.load_workbook(io.BytesIO(r.data)).active.iter_rows(values_only=True))
    assert filas == [
        ('Nombre', 'Costo', 'Fecha Vencimiento', 'Es Material Impresion', 'Categoria',
         'Atributos Extra', 'Stock Comprometido', 'Ubicacion'),
        # Ordenados por nombre; costo a 2 decimales; booleanos Sí/No; JSON sin escapar la ñ
        ('Cinta', 2, None, 'No', 'A', '{}', 0, None),
        ('Rollo', 10.46, '2027-01-31', 'Sí', 'B', '{"acabado": "mate ñ"}', 0, None),
    ]


def test_exportar_sin_columnas_y_pantalla(app, admin_client):
    r = admin_client.post('/inventario/exportar', data={})
    assert r.status_code == 302 and r.headers['Location'].endswith('/inventario/exportar')
    assert _flashes(admin_client) == [('danger', 'Selecciona al menos una columna.')]
    from tests.test_inventario_productos import _contexto
    with _contexto(app) as cap:
        assert admin_client.get('/inventario/exportar?categoria_id=3').status_code == 200
    assert len(cap['ctx']['columnas']) == 24 and cap['ctx']['categoria_seleccionada'] == 3


# ---------------------------------------------------------------- importar

CABECERAS = ['Nombre', 'Descripcion', 'Costo Unitario', 'Inversion Total', 'Stock', 'Stock Metros',
             'Stock Minimo', 'Stock Comprometido', 'Stock Comprometido Metros', 'Fecha Vencimiento',
             'Categoria', 'Area', 'Ancho Rollo', 'Largo Rollo', 'Gap Panno Cm', 'Es Material Impresion',
             'Es Consumible', 'Unidad Medida', 'Simbolo Unidad', 'Atributos Extra']


def test_importar_actualiza_y_crea(app, admin_client, producto_rollo):
    filas = [
        CABECERAS,
        # Actualiza el existente
        ['Vinilo prueba', 'nueva', '12,5', 30, 0, 80, 1, 0.5, 25, datetime(2027, 1, 31),
         'Vinilos', 'Taller', 1.5, 40, 5, 'no', 'Sí', 'Metro', 'm', '{"acabado": "mate"}'],
        [None] * 20,                                   # fila vacía: se salta
        [None, 'sin nombre'] + [None] * 18,            # sin nombre: se salta
        # Nuevo
        ['Lona', None, 3.5, None, 4, None, None, None, None, 45658,
         'Vinilos', None, None, None, None, 'x', 'Sí', 'Metro', 'otro', '{mal'],
    ]
    r = _importar(admin_client, filas)
    assert r.status_code == 302 and r.headers['Location'].endswith('/inventario/')
    assert _flashes(admin_client) == [('success', 'Importación completada: 1 nuevos, 1 actualizados.')]
    with app.app_context():
        v = db.session.get(Producto, producto_rollo)
        # Coma decimal: '12,5' -> 12,5.
        assert (v.descripcion, v.costo, v.inversion_total) == ('nueva', 12.5, 30.0)
        # Un 0 es un valor válido: el stock pasa a 0.
        assert (v.stock, v.stock_metros, v.stock_minimo) == (0.0, 80.0, 1.0)
        assert (v.stock_comprometido, v.stock_comprometido_metros) == (0.5, 25.0)
        assert (v.fecha_vencimiento, v.ancho_rollo, v.largo_rollo, v.gap_panno_cm) == (date(2027, 1, 31), 1.5, 40.0, 5.0)
        assert (v.es_material_impresion, v.es_consumible, v.atributos_extra) == (False, True, {'acabado': 'mate'})
        assert (v.categoria.nombre, v.area.nombre, v.unidad_rel.nombre, v.unidad_rel.simbolo) == ('Vinilos', 'Taller', 'Metro', 'm')

        n = Producto.query.filter_by(nombre='Lona').one()
        # 45658 es el número de serie de Excel del 1-1-2025
        assert (n.costo, n.stock, n.fecha_vencimiento, n.es_material_impresion) == (3.5, 4.0, date(2025, 1, 1), True)
        # FALLO CONOCIDO (doc 34): al crear, "Consumible" no se lee.
        assert n.es_consumible is False
        assert n.atributos_extra == {}                  # JSON roto: se ignora
        assert (n.categoria_id, n.unidad_id) == (v.categoria_id, v.unidad_id)   # se reutilizan

        assert (Categoria.query.count(), Area.query.count(), Unidad.query.count()) == (1, 1, 1)
        # FALLO CONOCIDO (doc 34): cambiar el stock por importación no deja movimiento.
        assert Movimiento.query.count() == 0


def test_importar_ceros(app, admin_client, producto_rollo):
    with app.app_context():
        p = db.session.get(Producto, producto_rollo)
        p.stock_minimo, p.es_consumible = 3.0, True
        db.session.commit()
    _importar(admin_client, [['Nombre', 'Stock Minimo', 'Costo Unitario', 'Es Material Impresion', 'Es Consumible'],
                             ['Vinilo prueba', 0, '0', 0, 0]])
    with app.app_context():
        v = db.session.get(Producto, producto_rollo)
        assert (v.stock_minimo, v.costo, v.es_material_impresion, v.es_consumible) == (0.0, 0.0, False, False)


@pytest.mark.parametrize('minimo', ['Stock Mínimo', 'Stock Minimo', 'STOCK MÍNIMO'])
def test_importar_cabeceras_con_tilde(app, admin_client, producto_rollo, minimo):
    # Las tildes no cuentan al leer las cabeceras: "Stock Mínimo" es el stock
    # mínimo (nunca el stock) y "Descripción" la descripción. "Costo" (la
    # cabecera que escribe exportar) es el costo unitario.
    _importar(admin_client, [['Nombre', 'Stock', minimo, 'Descripción', 'Costo'],
                             ['Vinilo prueba', 5, 1, 'x', 99]])
    with app.app_context():
        v = db.session.get(Producto, producto_rollo)
        assert (v.stock, v.stock_minimo, v.descripcion, v.costo) == (5.0, 1.0, 'x', 99.0)


def test_exportar_y_reimportar_el_costo(app, admin_client, producto_rollo):
    r = admin_client.post('/inventario/exportar', data={'columnas': ['nombre', 'costo']})
    with app.app_context():
        db.session.get(Producto, producto_rollo).costo = 1.0
        db.session.commit()
    admin_client.post('/inventario/importar', data={'archivo': (io.BytesIO(r.data), 'productos.xlsx')},
                      content_type='multipart/form-data')
    with app.app_context():
        assert db.session.get(Producto, producto_rollo).costo == 10.0


def test_importar_errores(app, admin_client, producto_rollo):
    def flash_de(r):
        assert r.status_code == 302 and r.headers['Location'].endswith('/inventario/importar')
        return _flashes(admin_client)

    assert flash_de(admin_client.post('/inventario/importar', data={})) == \
        [('danger', 'No se seleccionó ningún archivo.')]
    r = admin_client.post('/inventario/importar', data={'archivo': (io.BytesIO(b''), '')},
                          content_type='multipart/form-data')
    assert flash_de(r) == [('danger', 'No se seleccionó ningún archivo.')]
    for nombre in ('datos.csv', 'DATOS.XLSX'):      # la extensión en mayúsculas tampoco vale
        assert flash_de(_importar(admin_client, [['Nombre'], ['X']], nombre)) == \
            [('danger', 'Formato no soportado. Use .xlsx o .xls')]
    assert flash_de(_importar(admin_client, [['Producto'], ['X']])) == \
        [('danger', 'El archivo debe contener una columna "Nombre".')]
    r = admin_client.post('/inventario/importar', data={'archivo': (io.BytesIO(b'no es excel'), 'roto.xlsx')},
                          content_type='multipart/form-data')
    mensajes = flash_de(r)
    assert len(mensajes) == 1 and mensajes[0][0] == 'danger' and mensajes[0][1].startswith('Error al importar: ')
    with app.app_context():
        assert Producto.query.count() == 1


def test_importar_pantalla(admin_client):
    assert admin_client.get('/inventario/importar').status_code == 200

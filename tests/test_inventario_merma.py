"""Merma: reporte de merma (real y operativa, por producto, categoría y línea),
desglose por producto y merma por orden.

Fijan el comportamiento actual antes de pasar estas rutas a routes_merma.py
(etapa 2c). Todas las cifras están calculadas a mano en los comentarios.

Datos: marzo de 2026. Categorías Vinilos y Lonas. Productos: Vinilo A y
Vinilo B (Vinilos), Lona (Lonas) y Suelto (sin categoría).
"""
import json
from datetime import date, datetime, timedelta

import pytest

from app import db
from app.models import ArchivoAdjunto, Categoria, Movimiento, Order, Producto
from tests.test_inventario_productos import _contexto

MARZO = '?fecha_inicio=2026-03-01&fecha_fin=2026-03-31'


@pytest.fixture
def base(app, cliente):
    with app.app_context():
        vin = Categoria(nombre='Vinilos'); lon = Categoria(nombre='Lonas')
        db.session.add_all([vin, lon]); db.session.flush()
        pa = Producto(nombre='Vinilo A', categoria_id=vin.id, es_material_impresion=True)
        pb = Producto(nombre='Vinilo B', categoria_id=vin.id)
        lona = Producto(nombre='Lona', categoria_id=lon.id)
        suelto = Producto(nombre='Suelto')
        db.session.add_all([pa, pb, lona, suelto]); db.session.commit()
        return {'A': pa.id, 'B': pb.id, 'lona': lona.id, 'suelto': suelto.id, 'cliente': cliente}


# ---------------------------------------------------------------- merma real (movimientos)

@pytest.fixture
def movimientos(app, base):
    m = datetime(2026, 3, 10, 12)
    datos = [
        (base['A'], 'entrada', 10, m), (base['A'], 'consumo', 4, m), (base['A'], 'merma', 1, m),
        (base['A'], 'sobrante', 0.25, m),                  # resta de la merma
        (base['A'], 'correccion_baja', 5, m),              # las correcciones no cuentan
        (base['A'], 'reserva', 3, m),                      # tipo sin efecto
        (base['A'], 'merma', 9, datetime(2026, 4, 1, 0, 0)),        # fuera (después)
        (base['A'], 'merma', 9, datetime(2026, 2, 28, 23, 59)),     # fuera (antes)
        (base['B'], 'entrada', 5, m), (base['B'], 'merma', 0.5, m),
        (base['B'], 'consumo', 1, datetime(2026, 3, 31, 23, 59)),   # último minuto: dentro
        (base['lona'], 'consumo', 2, m), (base['lona'], 'merma', 0.3, m),
        (base['suelto'], 'merma', 0.2, m),
    ]
    with app.app_context():
        for pid, tipo, cant, fecha in datos:
            db.session.add(Movimiento(producto_id=pid, tipo=tipo, cantidad=cant, fecha=fecha))
        db.session.commit()


def _merma(app, client, query):
    with _contexto(app) as cap:
        assert client.get('/inventario/merma' + query).status_code == 200
    return cap['ctx']


def test_merma_real_por_producto(app, admin_client, movimientos):
    ctx = _merma(app, admin_client, MARZO)
    # % = merma / (entradas + consumos) x 100
    # Vinilo A: 10 y 4; merma 1 - 0,25 = 0,75; 0,75 / 14 = 5,36 %
    # Vinilo B: 5 y 1; merma 0,5; 0,5 / 6 = 8,33 %
    # Lona: 0 y 2; merma 0,3; 0,3 / 2 = 15 %
    # Suelto: sin entradas ni consumos: 0 %
    assert ctx['datos'] == [
        {'nombre': 'Vinilo A', 'categoria': 'Vinilos', 'entradas': 10, 'consumos': 4, 'merma': 0.75, 'porcentaje': 5.36},
        {'nombre': 'Vinilo B', 'categoria': 'Vinilos', 'entradas': 5, 'consumos': 1, 'merma': 0.5, 'porcentaje': 8.33},
        {'nombre': 'Lona', 'categoria': 'Lonas', 'entradas': 0, 'consumos': 2, 'merma': 0.3, 'porcentaje': 15.0},
        {'nombre': 'Suelto', 'categoria': 'Sin categoría', 'entradas': 0, 'consumos': 0, 'merma': 0.2, 'porcentaje': 0},
    ]
    assert (ctx['fecha_inicio'], ctx['fecha_fin'], ctx['tipo_merma'], ctx['agrupar_por']) == ('2026-03-01', '2026-03-31', 'real', 'producto')
    assert ctx['labels'] == ['Vinilo A', 'Vinilo B', 'Lona', 'Suelto'] == ctx['pie_labels']
    assert ctx['merma_values'] == [0.75, 0.5, 0.3, 0.2] == ctx['pie_values']


def test_merma_real_por_categoria(app, admin_client, movimientos):
    ctx = _merma(app, admin_client, MARZO + '&agrupar_por=categoria')
    # Vinilos: entradas 15, consumos 5, merma 0,75 + 0,5 = 1,25 -> 1,25 / 20 = 6,25 %
    assert ctx['datos'] == [
        {'nombre': 'Vinilos', 'categoria': '—', 'entradas': 15, 'consumos': 5, 'merma': 1.25, 'porcentaje': 6.25},
        {'nombre': 'Lonas', 'categoria': '—', 'entradas': 0, 'consumos': 2, 'merma': 0.3, 'porcentaje': 15.0},
        {'nombre': 'Sin categoría', 'categoria': '—', 'entradas': 0, 'consumos': 0, 'merma': 0.2, 'porcentaje': 0},
    ]


def test_merma_real_por_linea_agrupa_por_producto(app, admin_client, movimientos):
    # En la merma real no hay agrupación por línea: se agrupa por producto.
    assert _merma(app, admin_client, MARZO + '&agrupar_por=linea')['datos'] == \
        _merma(app, admin_client, MARZO)['datos']


def test_merma_real_orden_y_paginas(app, admin_client, movimientos):
    ctx = _merma(app, admin_client, MARZO + '&sort=nombre&order=asc&page=9')
    assert [d['nombre'] for d in ctx['datos']] == ['Lona', 'Suelto', 'Vinilo A', 'Vinilo B']
    assert (ctx['page'], ctx['total_pages'], ctx['total_registros'], ctx['per_page']) == (1, 1, 4, 20)
    ctx = _merma(app, admin_client, MARZO + '&sort=porcentaje&order=desc')
    assert [d['nombre'] for d in ctx['datos']] == ['Lona', 'Vinilo B', 'Vinilo A', 'Suelto']


def test_merma_real_mas_de_una_pagina(app, admin_client, base):
    with app.app_context():
        for i in range(23):
            p = Producto(nombre=f'P{i:02d}')
            db.session.add(p); db.session.flush()
            db.session.add(Movimiento(producto_id=p.id, tipo='merma', cantidad=i + 1, fecha=datetime(2026, 3, 5)))
        db.session.commit()
    ctx = _merma(app, admin_client, MARZO + '&page=2')
    # 23 grupos, 20 por página; en la 2.ª quedan los 3 de menos merma (3, 2, 1).
    assert (ctx['total_registros'], ctx['total_pages'], ctx['page']) == (23, 2, 2)
    assert [d['merma'] for d in ctx['datos']] == [3, 2, 1]
    assert len(ctx['labels']) == 10 and ctx['merma_values'][0] == 23


# ---------------------------------------------------------------- merma operativa (líneas de órdenes)

@pytest.fixture
def lineas(app, base):
    with app.app_context():
        def orden(dia, num):
            o = Order(date=dia, client_id=base['cliente'], column='pendiente', order_num=num)
            db.session.add(o); db.session.flush()
            return o.id
        o1, o2 = orden(date(2026, 3, 3), 'S-1'), orden(date(2026, 3, 31), 'S-2')
        abril, febrero = orden(date(2026, 4, 1), 'S-3'), orden(date(2026, 2, 28), 'S-4')
        datos = [
            (o1, base['A'], 'Etiqueta 1', {'area_m2': 2, 'material_consumido_m2': 2.5, 'merma_operativa_m2': 0.5,
                                           'ancho': 50, 'alto': 40, 'n_paños': 2, 'filas': 3, 'columnas': 4,
                                           'largo_total_m': 1.8, 'largo_etiquetas_m': 1.5, 'largo_gaps_m': 0.2,
                                           'largo_cut_m': 0.1, 'gap_usado_cm': 5}),
            (o1, base['A'], 'Etiqueta 2', {'area_m2': 1, 'material_consumido_m2': 1.3, 'merma_estimada_m2': 0.3}),  # clave antigua
            (o1, base['lona'], 'Pancarta', {'area_m2': 4, 'material_consumido_m2': 4.4, 'merma_operativa_m2': 0.4}),
            (o2, base['suelto'], 'Suelta', {'area_m2': 0, 'material_consumido_m2': 0.1, 'merma_operativa_m2': 0.1}),
            (o2, None, 'Sin prod', {'area_m2': 1, 'material_consumido_m2': 1.2, 'merma_operativa_m2': 0.2}),
            (o2, base['B'], 'Sin merma', {'area_m2': 7}),          # sin clave de merma: no cuenta
            (o2, base['B'], 'Rota', '{no es json'),               # JSON roto: no cuenta
            (abril, base['A'], 'Abril', {'area_m2': 10, 'material_consumido_m2': 15, 'merma_operativa_m2': 5}),
            (febrero, base['A'], 'Febrero', {'area_m2': 10, 'merma_operativa_m2': 5}),
        ]
        ids = {}
        for oid, pid, nombre, params in datos:
            a = ArchivoAdjunto(orden_id=oid, producto_id=pid, nombre_original=nombre, nombre_visible=nombre,
                               cantidad=3, unidad='u',
                               parametros_etiqueta=params if isinstance(params, str) else json.dumps(params))
            db.session.add(a); db.session.flush()
            ids[nombre] = a.id
        db.session.commit()
        return {'o1': o1, 'o2': o2, 'abril': abril, **ids}


def test_merma_operativa_por_producto(app, admin_client, lineas):
    ctx = _merma(app, admin_client, MARZO + '&tipo_merma=estimada')
    # Vinilo A: área 2 + 1 = 3; material 2,5 + 1,3 = 3,8; merma 0,5 + 0,3 = 0,8; 0,8 / 3 = 26,67 %
    # Lona: 4; 4,4; 0,4 -> 10 %.  Sin producto: 1; 1,2; 0,2 -> 20 %.  Suelto: área 0 -> 0 %
    assert ctx['datos'] == [
        {'nombre': 'Vinilo A', 'categoria': 'Vinilos', 'area_facturada_m2': 3.0, 'material_consumido_m2': 3.8,
         'merma_operativa_m2': 0.8, 'merma_operativa_pct': 26.67, 'lineas': 2},
        {'nombre': 'Lona', 'categoria': 'Lonas', 'area_facturada_m2': 4.0, 'material_consumido_m2': 4.4,
         'merma_operativa_m2': 0.4, 'merma_operativa_pct': 10.0, 'lineas': 1},
        {'nombre': 'Sin producto', 'categoria': 'Sin categoría', 'area_facturada_m2': 1.0, 'material_consumido_m2': 1.2,
         'merma_operativa_m2': 0.2, 'merma_operativa_pct': 20.0, 'lineas': 1},
        {'nombre': 'Suelto', 'categoria': 'Sin categoría', 'area_facturada_m2': 0.0, 'material_consumido_m2': 0.1,
         'merma_operativa_m2': 0.1, 'merma_operativa_pct': 0, 'lineas': 1},
    ]
    assert ctx['labels'] == ['Vinilo A', 'Lona', 'Sin producto', 'Suelto']
    assert ctx['merma_values'] == [0.8, 0.4, 0.2, 0.1]


def test_merma_operativa_por_categoria(app, admin_client, lineas):
    ctx = _merma(app, admin_client, MARZO + '&tipo_merma=estimada&agrupar_por=categoria')
    # Sin categoría: Suelto + sin producto -> área 1, material 1,3, merma 0,3, 30 %
    assert ctx['datos'] == [
        {'nombre': 'Vinilos', 'categoria': '—', 'area_facturada_m2': 3.0, 'material_consumido_m2': 3.8,
         'merma_operativa_m2': 0.8, 'merma_operativa_pct': 26.67, 'lineas': 2},
        {'nombre': 'Lonas', 'categoria': '—', 'area_facturada_m2': 4.0, 'material_consumido_m2': 4.4,
         'merma_operativa_m2': 0.4, 'merma_operativa_pct': 10.0, 'lineas': 1},
        {'nombre': 'Sin categoría', 'categoria': '—', 'area_facturada_m2': 1.0, 'material_consumido_m2': 1.3,
         'merma_operativa_m2': 0.3, 'merma_operativa_pct': 30.0, 'lineas': 2},
    ]


def test_merma_operativa_por_linea(app, admin_client, lineas):
    ctx = _merma(app, admin_client, MARZO + '&tipo_merma=estimada&agrupar_por=linea')

    def fila(nombre, cat, num, area, mat, merma, pct):
        return {'nombre': nombre, 'categoria': cat, 'orden_num': num, 'cliente': 'Cliente de prueba',
                'area_facturada_m2': area, 'material_consumido_m2': mat, 'merma_operativa_m2': merma,
                'merma_operativa_pct': pct, 'lineas': 1}
    # % de cada línea = merma / área x 100: 0,5/2 = 25; 0,4/4 = 10; 0,3/1 = 30; 0,2/1 = 20; área 0 -> 0
    assert ctx['datos'] == [
        fila('Etiqueta 1', 'Vinilos', 'S-1', 2.0, 2.5, 0.5, 25.0),
        fila('Pancarta', 'Lonas', 'S-1', 4.0, 4.4, 0.4, 10.0),
        fila('Etiqueta 2', 'Vinilos', 'S-1', 1.0, 1.3, 0.3, 30.0),
        fila('Sin prod', 'Sin categoría', 'S-2', 1.0, 1.2, 0.2, 20.0),
        fila('Suelta', 'Sin categoría', 'S-2', 0.0, 0.1, 0.1, 0),
    ]
    ctx = _merma(app, admin_client, MARZO + '&tipo_merma=estimada&agrupar_por=linea&sort=orden&order=desc')
    assert [d['orden_num'] for d in ctx['datos']][:2] == ['S-2', 'S-2']


@pytest.mark.parametrize('periodo', ['day', 'week', 'month', 'year'])
def test_merma_periodos_sin_fechas(app, admin_client, periodo):
    hoy = datetime.now()
    inicio = {'day': hoy, 'week': hoy - timedelta(days=hoy.weekday()),
              'month': hoy.replace(day=1), 'year': hoy.replace(month=1, day=1)}[periodo]
    ctx = _merma(app, admin_client, f'?periodo={periodo}')
    assert (ctx['fecha_inicio'], ctx['fecha_fin']) == (inicio.strftime('%Y-%m-%d'), hoy.strftime('%Y-%m-%d'))
    assert ctx['datos'] == [] and ctx['total_pages'] == 1


def test_merma_fechas_mal_escritas_usan_el_mes(app, admin_client):
    hoy = datetime.now()
    ctx = _merma(app, admin_client, '?fecha_inicio=mal&fecha_fin=2026-03-31')
    assert (ctx['fecha_inicio'], ctx['fecha_fin']) == (hoy.replace(day=1).strftime('%Y-%m-%d'), hoy.strftime('%Y-%m-%d'))


# ---------------------------------------------------------------- desglose por producto

def test_desglose_merma_producto(app, admin_client, base, lineas):
    with _contexto(app) as cap:
        assert admin_client.get(f'/inventario/producto/{base["A"]}/desglose-merma').status_code == 200
    ctx = cap['ctx']
    # Sin filtro de fechas: Etiqueta 1, Etiqueta 2 (clave antigua), Abril y Febrero.
    # Área 2 + 1 + 10 + 10 = 23; material 2,5 + 1,3 + 15 + 0 = 18,8;
    # merma 0,5 + 0,3 + 5 + 5 = 10,8; 10,8 / 23 = 46,96 %
    assert ctx['totales'] == {'area_facturada_m2': 23.0, 'material_consumido_m2': 18.8,
                              'merma_operativa_m2': 10.8, 'merma_operativa_pct': 46.96, 'total_lineas': 4}
    por_nombre = {l['nombre_linea']: l for l in ctx['lineas']}
    assert set(por_nombre) == {'Etiqueta 1', 'Etiqueta 2', 'Abril', 'Febrero'}
    # Ordenadas por orden, de la más nueva a la más vieja (id de orden).
    assert [l['orden_num'] for l in ctx['lineas']] == ['S-4', 'S-3', 'S-1', 'S-1']
    e1 = por_nombre['Etiqueta 1']
    assert {k: e1[k] for k in ('orden_num', 'cliente', 'fecha', 'cantidad', 'unidad', 'ancho_cm', 'alto_cm', 'n_paños',
                                'filas', 'columnas', 'area_facturada_m2', 'material_consumido_m2', 'largo_total_m',
                                'merma_operativa_m2', 'merma_operativa_pct', 'gap_usado_cm', 'desglose_paños')} == {
        'orden_num': 'S-1', 'cliente': 'Cliente de prueba', 'fecha': date(2026, 3, 3), 'cantidad': 3, 'unidad': 'u',
        'ancho_cm': 50, 'alto_cm': 40, 'n_paños': 2, 'filas': 3, 'columnas': 4, 'area_facturada_m2': 2.0,
        'material_consumido_m2': 2.5, 'largo_total_m': 1.8, 'merma_operativa_m2': 0.5, 'merma_operativa_pct': 25.0,
        'gap_usado_cm': 5, 'desglose_paños': []}
    e2 = por_nombre['Etiqueta 2']
    assert (e2['merma_operativa_m2'], e2['ancho_cm'], e2['n_paños'], e2['gap_usado_cm']) == (0.3, '—', 1, 6.5)


def test_desglose_merma_producto_sin_lineas(app, admin_client, base):
    with _contexto(app) as cap:
        admin_client.get(f'/inventario/producto/{base["B"]}/desglose-merma')
    assert cap['ctx']['lineas'] == []
    assert cap['ctx']['totales'] == {'area_facturada_m2': 0, 'material_consumido_m2': 0, 'merma_operativa_m2': 0,
                                     'merma_operativa_pct': 0, 'total_lineas': 0}
    assert admin_client.get('/inventario/producto/999/desglose-merma').status_code == 404


# ---------------------------------------------------------------- merma por orden

def _por_orden(app, client, query):
    with _contexto(app) as cap:
        assert client.get('/inventario/merma-por-orden' + query).status_code == 200
    return cap['ctx']


def test_merma_por_orden(app, admin_client, base, lineas):
    ctx = _por_orden(app, admin_client, MARZO)
    # La clave antigua (Etiqueta 2) también cuenta.
    # S-2 (31 de marzo) primero: Suelta + Sin prod -> área 1, material 1,3, merma 0,3.
    # S-1: Etiqueta 1 + Etiqueta 2 + Pancarta -> área 7, material 8,2, merma 1,2.
    resumen = [(o['orden_num'], o['estado'], [l['nombre'] for l in o['lineas']], round(o['total_area_m2'], 2),
                round(o['total_material_m2'], 2), round(o['total_merma_m2'], 2)) for o in ctx['ordenes']]
    assert resumen == [('S-2', 'pendiente', ['Suelta', 'Sin prod'], 1.0, 1.3, 0.3),
                       ('S-1', 'pendiente', ['Etiqueta 1', 'Etiqueta 2', 'Pancarta'], 7.0, 8.2, 1.2)]
    # Totales: área 8, material 9,5, merma 1,5; 1,5 / 8 = 18,75 %
    assert (ctx['total_area'], ctx['total_material'], ctx['total_merma'], ctx['pct_global']) == (8.0, 9.5, 1.5, 18.75)
    assert ctx['ordenes'][1]['lineas'][1]['merma_m2'] == 0.3
    assert (ctx['fecha_inicio'], ctx['fecha_fin']) == ('2026-03-01', '2026-03-31')
    e1 = ctx['ordenes'][1]['lineas'][0]
    assert (e1['producto'], e1['merma_pct'], e1['largo_total_m'], e1['largo_etiquetas_m'], e1['largo_gaps_m'],
            e1['largo_cut_m'], e1['gap_usado_cm']) == ('Vinilo A', 0.0, 1.8, 1.5, 0.2, 0.1, 5)
    assert ctx['ordenes'][0]['lineas'][1]['producto'] == '—'
    assert [p.nombre for p in ctx['productos']] == ['Vinilo A']          # solo material de impresión


def test_merma_por_orden_filtros(app, admin_client, base, lineas):
    ctx = _por_orden(app, admin_client, MARZO + '&order_num=s-1')
    assert [o['orden_num'] for o in ctx['ordenes']] == ['S-1']
    ctx = _por_orden(app, admin_client, MARZO + f'&producto_id={base["lona"]}')
    assert [(o['orden_num'], [l['nombre'] for l in o['lineas']]) for o in ctx['ordenes']] == [('S-1', ['Pancarta'])]
    assert (ctx['total_area'], ctx['total_merma'], ctx['pct_global'], ctx['producto_seleccionado']) == (4.0, 0.4, 10.0, base['lona'])


def test_merma_por_orden_fechas_por_defecto(app, admin_client):
    hoy = datetime.utcnow()
    for query in ('', '?fecha_inicio=mal&fecha_fin=mal'):
        ctx = _por_orden(app, admin_client, query)
        assert (ctx['fecha_inicio'], ctx['fecha_fin']) == ((hoy - timedelta(days=30)).strftime('%Y-%m-%d'), hoy.strftime('%Y-%m-%d'))
        assert ctx['ordenes'] == [] and ctx['pct_global'] == 0

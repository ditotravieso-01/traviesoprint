"""Stock y movimientos: comprar, ajustar, borrar historial, poner a cero lo
comprometido, movimientos en JSON y pantalla de movimientos (filtros, m² y
resumen).

Fijan el comportamiento actual antes de pasar estas rutas a routes_stock.py
(etapa 2c). Cifras calculadas a mano. Completan tests/test_inventario.py,
que ya prueba la compra y el ajuste básicos de un rollo.
"""
from datetime import date, datetime, timedelta

import pytest

from app import db
from app.models import Area, Categoria, Client, Movimiento, Notificacion, Order, Producto, Proveedor
from tests.test_inventario_productos import _contexto


def _flashes(client):
    """Mensajes flash pendientes (sin el de bienvenida del login); los vacía."""
    with client.session_transaction() as s:
        return [m for m in s.pop('_flashes', []) if not m[1].startswith('Bienvenido')]


def _producto(app, **campos):
    with app.app_context():
        p = Producto(**campos)
        db.session.add(p)
        db.session.commit()
        return p.id


def _movs(app, producto_id):
    with app.app_context():
        return [(m.tipo, m.cantidad, m.cantidad_metros, m.costo_unitario, m.costo_total, m.comentario,
                 m.proveedor_id, m.tipo_ajuste)
                for m in Movimiento.query.filter_by(producto_id=producto_id).order_by(Movimiento.id)]


def _p(app, producto_id):
    with app.app_context():
        return db.session.get(Producto, producto_id)


# ---------------------------------------------------------------- acciones de administración

def test_borrar_historial(app, admin_client, producto_rollo):
    otro = _producto(app, nombre='Otro')
    with app.app_context():
        p = db.session.get(Producto, producto_rollo)
        p.stock_comprometido, p.stock_comprometido_metros = 0.5, 25.0
        db.session.add_all([Movimiento(producto_id=producto_rollo, tipo='entrada', cantidad=1),
                            Movimiento(producto_id=producto_rollo, tipo='consumo', cantidad=1),
                            Movimiento(producto_id=otro, tipo='entrada', cantidad=1)])
        db.session.commit()
    r = admin_client.post(f'/inventario/producto/{producto_rollo}/borrar-historial')
    assert r.headers['Location'].endswith(f'/inventario/producto/{producto_rollo}')
    assert _flashes(admin_client) == [('success', 'Historial de "Vinilo prueba" eliminado.')]
    p = _p(app, producto_rollo)
    # El stock no se toca; lo comprometido sí, a 0.
    assert (p.stock, p.stock_metros, p.stock_comprometido, p.stock_comprometido_metros) == (2.0, 100.0, 0, 0)
    assert _movs(app, producto_rollo) == [] and len(_movs(app, otro)) == 1


def test_resetear_comprometido(app, admin_client, producto_rollo):
    with app.app_context():
        p = db.session.get(Producto, producto_rollo)
        p.stock_comprometido, p.stock_comprometido_metros = 0.5, 25.0
        db.session.commit()
    r = admin_client.post(f'/inventario/producto/{producto_rollo}/resetear-comprometido')
    assert r.headers['Location'].endswith(f'/inventario/producto/{producto_rollo}')
    assert _flashes(admin_client) == [('success', 'Stock comprometido de "Vinilo prueba" reseteado a 0.')]
    p = _p(app, producto_rollo)
    assert (p.stock, p.stock_comprometido, p.stock_comprometido_metros) == (2.0, 0, 0)


def test_resetear_comprometido_area(app, admin_client):
    with app.app_context():
        area = Area(nombre='Taller'); db.session.add(area); db.session.commit()
        area_id = area.id
    dentro = _producto(app, nombre='Dentro', area_id=area_id, stock_comprometido=2, stock_comprometido_metros=3)
    fuera = _producto(app, nombre='Fuera', stock_comprometido=2, stock_comprometido_metros=3)
    r = admin_client.post(f'/inventario/area/{area_id}/resetear-comprometido')
    assert r.headers['Location'].endswith('/inventario/')
    assert _flashes(admin_client) == [('success', 'Stock comprometido reseteado.')]
    assert (_p(app, dentro).stock_comprometido, _p(app, dentro).stock_comprometido_metros) == (0, 0)
    assert (_p(app, fuera).stock_comprometido, _p(app, fuera).stock_comprometido_metros) == (2, 3)


# ---------------------------------------------------------------- comprar

def test_comprar_sin_costo_usa_el_del_producto(app, admin_client, producto_rollo):
    with app.app_context():
        prov = Proveedor(nombre='Prov'); db.session.add(prov); db.session.commit(); prov_id = prov.id
    r = admin_client.post('/inventario/comprar', data={'producto_id': producto_rollo, 'cantidad': '1',
                                                       'proveedor_id': prov_id})
    assert r.headers['Location'].endswith(f'/inventario/producto/{producto_rollo}')
    assert _flashes(admin_client) == [('success', 'Compra registrada.')]
    p = _p(app, producto_rollo)
    # 1 rollo x 50 m; costo del producto 10 -> inversión 0 + 1 x 10 = 10
    assert (p.stock, p.stock_metros, p.costo, p.inversion_total) == (3.0, 150.0, 10.0, 10.0)
    assert _movs(app, producto_rollo) == [('entrada', 1.0, 50.0, 10.0, 10.0, 'Compra', prov_id, None)]


def test_comprar_hoja_no_suma_metros(app, admin_client):
    pid = _producto(app, nombre='Papel A3', formato='hoja', stock=1.0, stock_metros=0.0, costo=2.0)
    admin_client.post('/inventario/comprar', data={'producto_id': pid, 'cantidad': '3', 'costo': '2.5',
                                                   'comentario': ' Lote '})
    p = _p(app, pid)
    # 3 x 2,5 = 7,5 de inversión; el costo pasa a 2,5
    assert (p.stock, p.stock_metros, p.costo, p.inversion_total) == (4.0, 0.0, 2.5, 7.5)
    assert _movs(app, pid) == [('entrada', 3.0, 0.0, 2.5, 7.5, 'Lote', None, None)]


@pytest.mark.parametrize('metros, esperado', [('7', 7.0), ('', 2.0)])
def test_comprar_sin_largo_suma_metros_dados_o_la_cantidad(app, admin_client, metros, esperado):
    pid = _producto(app, nombre='Tinta', stock=1.0, stock_metros=1.0)
    admin_client.post('/inventario/comprar', data={'producto_id': pid, 'cantidad': '2', 'cantidad_metros': metros})
    p = _p(app, pid)
    assert (p.stock, p.stock_metros) == (3.0, 1.0 + esperado)
    assert _movs(app, pid)[0][2] == esperado


def test_comprar_avisa_si_sigue_bajo_el_minimo(app, admin_client):
    pid = _producto(app, nombre='Tinta', stock=0.0, stock_metros=0.0, stock_minimo=5.0)
    admin_client.post('/inventario/comprar', data={'producto_id': pid, 'cantidad': '1'})
    with app.app_context():
        assert Notificacion.query.filter_by(tipo='stock_bajo').count() == 1


@pytest.mark.parametrize('datos, mensaje', [
    ({'producto_id': '1', 'cantidad': '0'}, 'Datos inválidos.'),
    ({'cantidad': '1'}, 'Datos inválidos.'),
    ({'producto_id': '999', 'cantidad': '1'}, 'Producto no encontrado.'),
])
def test_comprar_datos_malos(app, admin_client, producto_rollo, datos, mensaje):
    r = admin_client.post('/inventario/comprar', data=datos)
    assert r.headers['Location'].endswith('/inventario/')
    assert _flashes(admin_client) == [('danger', mensaje)]
    assert _p(app, producto_rollo).stock == 2.0


# ---------------------------------------------------------------- ajustar

def test_ajustar_al_alza(app, admin_client, producto_rollo):
    admin_client.post('/inventario/ajustar', data={'producto_id': producto_rollo, 'stock_real': '3'})
    assert _flashes(admin_client) == [('success', 'Corrección registrada. Para conteos físicos usa "Conteos semanales".')]
    p = _p(app, producto_rollo)
    assert (p.stock, p.stock_metros) == (3.0, 150.0)          # 3 rollos x 50 m
    assert _movs(app, producto_rollo) == [
        ('correccion_alta', 1.0, 50.0, None, None, 'Corrección de captura (alta)', None, 'correccion')]


def test_ajustar_igual_no_hace_nada(app, admin_client, producto_rollo):
    r = admin_client.post('/inventario/ajustar', data={'producto_id': producto_rollo, 'stock_real': '2'})
    assert r.headers['Location'].endswith(f'/inventario/producto/{producto_rollo}')
    assert _flashes(admin_client) == [('info', 'El stock ya coincide con el valor ingresado.')]
    assert _movs(app, producto_rollo) == []


def test_ajustar_por_debajo_de_lo_comprometido_avisa(app, admin_client, producto_rollo):
    with app.app_context():
        db.session.get(Producto, producto_rollo).stock_comprometido = 1.5
        db.session.commit()
    admin_client.post('/inventario/ajustar', data={'producto_id': producto_rollo, 'stock_real': '1',
                                                   'comentario': 'rollo dañado'})
    assert _flashes(admin_client) == [
        ('warning', '⚠️ Advertencia: El stock ingresado (1.0) es menor que el comprometido en órdenes '
                    'activas (1.5). El stock disponible aparecerá en negativo.'),
        ('success', 'Corrección registrada. Para conteos físicos usa "Conteos semanales".'),
    ]
    assert _movs(app, producto_rollo)[0][:3] == ('correccion_baja', 1.0, 50.0)
    assert _movs(app, producto_rollo)[0][5] == 'rollo dañado'


def test_ajustar_hoja_y_sin_largo(app, admin_client):
    hoja = _producto(app, nombre='Hoja', formato='hoja', stock=10.0, stock_metros=0.0)
    unidad = _producto(app, nombre='Unidad', stock=10.0, stock_metros=10.0)
    admin_client.post('/inventario/ajustar', data={'producto_id': hoja, 'stock_real': '8'})
    admin_client.post('/inventario/ajustar', data={'producto_id': unidad, 'stock_real': '7.5'})
    assert (_p(app, hoja).stock, _p(app, hoja).stock_metros) == (8.0, 0.0)
    # Sin largo de rollo se toma 1 m por unidad. El movimiento de la hoja
    # también lleva metros (2 x 1) aunque su stock en metros quede en 0.
    assert _movs(app, hoja)[0][:3] == ('correccion_baja', 2.0, 2.0)
    assert (_p(app, unidad).stock, _p(app, unidad).stock_metros) == (7.5, 7.5)
    assert _movs(app, unidad)[0][:3] == ('correccion_baja', 2.5, 2.5)


@pytest.mark.parametrize('datos, mensaje', [
    ({'producto_id': '1', 'stock_real': '-1'}, 'Datos inválidos.'),
    ({'producto_id': '1'}, 'Datos inválidos.'),
    ({'producto_id': '999', 'stock_real': '1'}, 'Producto no encontrado.'),
])
def test_ajustar_datos_malos(app, admin_client, producto_rollo, datos, mensaje):
    r = admin_client.post('/inventario/ajustar', data=datos)
    assert r.headers['Location'].endswith('/inventario/')
    assert _flashes(admin_client) == [('danger', mensaje)]


# ---------------------------------------------------------------- movimientos en JSON

def test_movimientos_json(app, admin_client, cliente, producto_rollo):
    with app.app_context():
        o = Order(date=date.today(), client_id=cliente, column='pendiente', order_num='S-77')
        db.session.add(o); db.session.flush()
        db.session.add(Movimiento(producto_id=producto_rollo, tipo='entrada', cantidad=1.234, cantidad_metros=61.7,
                                  costo_unitario=10.004, costo_total=12.346, comentario='c',
                                  fecha=datetime(2026, 3, 2, 9, 5)))
        db.session.add(Movimiento(producto_id=producto_rollo, tipo='consumo', cantidad=0.5, orden_id=o.id,
                                  fecha=datetime(2026, 3, 3, 18, 30)))
        for i in range(30):
            db.session.add(Movimiento(producto_id=producto_rollo, tipo='reserva', cantidad=1,
                                      fecha=datetime(2026, 1, 1) + timedelta(minutes=i)))
        db.session.commit()
    datos = admin_client.get(f'/inventario/movimientos-json/{producto_rollo}').get_json()
    # Solo los 30 más recientes, del más nuevo al más viejo.
    assert len(datos) == 30 and [d['tipo'] for d in datos[:3]] == ['consumo', 'entrada', 'reserva']
    consumo, entrada = datos[0], datos[1]
    assert {k: v for k, v in consumo.items() if k != 'id'} == {
        'tipo': 'consumo', 'cantidad': 0.5, 'cantidad_metros': None, 'costo_unitario': None,
        'costo_total': None, 'fecha': '03/03/2026 18:30', 'comentario': None, 'orden': 'S-77'}
    assert (entrada['cantidad'], entrada['cantidad_metros'], entrada['costo_unitario'], entrada['costo_total'],
            entrada['fecha'], entrada['orden']) == (1.23, 61.7, 10.0, 12.35, '02/03/2026 09:05', None)
    assert admin_client.get('/inventario/movimientos-json/999').status_code == 404


# ---------------------------------------------------------------- pantalla de movimientos

@pytest.fixture
def escenario(app, admin_user):
    """Dos categorías (A > B), un rollo en B, una tinta en A, órdenes de dos clientes."""
    with app.app_context():
        a = Categoria(nombre='A'); db.session.add(a); db.session.flush()
        b = Categoria(nombre='B', parent_id=a.id); db.session.add(b); db.session.flush()
        rollo = Producto(nombre='Rollo', categoria_id=b.id, es_material_impresion=True, ancho_rollo=1.5)
        tinta = Producto(nombre='Tinta', categoria_id=a.id)
        c1 = Client(referencia='C1', nombre='Uno', created_by_id=admin_user)
        c2 = Client(referencia='C2', nombre='Dos', created_by_id=admin_user)
        db.session.add_all([rollo, tinta, c1, c2]); db.session.flush()
        o1 = Order(date=date.today(), client_id=c1.id, column='pendiente', order_num='S-100')
        o2 = Order(date=date.today(), client_id=c2.id, column='pendiente', order_num='S-200')
        db.session.add_all([o1, o2]); db.session.flush()
        movs = [
            ('m1', rollo.id, 'entrada', 2.0, 20.0, datetime(2026, 3, 1, 10), None),
            ('m2', rollo.id, 'consumo', 0.5, 4.0, datetime(2026, 3, 2, 23, 59), o1.id),
            ('m3', tinta.id, 'consumo', 1.0, None, datetime(2026, 3, 3, 8), o2.id),
            ('m4', tinta.id, 'merma', 0.25, None, datetime(2026, 3, 4, 8), None),
        ]
        for com, pid, tipo, cant, metros, fecha, oid in movs:
            db.session.add(Movimiento(producto_id=pid, tipo=tipo, cantidad=cant, cantidad_metros=metros,
                                      fecha=fecha, orden_id=oid, comentario=com))
        db.session.commit()
        return {'A': a.id, 'B': b.id, 'rollo': rollo.id, 'tinta': tinta.id, 'c1': c1.id}


def _pantalla(app, client, query=''):
    with _contexto(app) as cap:
        assert client.get('/inventario/movimientos' + query).status_code == 200
    return cap['ctx']


def _coms(ctx):
    return [m.comentario for m in ctx['movimientos']]


def test_movimientos_filtros(app, admin_client, escenario):
    e = escenario
    assert _coms(_pantalla(app, admin_client)) == ['m4', 'm3', 'm2', 'm1']
    assert _coms(_pantalla(app, admin_client, f'?categoria_id={e["A"]}&sort=fecha&order=asc')) == ['m1', 'm2', 'm3', 'm4']
    assert _coms(_pantalla(app, admin_client, f'?categoria_id={e["B"]}')) == ['m2', 'm1']
    assert _coms(_pantalla(app, admin_client, f'?producto_id={e["tinta"]}')) == ['m4', 'm3']
    assert _coms(_pantalla(app, admin_client, '?tipo=consumo')) == ['m3', 'm2']
    # La fecha final incluye todo ese día (hasta las 23:59:59).
    assert _coms(_pantalla(app, admin_client, '?fecha_inicio=2026-03-02&fecha_fin=2026-03-02')) == ['m2']
    assert _coms(_pantalla(app, admin_client, '?fecha_inicio=mal&fecha_fin=mal')) == ['m4', 'm3', 'm2', 'm1']
    assert _coms(_pantalla(app, admin_client, f'?cliente_id={e["c1"]}')) == ['m2']
    assert _coms(_pantalla(app, admin_client, '?order_num=s-2')) == ['m3']
    ctx = _pantalla(app, admin_client, '?sort=producto&order=asc')     # empates: orden no fijado
    assert [m.producto.nombre for m in ctx['movimientos']] == ['Rollo', 'Rollo', 'Tinta', 'Tinta']
    assert _coms(_pantalla(app, admin_client, '?sort=cantidad&order=desc')) == ['m1', 'm3', 'm2', 'm4']


def test_movimientos_m2_y_valores_por_defecto(app, admin_client, escenario):
    ctx = _pantalla(app, admin_client)
    # Rollo: metros x 1,5 m de ancho (20 -> 30 m², 4 -> 6 m²); tinta: sin m².
    assert [m.cantidad_metros_m2 for m in ctx['movimientos']] == [None, None, 6.0, 30.0]
    assert ctx['fecha_inicio'] == (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
    assert ctx['fecha_fin'] == datetime.now().strftime('%Y-%m-%d')
    assert (ctx['total_movimientos'], ctx['per_page'], ctx['total_pages']) == (4, 20, 1)
    assert ctx['tipos'] == ['entrada', 'consumo', 'reserva', 'merma', 'sobrante', 'correccion_baja', 'correccion_alta']


def test_resumen_de_movimientos_suma_todo_el_filtro(app, admin_client, producto_rollo):
    # Las cifras del resumen suman todos los movimientos filtrados, no solo
    # los 20 de la página visible.
    with app.app_context():
        for i in range(45):     # 30 entradas (las más antiguas) y 15 consumos
            db.session.add(Movimiento(producto_id=producto_rollo, tipo='entrada' if i < 30 else 'consumo',
                                      cantidad=1.0, fecha=datetime(2026, 1, 1) + timedelta(hours=i)))
        db.session.commit()
    html = admin_client.get('/inventario/movimientos').get_data(as_text=True)
    resumen = html[html.index('class="resumen-card"'):]
    resumen = ' '.join(resumen[:resumen.index('</div>\n    </div>')].split())
    # La página 1 solo muestra 5 de las 30 entradas, pero el resumen cuenta las 30.
    assert 'Entradas</span> <span class="value positivo"> +30.0 </span>' in resumen
    assert 'Consumos</span> <span class="value negativo"> 15.0 </span>' in resumen
    assert 'Total movimientos</span> <span class="value">45</span>' in resumen
    # Con filtro de tipo, solo cuenta ese tipo.
    html = admin_client.get('/inventario/movimientos?tipo=consumo').get_data(as_text=True)
    resumen = html[html.index('class="resumen-card"'):]
    resumen = ' '.join(resumen[:resumen.index('</div>\n    </div>')].split())
    assert 'Entradas</span> <span class="value neutral"> 0 </span>' in resumen
    assert 'Consumos</span> <span class="value negativo"> 15.0 </span>' in resumen

"""Productos de inventario: panel principal, listados, crear, editar, eliminar,
duplicar, detalle, API de atributos y áreas antiguas.

Fijan el comportamiento actual antes de pasar estas rutas a routes_productos.py
(etapa 2c). Las cifras están calculadas a mano en cada caso.
"""
import json
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone

import pytest
from flask import template_rendered

from app import db
from app.models import (
    Area, ArchivoAdjunto, Atributo, Categoria, ConteoSemanal, GrupoAtributos,
    Movimiento, Notificacion, Order, OrdenProducto, Producto,
)


def _flashes(client):
    """Mensajes flash pendientes (sin el de bienvenida del login); los vacía."""
    with client.session_transaction() as s:
        return [m for m in s.pop('_flashes', []) if not m[1].startswith('Bienvenido')]


@contextmanager
def _contexto(app):
    """Captura las variables que la ruta pasa a su plantilla."""
    capturado = {}

    def guardar(sender, template, context, **extra):
        capturado.setdefault('plantilla', template.name)
        capturado.setdefault('ctx', context)
    template_rendered.connect(guardar, app)
    try:
        yield capturado
    finally:
        template_rendered.disconnect(guardar, app)


@pytest.fixture
def cats(app):
    """Raíz A (con grupo de atributos) > B; C suelta."""
    with app.app_context():
        a = Categoria(nombre='A'); c = Categoria(nombre='C')
        db.session.add_all([a, c]); db.session.flush()
        b = Categoria(nombre='B', parent_id=a.id, es_material_impresion=True)
        db.session.add(b); db.session.flush()
        g = GrupoAtributos(nombre='GA', categoria_id=a.id)
        db.session.add(g); db.session.flush()
        db.session.add_all([
            Atributo(grupo_id=g.id, nombre='grosor', etiqueta='Grosor', tipo='numero', orden=2),
            Atributo(grupo_id=g.id, nombre='laminado', etiqueta='Laminado', tipo='booleano', orden=1),
            Atributo(grupo_id=g.id, nombre='color', etiqueta='Color', tipo='select', opciones='rojo,azul', orden=3),
        ])
        db.session.commit()
        return {'A': a.id, 'B': b.id, 'C': c.id}


# ---------------------------------------------------------------- crear

def test_crear_producto_con_stock_inicial(app, admin_client, admin_user, cats):
    r = admin_client.post('/inventario/crear', data={
        'nombre': ' Lona ', 'categoria_id': cats['B'], 'stock': '2', 'largo_rollo': '50',
        'ancho_rollo': '1.5', 'costo': '40', 'stock_minimo': '5', 'es_material_impresion': 'on',
        'fecha_vencimiento': '2026-13-01',                      # fecha imposible: se ignora
        'attr_grosor': '3,5', 'attr_laminado': 'on', 'attr_color': 'azul',
    })
    with app.app_context():
        p = Producto.query.filter_by(nombre='Lona').one()
        assert r.status_code == 302 and r.headers['Location'].endswith(f'/inventario/categoria/{cats["B"]}')
        # 2 rollos x 50 m = 100 m; gap por defecto 6,5 cm
        assert (p.stock, p.stock_metros, p.costo, p.inversion_total, p.gap_panno_cm) == (2.0, 100.0, 40.0, 0.0, 6.5)
        assert p.fecha_vencimiento is None and p.formato == 'rollo'
        # Atributos heredados del grupo de A: '3,5' no es número -> 0
        assert p.atributos_extra == {'grosor': 0, 'laminado': True, 'color': 'azul'}
        mov = Movimiento.query.filter_by(producto_id=p.id).one()
        assert (mov.tipo, mov.cantidad, mov.cantidad_metros, mov.comentario, mov.usuario_id) == \
            ('entrada', 2.0, 100.0, 'Stock inicial', admin_user)
        # 2 < 5: aviso de stock bajo
        assert Notificacion.query.filter_by(tipo='stock_bajo').count() == 1
    assert _flashes(admin_client) == [('success', 'Producto "Lona" creado correctamente.')]


def test_crear_producto_sin_stock_no_crea_movimiento(app, admin_client, cats):
    admin_client.post('/inventario/crear', data={'nombre': 'Tinta', 'categoria_id': cats['C'],
                                                 'stock_metros': '7', 'fecha_vencimiento': '2027-01-31'})
    with app.app_context():
        p = Producto.query.filter_by(nombre='Tinta').one()
        assert (p.stock, p.stock_metros, p.fecha_vencimiento) == (0.0, 7.0, date(2027, 1, 31))
        assert p.atributos_extra is None
        assert Movimiento.query.count() == 0


def test_crear_producto_rechaza_faltantes_y_repetidos(app, admin_client, cats, producto_rollo):
    r = admin_client.post('/inventario/crear', data={'nombre': 'X'})
    assert r.status_code == 200 and 'Nombre y categoría son obligatorios.' in r.get_data(as_text=True)
    r = admin_client.post('/inventario/crear', data={'nombre': 'Vinilo prueba', 'categoria_id': cats['C']})
    assert r.status_code == 200 and 'Ya existe un producto con ese nombre.' in r.get_data(as_text=True)
    with app.app_context():
        assert Producto.query.count() == 1


# ---------------------------------------------------------------- editar

def test_editar_producto_no_toca_el_stock_en_unidades(app, admin_client, cats, producto_rollo):
    r = admin_client.post(f'/inventario/editar/{producto_rollo}', data={
        'nombre': 'Vinilo nuevo', 'categoria_id': cats['C'], 'stock': '99', 'stock_metros': '80',
        'costo': '11', 'gap_panno_cm': '', 'formato': 'hoja', 'area_por_hoja': '0.5',
    })
    assert r.status_code == 302 and r.headers['Location'].endswith(f'/inventario/producto/{producto_rollo}')
    assert _flashes(admin_client) == [('success', 'Producto "Vinilo nuevo" actualizado.')]
    with app.app_context():
        p = db.session.get(Producto, producto_rollo)
        assert (p.nombre, p.stock, p.stock_metros, p.costo, p.gap_panno_cm) == ('Vinilo nuevo', 2.0, 80.0, 11.0, 6.5)
        assert (p.formato, p.area_por_hoja, p.categoria_id, p.atributos_extra) == ('hoja', 0.5, cats['C'], None)
        # Los casilleros no enviados quedan en False; ancho y largo sin enviar, a None.
        assert (p.es_material_impresion, p.ancho_rollo, p.largo_rollo) == (False, None, None)


def test_editar_producto_sin_stock_metros_lo_conserva(app, admin_client, cats, producto_rollo):
    admin_client.post(f'/inventario/editar/{producto_rollo}', data={
        'nombre': 'Vinilo prueba', 'categoria_id': cats['B'], 'attr_grosor': '2', 'fecha_vencimiento': 'mal'})
    with app.app_context():
        p = db.session.get(Producto, producto_rollo)
        assert p.stock_metros == 100.0 and p.fecha_vencimiento is None
        assert p.atributos_extra == {'grosor': 2.0}


# ---------------------------------------------------------------- eliminar

def test_eliminar_producto_con_movimientos_u_ordenes_no_se_borra(app, admin_client, cliente, producto_rollo):
    with app.app_context():
        db.session.add(Movimiento(producto_id=producto_rollo, tipo='entrada', cantidad=1))
        db.session.commit()
    r = admin_client.post(f'/inventario/eliminar/{producto_rollo}')
    assert r.headers['Location'].endswith('/inventario/categoria/0')          # sin categoría -> 0
    assert _flashes(admin_client) == [('danger', 'No se puede eliminar un producto con movimientos.')]
    with app.app_context():
        Movimiento.query.delete()
        o = Order(date=date.today(), client_id=cliente, column='pendiente')
        db.session.add(o); db.session.flush()
        db.session.add(OrdenProducto(orden_id=o.id, producto_id=producto_rollo, cantidad_estimada=1))
        db.session.commit()
    admin_client.post(f'/inventario/eliminar/{producto_rollo}')
    assert _flashes(admin_client) == [('danger', 'No se puede eliminar un producto asociado a órdenes.')]
    with app.app_context():
        assert db.session.get(Producto, producto_rollo) is not None


def test_eliminar_producto_libre(app, admin_client, producto_rollo):
    r = admin_client.post(f'/inventario/eliminar/{producto_rollo}')
    assert r.headers['Location'].endswith('/inventario/')
    assert _flashes(admin_client) == [('success', 'Producto "Vinilo prueba" eliminado.')]
    with app.app_context():
        assert db.session.get(Producto, producto_rollo) is None


# ---------------------------------------------------------------- duplicar

def test_duplicar_producto_con_post(app, admin_client, cats, producto_rollo):
    with app.app_context():
        p = db.session.get(Producto, producto_rollo)
        p.categoria_id, p.stock_minimo, p.inversion_total, p.atributos_extra = cats['B'], 1.5, 20.0, {'grosor': 2}
        db.session.commit()
    # Con GET ya no se crea nada.
    assert admin_client.get(f'/inventario/duplicar/{producto_rollo}').status_code == 405
    r = admin_client.post(f'/inventario/duplicar/{producto_rollo}')
    assert _flashes(admin_client) == [('success', 'Producto "Vinilo prueba" duplicado correctamente.')]
    with app.app_context():
        c = Producto.query.filter_by(nombre='Copia de Vinilo prueba').one()
        assert r.headers['Location'].endswith(f'/inventario/editar/{c.id}')
        assert (c.stock, c.stock_metros, c.inversion_total) == (0, 0, 0.0)
        assert (c.costo, c.stock_minimo, c.categoria_id, c.ancho_rollo, c.largo_rollo, c.atributos_extra) == \
            (10.0, 1.5, cats['B'], 1.34, 50.0, {'grosor': 2})
        assert Movimiento.query.count() == 0


def test_duplicar_varias_veces_busca_un_nombre_libre(app, admin_client, producto_rollo):
    for _ in range(3):
        assert admin_client.post(f'/inventario/duplicar/{producto_rollo}').status_code == 302
    with app.app_context():
        assert sorted(p.nombre for p in Producto.query) == [
            'Copia de Vinilo prueba', 'Copia de Vinilo prueba (2)', 'Copia de Vinilo prueba (3)', 'Vinilo prueba']


def test_duplicar_exige_csrf(app, admin_client, producto_rollo):
    app.config['WTF_CSRF_ENABLED'] = True
    app.config['PROPAGATE_EXCEPTIONS'] = False
    r = admin_client.post(f'/inventario/duplicar/{producto_rollo}')
    assert not (r.status_code == 302 and '/inventario/editar/' in r.headers.get('Location', ''))
    with app.app_context():
        assert Producto.query.count() == 1


@pytest.mark.parametrize('pantalla', ['detalle', 'todos', 'categoria'])
def test_boton_duplicar_es_un_formulario_post_con_csrf(app, admin_client, cats, producto_rollo, pantalla):
    with app.app_context():
        db.session.get(Producto, producto_rollo).categoria_id = cats['C']
        db.session.commit()
    ruta = {'detalle': f'/inventario/producto/{producto_rollo}', 'todos': '/inventario/todos',
            'categoria': f'/inventario/categoria/{cats["C"]}'}[pantalla]
    html = admin_client.get(ruta).get_data(as_text=True)
    accion = f'action="/inventario/duplicar/{producto_rollo}"'
    assert f'href="/inventario/duplicar/{producto_rollo}"' not in html
    i = html.index(accion)
    formulario = html[html.rindex('<form', 0, i):html.index('</form>', i)]
    assert 'method="POST"' in formulario and 'name="csrf_token"' in formulario


# ---------------------------------------------------------------- detalle

def test_detalle_producto_saldos_y_m2(app, admin_client, producto_rollo):
    t0 = datetime(2026, 3, 2, 10, 0)
    with app.app_context():
        p = db.session.get(Producto, producto_rollo)
        p.stock_comprometido_metros, p.stock_comprometido = 10.0, 0.2
        for i, (tipo, cant, metros) in enumerate([
                ('entrada', 2.0, 100.0), ('consumo', 0.5, 25.0), ('reserva', 9.0, 9.0),
                ('correccion_baja', 0.2, None)]):
            db.session.add(Movimiento(producto_id=producto_rollo, tipo=tipo, cantidad=cant,
                                      cantidad_metros=metros, fecha=t0 + timedelta(hours=i)))
        db.session.commit()
    with _contexto(app) as cap:
        assert admin_client.get(f'/inventario/producto/{producto_rollo}').status_code == 200
    ctx = cap['ctx']
    # Saldo: +2 / -0,5 / la reserva no cuenta / -0,2. En metros, la corrección
    # sin metros resta su cantidad (0,2): 100 - 25 - 0,2 = 74,8.
    assert ctx['saldos_json'] == [2.0, 1.5, 1.5, 1.3]
    assert ctx['saldos_metros_json'] == [100.0, 75.0, 75.0, 74.8]
    local = lambda h: (t0 + timedelta(hours=h)).replace(tzinfo=timezone.utc).astimezone().strftime('%Y-%m-%d %H:%M')
    assert ctx['fechas_json'] == [local(0), local(1), local(2), local(3)]
    prod = ctx['producto']
    # 100 m x 1,34 = 134 m²; disponible 90 m x 1,34 = 120,6 m²
    assert (prod.disponible, prod.disponible_metros, prod.stock_m2) == (1.8, 90.0, 134.0)
    assert prod.disponible_m2 == pytest.approx(120.6)
    assert [m.tipo for m in ctx['movimientos']] == ['correccion_baja', 'reserva', 'consumo', 'entrada']
    assert ctx['merma_estimada'] is None


def test_detalle_producto_sin_movimientos_y_con_mas_de_50(app, admin_client, producto_rollo):
    with _contexto(app) as cap:
        admin_client.get(f'/inventario/producto/{producto_rollo}')
    assert cap['ctx']['saldos_json'] == [2.0] and cap['ctx']['saldos_metros_json'] == [100.0]
    with app.app_context():
        for i in range(55):
            db.session.add(Movimiento(producto_id=producto_rollo, tipo='entrada', cantidad=1.0,
                                      fecha=datetime(2026, 1, 1) + timedelta(minutes=i)))
        db.session.commit()
    with _contexto(app) as cap:
        admin_client.get(f'/inventario/producto/{producto_rollo}')
    # Se quedan los 50 últimos puntos: saldos 6..55
    assert cap['ctx']['saldos_json'] == [float(n) for n in range(6, 56)]
    assert len(cap['ctx']['movimientos']) == 50


# ---------------------------------------------------------------- panel principal

@pytest.fixture
def panel(app, cats, cliente):
    """Rollo en B (2 rollos, 100 m, 1,34 m de ancho, inversión 30, mínimo 3),
    tinta en A (5 u, inversión 20) y papel agotado en C (mínimo 4)."""
    with app.app_context():
        rollo = Producto(nombre='Rollo', categoria_id=cats['B'], es_material_impresion=True,
                         ancho_rollo=1.34, largo_rollo=50, stock=2.0, stock_metros=100.0,
                         inversion_total=30.0, stock_minimo=3.0)
        tinta = Producto(nombre='Tinta', categoria_id=cats['A'], stock=5.0, inversion_total=20.0)
        papel = Producto(nombre='Papel', categoria_id=cats['C'], stock=0.0, stock_minimo=4.0)
        db.session.add_all([rollo, tinta, papel]); db.session.flush()
        hoy = datetime.now().replace(hour=12, minute=0, second=0, microsecond=0)
        db.session.add(Movimiento(producto_id=rollo.id, tipo='entrada', cantidad=2.0,
                                  cantidad_metros=100.0, fecha=hoy - timedelta(days=5)))
        db.session.add(Movimiento(producto_id=rollo.id, tipo='consumo', cantidad=0.5,
                                  fecha=hoy - timedelta(days=2)))
        db.session.commit()
        return {'rollo': rollo.id, 'tinta': tinta.id, 'papel': papel.id, 'cliente': cliente}


def _archivos_mes(app, ids):
    with app.app_context():
        este_mes = Order(date=date.today(), client_id=ids['cliente'], column='pendiente', order_num='P-1')
        antigua = Order(date=date(2000, 1, 1), client_id=ids['cliente'], column='pendiente', order_num='P-2')
        db.session.add_all([este_mes, antigua]); db.session.flush()
        for orden, params in ((este_mes, {'area_m2': 2.0, 'merma_operativa_m2': 0.3}),
                              (este_mes, {'area_m2': 1.0, 'merma_estimada_m2': 0.2}),   # clave antigua
                              (este_mes, {'area_m2': 50.0}),                            # sin merma: no cuenta
                              (antigua, {'area_m2': 9.0, 'merma_operativa_m2': 9.0})):  # otro mes
            db.session.add(ArchivoAdjunto(orden_id=orden.id, producto_id=ids['rollo'], nombre_original='a',
                                          nombre_visible='a', parametros_etiqueta=json.dumps(params)))
        db.session.commit()


def _conteos_mes(app, ids):
    with app.app_context():
        db.session.add_all([
            ConteoSemanal(producto_id=ids['rollo'], semana='2026-W51', fecha=datetime.now(),
                          diferencia_metros=2.0, merma_imprevista_m2=0.4, merma_operativa_semana_m2=0.1),
            # Producto sin ancho: se usa 1,34 m
            ConteoSemanal(producto_id=ids['tinta'], semana='2026-W51', fecha=datetime.now(), diferencia_metros=1.0),
        ])
        db.session.commit()


def _panel(app, admin_client):
    with _contexto(app) as cap:
        assert admin_client.get('/inventario/').status_code == 200
    return cap['ctx']


def test_panel_totales_y_grafico(app, admin_client, panel, cats):
    ctx = _panel(app, admin_client)
    # Stock 2+5+0 = 7; metros 100; m² 100 x 1,34 = 134; valor 30+20 = 50.
    # Críticos: solo el rollo (2 < 3); el papel tiene stock 0 y no cuenta.
    assert (ctx['total_productos'], ctx['stock_total'], ctx['stock_metros_total'],
            ctx['stock_m2_total'], ctx['valor_total'], ctx['criticos']) == (3, 7.0, 100.0, 134.0, 50.0, 1)
    # Gráfico de 31 días: saldo inicial 7 - (2 - 0,5) = 5,5; +2 hace 5 días; -0,5 hace 2.
    assert ctx['valores_json'] == [5.5] * 25 + [7.5] * 3 + [7.0] * 3
    # m² de los últimos movimientos: 100 m x 1,34 = 134; sin metros, 0,5 x 1,34 = 0,67
    assert [round(m.cantidad_m2, 2) for m in ctx['ultimos_movimientos']] == [0.67, 134.0]
    # Categorías raíz: A suma A y B (rollo + tinta); C, el papel.
    resumen = {d['categoria'].nombre: (d['total_productos'], d['stock_total'], d['inversion_total'])
               for d in ctx['categorias_data']}
    assert resumen == {'A': (2, 7.0, 50.0), 'C': (1, 0.0, 0)}
    # Sin órdenes ni conteos: merma 0, base = stock en m²
    assert (ctx['merma_estimada_mes_m2'], ctx['merma_estimada_mes_pct'], ctx['merma_mes_origen']) == (0, 0, 'órdenes')


def test_panel_merma_del_mes_desde_ordenes(app, admin_client, panel):
    _archivos_mes(app, panel)
    ctx = _panel(app, admin_client)
    # 0,3 + 0,2 = 0,5 m² sobre 2 + 1 = 3 m² facturados -> 16,7 %
    assert (ctx['merma_estimada_mes_m2'], ctx['merma_estimada_mes_pct'], ctx['merma_mes_origen'],
            ctx['merma_operativa_ordenes_m2']) == (0.5, 16.7, 'órdenes', 0.5)


def test_panel_merma_del_mes_desde_conteos(app, admin_client, panel):
    _archivos_mes(app, panel)
    _conteos_mes(app, panel)
    ctx = _panel(app, admin_client)
    # Bruta: 2 m x 1,34 + 1 m x 1,34 = 4,02 m²; sobre 3 m² facturados = 134 %
    assert (ctx['merma_estimada_mes_m2'], ctx['merma_estimada_mes_pct'], ctx['merma_mes_origen']) == (4.02, 134.0, 'conteo')
    assert (ctx['merma_bruta_conteos_m2'], ctx['merma_imprevista_conteos_m2'], ctx['merma_operativa_ordenes_m2']) == (4.02, 0.4, 0.5)


def test_panel_merma_de_conteos_sin_area_facturada_usa_el_stock(app, admin_client, panel):
    _conteos_mes(app, panel)
    ctx = _panel(app, admin_client)
    # 4,02 m² sobre 134 m² en stock = 3 %
    assert (ctx['merma_estimada_mes_m2'], ctx['merma_estimada_mes_pct']) == (4.02, 3.0)


# ---------------------------------------------------------------- listados

def _crear_productos(app, cats):
    with app.app_context():
        db.session.add_all([
            Producto(nombre='Vinilo blanco', categoria_id=cats['B'], stock=5, stock_comprometido=4,
                     stock_metros=10, stock_comprometido_metros=4, es_material_impresion=True, ancho_rollo=1.5),
            Producto(nombre='Vinilo negro', categoria_id=cats['A'], stock=3, stock_comprometido=0, stock_metros=2),
            Producto(nombre='Papel', categoria_id=cats['C'], stock=9),
        ])
        db.session.commit()


def test_todos_productos_filtra_ordena_y_calcula(app, admin_client, cats):
    _crear_productos(app, cats)
    with _contexto(app) as cap:
        admin_client.get(f'/inventario/todos?categoria={cats["A"]}&search=vinilo&sort=disponible&order=desc&per_page=1')
    ctx = cap['ctx']
    # A incluye B. Disponible: negro 3-0 = 3, blanco 5-4 = 1. per_page mínimo 10.
    assert [p.nombre for p in ctx['productos']] == ['Vinilo negro', 'Vinilo blanco']
    assert ctx['per_page'] == 10 and ctx['total'] == 2 and ctx['total_pages'] == 1
    blanco = ctx['productos'][1]
    # Metros: 10 x 1,5 = 15 m²; comprometido 4 x 1,5 = 6; disponible 6 m x 1,5 = 9
    assert (blanco.disponible, blanco.disponible_metros, blanco.stock_metros_m2,
            blanco.comprometido_metros_m2, blanco.disponible_metros_m2) == (1, 6, 15.0, 6.0, 9.0)
    negro = ctx['productos'][0]
    assert (negro.stock_metros_m2, negro.disponible_metros_m2) == (2, 2)
    with _contexto(app) as cap:
        admin_client.get('/inventario/todos?per_page=9999')
    assert cap['ctx']['per_page'] == 500 and cap['ctx']['total'] == 3


def test_productos_por_categoria_con_subcategoria(app, admin_client, cats):
    _crear_productos(app, cats)
    with _contexto(app) as cap:
        admin_client.get(f'/inventario/categoria/{cats["A"]}?sort=stock')
    assert [p.nombre for p in cap['ctx']['productos']] == ['Vinilo negro', 'Vinilo blanco']
    assert [c.nombre for c in cap['ctx']['subcategorias']] == ['B']
    with _contexto(app) as cap:
        admin_client.get(f'/inventario/categoria/{cats["A"]}?subcategoria={cats["B"]}')
    assert [p.nombre for p in cap['ctx']['productos']] == ['Vinilo blanco']
    assert admin_client.get('/inventario/categoria/999').status_code == 404


# ---------------------------------------------------------------- API de atributos y áreas antiguas

def test_api_atributos_hereda_del_padre(admin_client, cats):
    r = admin_client.get(f'/inventario/api/atributos-por-categoria/{cats["B"]}')
    datos = r.get_json()
    assert [a['nombre'] for a in datos['atributos']] == ['laminado', 'grosor', 'color']    # por orden
    assert datos['atributos'][2]['opciones'] == ['rojo', 'azul'] and datos['atributos'][0]['opciones'] == []
    assert {k: v for k, v in datos.items() if k != 'atributos'} == {
        'es_material_impresion': True, 'es_consumible': False, 'grupo_origen': 'GA', 'grupo_categoria': 'A'}
    datos = admin_client.get(f'/inventario/api/atributos-por-categoria/{cats["C"]}').get_json()
    assert datos['atributos'] == [] and datos['grupo_origen'] is None and datos['grupo_categoria'] is None


def test_productos_por_area_redirige(app, admin_client, cats):
    with app.app_context():
        igual = Area(nombre='C'); otra = Area(nombre='Taller'); vacia = Area(nombre='Vacía')
        db.session.add_all([igual, otra, vacia]); db.session.flush()
        db.session.add(Producto(nombre='P', categoria_id=cats['B'], area_id=otra.id))
        db.session.commit()
        ids = (igual.id, otra.id, vacia.id)
    assert admin_client.get(f'/inventario/area/{ids[0]}').headers['Location'].endswith(f'/inventario/categoria/{cats["C"]}')
    assert admin_client.get(f'/inventario/area/{ids[1]}').headers['Location'].endswith(f'/inventario/categoria/{cats["B"]}')
    r = admin_client.get(f'/inventario/area/{ids[2]}')
    assert r.headers['Location'].endswith('/inventario/')
    assert _flashes(admin_client) == [('warning', 'No se encontró una categoría equivalente para esta área.')]

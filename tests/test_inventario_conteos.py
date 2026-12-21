"""Conteos semanales: crear, editar, eliminar, eliminar semana, listado y reporte.

Fijan el comportamiento actual antes de pasar estas rutas a routes_conteos.py
(etapa 2c). Cifras calculadas a mano con un rollo de 50 m y 1,34 m de ancho.
"""
import json
from datetime import date, datetime

import pytest

from app import db
from app.models import ArchivoAdjunto, ConteoSemanal, Movimiento, Order, Producto
from tests.test_inventario_productos import _contexto

W10 = '2026-W10'     # lunes 2 a domingo 8 de marzo de 2026
PAÑO = {'n': 1, 'area': 1.0, 'filas': 1, 'aire_mm': 10, 'gap_efectivo_mm': 40, 'sobrante_mm': 0}


def _flashes(client):
    """Mensajes flash pendientes (sin el de bienvenida del login); los vacía."""
    with client.session_transaction() as s:
        return [m for m in s.pop('_flashes', []) if not m[1].startswith('Bienvenido')]


def _p(app, pid):
    with app.app_context():
        p = db.session.get(Producto, pid)
        return (p.stock, p.stock_metros)


def _movs(app, pid):
    with app.app_context():
        return [(m.tipo, m.cantidad, m.cantidad_metros, m.comentario, m.tipo_ajuste)
                for m in Movimiento.query.filter_by(producto_id=pid).order_by(Movimiento.id)]


def _conteos(app):
    with app.app_context():
        return ConteoSemanal.query.order_by(ConteoSemanal.id).all()


@pytest.fixture
def merma_semana(app, cliente, producto_rollo):
    """1 m² de merma operativa en una orden del martes 3 de marzo (W10)."""
    with app.app_context():
        o = Order(date=date(2026, 3, 3), client_id=cliente, column='pendiente', order_num='S-1')
        db.session.add(o); db.session.flush()
        db.session.add(ArchivoAdjunto(orden_id=o.id, producto_id=producto_rollo, nombre_original='a',
                                      nombre_visible='a', parametros_etiqueta=json.dumps({'merma_operativa_m2': 1.0})))
        db.session.commit()


@pytest.fixture
def tinta(app):
    with app.app_context():
        p = Producto(nombre='Tinta cian', stock=10.0, stock_metros=0.0, es_consumible=True)
        db.session.add(p); db.session.commit()
        return p.id


def _nuevo(client, pid, fisico, fecha='2026-03-04', comentario=''):
    return client.post('/inventario/conteos-semanales/nuevo', data={
        'producto_id': pid, 'stock_fisico_unidades': fisico, 'fecha': fecha, 'comentario': comentario})


# ---------------------------------------------------------------- nuevo conteo

def test_nuevo_conteo_de_rollo(app, admin_client, admin_user, producto_rollo, merma_semana):
    r = _nuevo(admin_client, producto_rollo, '1.5')
    assert r.headers['Location'].endswith(f'/inventario/conteos-semanales/reporte?semana={W10}')
    assert _flashes(admin_client) == [('success', f'Conteo registrado para la semana {W10}.')]
    (c,) = _conteos(app)
    # Sistema 2 rollos / 100 m; físico 1,5 rollos = 75 m. Diferencia 0,5 u, 25 m,
    # 25 x 1,34 = 33,5 m². Operativa de la semana 1 m² -> imprevista 32,5 m²
    # = 32,5 / 1,34 m lineales.
    assert (c.semana, c.fecha, c.usuario_id) == (W10, datetime(2026, 3, 4), admin_user)
    assert (c.stock_sistema_unidades, c.stock_sistema_metros, c.stock_fisico_unidades, c.stock_fisico_metros) == (2.0, 100.0, 1.5, 75.0)
    assert (c.diferencia_unidades, c.diferencia_metros, c.merma_operativa_semana_m2) == (0.5, 25.0, 1.0)
    assert c.merma_imprevista_m2 == pytest.approx(32.5)
    assert c.merma_imprevista_metros == pytest.approx(32.5 / 1.34)
    assert _p(app, producto_rollo) == (1.5, 75.0)
    assert _movs(app, producto_rollo) == [('merma', 0.5, 25.0, f'Conteo semanal {W10}: ajuste por conteo', 'conteo')]


def test_nuevo_conteo_de_unidades_con_sobrante(app, admin_client, tinta):
    _nuevo(admin_client, tinta, '12', comentario='caja nueva')
    (c,) = _conteos(app)
    # Sin largo de rollo: todo en unidades, sin metros ni m².
    assert (c.diferencia_unidades, c.stock_fisico_metros, c.diferencia_metros, c.merma_imprevista_m2) == (-2.0, 0.0, 0.0, 0.0)
    assert _p(app, tinta) == (12.0, 0.0)
    assert _movs(app, tinta) == [('sobrante', 2.0, None, f'Conteo semanal {W10}: caja nueva', 'conteo')]


def test_nuevo_conteo_casi_igual_no_mueve_stock(app, admin_client, producto_rollo):
    _nuevo(admin_client, producto_rollo, '2.0005')       # diferencia 0,0005 < 0,001
    assert len(_conteos(app)) == 1
    assert _p(app, producto_rollo) == (2.0, 100.0) and _movs(app, producto_rollo) == []


@pytest.mark.parametrize('datos, mensaje', [
    ({'producto_id': '1'}, 'Datos inválidos. Verifica producto y unidades.'),
    ({'producto_id': '1', 'stock_fisico_unidades': '-1'}, 'Datos inválidos. Verifica producto y unidades.'),
    ({'producto_id': '999', 'stock_fisico_unidades': '1'}, 'Producto no encontrado.'),
])
def test_nuevo_conteo_datos_malos(app, admin_client, producto_rollo, datos, mensaje):
    r = admin_client.post('/inventario/conteos-semanales/nuevo', data=datos)
    assert r.headers['Location'].endswith('/inventario/conteos-semanales/nuevo')
    assert _flashes(admin_client) == [('danger', mensaje)]
    assert _conteos(app) == []


# ---------------------------------------------------------------- editar

def test_editar_conteo_revierte_y_vuelve_a_ajustar(app, admin_client, producto_rollo, merma_semana):
    _nuevo(admin_client, producto_rollo, '1.5')
    cid = _conteos(app)[0].id
    r = admin_client.post(f'/inventario/conteos-semanales/editar/{cid}', data={
        'stock_fisico_unidades': '1', 'fecha': '2026-03-05', 'comentario': 'recuento'})
    assert r.headers['Location'].endswith(f'/inventario/conteos-semanales/reporte?semana={W10}')
    _flashes(admin_client)
    (c,) = _conteos(app)
    # Se revierte (2 / 100 m) y se ajusta otra vez: físico 1 rollo = 50 m;
    # diferencia 1 u, 50 m, 67 m²; imprevista 67 - 1 = 66 m².
    assert (c.stock_fisico_unidades, c.diferencia_unidades, c.diferencia_metros, c.fecha) == (1.0, 1.0, 50.0, datetime(2026, 3, 5))
    assert c.merma_imprevista_m2 == pytest.approx(66.0) and c.comentario == 'recuento'
    assert _p(app, producto_rollo) == (1.0, 50.0)
    assert _movs(app, producto_rollo) == [('merma', 1.0, 50.0, f'Conteo semanal {W10}: recuento', 'conteo')]


def test_editar_conteo_al_valor_del_sistema(app, admin_client, producto_rollo):
    _nuevo(admin_client, producto_rollo, '1.5')
    cid = _conteos(app)[0].id
    admin_client.post(f'/inventario/conteos-semanales/editar/{cid}', data={'stock_fisico_unidades': '2'})
    assert _p(app, producto_rollo) == (2.0, 100.0) and _movs(app, producto_rollo) == []
    assert _conteos(app)[0].diferencia_unidades == 0.0


def test_editar_conteo_invalido_no_cambia_nada(app, admin_client, producto_rollo):
    _nuevo(admin_client, producto_rollo, '1.5')
    cid = _conteos(app)[0].id
    _flashes(admin_client)
    r = admin_client.post(f'/inventario/conteos-semanales/editar/{cid}', data={'stock_fisico_unidades': '-3'})
    assert r.headers['Location'].endswith(f'/inventario/conteos-semanales/editar/{cid}')
    assert _flashes(admin_client) == [('danger', 'Stock físico inválido.')]
    assert _p(app, producto_rollo) == (1.5, 75.0) and len(_movs(app, producto_rollo)) == 1


# ---------------------------------------------------------------- eliminar

def test_url_de_eliminar_conteo_la_atiende_eliminar_conteo(app):
    # La URL la atiende eliminar_conteo; la ruta duplicada eliminar_conteo_admin
    # (nunca se ejecutaba) ya no existe.
    ruta = '/inventario/conteos-semanales/eliminar/7'
    assert app.url_map.bind('localhost').match(ruta, method='POST')[0] == 'inventario.eliminar_conteo'
    assert 'inventario.eliminar_conteo_admin' not in app.view_functions
    assert [r.endpoint for r in app.url_map.iter_rules()
            if r.rule == '/inventario/conteos-semanales/eliminar/<int:conteo_id>'] == ['inventario.eliminar_conteo']


def test_eliminar_conteo_revierte_el_stock(app, admin_client, producto_rollo):
    _nuevo(admin_client, producto_rollo, '1.5')
    cid = _conteos(app)[0].id
    _flashes(admin_client)
    r = admin_client.post(f'/inventario/conteos-semanales/eliminar/{cid}')
    # Responde eliminar_conteo, que redirige al reporte.
    assert r.headers['Location'].endswith(f'/inventario/conteos-semanales/reporte?semana={W10}')
    assert _flashes(admin_client) == [('success', 'Conteo eliminado y stock revertido.')]
    assert _conteos(app) == [] and _movs(app, producto_rollo) == []
    assert _p(app, producto_rollo) == (2.0, 100.0)


def test_eliminar_el_primero_de_dos_conteos_borra_solo_su_movimiento(app, admin_client, producto_rollo):
    # Dos conteos del mismo producto en la misma semana: al borrar el primero
    # se borra su movimiento, no el del segundo.
    _nuevo(admin_client, producto_rollo, '1.5', comentario='primero')   # 2 -> 1,5
    _nuevo(admin_client, producto_rollo, '1', comentario='segundo')     # 1,5 -> 1
    primero = _conteos(app)[0].id
    admin_client.post(f'/inventario/conteos-semanales/eliminar/{primero}')
    # Revierte la diferencia del primero (0,5 u, 25 m): 1 -> 1,5 y 50 -> 75 m.
    assert _p(app, producto_rollo) == (1.5, 75.0)
    assert _movs(app, producto_rollo) == [('merma', 0.5, 25.0, f'Conteo semanal {W10}: segundo', 'conteo')]
    assert [c.comentario for c in _conteos(app)] == ['segundo']


def test_editar_el_primero_de_dos_conteos_cambia_solo_su_movimiento(app, admin_client, producto_rollo):
    _nuevo(admin_client, producto_rollo, '1.5', comentario='primero')   # 2 -> 1,5 (merma 0,5)
    _nuevo(admin_client, producto_rollo, '1', comentario='segundo')     # 1,5 -> 1 (merma 0,5)
    primero = _conteos(app)[0].id
    admin_client.post(f'/inventario/conteos-semanales/editar/{primero}',
                      data={'stock_fisico_unidades': '1.8', 'comentario': 'primero bis'})
    # Se revierte el del primero (1 + 0,5 = 1,5) y se ajusta otra vez con su
    # stock de sistema (2): diferencia 0,2 u y 10 m; el stock queda en 1,8.
    assert [m[3] for m in _movs(app, producto_rollo)] == [f'Conteo semanal {W10}: segundo',
                                                          f'Conteo semanal {W10}: primero bis']
    tipo, cantidad, metros = _movs(app, producto_rollo)[1][:3]
    assert (tipo, cantidad, metros) == ('merma', pytest.approx(0.2), pytest.approx(10.0))
    assert _p(app, producto_rollo) == (1.8, 90.0)


def test_conteo_sin_diferencia_no_revierte_otro_movimiento(app, admin_client, producto_rollo):
    _nuevo(admin_client, producto_rollo, '1.5', comentario='con diferencia')   # 2 -> 1,5
    _nuevo(admin_client, producto_rollo, '1.5')                               # igual: sin movimiento
    sin_dif = _conteos(app)[1].id
    admin_client.post(f'/inventario/conteos-semanales/eliminar/{sin_dif}')
    assert _p(app, producto_rollo) == (1.5, 75.0)
    assert len(_movs(app, producto_rollo)) == 1


def test_eliminar_semana(app, admin_client, producto_rollo, tinta):
    _nuevo(admin_client, producto_rollo, '1.5')
    _nuevo(admin_client, producto_rollo, '1', comentario='otro')     # mismo producto y semana
    _nuevo(admin_client, tinta, '7')
    _nuevo(admin_client, tinta, '6', fecha='2026-03-10')      # W11: no se toca
    _flashes(admin_client)
    r = admin_client.post(f'/inventario/conteos-semanales/eliminar-semana/{W10}')
    assert r.headers['Location'].endswith('/inventario/conteos-semanales')
    assert _flashes(admin_client) == [
        ('success', f'Todos los conteos de la semana {W10} han sido eliminados y el stock revertido.')]
    assert [c.semana for c in _conteos(app)] == ['2026-W11']
    assert _p(app, producto_rollo) == (2.0, 100.0) and _movs(app, producto_rollo) == []
    # Tinta: 10 -> 7 (W10) -> 6 (W11); al revertir W10 se suman 3: 9.
    assert _p(app, tinta) == (9.0, 0.0)
    assert _movs(app, tinta) == [('merma', 1.0, None, 'Conteo semanal 2026-W11: ajuste por conteo', 'conteo')]


# ---------------------------------------------------------------- listado y reporte

@pytest.fixture
def semana_completa(app, cliente, producto_rollo, tinta):
    """W10 con dos rollos y dos tintas contados, órdenes con merma y una W11."""
    with app.app_context():
        rollo2 = Producto(nombre='Rollo sin ancho', largo_rollo=30.0)        # ancho por defecto 1,34
        tinta2 = Producto(nombre='Tinta negra', es_consumible=True)
        db.session.add_all([rollo2, tinta2]); db.session.flush()
        conteos = [
            (producto_rollo, W10, datetime(2026, 3, 4), dict(diferencia_unidades=0.5, diferencia_metros=25.0,
                                                             merma_operativa_semana_m2=1.0, merma_imprevista_m2=32.5)),
            (rollo2.id, W10, datetime(2026, 3, 5), dict(diferencia_unidades=0.3, diferencia_metros=10.0,
                                                        merma_operativa_semana_m2=0.5, merma_imprevista_m2=2.0)),
            (tinta, W10, datetime(2026, 3, 6), dict(diferencia_unidades=2.0)),
            (tinta2.id, W10, datetime(2026, 3, 7), dict(diferencia_unidades=-3.0)),
            (tinta, '2026-W11', datetime(2026, 3, 10), dict(diferencia_unidades=1.0, merma_imprevista_m2=0.7)),
        ]
        for pid, semana, fecha, campos in conteos:
            db.session.add(ConteoSemanal(producto_id=pid, semana=semana, fecha=fecha, **campos))
        o1 = Order(date=date(2026, 3, 3), client_id=cliente, column='pendiente', order_num='S-1')
        o2 = Order(date=date(2026, 3, 8), client_id=cliente, column='pendiente', order_num=None)
        fuera = Order(date=date(2026, 3, 9), client_id=cliente, column='pendiente', order_num='S-9')
        db.session.add_all([o1, o2, fuera]); db.session.flush()
        lineas = [
            (o1, 'L1', {'area_m2': 2.0, 'material_consumido_m2': 2.6, 'merma_operativa_m2': 0.6,
                        'merma_operativa_pct': 30, 'ancho': 100, 'alto': 200, 'n_paños': 2, 'filas': 1,
                        'columnas': 2, 'largo_total_m': 2.1, 'gap_usado_cm': 5, 'desglose_paños': [PAÑO]}),
            (o1, 'L2', {'area_m2': 1.0, 'material_consumido_m2': 1.4, 'merma_operativa_m2': 0.4}),
            (o1, 'L3', {'area_m2': 9.0, 'merma_estimada_m2': 9.0}),     # clave antigua: también cuenta
            (o2, 'L4', {'area_m2': 3.0, 'material_consumido_m2': 4.5, 'merma_operativa_m2': 1.5}),
            (fuera, 'L5', {'area_m2': 9.0, 'merma_operativa_m2': 9.0}),  # lunes de la semana siguiente
        ]
        for orden, nombre, params in lineas:
            db.session.add(ArchivoAdjunto(orden_id=orden.id, producto_id=producto_rollo, nombre_original=nombre,
                                          nombre_visible=nombre, parametros_etiqueta=json.dumps(params)))
        db.session.commit()
        return {'o1': o1.id, 'o2': o2.id, 'rollo2': rollo2.id}


def test_listar_conteos_resumen_por_semana(app, admin_client, semana_completa, tinta):
    with _contexto(app) as cap:
        admin_client.get('/inventario/conteos-semanales')
    ctx = cap['ctx']
    assert [(s['semana'], s['total_conteos'], s['total_merma_imprevista_m2'], s['total_merma_operativa_m2'])
            for s in ctx['semanas_lista']] == [('2026-W11', 1, 0.7, 0.0), (W10, 4, 34.5, 1.5)]
    # fecha_primera es la del conteo más reciente de la semana (orden por fecha desc)
    assert ctx['semanas_lista'][1]['fecha_primera'] == datetime(2026, 3, 7)
    assert [p.nombre for p in ctx['productos']] == ['Tinta cian', 'Tinta negra']    # solo consumibles
    with _contexto(app) as cap:
        admin_client.get(f'/inventario/conteos-semanales?semana={W10}&producto_id={tinta}')
    assert [c.diferencia_unidades for c in cap['ctx']['conteos']] == [2.0]


def _reporte(app, client, semana):
    with _contexto(app) as cap:
        assert client.get(f'/inventario/conteos-semanales/reporte?semana={semana}').status_code == 200
    return cap['ctx']


def test_reporte_conteos_totales(app, admin_client, semana_completa, producto_rollo, tinta):
    ctx = _reporte(app, admin_client, W10)
    assert ctx['semana_natural'] == 'Semana del 2 al 8 de marzo de 2026'
    # Rollos: 25 m x 1,34 = 33,5 m² y 10 m x 1,34 (sin ancho) = 13,4 m² -> 46,9.
    # Operativa 1 + 0,5 = 1,5; imprevista 32,5 + 2 = 34,5.
    assert (ctx['total_diferencia_m2'], ctx['total_merma_operativa_m2'], ctx['total_merma_imprevista_m2']) == (46.9, 1.5, 34.5)
    # Tintas: falta 2 (sistema > físico) y sobran 3.
    assert (ctx['total_faltante_unidades'], ctx['total_sobrante_unidades']) == (2.0, 3.0)
    assert (ctx['tiene_rollos'], ctx['tiene_tintas'], ctx['total_conteos_rollos'], ctx['total_conteos_tintas']) == (True, True, 2, 2)
    pp = ctx['por_producto']
    assert pp[producto_rollo]['total_diferencia_m2'] == pytest.approx(33.5)
    assert pp[semana_completa['rollo2']]['total_diferencia_m2'] == pytest.approx(13.4)
    assert pp[tinta]['total_diferencia_m2'] == 0.0
    assert ctx['semanas_disponibles'] == ['2026-W11', W10]


def test_reporte_conteos_merma_por_orden_y_linea(app, admin_client, semana_completa):
    ordenes = _reporte(app, admin_client, W10)['ordenes_lista']
    # Ordenadas por merma: S-1 suma 0,6 + 0,4 + 9 (clave antigua) = 10 y va
    # primero; área 2 + 1 + 9 = 12; material 2,6 + 1,4 = 4. La otra, 1,5.
    assert [(o['orden_num'], o['total_area_m2'], o['total_material_m2'], o['total_merma_m2'], o['cliente'])
            for o in ordenes] == [('S-1', 12.0, 4.0, 10.0, 'Cliente de prueba'),
                                  ('Sin número', 3.0, 4.5, 1.5, 'Cliente de prueba')]
    l1, l2, l3 = ordenes[0]['lineas']
    assert (l3['nombre'], l3['merma_m2'], l3['area_m2']) == ('L3', 9.0, 9.0)
    assert l1 == {'nombre': 'L1', 'producto': 'Vinilo prueba', 'area_m2': 2.0, 'material_m2': 2.6, 'merma_m2': 0.6,
                  'merma_pct': 30.0, 'ancho_cm': 100, 'alto_cm': 200, 'n_paños': 2, 'filas': 1, 'columnas': 2,
                  'largo_total_m': 2.1, 'gap_usado_cm': 5, 'desglose_paños': [PAÑO]}
    # Valores por defecto cuando faltan en los parámetros
    assert (l2['merma_pct'], l2['ancho_cm'], l2['alto_cm'], l2['n_paños'], l2['filas'], l2['gap_usado_cm'],
            l2['desglose_paños']) == (0.0, '—', '—', 1, 0, 6.5, [])


def test_reporte_sin_rollos_no_busca_ordenes(app, admin_client, semana_completa):
    ctx = _reporte(app, admin_client, '2026-W11')
    assert ctx['ordenes_lista'] == [] and ctx['tiene_rollos'] is False
    assert ctx['total_faltante_unidades'] == 1.0


@pytest.mark.parametrize('semana, texto', [
    ('2026-W05', 'Semana del 26 de enero al 1 de febrero de 2026'),
    ('2026-W53', 'Semana del 28 de diciembre de 2026 al 3 de enero de 2027'),
    ('semana-mal', 'semana-mal'),
])
def test_reporte_nombre_de_la_semana(app, admin_client, semana, texto):
    assert _reporte(app, admin_client, semana)['semana_natural'] == texto

"""Movimientos de inventario: entrada (compra), salida (consumo de una orden) y ajuste."""
from datetime import date

from flask_login import login_user

from app import db
from app.models import Movimiento, Order, OrdenProducto, Producto, User
from tests.conftest import ADMIN


def test_entrada_por_compra_suma_stock(app, admin_client, producto_rollo):
    r = admin_client.post('/inventario/comprar', data={
        'producto_id': producto_rollo, 'cantidad': '1', 'costo': '12', 'comentario': 'Compra test',
    })
    assert r.status_code == 302
    with app.app_context():
        p = db.session.get(Producto, producto_rollo)
        assert p.stock == 3.0
        assert p.stock_metros == 150.0       # 1 rollo x 50 m
        assert p.costo == 12.0
        mov = db.session.query(Movimiento).filter_by(producto_id=producto_rollo, tipo='entrada').one()
        assert mov.cantidad == 1.0 and mov.costo_total == 12.0


def test_salida_por_consumo_de_orden_resta_stock(app, cliente, producto_rollo):
    from app.modulos.ordenes import consumir_materiales
    with app.app_context():
        o = Order(date=date.today(), client_id=cliente, column='produccion', order_num='T-CONS')
        db.session.add(o)
        db.session.flush()
        db.session.add(OrdenProducto(orden_id=o.id, producto_id=producto_rollo, cantidad_estimada=25.0))
        p = db.session.get(Producto, producto_rollo)
        p.stock_comprometido_metros = 25.0
        p.stock_comprometido = 0.5
        db.session.commit()
        order_id = o.id

    with app.test_request_context():
        login_user(db.session.query(User).filter_by(username=ADMIN[0]).one())
        ok, msg = consumir_materiales(order_id)
        assert ok, msg

    with app.app_context():
        p = db.session.get(Producto, producto_rollo)
        assert p.stock_metros == 75.0               # 100 - 25 m
        assert p.stock == 1.5                       # 25 m = 0,5 rollos
        assert p.stock_comprometido_metros == 0.0
        mov = db.session.query(Movimiento).filter_by(orden_id=order_id, tipo='consumo').one()
        assert mov.cantidad_metros == 25.0


def test_salida_sin_stock_suficiente_no_descuenta(app, cliente, producto_rollo):
    from app.modulos.ordenes import consumir_materiales
    with app.app_context():
        o = Order(date=date.today(), client_id=cliente, column='produccion')
        db.session.add(o)
        db.session.flush()
        db.session.add(OrdenProducto(orden_id=o.id, producto_id=producto_rollo, cantidad_estimada=500.0))
        db.session.commit()
        order_id = o.id
    with app.test_request_context():
        ok, _ = consumir_materiales(order_id)
        assert not ok
    with app.app_context():
        assert db.session.get(Producto, producto_rollo).stock_metros == 100.0


def test_ajuste_a_la_baja_registra_correccion(app, admin_client, producto_rollo):
    r = admin_client.post('/inventario/ajustar', data={'producto_id': producto_rollo, 'stock_real': '1'})
    assert r.status_code == 302
    with app.app_context():
        p = db.session.get(Producto, producto_rollo)
        assert p.stock == 1.0
        assert p.stock_metros == 50.0
        mov = db.session.query(Movimiento).filter_by(producto_id=producto_rollo).one()
        assert mov.tipo == 'correccion_baja' and mov.cantidad == 1.0

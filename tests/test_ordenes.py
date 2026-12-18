"""Órdenes: alta con una línea de producto y PDF."""
from datetime import date

from app import db
from app.models import ArchivoAdjunto, Movimiento, Order, OrdenProducto, Producto


def _datos_orden(cliente, producto, proyecto_linea, **extra):
    datos = {
        'order_num': 'T-0001',
        'date': date.today().isoformat(),
        'client_id': str(cliente),
        'solicitado': 'Prueba',
        'tipo_proyecto': 'produccion',
        'priority': 'normal',
        'descripcion': 'Orden de prueba',
        'nombres_visibles[]': ['Etiqueta redonda'],
        'productos_ids[]': [str(producto)],
        'cantidades[]': ['100'],
        'unidades[]': ['unidades'],
        'proyecto_linea[]': [proyecto_linea],
    }
    datos.update(extra)
    return datos


def test_crear_orden_con_linea_de_etiquetas_reserva_material(app, admin_client, cliente, producto_rollo):
    r = admin_client.post('/ordenes/crear', data=_datos_orden(
        cliente, producto_rollo, 'etiquetas',
        **{'ancho_etiqueta[]': ['5'], 'alto_etiqueta[]': ['5'], 'precio_etiqueta[]': ['10']},
    ))
    assert r.status_code == 302, r.get_data(as_text=True)[:500]
    with app.app_context():
        o = db.session.query(Order).filter_by(order_num='T-0001').one()
        assert o.client_id == cliente
        assert o.column == 'pendiente'
        lineas = db.session.query(ArchivoAdjunto).filter_by(orden_id=o.id).all()
        assert len(lineas) == 1 and lineas[0].producto_id == producto_rollo
        assert db.session.query(OrdenProducto).filter_by(orden_id=o.id).count() == 1
        assert db.session.query(Movimiento).filter_by(orden_id=o.id, tipo='reserva').count() == 1
        p = db.session.get(Producto, producto_rollo)
        assert p.stock_comprometido_metros > 0
        assert p.stock_metros == 100.0  # reservar no descuenta stock


def test_crear_orden_con_linea_simple(app, admin_client, cliente, producto_rollo):
    r = admin_client.post('/ordenes/crear', data=_datos_orden(cliente, producto_rollo, 'otros'))
    assert r.status_code == 302
    with app.app_context():
        o = db.session.query(Order).filter_by(order_num='T-0001').one()
        assert db.session.query(ArchivoAdjunto).filter_by(orden_id=o.id).count() == 1


def test_crear_orden_sin_cliente_no_guarda(app, admin_client, producto_rollo):
    datos = _datos_orden('', producto_rollo, 'otros')
    datos['client_id'] = ''
    r = admin_client.post('/ordenes/crear', data=datos)
    assert r.status_code == 200
    with app.app_context():
        assert db.session.query(Order).count() == 0


def test_pdf_de_la_orden(app, admin_client, cliente, producto_rollo):
    admin_client.post('/ordenes/crear', data=_datos_orden(cliente, producto_rollo, 'otros'))
    with app.app_context():
        order_id = db.session.query(Order).filter_by(order_num='T-0001').one().id
    r = admin_client.get(f'/ordenes/pdf/{order_id}')
    assert r.status_code == 200
    assert r.mimetype == 'application/pdf'
    assert r.data[:4] == b'%PDF'

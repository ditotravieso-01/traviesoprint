"""Descuento de material al mover órdenes en el tablero y al editarlas después de imprimir."""
from datetime import date

import pytest

from app import db
from app.models import ArchivoAdjunto, Movimiento, Order, OrdenProducto, Producto


@pytest.fixture
def orden(app, admin_client, cliente, producto_rollo):
    """Orden mixta con entrada y una línea de etiquetas reservada."""
    r = admin_client.post('/ordenes/crear', data=_form(cliente, **_linea_nueva(producto_rollo, '1000')))
    assert r.status_code == 302
    with app.app_context():
        o = db.session.query(Order).one()
        o.entrada_ok = True
        db.session.commit()
        return o.id


def _form(cliente, **extra):
    return {'order_num': 'T-1', 'date': date.today().isoformat(), 'client_id': str(cliente),
            'solicitado': 'x', 'tipo_proyecto': 'mixto', 'priority': 'normal', 'descripcion': 'x', **extra}


def _linea_nueva(producto, cantidad):
    return {'nombres_visibles[]': ['Etiqueta'], 'productos_ids[]': [str(producto)], 'cantidades[]': [cantidad],
            'unidades[]': ['unidades'], 'proyecto_linea[]': ['etiquetas'], 'ancho_etiqueta[]': ['5'],
            'alto_etiqueta[]': ['5'], 'precio_etiqueta[]': ['10']}


def _linea_existente(app, archivo_id, **cambios):
    """Campos que envía el formulario para una línea ya guardada, sin cambios salvo los indicados."""
    with app.app_context():
        a = db.session.get(ArchivoAdjunto, archivo_id)
        p = a.get_parametros_etiqueta()
        datos = {f'nombre_visible_{a.id}': a.nombre_visible, f'cantidad_{a.id}': str(a.cantidad),
                 f'unidad_{a.id}': a.unidad, f'producto_{a.id}': str(a.producto_id),
                 f'ancho_etiqueta_edit_{a.id}': str(p['ancho']), f'alto_etiqueta_edit_{a.id}': str(p['alto'])}
        for campo, defecto in (('mesa', False), ('girar', False), ('auto_girar', True), ('centrar', True)):
            if p.get(campo, defecto):
                datos[f'{campo}_etiqueta_edit_{a.id}'] = '1'
        datos['precio_etiqueta_edit[]'] = [str(p['precio'])]
    datos.update({f'{k}_{archivo_id}': v for k, v in cambios.items()})
    return datos


def _mover(client, orden, *columnas):
    for c in columnas:
        r = client.post(f'/workflow/mover/{orden}', json={'columna': c})
        assert r.status_code == 200, r.get_json()


def _editar(client, orden, cliente, **extra):
    r = client.post(f'/ordenes/editar/{orden}', data=_form(cliente, **extra))
    assert r.status_code == 302, r.get_data(as_text=True)[:500]


def _comprobar(app, producto, orden, consumido):
    """El stock debe coincidir con las líneas actuales: todo descontado o todo reservado."""
    with app.app_context():
        p = db.session.get(Producto, producto)
        metros = sum(i.cantidad_estimada for i in db.session.query(OrdenProducto).filter_by(orden_id=orden))
        assert metros > 0
        assert p.stock_metros == pytest.approx(100 - (metros if consumido else 0))
        assert p.stock == pytest.approx(p.stock_metros / 50)
        assert p.stock_comprometido_metros == pytest.approx(0 if consumido else metros)
        return metros


def test_volver_antes_de_imprimir_repone_y_al_avanzar_descuenta(app, admin_client, orden, producto_rollo):
    _comprobar(app, producto_rollo, orden, False)
    _mover(admin_client, orden, 'impreso-corte')
    _comprobar(app, producto_rollo, orden, True)
    _mover(admin_client, orden, 'imprimir-hoy')
    _comprobar(app, producto_rollo, orden, False)
    _mover(admin_client, orden, 'impreso-corte')
    _comprobar(app, producto_rollo, orden, True)


@pytest.mark.parametrize('atras', ['impreso-corte', 'produccion'])
def test_retroceder_despues_de_imprimir_no_pierde_el_descuento(app, admin_client, orden, producto_rollo, atras):
    _mover(admin_client, orden, 'impreso-corte', 'listo', atras)
    _comprobar(app, producto_rollo, orden, True)
    _mover(admin_client, orden, 'listo', 'entregados')
    _comprobar(app, producto_rollo, orden, True)
    with app.app_context():
        assert db.session.query(Movimiento).filter_by(tipo='consumo').count() == 1


@pytest.mark.parametrize('destino', ['produccion', 'listo', 'entregados'])
def test_saltar_impreso_corte_tambien_descuenta(app, admin_client, orden, producto_rollo, destino):
    _mover(admin_client, orden, destino)
    _comprobar(app, producto_rollo, orden, True)


def test_sin_stock_no_se_mueve_ni_descuenta(app, admin_client, orden, producto_rollo):
    with app.app_context():
        db.session.get(Producto, producto_rollo).stock_metros = 0.01
        db.session.commit()
    r = admin_client.post(f'/workflow/mover/{orden}', json={'columna': 'listo'})
    assert r.status_code == 400
    with app.app_context():
        assert db.session.get(Order, orden).column == 'pendiente'
        assert db.session.get(Producto, producto_rollo).stock_metros == 0.01


def test_linea_anadida_despues_de_imprimir_se_descuenta(app, admin_client, orden, cliente, producto_rollo):
    _mover(admin_client, orden, 'impreso-corte')
    antes = _comprobar(app, producto_rollo, orden, True)
    _editar(admin_client, orden, cliente, **_linea_nueva(producto_rollo, '3000'))
    assert _comprobar(app, producto_rollo, orden, True) > antes


def test_editar_lineas_despues_de_imprimir_ajusta_el_stock(app, admin_client, orden, cliente, producto_rollo):
    """Dos líneas del mismo producto: se cambia la segunda y luego se elimina."""
    _editar(admin_client, orden, cliente, **_linea_nueva(producto_rollo, '3000'))
    _mover(admin_client, orden, 'impreso-corte')
    total = _comprobar(app, producto_rollo, orden, True)
    with app.app_context():
        primera, segunda = [a.id for a in db.session.query(ArchivoAdjunto).order_by(ArchivoAdjunto.id)]
        item_primera = db.session.query(OrdenProducto).order_by(OrdenProducto.id).first().cantidad_estimada

    # Solo cambia el nombre: el stock no se mueve.
    _editar(admin_client, orden, cliente, **{'archivo_ids[]': [str(segunda)]},
            **_linea_existente(app, segunda, nombre_visible='Otro nombre'))
    assert _comprobar(app, producto_rollo, orden, True) == total
    with app.app_context():
        assert db.session.query(Movimiento).filter_by(tipo='reposicion').count() == 0

    _editar(admin_client, orden, cliente, **{'archivo_ids[]': [str(segunda)]},
            **_linea_existente(app, segunda, cantidad='6000'))
    assert _comprobar(app, producto_rollo, orden, True) > total

    _editar(admin_client, orden, cliente, **{'eliminar_archivos[]': [str(segunda)]})
    assert _comprobar(app, producto_rollo, orden, True) == pytest.approx(item_primera)


def test_editar_antes_de_imprimir_solo_cambia_la_reserva(app, admin_client, orden, cliente, producto_rollo):
    _editar(admin_client, orden, cliente, **_linea_nueva(producto_rollo, '3000'))
    _comprobar(app, producto_rollo, orden, False)
    with app.app_context():
        segunda = db.session.query(ArchivoAdjunto).order_by(ArchivoAdjunto.id.desc()).first().id
    _editar(admin_client, orden, cliente, **{'eliminar_archivos[]': [str(segunda)]})
    _comprobar(app, producto_rollo, orden, False)


@pytest.mark.parametrize('ruta', ['/ordenes/eliminar/{}', '/workflow/eliminar/{}'])
@pytest.mark.parametrize('columna', [None, 'impreso-corte', 'entregados'])
def test_eliminar_orden_deja_el_stock_como_antes(app, admin_client, orden, producto_rollo, ruta, columna):
    """Desde la lista o el tablero: vuelve lo consumido y no se toca la reserva de otras órdenes."""
    with app.app_context():
        p = db.session.get(Producto, producto_rollo)
        p.stock_comprometido_metros += 10          # reserva de otra orden
        p.stock_comprometido += 0.2
        db.session.commit()
    if columna:
        _mover(admin_client, orden, columna)
    assert admin_client.post(ruta.format(orden)).status_code in (200, 302)
    with app.app_context():
        assert db.session.get(Order, orden) is None
        for modelo in (OrdenProducto, ArchivoAdjunto, Movimiento):
            assert db.session.query(modelo).filter_by(orden_id=orden).count() == 0
        p = db.session.get(Producto, producto_rollo)
        assert p.stock_metros == pytest.approx(100)
        assert p.stock == pytest.approx(2)
        assert p.stock_comprometido_metros == pytest.approx(10)
        assert p.stock_comprometido == pytest.approx(0.2)

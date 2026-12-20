"""Editar un cartel ya guardado: se aplican las medidas nuevas y el stock se ajusta."""
import pytest

from app import db
from app.models import ArchivoAdjunto, OrdenProducto, Order
from tests.test_consumo_material import _comprobar, _editar, _form, _mover


@pytest.fixture
def cartel(app, admin_client, cliente, producto_rollo):
    """Orden mixta con un cartel de 100x200 cm y dos piezas. Devuelve (orden, línea)."""
    r = admin_client.post('/ordenes/crear', data=_form(cliente, **{
        'nombres_visibles[]': ['Cartel'], 'productos_ids[]': [str(producto_rollo)], 'cantidades[]': [''],
        'unidades[]': ['m2'], 'proyecto_linea[]': ['cartel'], 'ancho_cartel[]': ['100'], 'alto_cartel[]': ['200'],
        'cantidad_cartel[]': ['2'], 'auto_girar_cartel[]': ['1'], 'centrar_cartel[]': ['1'],
        'tipo_material_cartel[]': ['Vinilo'], 'precio_impresion_cartel[]': ['10'], 'precio_merma_cartel[]': ['4']}))
    assert r.status_code == 302
    with app.app_context():
        o = db.session.query(Order).one()
        o.entrada_ok = True
        db.session.commit()
        return o.id, db.session.query(ArchivoAdjunto).one().id


def _params(app, linea):
    with app.app_context():
        return db.session.get(ArchivoAdjunto, linea).get_parametros_etiqueta()


def _campos(app, linea, **cambios):
    """Lo que envía la pantalla para el cartel, sin cambios salvo los indicados."""
    with app.app_context():
        a = db.session.get(ArchivoAdjunto, linea)
        p = a.get_parametros_etiqueta()
        datos = {'archivo_ids[]': [str(linea)], f'nombre_visible_{linea}': a.nombre_visible,
                 f'producto_{linea}': str(a.producto_id), f'cantidad_{linea}': str(a.cantidad),
                 f'unidad_{linea}': a.unidad,
                 f'ancho_etiqueta_edit_{linea}': str(p['ancho']), f'alto_etiqueta_edit_{linea}': str(p['alto']),
                 f'cantidad_cartel_edit_{linea}': str(p['cantidad']),
                 f'tipo_material_cartel_edit_{linea}': p['tipo_material'],
                 'ancho_util_override_cartel_edit[]': [str(p['ancho_util_usado'])],
                 'precio_impresion_cartel_edit[]': [str(p['precio_impresion_m2'])],
                 'precio_merma_cartel_edit[]': [str(p['precio_merma_m2'])]}
        for campo in ('girar', 'auto_girar', 'centrar'):
            datos[f'{campo}_cartel_edit_{linea}'] = ['0', '1'] if p[campo] else ['0']
    datos.update({f'{k}_{linea}': v for k, v in cambios.items()})
    return datos


@pytest.mark.parametrize('impresa', [False, True])
def test_cambiar_medidas_y_piezas_ajusta_el_stock(app, admin_client, cliente, producto_rollo, cartel, impresa):
    orden, linea = cartel
    if impresa:
        _mover(admin_client, orden, 'impreso-corte')
    antes = _comprobar(app, producto_rollo, orden, impresa)

    _editar(admin_client, orden, cliente, **_campos(app, linea, cantidad_cartel_edit='4'))
    assert _params(app, linea)['cantidad'] == 4
    mas = _comprobar(app, producto_rollo, orden, impresa)
    assert mas > antes

    _editar(admin_client, orden, cliente, **_campos(
        app, linea, ancho_etiqueta_edit='60', alto_etiqueta_edit='80.5', cantidad_cartel_edit='1'))
    p = _params(app, linea)
    assert (p['ancho'], p['alto'], p['cantidad']) == (60, 80.5, 1)
    assert _comprobar(app, producto_rollo, orden, impresa) < antes
    with app.app_context():
        assert db.session.query(OrdenProducto).filter_by(orden_id=orden).count() == 1
        assert db.session.get(ArchivoAdjunto, linea).cantidad == 1


def test_cambiar_opciones(app, admin_client, cliente, cartel):
    orden, linea = cartel
    _editar(admin_client, orden, cliente, **_campos(
        app, linea, alto_etiqueta_edit='120', girar_cartel_edit=['0', '1'], auto_girar_cartel_edit=['0'], centrar_cartel_edit=['0']))
    p = _params(app, linea)
    assert (p['girar'], p['auto_girar'], p['centrar']) == (True, False, False)


def test_guardar_sin_cambios_no_toca_nada(app, admin_client, cliente, producto_rollo, cartel):
    orden, linea = cartel
    antes = _params(app, linea)
    with app.app_context():
        item = db.session.query(OrdenProducto).one().id
    _editar(admin_client, orden, cliente, **_campos(app, linea))
    assert _params(app, linea) == antes
    with app.app_context():
        assert db.session.query(OrdenProducto).one().id == item


@pytest.mark.parametrize('campo,valor', [
    ('cantidad_cartel_edit', '0'), ('ancho_etiqueta_edit', ''), ('alto_etiqueta_edit', '-5'), ('ancho_etiqueta_edit', 'nan')])
def test_medidas_invalidas_no_se_guardan(app, admin_client, cliente, producto_rollo, cartel, campo, valor):
    orden, linea = cartel
    antes = _params(app, linea)
    r = admin_client.post(f'/ordenes/editar/{orden}', data=_form(cliente, **_campos(app, linea, **{campo: valor})))
    assert r.status_code == 200 and 'mayores que cero' in r.get_data(as_text=True)
    assert _params(app, linea) == antes
    _comprobar(app, producto_rollo, orden, False)


def test_la_pantalla_tiene_los_campos_que_lee_el_calculo(app, admin_client, cartel):
    """El JavaScript busca estas clases: con otro nombre, la vista previa sale en blanco."""
    orden, linea = cartel
    html = admin_client.get(f'/ordenes/editar/{orden}').get_data(as_text=True)
    for campo in ('ancho', 'alto', 'cantidad'):
        assert f'class="{campo}_cartel_edit"' in html
    for campo in ('cantidad', 'girar', 'auto_girar', 'centrar', 'tipo_material'):
        assert f'name="{campo}_cartel_edit_{linea}"' in html

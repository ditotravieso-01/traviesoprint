"""Catálogos de inventario: categorías, áreas antiguas, ubicaciones, unidades,
grupos de atributos, proveedores y permisos.

Fijan el comportamiento actual (mensajes, redirecciones y datos guardados)
antes de pasar estas rutas a routes_catalogos.py (etapa 2c).
"""
import pytest

from app import db
from app.models import (
    Atributo, Categoria, GrupoAtributos, Movimiento, Permiso, Producto,
    Proveedor, Ubicacion, Unidad,
)


def _flashes(client):
    """Mensajes flash pendientes (sin el de bienvenida del login); los vacía."""
    with client.session_transaction() as s:
        mensajes = [m for m in s.pop('_flashes', []) if not m[1].startswith('Bienvenido')]
    return mensajes


def _crear(app, modelo, **campos):
    with app.app_context():
        obj = modelo(**campos)
        db.session.add(obj)
        db.session.commit()
        return obj.id


# ---------------------------------------------------------------- categorías

def test_crear_categoria(app, admin_client):
    r = admin_client.post('/inventario/categoria/crear', data={
        'nombre': ' Vinilos ', 'descripcion': 'd', 'es_material_impresion': 'on',
    })
    assert r.status_code == 302 and r.headers['Location'].endswith('/inventario/categorias')
    assert _flashes(admin_client) == [('success', 'Categoría "Vinilos" creada correctamente.')]
    with app.app_context():
        c = Categoria.query.filter_by(nombre='Vinilos').one()
        assert c.es_material_impresion is True and c.es_consumible is False and c.parent_id is None


def test_crear_categoria_repetida_o_sin_nombre(app, admin_client):
    _crear(app, Categoria, nombre='Vinilos')
    r = admin_client.post('/inventario/categoria/crear', data={'nombre': 'Vinilos'})
    assert r.status_code == 200
    assert 'Ya existe una categoría con ese nombre.' in r.get_data(as_text=True)
    r = admin_client.post('/inventario/categoria/crear', data={'nombre': '  '})
    assert r.status_code == 200
    assert 'El nombre es obligatorio.' in r.get_data(as_text=True)
    with app.app_context():
        assert Categoria.query.count() == 1


def test_editar_categoria_no_puede_ser_su_propio_padre(app, admin_client):
    cid = _crear(app, Categoria, nombre='Vinilos')
    r = admin_client.post(f'/inventario/categoria/editar/{cid}', data={'nombre': 'X', 'parent_id': cid})
    assert r.status_code == 200
    assert 'No se puede asignar una categoría como su propio padre.' in r.get_data(as_text=True)
    with app.app_context():
        assert db.session.get(Categoria, cid).nombre == 'Vinilos'


def test_editar_categoria(app, admin_client):
    padre = _crear(app, Categoria, nombre='Materiales')
    cid = _crear(app, Categoria, nombre='Vinilos')
    r = admin_client.post(f'/inventario/categoria/editar/{cid}', data={
        'nombre': 'Vinilos mate', 'parent_id': padre, 'es_consumible': 'on',
    })
    assert r.status_code == 302
    assert _flashes(admin_client) == [('success', 'Categoría actualizada.')]
    with app.app_context():
        c = db.session.get(Categoria, cid)
        assert (c.nombre, c.parent_id, c.es_consumible, c.es_material_impresion) == ('Vinilos mate', padre, True, False)


def test_eliminar_categoria_con_productos_no_se_borra(app, admin_client):
    cid = _crear(app, Categoria, nombre='Vinilos')
    _crear(app, Producto, nombre='P', categoria_id=cid)
    admin_client.post(f'/inventario/categoria/eliminar/{cid}')
    assert _flashes(admin_client) == [('danger', 'No se puede eliminar una categoría con productos asociados.')]
    with app.app_context():
        assert db.session.get(Categoria, cid) is not None


def test_eliminar_categoria_pasa_los_hijos_al_abuelo(app, admin_client):
    abuelo = _crear(app, Categoria, nombre='A')
    padre = _crear(app, Categoria, nombre='B', parent_id=abuelo)
    hijo = _crear(app, Categoria, nombre='C', parent_id=padre)
    hijo2 = _crear(app, Categoria, nombre='D', parent_id=padre)
    nieto = _crear(app, Categoria, nombre='E', parent_id=hijo)
    admin_client.post(f'/inventario/categoria/eliminar/{padre}')
    assert _flashes(admin_client) == [('success', 'Categoría eliminada.')]
    with app.app_context():
        assert db.session.get(Categoria, padre) is None
        assert (db.session.get(Categoria, hijo).parent_id, db.session.get(Categoria, hijo2).parent_id) == (abuelo, abuelo)
        assert db.session.get(Categoria, nieto).parent_id == hijo          # los nietos no cambian


def test_eliminar_categoria_raiz_deja_a_los_hijos_como_raiz(app, admin_client):
    raiz = _crear(app, Categoria, nombre='A')
    hijo = _crear(app, Categoria, nombre='B', parent_id=raiz)
    admin_client.post(f'/inventario/categoria/eliminar/{raiz}')
    with app.app_context():
        assert db.session.get(Categoria, raiz) is None
        assert db.session.get(Categoria, hijo).parent_id is None


# ---------------------------------------------------------------- áreas (antiguas)

@pytest.mark.parametrize('metodo, ruta, destino', [
    ('get', '/inventario/areas', '/inventario/admin'),
    ('get', '/inventario/area/crear', '/inventario/categoria/crear'),
    ('post', '/inventario/area/editar/1', '/inventario/admin'),
    ('post', '/inventario/area/eliminar/1', '/inventario/admin'),
])
def test_areas_obsoletas_redirigen(admin_client, metodo, ruta, destino):
    r = getattr(admin_client, metodo)(ruta)
    assert r.status_code == 302 and r.headers['Location'].endswith(destino)
    assert _flashes(admin_client) == [('info', 'Las áreas están obsoletas. Usa Categorías en su lugar.')]


# ---------------------------------------------------------------- ubicaciones y unidades

def test_ubicacion_crear_editar_y_eliminar(app, admin_client):
    admin_client.post('/inventario/ubicacion/crear', data={'nombre': 'Almacén', 'descripcion': 'a'})
    assert _flashes(admin_client) == [('success', 'Ubicación "Almacén" creada correctamente.')]
    otra = _crear(app, Ubicacion, nombre='Taller')
    r = admin_client.post(f'/inventario/ubicacion/editar/{otra}', data={'nombre': 'Almacén'})
    assert 'Ya existe otra ubicación con ese nombre.' in r.get_data(as_text=True)
    _crear(app, Producto, nombre='P', ubicacion_id=otra)
    admin_client.post(f'/inventario/ubicacion/eliminar/{otra}')
    assert _flashes(admin_client) == [('danger', 'No se puede eliminar una ubicación con productos asociados.')]
    with app.app_context():
        assert sorted(u.nombre for u in Ubicacion.query) == ['Almacén', 'Taller']


def test_unidad_crear_editar_y_eliminar(app, admin_client):
    admin_client.post('/inventario/unidad/crear', data={'nombre': 'Metro', 'simbolo': 'm'})
    assert _flashes(admin_client) == [('success', 'Unidad "Metro" creada correctamente.')]
    with app.app_context():
        uid = Unidad.query.filter_by(nombre='Metro').one().id
    admin_client.post(f'/inventario/unidad/editar/{uid}', data={'nombre': 'Metros', 'simbolo': 'mt'})
    assert _flashes(admin_client) == [('success', 'Unidad actualizada.')]
    admin_client.post(f'/inventario/unidad/eliminar/{uid}')
    assert _flashes(admin_client) == [('success', 'Unidad eliminada.')]
    with app.app_context():
        assert Unidad.query.count() == 0


# ---------------------------------------------------------------- grupos y atributos

def test_grupo_y_atributos(app, admin_client):
    admin_client.post('/inventario/grupo-atributos/crear', data={'nombre': 'Vinilo'})
    assert _flashes(admin_client) == [('success', 'Grupo "Vinilo" creado correctamente.')]
    with app.app_context():
        gid = GrupoAtributos.query.one().id
    datos = {'nombre': 'acabado', 'etiqueta': 'Acabado', 'tipo': 'select', 'opciones': 'mate,brillo', 'orden': '2'}
    admin_client.post(f'/inventario/grupo-atributos/{gid}/atributo/crear', data=datos)
    assert _flashes(admin_client) == [('success', 'Atributo creado correctamente.')]
    r = admin_client.post(f'/inventario/grupo-atributos/{gid}/atributo/crear', data=datos)
    assert 'Ya existe un atributo con ese nombre en este grupo.' in r.get_data(as_text=True)
    with app.app_context():
        a = Atributo.query.one()
        assert (a.tipo, a.opciones, a.orden, a.requerido) == ('select', 'mate,brillo', 2, False)
        aid = a.id
    admin_client.post(f'/inventario/grupo-atributos/{gid}/atributo/eliminar/{aid}')
    assert _flashes(admin_client) == [('success', 'Atributo eliminado.')]
    admin_client.post(f'/inventario/grupo-atributos/eliminar/{gid}')
    assert _flashes(admin_client) == [('success', 'Grupo eliminado.')]
    with app.app_context():
        assert GrupoAtributos.query.count() == 0 and Atributo.query.count() == 0


# ---------------------------------------------------------------- proveedores

def test_proveedor_con_movimientos_no_se_borra(app, admin_client, producto_rollo):
    admin_client.post('/inventario/proveedor/crear', data={'nombre': 'Proveedor A', 'telefono': ' 555 '})
    assert _flashes(admin_client) == [('success', 'Proveedor "Proveedor A" creado correctamente.')]
    with app.app_context():
        prov = Proveedor.query.one()
        assert prov.telefono == '555'
        db.session.add(Movimiento(producto_id=producto_rollo, tipo='entrada', cantidad=1, proveedor_id=prov.id))
        db.session.commit()
        pid = prov.id
    admin_client.post(f'/inventario/proveedor/eliminar/{pid}')
    assert _flashes(admin_client) == [('danger', 'No se puede eliminar un proveedor con movimientos asociados.')]


def test_estadisticas_proveedores_suman_solo_entradas(app, admin_client, producto_rollo):
    pid = _crear(app, Proveedor, nombre='Proveedor A')
    with app.app_context():
        # Entradas: 3 u por 30 $ y 2 u por 20 $ -> 5 u y 50 $. El consumo no cuenta.
        for tipo, cant, costo in (('entrada', 3, 30), ('entrada', 2, 20), ('consumo', 7, 70)):
            db.session.add(Movimiento(producto_id=producto_rollo, tipo=tipo, cantidad=cant,
                                      costo_total=costo, proveedor_id=pid))
        db.session.commit()
    html = admin_client.get('/inventario/proveedores/estadisticas').get_data(as_text=True)
    assert '>5.0<' in html and '$50.0' in html
    assert '$120' not in html


# ---------------------------------------------------------------- permisos

@pytest.fixture
def lector_client(app, operario_client):
    """Operario con permiso de ver inventario, pero no de editarlo."""
    with app.app_context():
        Permiso.set_permission('operario', 'inventario', 'view', True)
    return operario_client


def test_solo_ver_puede_listar_proveedores_pero_no_crear(app, lector_client):
    assert lector_client.get('/inventario/proveedores').status_code == 200
    assert lector_client.get('/inventario/proveedores/estadisticas').status_code == 200
    r = lector_client.post('/inventario/proveedor/crear', data={'nombre': 'X'})
    assert r.status_code == 302 and '/auth/login' not in r.headers['Location']
    with app.app_context():
        assert Proveedor.query.count() == 0


@pytest.mark.parametrize('ruta', [
    '/inventario/admin', '/inventario/admin/help', '/inventario/categorias',
    '/inventario/ubicaciones', '/inventario/unidades', '/inventario/grupos-atributos',
])
def test_solo_ver_no_entra_en_la_administracion(lector_client, ruta):
    r = lector_client.get(ruta)
    assert r.status_code == 302 and '/auth/login' not in r.headers['Location']

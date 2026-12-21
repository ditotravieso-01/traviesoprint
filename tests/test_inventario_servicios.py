"""Funciones auxiliares de inventario (futuro services.py).

Cifras calculadas a mano en cada caso, no copiadas de lo que devuelve el código.
"""
import json
from datetime import date

import pytest

from app import db
from app.models import (
    ArchivoAdjunto, Categoria, GrupoAtributos, Notificacion, Order, Producto, User,
)
from app.modulos import inventario as inv


def _orden(cliente, dia, num):
    o = Order(date=dia, client_id=cliente, column='pendiente', order_num=num)
    db.session.add(o)
    db.session.flush()
    return o.id


def _archivo(orden_id, producto_id, params):
    texto = params if isinstance(params, str) else json.dumps(params)
    db.session.add(ArchivoAdjunto(orden_id=orden_id, producto_id=producto_id, nombre_original='a.pdf',
                                  nombre_visible='a.pdf', parametros_etiqueta=texto))


# ---------------------------------------------------------------- merma estimada por producto

def test_merma_estimada_producto_suma_lineas_validas(app, cliente, producto_rollo):
    with app.app_context():
        otro = Producto(nombre='Otro')
        db.session.add(otro)
        db.session.flush()
        o1 = _orden(cliente, date(2026, 3, 2), 'M-1')
        o2 = _orden(cliente, date(2026, 3, 3), 'M-2')
        _archivo(o1, producto_rollo, {
            'area_m2': 2.0, 'material_consumido_m2': 2.5, 'merma_operativa_m2': 0.5,
            'merma_borde_rollo_m2': 0.2, 'merma_cut_marks_m2': 0.1, 'merma_gap_m2': 0.15,
            'merma_interna_m2': 0.05})
        # Clave antigua: merma_estimada_m2 vale como merma operativa.
        _archivo(o1, producto_rollo, {'area_m2': 1.0, 'material_consumido_m2': 1.3, 'merma_estimada_m2': 0.3})
        _archivo(o2, producto_rollo, {'area_m2': 9.0})          # sin clave de merma: no cuenta
        _archivo(o2, producto_rollo, '{no es json')              # JSON roto: no cuenta
        _archivo(o2, otro.id, {'area_m2': 9.0, 'merma_operativa_m2': 9.0})   # otro producto
        db.session.commit()

        r = inv.calcular_merma_estimada_producto(producto_rollo)
    # área 2+1=3; consumido 2,5+1,3=3,8; merma 0,5+0,3=0,8; % = 0,8/3*100 = 26,67
    assert r == {
        'area_facturada_m2': 3.0, 'material_consumido_m2': 3.8,
        'merma_operativa_m2': 0.8, 'merma_operativa_pct': 26.67,
        'merma_borde_rollo_m2': 0.2, 'merma_cut_marks_m2': 0.1,
        'merma_gap_m2': 0.15, 'merma_interna_m2': 0.05,
        'total_lineas': 2, 'total_ordenes': 1,
    }


def test_merma_estimada_producto_sin_lineas_es_none(app, producto_rollo):
    with app.app_context():
        assert inv.calcular_merma_estimada_producto(producto_rollo) is None


def test_merma_estimada_con_area_cero_da_porcentaje_cero(app, cliente, producto_rollo):
    with app.app_context():
        o = _orden(cliente, date(2026, 3, 2), 'M-1')
        _archivo(o, producto_rollo, {'merma_operativa_m2': 0.4})
        db.session.commit()
        r = inv.calcular_merma_estimada_producto(producto_rollo)
    assert r['merma_operativa_m2'] == 0.4 and r['merma_operativa_pct'] == 0


# ---------------------------------------------------------------- merma operativa de una semana

def test_merma_operativa_semana_cuenta_ordenes_de_lunes_a_domingo(app, cliente, producto_rollo):
    # 2026-W10 va del lunes 2 al domingo 8 de marzo de 2026.
    with app.app_context():
        dentro_lunes = _orden(cliente, date(2026, 3, 2), 'S-1')
        dentro_domingo = _orden(cliente, date(2026, 3, 8), 'S-2')
        antes = _orden(cliente, date(2026, 3, 1), 'S-3')
        despues = _orden(cliente, date(2026, 3, 9), 'S-4')
        _archivo(dentro_lunes, producto_rollo, {'merma_operativa_m2': 0.12344})
        _archivo(dentro_domingo, producto_rollo, {'merma_operativa_m2': 0.2})
        _archivo(dentro_domingo, producto_rollo, {'merma_estimada_m2': 1.0})   # clave antigua: también cuenta
        _archivo(antes, producto_rollo, {'merma_operativa_m2': 5.0})
        _archivo(despues, producto_rollo, {'merma_operativa_m2': 5.0})
        db.session.commit()
        # 0,12344 + 0,2 + 1 = 1,32344 -> redondeo a 4 decimales: 1,3234
        assert inv._calcular_merma_operativa_semana('2026-W10') == 1.3234
        assert inv._calcular_merma_operativa_semana('2026-W11') == 5.0
        assert inv._calcular_merma_operativa_semana('semana mal') == 0.0


# ---------------------------------------------------------------- aviso de stock bajo

@pytest.fixture
def economicos(app):
    with app.app_context():
        for nombre, activo in (('eco_activo', True), ('eco_inactivo', False)):
            u = User(username=nombre, role='economico', is_active=activo)
            u.set_password('Eco-Pass-123')
            db.session.add(u)
        db.session.commit()


def _avisos(app):
    with app.app_context():
        return sorted((db.session.get(User, n.usuario_id).username, n.tipo, n.mensaje, n.enlace)
                      for n in Notificacion.query)


def test_stock_bajo_avisa_a_quien_edita_inventario(app, economicos, producto_rollo):
    with app.test_request_context():
        p = db.session.get(Producto, producto_rollo)
        p.stock, p.stock_minimo = 1.0, 2.0
        db.session.commit()
        inv.verificar_y_notificar_stock_bajo(p)
    msg = '⚠️ Stock crítico: Vinilo prueba (stock: 1.00 rollo, mínimo: 2.00)'
    enlace = f'http://localhost/inventario/producto/{producto_rollo}'
    assert _avisos(app) == [
        ('admin_test', 'stock_bajo', msg, enlace),
        ('eco_activo', 'stock_bajo', msg, enlace),
    ]


@pytest.mark.parametrize('stock, minimo', [(2.0, 2.0), (1.0, 0.0), (1.0, None)])
def test_stock_bajo_no_avisa(app, producto_rollo, stock, minimo):
    with app.test_request_context():
        p = db.session.get(Producto, producto_rollo)
        p.stock, p.stock_minimo = stock, minimo
        db.session.commit()
        inv.verificar_y_notificar_stock_bajo(p)
        inv.verificar_y_notificar_stock_bajo(None)
    assert _avisos(app) == []


# ---------------------------------------------------------------- categorías

@pytest.fixture
def arbol(app):
    """A > B > C, y D suelta."""
    with app.app_context():
        a = Categoria(nombre='A'); d = Categoria(nombre='D')
        db.session.add_all([a, d]); db.session.flush()
        b = Categoria(nombre='B', parent_id=a.id); db.session.add(b); db.session.flush()
        c = Categoria(nombre='C', parent_id=b.id); db.session.add(c)
        db.session.commit()
        return {'A': a.id, 'B': b.id, 'C': c.id, 'D': d.id}


def test_opciones_de_categoria_en_arbol(app, arbol):
    with app.app_context():
        ops = inv.get_categoria_options()
    assert [(o['id'], o['nombre'], o['nombre_puro'], o['nivel']) for o in ops] == [
        (arbol['A'], 'A', 'A', 0),
        (arbol['B'], '└─ B', 'B', 1),
        (arbol['C'], '　└─ C', 'C', 2),
        (arbol['D'], 'D', 'D', 0),
    ]


def test_subcategorias(app, arbol):
    with app.app_context():
        assert inv.get_all_subcategory_ids(arbol['A']) == [arbol['A'], arbol['B'], arbol['C']]
        assert inv.get_all_subcategory_ids(arbol['D']) == [arbol['D']]
        assert inv.get_all_subcategory_ids(None) == []
        assert inv.get_all_subcategory_ids(999) == []


def test_grupo_de_atributos_se_hereda_del_ancestro_mas_cercano(app, arbol):
    with app.app_context():
        assert inv.get_grupo_atributos_para_categoria(arbol['C']) is None
        db.session.add(GrupoAtributos(nombre='GA', categoria_id=arbol['A']))
        db.session.commit()
        assert inv.get_grupo_atributos_para_categoria(arbol['C']).nombre == 'GA'
        db.session.add(GrupoAtributos(nombre='GB', categoria_id=arbol['B']))
        db.session.commit()
        assert inv.get_grupo_atributos_para_categoria(arbol['C']).nombre == 'GB'
        assert inv.get_grupo_atributos_para_categoria(None) is None


def test_productos_para_conteo(app, arbol):
    with app.app_context():
        db.session.get(Categoria, arbol['B']).es_consumible = True     # B y su hija C
        db.session.add_all([
            Producto(nombre='zeta', es_consumible=True),
            Producto(nombre='Alfa', categoria_id=arbol['C']),
            Producto(nombre='beta', es_consumible=True, categoria_id=arbol['B']),   # no se repite
            Producto(nombre='No', categoria_id=arbol['A']),
        ])
        db.session.commit()
        assert [p.nombre for p in inv.get_productos_consumibles_para_conteo()] == ['Alfa', 'beta', 'zeta']

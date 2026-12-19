"""Fase 1.5: paginación de las listas grandes conservando filtros."""
import io
import re
from datetime import date, datetime, timedelta

import openpyxl
import pytest

from app import db
from app.models import Client, Movimiento, Order, Producto


@pytest.fixture
def muchos_movimientos(app, producto_rollo, admin_user):
    """45 movimientos: 30 entradas y 15 consumos."""
    with app.app_context():
        base = datetime(2026, 1, 1)
        for i in range(45):
            db.session.add(Movimiento(
                producto_id=producto_rollo, tipo='entrada' if i < 30 else 'consumo',
                cantidad=1.0, cantidad_metros=1.0, comentario=f'mov {i}',
                fecha=base + timedelta(hours=i), usuario_id=admin_user,
            ))
        db.session.commit()


def _enlaces_pagina(html):
    return re.findall(r'href="(/inventario/movimientos\?[^"]*page=\d+[^"]*)"', html)


def test_movimientos_paginados_20_por_pagina(admin_client, muchos_movimientos):
    html = admin_client.get('/inventario/movimientos').get_data(as_text=True)
    assert 'Página 1 de 3' in html
    assert html.count('<span class="badge-tipo') == 20
    html3 = admin_client.get('/inventario/movimientos?page=3').get_data(as_text=True)
    assert html3.count('<span class="badge-tipo') == 5


def test_enlaces_de_pagina_conservan_filtros(admin_client, muchos_movimientos):
    html = admin_client.get('/inventario/movimientos?tipo=entrada&sort=fecha&order=asc').get_data(as_text=True)
    assert 'Página 1 de 2' in html                     # 30 entradas -> 2 páginas
    enlaces = [e.replace('&amp;', '&') for e in _enlaces_pagina(html)]
    assert enlaces
    for e in enlaces:
        assert 'tipo=entrada' in e and 'sort=fecha' in e and 'order=asc' in e
        assert 'export' not in e
        assert e.count('page=') == 1
    # Sin filtro de fechas en la URL, los enlaces no añaden uno.
    assert not any('fecha_inicio' in e for e in enlaces)


def test_exportar_movimientos_incluye_todos_los_filtrados(admin_client, muchos_movimientos):
    r = admin_client.get('/inventario/movimientos?export=1&tipo=entrada')
    assert r.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(r.data))
    filas = wb.active.max_row - 1                     # sin la cabecera
    assert filas == 30                                # todas las entradas, no solo 20


def test_ordenes_paginadas_conservan_filtros(app, admin_client, cliente):
    with app.app_context():
        for i in range(25):
            db.session.add(Order(order_num=f'P-{i:03d}', date=date.today(), client_id=cliente, column='pendiente'))
        db.session.commit()
    html = admin_client.get('/ordenes/?search=P-&estado=pendiente').get_data(as_text=True)
    enlaces = re.findall(r'href="(/ordenes/\?[^"]*page=2[^"]*)"', html)
    assert enlaces
    assert 'search=P-' in enlaces[0] and 'estado=pendiente' in enlaces[0]


def test_clientes_paginados(app, admin_client, admin_user):
    with app.app_context():
        for i in range(25):
            db.session.add(Client(referencia=f'PAG-{i:03d}', nombre=f'Cliente pag {i}', created_by_id=admin_user))
        db.session.commit()
    html = admin_client.get('/clientes/?search=pag').get_data(as_text=True)
    enlaces = re.findall(r'href="(/clientes/\?[^"]*page=2[^"]*)"', html)
    assert enlaces and 'search=pag' in enlaces[0]


def test_todos_productos_conserva_tamano_de_pagina(app, admin_client):
    with app.app_context():
        for i in range(30):
            db.session.add(Producto(nombre=f'Prod {i:02d}', formato='rollo'))
        db.session.commit()
    html = admin_client.get('/inventario/todos?per_page=10').get_data(as_text=True)
    enlaces = re.findall(r'href="(/inventario/todos\?[^"]*page=2[^"]*)"', html)
    assert enlaces and 'per_page=10' in enlaces[0]


def _chart_data(html):
    import json
    m = re.search(r'<script type="application/json" id="datos-movimientos">(.*?)</script>', html, re.S)
    assert m, 'no se encontraron los datos de los gráficos en la página'
    return json.loads(m.group(1))


def test_graficos_usan_todos_los_movimientos_filtrados(admin_client, muchos_movimientos):
    datos = _chart_data(admin_client.get('/inventario/movimientos').get_data(as_text=True))
    totales = dict(zip(datos['pie_labels'], datos['pie_values']))
    assert totales == {'entrada': 30.0, 'consumo': 15.0}      # los 45, no solo los 20 de la página
    assert datos['top_labels'] == ['Vinilo prueba'] and datos['top_values'] == [45.0]
    assert sum(sum(ds['data']) for ds in datos['datasets']) == 45.0
    assert len(datos['fechas']) == 2                           # 45 horas desde el 1 de enero -> 2 días


def test_graficos_respetan_los_filtros(admin_client, muchos_movimientos):
    datos = _chart_data(admin_client.get('/inventario/movimientos?tipo=consumo&page=1').get_data(as_text=True))
    assert dict(zip(datos['pie_labels'], datos['pie_values'])) == {'consumo': 15.0}
    datos = _chart_data(admin_client.get(
        '/inventario/movimientos?fecha_inicio=2026-01-02&fecha_fin=2026-01-02').get_data(as_text=True))
    assert datos['fechas'] == ['2026-01-02']
    assert sum(datos['pie_values']) == 21.0                    # horas 24 a 44 del 2 de enero


def test_graficos_iguales_en_todas_las_paginas(admin_client, muchos_movimientos):
    p1 = _chart_data(admin_client.get('/inventario/movimientos?page=1').get_data(as_text=True))
    p3 = _chart_data(admin_client.get('/inventario/movimientos?page=3').get_data(as_text=True))
    assert p1 == p3

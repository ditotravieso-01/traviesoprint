"""Fase 1.3: páginas de error, rollback en el 500, log a archivo, comandos y excepciones."""
import ast
import os
import pathlib

import pytest
from flask import abort

from app import db
from app.models import Client, Empleado


@pytest.fixture
def app_con_rutas_de_error(app):
    """Añade rutas de prueba que provocan 403 y 500 (antes de la primera petición)."""
    app.config['PROPAGATE_EXCEPTIONS'] = False

    @app.route('/_prueba/403')
    def _prueba_403():
        abort(403)

    @app.route('/_prueba/500')
    def _prueba_500():
        # Deja un cambio a medias en la sesión y falla: el 500 debe deshacerlo.
        db.session.add(Client(referencia='A-MEDIAS', nombre='No debe guardarse'))
        db.session.flush()
        raise RuntimeError('fallo provocado en prueba')

    return app


def test_404_pagina_propia(client):
    r = client.get('/no-existe-esta-ruta')
    assert r.status_code == 404
    html = r.get_data(as_text=True)
    assert 'Página no encontrada' in html
    assert 'css/errors/errors.css' in html          # extiende base.html y carga su CSS


def test_404_en_ajax_devuelve_json(client):
    r = client.get('/no-existe', headers={'X-Requested-With': 'XMLHttpRequest'})
    assert r.status_code == 404
    assert r.get_json()['ok'] is False


def test_403_pagina_propia(app_con_rutas_de_error):
    r = app_con_rutas_de_error.test_client().get('/_prueba/403')
    assert r.status_code == 403
    assert 'Acceso no permitido' in r.get_data(as_text=True)


def test_500_pagina_propia_rollback_y_log(app_con_rutas_de_error):
    app = app_con_rutas_de_error
    r = app.test_client().get('/_prueba/500')
    assert r.status_code == 500
    assert 'Algo ha salido mal' in r.get_data(as_text=True)
    with app.app_context():
        assert db.session.query(Client).filter_by(referencia='A-MEDIAS').count() == 0
    log = pathlib.Path(app.config['LOG_FILE']).read_text(encoding='utf-8')
    assert 'fallo provocado en prueba' in log         # traceback en el archivo
    assert 'GET /_prueba/500' in log                  # con método y ruta


def test_500_en_ajax_devuelve_json(app_con_rutas_de_error):
    r = app_con_rutas_de_error.test_client().get(
        '/_prueba/500', headers={'Accept': 'application/json'})
    assert r.status_code == 500
    assert r.get_json()['ok'] is False


def test_log_incluye_usuario(app_con_rutas_de_error, admin_client):
    admin_client.get('/_prueba/500')
    log = pathlib.Path(app_con_rutas_de_error.config['LOG_FILE']).read_text(encoding='utf-8')
    linea = next(l for l in log.splitlines() if 'GET /_prueba/500' in l)
    assert 'ERROR' in linea and 'admin_test' in linea


def test_log_fuera_de_peticion_usa_guiones(app):
    with app.app_context():
        app.logger.info('mensaje fuera de petición')
    log = pathlib.Path(app.config['LOG_FILE']).read_text(encoding='utf-8')
    assert '- - - - - mensaje fuera de petición' in log


def test_log_sigue_escribiendo_tras_rotar(app):
    """logrotate mueve el archivo: WatchedFileHandler debe abrir uno nuevo solo."""
    ruta = pathlib.Path(app.config['LOG_FILE'])
    with app.app_context():
        app.logger.info('antes de rotar')
    os.rename(ruta, str(ruta) + '.1')
    with app.app_context():
        app.logger.info('después de rotar')
    assert 'después de rotar' in ruta.read_text(encoding='utf-8')
    assert 'antes de rotar' in pathlib.Path(str(ruta) + '.1').read_text(encoding='utf-8')


def test_calendario_eventos_sin_fechas_devuelve_lista_vacia(admin_client):
    r = admin_client.get('/calendario/eventos')
    assert r.status_code == 200
    assert r.get_json() == []


def test_rutas_muertas_de_tipos_eliminadas(admin_client):
    assert admin_client.get('/inventario/tipos').status_code == 404
    assert admin_client.get('/inventario/tipo/crear').status_code == 404


# ---------- comandos de consola ----------

def test_comando_crear_empleado(app):
    runner = app.test_cli_runner()
    r = runner.invoke(args=['crear-empleado', 'operario_test'])
    assert r.exit_code == 0, r.output
    assert 'creado correctamente' in r.output
    with app.app_context():
        assert db.session.query(Empleado).count() == 1


def test_comando_crear_empleado_errores(app):
    runner = app.test_cli_runner()
    r = runner.invoke(args=['crear-empleado', 'no_existe'])
    assert r.exit_code == 1
    assert 'no encontrado' in r.output
    runner.invoke(args=['crear-empleado', 'operario_test'])
    r = runner.invoke(args=['crear-empleado', 'operario_test'])
    assert r.exit_code == 1
    assert 'ya es un empleado' in r.output


# ---------- calidad del código ----------

def test_no_quedan_except_sin_tipo():
    raiz = pathlib.Path(__file__).resolve().parent.parent / 'app'
    encontrados = []
    for archivo in raiz.rglob('*.py'):
        arbol = ast.parse(archivo.read_text(encoding='utf-8'))
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.ExceptHandler) and nodo.type is None:
                encontrados.append(f'{archivo.relative_to(raiz.parent)}:{nodo.lineno}')
    assert encontrados == []


def test_no_quedan_print():
    raiz = pathlib.Path(__file__).resolve().parent.parent / 'app'
    encontrados = []
    for archivo in raiz.rglob('*.py'):
        arbol = ast.parse(archivo.read_text(encoding='utf-8'))
        for nodo in ast.walk(arbol):
            if (isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Name)
                    and nodo.func.id == 'print'):
                encontrados.append(f'{archivo.relative_to(raiz.parent)}:{nodo.lineno}')
    assert encontrados == []


def test_404_de_estatico_es_simple(client):
    r = client.get('/static/no-existe.png')
    assert r.status_code == 404
    assert 'Página no encontrada' not in r.get_data(as_text=True)

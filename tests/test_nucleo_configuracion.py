"""Núcleo B1: ajustes (settings.py), pantalla de Configuración, roles, módulos y subidas."""
import io
import os

import pytest
from PIL import Image, ImageFile

from app import db
from app.models import Configuracion, Permiso, Rol, User
from app.modulos.configuracion import settings as ajustes
from app.modulos.configuracion import updates
from app.modulos.configuracion.roles_service import RoleServiceError, guardar_permisos_rol
from app.modulos.configuracion.settings import (
    SettingDefinition, SettingValidationError, get_json_setting, get_setting, is_module_enabled,
    register_setting, set_setting, set_settings, validate_settings,
)
from tests.conftest import login

URL = '/configuracion'


def leer(app, clave):
    with app.app_context():
        return get_setting(clave)


def guardar(cliente, url=URL, destino='apariencia', **datos):
    """POST que vuelve a la pestaña `destino` de Configuración."""
    r = cliente.post(url, data=datos)
    assert (r.status_code, r.headers['Location']) == (302, f'{URL}?tab={destino}')


def png(tamano=(40, 20), formato='PNG', color=(200, 30, 30)):
    salida = io.BytesIO()
    Image.new('RGB', tamano, color).save(salida, format=formato)
    salida.seek(0)
    return salida


# ---------- settings.py ----------

@pytest.fixture
def ajuste(monkeypatch):
    """Registra un ajuste de prueba que desaparece al terminar."""
    monkeypatch.setattr(ajustes, 'SETTINGS', dict(ajustes.SETTINGS))

    def crear(**campos):
        return register_setting({'key': 'prueba', **campos})
    return crear


@pytest.mark.parametrize('campos,valor,guardado', [
    ({'type': 'text'}, '  hola ', 'hola'),
    ({'type': 'text'}, None, ''),
    ({'type': 'select', 'choices': (('a', 'A'), 'b')}, 'b', 'b'),
    ({'type': 'bool'}, ' Sí ', True),
    ({'type': 'bool'}, '', False),
    ({'type': 'bool'}, 1, True),
    ({'type': 'int'}, ' 7 ', 7),
    ({'type': 'int'}, 7, 7),
    ({'type': 'int'}, 7.0, 7),
    ({'type': 'float', 'max_value': 10}, '2.5', 2.5),
    ({'type': 'color'}, ' #ABCDEF ', '#abcdef'),
    ({'type': 'json'}, '{"a": [1]}', {'a': [1]}),
    ({'type': 'json', 'default': [1]}, None, [1]),
    ({'type': 'json'}, {'ñ': 1}, {'ñ': 1}),
])
def test_valores_que_se_aceptan(app, ajuste, campos, valor, guardado):
    ajuste(**campos)
    with app.app_context():
        assert set_setting('prueba', valor) == guardado
        assert get_setting('prueba') == guardado
        assert type(get_setting('prueba')) is type(guardado)


@pytest.mark.parametrize('campos,valor,mensaje', [
    ({'type': 'text', 'required': True}, '  ', 'Este campo es obligatorio.'),
    ({'type': 'text', 'max_length': 3}, 'abcd', 'No puede superar 3 caracteres.'),
    ({'type': 'text', 'pattern': r'^\d+$'}, 'x', 'El formato no es válido.'),
    ({'type': 'text', 'pattern': r'^\d+$', 'pattern_message': 'Solo cifras.'}, 'x', 'Solo cifras.'),
    ({'type': 'select', 'choices': ('a',)}, 'z', 'El valor seleccionado no es válido.'),
    ({'type': 'bool'}, 'quizás', 'Debe ser verdadero o falso.'),
    ({'type': 'bool'}, 2, 'Debe ser verdadero o falso.'),
    ({'type': 'int'}, '1.5', 'Debe ser un número entero.'),
    ({'type': 'int'}, True, 'Debe ser un número entero.'),
    ({'type': 'int'}, 7.5, 'Debe ser un número entero.'),
    ({'type': 'int', 'min_value': 1}, 0, 'Debe ser mayor o igual que 1.'),
    ({'type': 'float'}, '2,5', 'Debe ser un número.'),
    ({'type': 'float'}, 'nan', 'Debe ser un número válido.'),
    ({'type': 'float', 'max_value': 10}, 11, 'Debe ser menor o igual que 10.'),
    ({'type': 'color'}, 'rojo', 'Usa un color hexadecimal válido, por ejemplo #1c71d8.'),
    ({'type': 'color', 'required': True}, '', 'Este campo es obligatorio.'),
    ({'type': 'json'}, '{mal', 'El JSON no es válido.'),
    ({'type': 'json'}, {1, 2}, 'El valor no se puede guardar como JSON.'),
])
def test_valores_que_se_rechazan(ajuste, campos, valor, mensaje):
    ajuste(**campos)
    assert validate_settings({'prueba': valor}) == ({}, {'prueba': mensaje})


@pytest.mark.parametrize('tipo,crudo', [('int', 'x'), ('float', 'inf'), ('json', '{mal')])
def test_un_dato_estropeado_en_la_bd_da_el_valor_por_defecto(app, ajuste, tipo, crudo):
    ajuste(type=tipo, default=5)
    with app.app_context():
        Configuracion.set_config('prueba', crudo)
        assert get_setting('prueba') == 5


def test_registrar_ajustes(ajuste):
    ajuste(type='text')
    with pytest.raises(ValueError, match='ya está registrado'):
        ajuste(type='text')
    assert register_setting(SettingDefinition(key='prueba', default='x'), replace=True).default == 'x'
    with pytest.raises(ValueError, match='Tipo de ajuste no soportado'):
        register_setting({'key': 'otra', 'type': 'fecha'})
    with pytest.raises(ValueError, match='debe incluir una clave'):
        register_setting({'key': ''})
    with pytest.raises(TypeError):
        register_setting('texto')


def test_leer_claves_sin_registrar_y_sin_valor(app):
    with app.app_context():
        assert get_setting('no_existe') is None
        assert get_setting('no_existe', 'x') == 'x'
        Configuracion.set_config('heredada', '[1, 2]')
        assert get_setting('heredada') == '[1, 2]'            # sin registrar: texto
        assert get_json_setting('heredada') == [1, 2]
        assert get_json_setting('no_existe', {'a': 1}) == {'a': 1}
        Configuracion.query.filter_by(clave='empresa_nombre').delete()
        assert get_setting('empresa_nombre') == 'TraviesoPrint'
        assert get_setting('empresa_nombre', 'x') == 'x'


def test_guardar_varios_es_todo_o_nada(app):
    with app.app_context():
        with pytest.raises(SettingValidationError) as error:
            set_settings({'empresa_nombre': 'Nueva', 'color_primario': 'rojo', 'inventada': '1'})
        assert set(error.value.errors) == {'color_primario', 'inventada'}
        assert error.value.errors['inventada'] == 'Ajuste no registrado.'
        assert get_setting('empresa_nombre') == 'TraviesoPrint'
        assert set_settings({}) == {}


def test_guardar_sin_commit_se_puede_deshacer(app):
    with app.app_context():
        set_setting('empresa_nombre', 'Provisional', commit=False)
        assert get_setting('empresa_nombre') == 'Provisional'
        db.session.rollback()
        assert get_setting('empresa_nombre') == 'TraviesoPrint'


def test_cache_por_peticion(app):
    with app.test_request_context():
        assert get_setting('empresa_nombre') == 'TraviesoPrint'
        Configuracion.set_config('empresa_nombre', 'Por fuera')      # sin pasar por settings.py
        assert get_setting('empresa_nombre') == 'TraviesoPrint'
        set_setting('empresa_subtitulo', 'x')                        # guardar vacía la caché
        assert get_setting('empresa_nombre') == 'Por fuera'


def test_el_valor_por_defecto_no_se_comparte(app):
    with app.app_context():
        Configuracion.query.filter_by(clave='workflow_config').delete()
        get_setting('workflow_config')['columnas'].clear()
        assert len(get_setting('workflow_config')['columnas']) == 8


def test_catalogo_de_ajustes(app):
    """Claves, tipos y grupos: al dividir settings.py tienen que seguir registrados todos."""
    catalogo = {d.key: (d.type, d.group) for d in ajustes.get_setting_definitions()}
    modulos = ['ordenes', 'workflow', 'clientes', 'inventario', 'etiquetas', 'carteles',
               'empleados', 'calendario', 'usuarios']
    assert catalogo == {
        'empresa_nombre': ('text', 'apariencia'),
        'empresa_subtitulo': ('text', 'apariencia'),
        'logo_url': ('image', 'apariencia'),
        'login_bg_url': ('image', 'apariencia'),
        'login_bg_estilo': ('select', 'apariencia'),
        'favicon_url': ('image', 'apariencia'),
        'color_primario': ('color', 'apariencia'),
        'color_secundario': ('color', 'apariencia'),
        'instalacion_completada': ('bool', 'sistema'),
        'actualizacion_canal': ('select', 'sistema'),
        'workflow_config': ('json', 'workflow'),
        'clientes_top_black_pct': ('float', 'clientes'),
        'clientes_top_golden_pct': ('float', 'clientes'),
        'clientes_columnas_visibles': ('json', 'clientes'),
        'clientes_colores_niveles': ('json', 'clientes'),
        'clientes_nombres_niveles': ('json', 'clientes'),
        'clientes_clasificacion_automatica': ('bool', 'clientes'),
        'clientes_dashboard_config': ('json', 'clientes'),
        'clientes_favoritos_max_mb': ('float', 'clientes'),
        'odoo_orders_sync_enabled': ('bool', 'integraciones'),
        'odoo_orders_sync_since': ('text', 'integraciones'),
        **{f'modulo_{m}_activo': ('bool', 'modulos') for m in modulos},
    }
    with app.app_context():                       # init_configuracion los siembra todos
        assert {c.clave for c in Configuracion.query.all()} == set(catalogo)


# ---------- pantalla y apariencia ----------

@pytest.mark.parametrize('pedida,mostrada', [
    (None, 'general'), ('apariencia', 'apariencia'), ('roles', 'roles'), ('modulos', 'modulos'),
    ('actualizaciones', 'actualizaciones'), ('inventada', 'general'),
])
def test_pestanas(admin_client, plantillas, sin_actualizar, pedida, mostrada):
    assert admin_client.get(URL, query_string={'tab': pedida} if pedida else {}).status_code == 200
    nombre, ctx = plantillas[-1]
    assert (nombre, ctx['tab']) == ('configuracion/index.html', mostrada)
    assert bool(sin_actualizar) is (mostrada == 'actualizaciones')     # solo ahí se consulta git


def test_guardar_identidad_y_colores(app, admin_client, mensajes, plantillas):
    guardar(admin_client, destino='general', origen='general',
            empresa_nombre=' Mi taller ', empresa_subtitulo='Lema')
    guardar(admin_client, color_primario='#AA0011', color_secundario='#001122')
    assert mensajes == [('success', 'Configuración actualizada correctamente.')] * 2
    assert leer(app, 'color_primario') == '#aa0011'
    admin_client.get('/auth/profile')                   # llega a todas las plantillas
    ctx = plantillas[-1][1]
    assert (ctx['empresa_nombre'], ctx['empresa_subtitulo']) == ('Mi taller', 'Lema')
    assert (ctx['color_primario'], ctx['color_secundario']) == ('#aa0011', '#001122')


def test_guardar_solo_toca_los_ajustes_del_formulario(app, admin_client):
    guardar(admin_client, instalacion_completada='false', actualizacion_canal='beta', logo_url='x')
    assert leer(app, 'instalacion_completada') is True
    assert leer(app, 'actualizacion_canal') == 'estable'
    assert leer(app, 'logo_url') == 'img/logo_default.png'


def test_un_error_no_guarda_nada_y_se_muestra_una_vez(app, admin_client, mensajes, plantillas):
    guardar(admin_client, empresa_nombre='Nueva', color_primario='rojo', color_secundario='x',
            logo=(png(), 'logo.png'))
    assert mensajes == [('danger', 'No se guardaron los cambios. Revisa los 2 campos marcados.')]
    assert leer(app, 'empresa_nombre') == 'TraviesoPrint'
    assert not os.path.exists(os.path.join(app.config['UPLOAD_FOLDER'], 'logo.png'))
    admin_client.get(URL, query_string={'tab': 'apariencia'})
    ctx = plantillas[-1][1]
    assert set(ctx['errores']) == {'color_primario', 'color_secundario'}
    assert ctx['valores_form']['empresa_nombre'] == 'Nueva'
    admin_client.get(URL, query_string={'tab': 'apariencia'})
    assert plantillas[-1][1]['errores'] == {}


@pytest.mark.parametrize('origen,vuelven,siguen', [
    ('general', ['empresa_nombre'], ['color_primario', 'logo_url']),
    ('apariencia', ['color_primario', 'logo_url'], ['empresa_nombre']),
])
def test_restaurar(app, admin_client, origen, vuelven, siguen):
    cambios = {'empresa_nombre': 'Otra', 'color_primario': '#000000', 'logo_url': 'uploads/logo.png'}
    with app.app_context():
        set_settings(cambios)
    guardar(admin_client, f'{URL}/restaurar', destino=origen, origen=origen)
    por_defecto = ajustes.get_default_settings(cambios)
    for clave in vuelven:
        assert leer(app, clave) == por_defecto[clave]
    for clave in siguen:
        assert leer(app, clave) == cambios[clave]


# ---------- subidas ----------

@pytest.mark.parametrize('campo,clave,ruta,tamano', [
    ('logo', 'logo_url', 'uploads/logo.png', (1200, 600)),
    ('login_bg', 'login_bg_url', 'uploads/login_bg.jpg', (1920, 960)),
    ('favicon', 'favicon_url', 'uploads/favicon.png', (64, 64)),
])
def test_subir_imagen_la_reduce_y_guarda_su_ruta(app, admin_client, campo, clave, ruta, tamano):
    guardar(admin_client, **{campo: (png((2400, 1200)), 'x.png')})
    assert leer(app, clave) == ruta
    carpeta = app.config['UPLOAD_FOLDER']
    assert os.listdir(carpeta) == [os.path.basename(ruta)]       # sin restos .tmp
    with Image.open(os.path.join(carpeta, os.path.basename(ruta))) as img:
        assert img.size == tamano


@pytest.mark.parametrize('campo,archivo,mensaje', [
    ('logo', lambda: (png(), 'logo.gif'), 'El logo debe ser una imagen PNG, JPG o WEBP.'),
    ('logo', lambda: (png(), 'logo'), 'El logo debe ser una imagen PNG, JPG o WEBP.'),
    ('logo', lambda: (io.BytesIO(b''), 'logo.png'), 'El logo está vacío.'),
    ('logo', lambda: (io.BytesIO(b'<svg/>'), 'logo.png'),
     'El logo no es una imagen válida. Usa PNG, JPG o WEBP.'),
    ('logo', lambda: (png(formato='GIF'), 'logo.png'),
     'El logo debe ser PNG, JPG o WEBP. El archivo recibido es GIF.'),
    ('logo', lambda: (io.BytesIO(b'x' * (5 * 1024 * 1024 + 1)), 'logo.png'), 'El logo no puede superar 5 MB.'),
    ('favicon', lambda: (png(), 'favicon.webp'), 'El favicon debe ser una imagen ICO, PNG o JPG.'),
])
def test_subida_rechazada(app, admin_client, mensajes, plantillas, campo, archivo, mensaje):
    guardar(admin_client, **{campo: archivo()})
    assert mensajes == [('danger', 'No se guardaron los cambios. Revisa el campo marcado.')]
    assert os.listdir(app.config['UPLOAD_FOLDER']) == []
    admin_client.get(URL)
    assert plantillas[-1][1]['errores'] == {campo: mensaje}


@pytest.mark.parametrize('formato', ['PNG', 'JPEG'])
def test_imagen_cortada_se_rechaza(app, admin_client, plantillas, formato):
    """WeasyPrint hace que Pillow las acepte en todo el proceso; aquí no, y a él no se le cambia."""
    assert ImageFile.LOAD_TRUNCATED_IMAGES is True
    entera = png((400, 400), formato).getvalue()
    guardar(admin_client, login_bg=(io.BytesIO(entera[:len(entera) // 2]), f'f.{formato.lower()}'))
    admin_client.get(URL)
    assert plantillas[-1][1]['errores'] == {
        'login_bg': 'El fondo de inicio de sesión está dañado o no se pudo procesar. Usa JPG, PNG o WEBP.'}
    assert ImageFile.LOAD_TRUNCATED_IMAGES is True


def test_subir_favicon_borra_los_anteriores(app, admin_client):
    carpeta = app.config['UPLOAD_FOLDER']
    for nombre in ('favicon.ico', 'favicon.txt', 'logo.png'):
        open(os.path.join(carpeta, nombre), 'wb').close()
    guardar(admin_client, favicon=(png(), 'f.png'))
    assert sorted(os.listdir(carpeta)) == ['favicon.png', 'favicon.txt', 'logo.png']


def test_si_no_se_puede_escribir_la_imagen_no_se_guarda_nada(app, admin_client, mensajes, tmp_path):
    ocupado = tmp_path / 'no-es-carpeta'
    ocupado.write_text('')
    app.config['UPLOAD_FOLDER'] = str(ocupado)
    guardar(admin_client, empresa_nombre='Nueva', logo=(png(), 'logo.png'))
    assert mensajes == [('danger', 'No se guardaron los cambios. No se pudo escribir la imagen.')]
    assert leer(app, 'empresa_nombre') == 'TraviesoPrint'


# ---------- módulos ----------

def test_desactivar_y_activar_un_modulo(app, admin_client, mensajes):
    url = f'{URL}/modulos/clientes/estado'
    guardar(admin_client, url, destino='modulos', activo='0')
    assert leer(app, 'modulo_clientes_activo') is False
    mensajes.clear()
    r = admin_client.get('/clientes/')                         # tampoco entra el admin
    assert (r.status_code, r.headers['Location']) == (302, '/')
    assert mensajes == [('warning', 'El módulo Clientes está desactivado.')]
    r = admin_client.get('/clientes/', headers={'X-Requested-With': 'XMLHttpRequest'})
    assert r.status_code == 403
    assert r.get_json() == {'ok': False, 'error': 'El módulo Clientes está desactivado.'}
    assert admin_client.get('/ordenes/').status_code == 200
    guardar(admin_client, url, destino='modulos', activo='on')
    assert admin_client.get('/clientes/').status_code == 200


def test_desactivar_usuarios_deja_login_y_perfil(app, client, admin_client):
    guardar(admin_client, f'{URL}/modulos/usuarios/estado', destino='modulos')
    assert admin_client.get('/auth/admin/users').headers['Location'] == '/'
    assert admin_client.get('/auth/profile').status_code == 200
    assert client.get('/auth/login').status_code == 200


def test_sin_sesion_un_modulo_desactivado_pide_login(app, client):
    with app.app_context():
        set_setting('modulo_clientes_activo', False)
    assert '/auth/login' in client.get('/clientes/').headers['Location']


@pytest.mark.parametrize('modulo', ['configuracion', 'dashboard', 'inventado'])
def test_modulos_que_no_se_pueden_cambiar(app, admin_client, modulo):
    assert admin_client.post(f'{URL}/modulos/{modulo}/estado').status_code == 404
    with app.app_context():
        assert is_module_enabled(modulo) is True


# ---------- roles ----------

def rol_id(app, nombre):
    with app.app_context():
        rol = Rol.get_by_nombre(nombre)
        return rol.id if rol else None


def permisos(app, nombre):
    with app.app_context():
        return Rol.get_by_nombre(nombre).permisos_set()


def post_rol(app, cliente, accion, rol, **datos):
    """POST a un rol existente, que vuelve a la pestaña con ese rol elegido."""
    rid = rol_id(app, rol)
    r = cliente.post(f'{URL}/roles/{rid}/{accion}', data=datos)
    assert (r.status_code, r.headers['Location']) == (302, f'{URL}?tab=roles&rol={rid}')


@pytest.fixture
def jefe(app, admin_client, mensajes):
    """Rol personalizado «jefe», copia de operario."""
    admin_client.post(f'{URL}/roles/crear', data={'nombre': 'jefe', 'copiar_de': 'operario'})
    mensajes.clear()
    return rol_id(app, 'jefe')


def test_crear_rol(app, admin_client, mensajes):
    r = admin_client.post(f'{URL}/roles/crear', data={
        'nombre': ' Jefe-Taller ', 'descripcion': 'Turno', 'copiar_de': 'operario'})
    rid = rol_id(app, 'jefe-taller')
    assert r.headers['Location'] == f'{URL}?tab=roles&rol={rid}'
    assert mensajes == [
        ('success', 'Rol "Jefe Taller" creado correctamente. Ahora puedes ajustar sus permisos.')]
    with app.app_context():
        rol = db.session.get(Rol, rid)
        assert (rol.etiqueta, rol.descripcion, rol.es_sistema) == ('Jefe Taller', 'Turno', False)
    assert permisos(app, 'jefe-taller') == permisos(app, 'operario')


def test_crear_rol_copiando_admin_o_de_cero(app, admin_client):
    admin_client.post(f'{URL}/roles/crear', data={'nombre': 'total', 'copiar_de': 'admin'})
    admin_client.post(f'{URL}/roles/crear', data={'nombre': 'nada', 'etiqueta': 'Sin permisos'})
    assert permisos(app, 'total') == permisos(app, 'admin') and len(permisos(app, 'total')) == 20
    assert permisos(app, 'nada') == set()


@pytest.mark.parametrize('datos,campo', [
    ({'nombre': '1jefe'}, 'nombre'), ({'nombre': 'x'}, 'nombre'), ({'nombre': 'con espacio'}, 'nombre'),
    ({'nombre': 'a' * 21}, 'nombre'), ({'nombre': 'Operario'}, 'nombre'),
    ({'etiqueta': 'x' * 61}, 'etiqueta'), ({'descripcion': 'x' * 256}, 'descripcion'),
    ({'copiar_de': 'inventado'}, 'copiar_de'),
])
def test_crear_rol_rechazado(app, admin_client, mensajes, plantillas, datos, campo):
    guardar(admin_client, f'{URL}/roles/crear', destino='roles', **{'nombre': 'jefe', **datos})
    assert mensajes == [('danger', 'Revisa los datos del rol.')]
    assert rol_id(app, 'jefe') is None
    admin_client.get(URL, query_string={'tab': 'roles'})
    estado = plantillas[-1][1]['role_state']
    assert estado['modal'] == 'crear' and set(estado['errores']) == {campo}


def test_guardar_permisos(app, admin_client, jefe, crear_usuario):
    crear_usuario('ana', role='jefe')
    ana = app.test_client()
    login(ana, ('ana', 'Clave-Test-123'))
    assert ana.get('/clientes/').status_code == 302
    post_rol(app, admin_client, 'permisos', 'jefe',
             permisos=['clientes:edit', 'ordenes:view', 'ordenes:borrar', 'inventado:view', 'sin-dos-puntos'])
    # Gestionar añade Ver, lo desconocido se descarta y lo no marcado se quita.
    assert permisos(app, 'jefe') == {'clientes:edit', 'clientes:view', 'ordenes:view'}
    assert ana.get('/clientes/').status_code == 200
    post_rol(app, admin_client, 'permisos', 'jefe')
    assert permisos(app, 'jefe') == set()


def test_rol_admin_protegido(app, admin_client, mensajes):
    post_rol(app, admin_client, 'editar', 'admin', etiqueta='Otro')
    post_rol(app, admin_client, 'permisos', 'admin', permisos=['ordenes:view'])
    post_rol(app, admin_client, 'eliminar', 'admin')
    assert mensajes == [
        ('warning', 'El rol Administrador es protegido y no se puede modificar.'),
        ('warning', 'El rol Administrador tiene todos los permisos de forma inherente y no se pueden editar.'),
        ('warning', 'Los roles de sistema no se pueden eliminar.')]


def test_nadie_se_quita_a_si_mismo_configuracion(app, jefe):
    """Desde la web solo llega el admin; el servicio conserva la protección."""
    with app.app_context():
        rol = db.session.get(Rol, jefe)
        with pytest.raises(RoleServiceError, match='No puedes quitarte a ti mismo'):
            guardar_permisos_rol(rol, ['configuracion:view'], User(username='ana', role='jefe'))
        assert guardar_permisos_rol(rol, ['configuracion:edit'], User(username='ana', role='jefe')) == {
            ('configuracion', 'edit'), ('configuracion', 'view')}


def test_renombrar_rol_arrastra_usuarios_permisos_y_workflow(app, admin_client, jefe, crear_usuario):
    uid = crear_usuario('ana', role='jefe')
    with app.app_context():
        set_setting('workflow_config', {
            'columnas': [], 'permisos_mover': {'jefe': ['listo']},
            'movimiento_notificaciones': {'a->b': ['jefe', 'operario']}})
    antes = permisos(app, 'jefe')
    r = admin_client.post(f'{URL}/roles/{jefe}/editar', data={'nombre': 'Capataz', 'etiqueta': 'Capataz'})
    assert r.headers['Location'] == f'{URL}?tab=roles&rol={jefe}'
    assert rol_id(app, 'jefe') is None and permisos(app, 'capataz') == antes
    with app.app_context():
        assert db.session.get(User, uid).role == 'capataz'
        assert Permiso.query.filter_by(rol='jefe').count() == 0
        assert get_setting('workflow_config') == {
            'columnas': [], 'permisos_mover': {'capataz': ['listo']},
            'movimiento_notificaciones': {'a->b': ['capataz', 'operario']}}


def test_rol_de_sistema_cambia_de_etiqueta_pero_no_de_nombre(app, admin_client):
    post_rol(app, admin_client, 'editar', 'operario', nombre='otro', etiqueta='Taller')
    with app.app_context():
        assert Rol.get_by_nombre('operario').etiqueta == 'Taller'
    assert rol_id(app, 'otro') is None


@pytest.mark.parametrize('datos,campo', [
    ({'etiqueta': ''}, 'etiqueta'), ({'nombre': 'manager'}, 'nombre'), ({'nombre': '¡no!'}, 'nombre')])
def test_editar_rol_rechazado(app, admin_client, jefe, mensajes, plantillas, datos, campo):
    post_rol(app, admin_client, 'editar', 'jefe', **{'nombre': 'jefe', 'etiqueta': 'Jefe', **datos})
    assert mensajes == [('danger', 'Revisa los datos del rol.')]
    admin_client.get(URL, query_string={'tab': 'roles'})
    estado = plantillas[-1][1]['role_state']
    assert (estado['modal'], estado['rol_id'], set(estado['errores'])) == ('editar', jefe, {campo})


def test_eliminar_rol(app, admin_client, jefe, crear_usuario, mensajes):
    uid = crear_usuario('ana', role='jefe')
    with app.app_context():
        set_setting('workflow_config', {
            'permisos_mover': {'jefe': ['listo']}, 'movimiento_notificaciones': {'a->b': ['jefe']}})
    post_rol(app, admin_client, 'eliminar', 'jefe')
    assert mensajes[0][0] == 'warning' and '1 usuario(s) asignado(s)' in mensajes[0][1]
    with app.app_context():
        db.session.get(User, uid).role = 'operario'
        db.session.commit()
    guardar(admin_client, f'{URL}/roles/{jefe}/eliminar', destino='roles')
    assert rol_id(app, 'jefe') is None
    with app.app_context():
        assert Permiso.query.filter_by(rol='jefe').count() == 0
        assert get_setting('workflow_config') == {
            'permisos_mover': {}, 'movimiento_notificaciones': {'a->b': []}}


@pytest.mark.parametrize('accion', ['editar', 'permisos', 'eliminar'])
def test_rol_que_no_existe_da_404(admin_client, accion):
    assert admin_client.post(f'{URL}/roles/999/{accion}').status_code == 404


# ---------- actualizaciones (sin git ni deploy.sh) ----------

def test_canal_de_actualizaciones(app, admin_client, sin_actualizar):
    for enviado, guardado in (('beta', 'beta'), ('inventado', 'estable')):
        guardar(admin_client, f'{URL}/actualizaciones/canal', destino='actualizaciones',
                actualizacion_canal=enviado)
        assert leer(app, 'actualizacion_canal') == guardado


def test_aplicar_actualizacion_usa_el_canal_guardado(app, admin_client, mensajes, sin_actualizar, monkeypatch):
    with app.app_context():
        set_setting('actualizacion_canal', 'beta')
    url = f'{URL}/actualizaciones/aplicar'
    guardar(admin_client, url, destino='actualizaciones', actualizacion_canal='estable')
    assert sin_actualizar == [('comprobar', 'beta'), ('aplicar', 'beta')]
    assert mensajes[-1][0] == 'success' and 'Reinicia el servidor' in mensajes[-1][1]

    def falla(canal):
        raise updates.UpdateError('sin red')
    monkeypatch.setattr(updates, 'aplicar_actualizacion', falla)
    guardar(admin_client, url, destino='actualizaciones')
    assert mensajes[-1] == ('danger', 'No se pudo actualizar: sin red')


def test_no_actualiza_si_la_instalacion_va_por_delante(app, admin_client, mensajes, sin_actualizar, monkeypatch):
    # Con commits locales sin subir y nada nuevo en el remoto, actualizar
    # descartaría esos cambios: ni se ofrece el botón ni se ejecuta deploy.sh.
    estado = {'disponible': True, 'canal': 'beta', 'rama': 'beta', 'rama_objetivo': 'beta',
              'etiqueta_canal': 'Beta', 'ramas': {}, 'commits_nuevos': [],
              'objetivo': {'existe': True, 'adelante': 3, 'detras': 0,
                           'commit': {'short': 'abc1234', 'titulo': 't', 'fecha': 'f', 'sha': 'abc'}},
              'cambio_de_rama': False, 'actualizacion_disponible': False,
              'al_dia': True, 'por_delante': True}
    monkeypatch.setattr(updates, 'comprobar_actualizaciones', lambda canal='estable', fetch=True: estado)
    with app.app_context():
        set_setting('actualizacion_canal', 'beta')
    html = admin_client.get(URL, query_string={'tab': 'actualizaciones'}).get_data(as_text=True)
    assert 'va por delante' in html and 'Actualizar a Beta' not in html
    guardar(admin_client, f'{URL}/actualizaciones/aplicar', destino='actualizaciones')
    assert sin_actualizar == []
    assert mensajes[-1][0] == 'info'


def test_actualizar_es_solo_para_el_rol_admin(app, client, crear_usuario, mensajes, plantillas, sin_actualizar):
    with app.app_context():
        Permiso.set_permission('manager', 'configuracion', 'view', True)
        Permiso.set_permission('manager', 'configuracion', 'edit', True)
    crear_usuario('ana', role='manager')
    login(client, ('ana', 'Clave-Test-123'))
    for accion in ('canal', 'aplicar'):
        guardar(client, f'{URL}/actualizaciones/{accion}', destino='general', actualizacion_canal='beta')
        assert mensajes[-1][0] == 'danger' and 'Solo el administrador' in mensajes[-1][1]
    client.get(URL, query_string={'tab': 'actualizaciones'})
    assert plantillas[-1][1]['tab'] == 'general'
    assert sin_actualizar == [] and leer(app, 'actualizacion_canal') == 'estable'


# ---------- direcciones antiguas ----------

@pytest.mark.parametrize('antigua,nueva', [
    ('/admin/configuracion?tab=roles', '/configuracion?tab=roles'),
    ('/admin/roles/crear', '/configuracion/roles/crear'),
    ('/admin/roles/3/editar', '/configuracion/roles/3/editar'),
    ('/admin/roles/3/permisos', '/configuracion/roles/3/permisos'),
    ('/admin/roles/3/eliminar', '/configuracion/roles/3/eliminar'),
])
def test_urls_antiguas_redirigen_conservando_el_post(client, antigua, nueva):
    r = client.post(antigua)
    assert (r.status_code, r.headers['Location']) == (307, nueva)


def test_estilo_del_fondo_se_guarda_sin_subir_imagen(app, admin_client, mensajes):
    assert leer(app, 'login_bg_estilo') == 'normal'
    guardar(admin_client, login_bg_estilo='borroso')
    assert mensajes == [('success', 'Configuración actualizada correctamente.')]
    assert leer(app, 'login_bg_estilo') == 'borroso'
    assert leer(app, 'login_bg_url') == 'img/login_bg_default.jpg'   # la imagen no cambia
    admin_client.post('/auth/logout')
    assert b'class="login-bg-borroso"' in admin_client.get('/auth/login').data


def test_estilo_del_fondo_invalido_no_se_guarda(app, admin_client, mensajes):
    guardar(admin_client, login_bg_estilo='neon')
    assert mensajes[0][0] == 'danger'
    assert leer(app, 'login_bg_estilo') == 'normal'

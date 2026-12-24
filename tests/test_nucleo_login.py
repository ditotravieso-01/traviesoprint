"""Núcleo B1: login, límite de intentos, sesión, LDAP (simulado) y contraseñas.

Fijan el comportamiento actual, también el que parece un fallo (marcado FALLO);
la lista está en la sección 35 de la documentación.
"""
from types import SimpleNamespace

import ldap3
import pytest

from app import db
from app.models import User
from app.services.auth_service import AuthService
from tests.conftest import ADMIN, OPERARIO, login

DIA = 24 * 3600
MAL = ('danger', 'Usuario o contraseña incorrectos, o cuenta desactivada.')


def con_sesion(cliente):
    """True si el cliente tiene sesión iniciada (el perfil no pide permisos)."""
    r = cliente.get('/auth/profile')
    if r.status_code == 200:
        return True
    assert r.status_code == 302 and '/auth/login' in r.headers['Location']
    return False


def usuario(app, username):
    with app.app_context():
        return db.session.query(User).filter_by(username=username).one_or_none()


# ---------- entrar ----------

def test_login_correcto_va_al_inicio_y_saluda(client, mensajes):
    r = login(client, ADMIN)
    assert (r.status_code, r.headers['Location']) == (302, '/')
    assert mensajes == [('success', 'Bienvenido admin_test')]
    assert con_sesion(client)


@pytest.mark.parametrize('datos', [
    {'username': ADMIN[0], 'password': 'mala'},
    {'username': 'no_existe', 'password': 'x'},
    {'username': '', 'password': ''},
    {'username': ADMIN[0]},
    {},
    {'username': ADMIN[0].upper(), 'password': ADMIN[1]},      # distingue mayúsculas
    {'username': f' {ADMIN[0]} ', 'password': ADMIN[1]},       # no quita espacios
])
def test_login_malo_muestra_el_formulario_con_un_mensaje_generico(client, mensajes, plantillas, datos):
    r = client.post('/auth/login', data=datos)
    assert r.status_code == 200
    assert mensajes == [MAL]
    assert plantillas[-1][0] == 'login.html'
    assert not con_sesion(client)


def test_cuenta_desactivada_no_entra(client, crear_usuario, mensajes):
    crear_usuario('baja', is_active=False)
    assert login(client, ('baja', 'Clave-Test-123')).status_code == 200
    assert mensajes == [MAL]


def test_cuenta_sin_contrasena_local_no_entra(client, crear_usuario):
    crear_usuario('solo_ad', password=None, ldap_dn='CN=x')
    assert login(client, ('solo_ad', 'loquesea')).status_code == 200


@pytest.mark.parametrize('destino,final', [
    ('/ordenes/?page=2', '/ordenes/?page=2'),
    ('https://malo.example/', '/'),
    ('//malo.example/', '/'),
    ('///malo.example/', '/'),
    ('/\\malo.example', '/'),
    ('ordenes', '/'),
    ('', '/'),
])
def test_next_solo_admite_rutas_internas(client, destino, final):
    r = client.post('/auth/login', query_string={'next': destino},
                    data={'username': ADMIN[0], 'password': ADMIN[1]})
    assert r.headers['Location'] == final


def test_sin_sesion_se_guarda_a_donde_iba(client, mensajes):
    r = client.get('/ordenes/?page=2')
    assert r.headers['Location'] == '/auth/login?next=%2Fordenes%2F%3Fpage%3D2'
    assert mensajes == [('warning', 'Por favor, inicia sesión para acceder.')]


def test_con_sesion_el_login_no_cambia_de_usuario(admin_client, plantillas):
    r = login(admin_client, OPERARIO)
    assert (r.status_code, r.headers['Location']) == (302, '/')
    admin_client.get('/auth/profile')
    assert plantillas[-1][1]['current_user'].username == ADMIN[0]


# ---------- límite de intentos ----------

def test_bloqueado_ni_la_contrasena_buena_entra(client, mensajes, plantillas):
    for _ in range(5):
        assert login(client, (ADMIN[0], 'mala')).status_code == 200
    r = login(client, ADMIN)
    assert r.status_code == 429
    assert mensajes[-1] == (
        'danger', 'Demasiados intentos fallidos. Espera un minuto antes de volver a intentarlo.')
    assert plantillas[-1][0] == 'login.html'
    assert client.get('/auth/login').status_code == 200         # ver el formulario no se limita
    assert not con_sesion(client)


def test_el_bloqueo_se_quita_al_pasar_el_minuto(client, avanzar_reloj):
    for _ in range(6):
        login(client, (ADMIN[0], 'mala'))
    assert login(client, ADMIN).status_code == 429
    avanzar_reloj(61)
    assert login(client, ADMIN).status_code == 302


def test_el_limite_es_por_ip_y_no_por_usuario(client):
    def entrar(ip, credenciales):
        return client.post('/auth/login', headers={'X-Forwarded-For': ip},
                           data={'username': credenciales[0], 'password': credenciales[1]}).status_code
    for i in range(5):
        assert entrar('10.0.0.1', (f'usuario{i}', 'mala')) == 200
    assert entrar('10.0.0.1', ADMIN) == 429
    # Solo se cree al último proxy: lo que añada el cliente delante no cambia la IP.
    assert entrar('10.9.9.9, 10.0.0.1', ADMIN) == 429
    assert entrar('10.0.0.2', ADMIN) == 302


def test_acertar_no_borra_los_fallos_anteriores(app):
    for _ in range(4):
        login(app.test_client(), (ADMIN[0], 'mala'))
    assert login(app.test_client(), ADMIN).status_code == 302
    assert login(app.test_client(), (ADMIN[0], 'mala')).status_code == 200
    assert login(app.test_client(), ADMIN).status_code == 429


def test_el_limite_se_lee_de_la_configuracion_en_cada_peticion(app, client):
    app.config['LOGIN_RATE_LIMIT'] = '2 per minute'
    for _ in range(2):
        assert login(client, (ADMIN[0], 'mala')).status_code == 200
    assert login(client, ADMIN).status_code == 429


# ---------- cerrar sesión ----------

@pytest.mark.parametrize('metodo', ['get', 'post'])
def test_logout_por_get_y_por_post(admin_client, mensajes, metodo):
    r = getattr(admin_client, metodo)('/auth/logout')
    assert (r.status_code, r.headers['Location']) == (302, '/auth/login')
    assert mensajes == [('success', 'Sesión cerrada correctamente. Hasta luego, admin_test.')]
    assert not con_sesion(admin_client)


@pytest.mark.parametrize('origen,sigue', [
    ('cross-site', True), ('same-site', True), ('same-origin', False), ('none', False)])
def test_logout_por_get_desde_otra_web_no_cierra_la_sesion(admin_client, origen, sigue):
    admin_client.get('/auth/logout', headers={'Sec-Fetch-Site': origen})
    assert con_sesion(admin_client) is sigue


def test_logout_sin_sesion_manda_al_login(client):
    assert '/auth/login' in client.get('/auth/logout').headers['Location']


def test_logout_borra_tambien_el_recordarme(client):
    client.post('/auth/login', data={'username': ADMIN[0], 'password': ADMIN[1], 'remember': 'on'})
    assert client.get_cookie('remember_token')
    client.post('/auth/logout')
    assert not client.get_cookie('remember_token')
    assert not con_sesion(client)


# ---------- duración de la sesión ----------

def test_la_sesion_dura_hasta_cerrar_el_navegador(client):
    r = login(client, ADMIN)
    cookies = r.headers.getlist('Set-Cookie')
    assert len(cookies) == 1 and cookies[0].startswith('session=')
    assert 'Expires' not in cookies[0] and 'Max-Age' not in cookies[0]


def test_la_sesion_caduca_a_los_31_dias(admin_client, avanzar_reloj):
    assert con_sesion(admin_client)
    avanzar_reloj(30 * DIA)
    assert con_sesion(admin_client)
    avanzar_reloj(32 * DIA)
    assert not con_sesion(admin_client)


def test_usar_la_app_sin_cambiar_la_sesion_no_la_renueva(admin_client, avanzar_reloj):
    admin_client.get('/auth/profile')                 # consume el saludo pendiente
    antes = admin_client.get_cookie('session').value
    avanzar_reloj(20 * DIA)
    assert 'Set-Cookie' not in admin_client.get('/auth/profile').headers
    assert admin_client.get_cookie('session').value == antes


def test_recordarme_abre_una_sesion_nueva(client, avanzar_reloj):
    r = client.post('/auth/login', data={
        'username': ADMIN[0], 'password': ADMIN[1], 'remember': 'on'})
    recordar = next(c for c in r.headers.getlist('Set-Cookie') if c.startswith('remember_token='))
    assert 'Expires' in recordar and 'HttpOnly' in recordar and 'SameSite=Lax' in recordar
    client.delete_cookie('session')
    assert con_sesion(client)
    with client.session_transaction() as s:
        assert s['_fresh'] is False                   # entró por la cookie, no por contraseña
    avanzar_reloj(32 * DIA)                           # sesión caducada, recordarme no
    assert con_sesion(client)


def test_solo_recordarme_con_valor_on(client):
    client.post('/auth/login', data={'username': ADMIN[0], 'password': ADMIN[1], 'remember': '1'})
    assert not client.get_cookie('remember_token')


@pytest.mark.parametrize('cambio', ['desactivar', 'eliminar'])
def test_desactivar_o_eliminar_corta_la_sesion_al_momento(app, operario_client, cambio):
    assert con_sesion(operario_client)
    with app.app_context():
        u = db.session.query(User).filter_by(username=OPERARIO[0]).one()
        if cambio == 'desactivar':
            u.is_active = False
        else:
            db.session.delete(u)
        db.session.commit()
    assert not con_sesion(operario_client)


def test_cambiar_de_navegador_no_corta_la_sesion(admin_client):
    r = admin_client.get('/auth/profile', headers={'User-Agent': 'Otro navegador'})
    assert r.status_code == 200


# ---------- cambiar contraseña ----------

NUEVA = 'Nueva-Clave-9'


def cambiar(cliente, actual=ADMIN[1], nueva=NUEVA, repetir=NUEVA):
    return cliente.post('/auth/change-password', data={
        'current_password': actual, 'new_password': nueva, 'confirm_password': repetir})


def test_cambiar_contrasena(app, admin_client, mensajes):
    r = cambiar(admin_client)
    assert (r.status_code, r.headers['Location']) == (302, '/auth/profile')
    assert mensajes == [('success', 'Contraseña actualizada correctamente.')]
    assert login(app.test_client(), ADMIN).status_code == 200
    assert login(app.test_client(), (ADMIN[0], NUEVA)).status_code == 302


@pytest.mark.parametrize('datos,mensaje', [
    ({'actual': 'mala'}, 'Contraseña actual incorrecta.'),
    ({'repetir': 'otra'}, 'Las contraseñas no coinciden.'),
    ({'nueva': '12345', 'repetir': '12345'}, 'La contraseña debe tener al menos 6 caracteres.'),
])
def test_cambiar_contrasena_rechazada(app, admin_client, mensajes, plantillas, datos, mensaje):
    assert cambiar(admin_client, **datos).status_code == 200
    assert mensajes == [('danger', mensaje)]
    assert plantillas[-1][0] == 'change_password.html'
    assert login(app.test_client(), ADMIN).status_code == 302


def con_recordarme(app, credenciales):
    c = app.test_client()
    c.post('/auth/login', data={'username': credenciales[0], 'password': credenciales[1], 'remember': 'on'})
    return c


def por_pantalla(cliente):
    return cambiar(cliente)


def por_perfil(cliente):
    return cliente.post('/auth/update-profile', data={
        'current_password': ADMIN[1], 'new_password': NUEVA, 'confirm_password': NUEVA})


def por_reseteo(cliente):
    return cliente.post('/auth/admin/user/1/reset-password', data={
        'new_password': NUEVA, 'confirm_password': NUEVA})


@pytest.mark.parametrize('cambio', [por_pantalla, por_perfil, por_reseteo])
def test_cambiar_contrasena_cierra_las_otras_sesiones(app, cambio):
    yo, otro = con_recordarme(app, ADMIN), con_recordarme(app, ADMIN)
    cambio(yo)
    assert con_sesion(yo)
    assert not con_sesion(otro)                       # ni con su cookie de recordarme
    yo.delete_cookie('session')
    assert con_sesion(yo)                             # la suya se ha renovado


def test_cambiar_contrasena_no_activa_recordarme(admin_client):
    cambiar(admin_client)
    assert con_sesion(admin_client) and not admin_client.get_cookie('remember_token')


def test_resetear_la_contrasena_de_otro_cierra_sus_sesiones(app, admin_client, operario_client):
    uid = usuario(app, OPERARIO[0]).id
    admin_client.post(f'/auth/admin/user/{uid}/reset-password', data={
        'new_password': NUEVA, 'confirm_password': NUEVA})
    assert con_sesion(admin_client) and not con_sesion(operario_client)


@pytest.mark.parametrize('valor', ['1', '1:', '1:falsa', 'x', ''])
def test_sesion_sin_huella_valida_no_entra(client, valor):
    with client.session_transaction() as s:
        s['_user_id'] = valor
    assert not con_sesion(client)


@pytest.mark.parametrize('datos,mensaje', [
    ({'current_password': ADMIN[1]}, 'La contraseña debe tener al menos 6 caracteres.'),
    ({}, 'Contraseña actual incorrecta.'),
])
def test_cambiar_contrasena_sin_campos(app, admin_client, mensajes, datos, mensaje):
    app.config['PROPAGATE_EXCEPTIONS'] = False
    assert admin_client.post('/auth/change-password', data=datos).status_code == 200
    assert mensajes == [('danger', mensaje)]


def test_usuario_ldap_no_cambia_la_contrasena_aqui(app, client, crear_usuario, mensajes):
    crear_usuario('de_ad', ldap_dn='CN=de_ad')
    login(client, ('de_ad', 'Clave-Test-123'))
    mensajes.clear()
    for r in (client.get('/auth/change-password'), cambiar(client, actual='Clave-Test-123')):
        assert (r.status_code, r.headers['Location']) == (302, '/auth/profile')
    assert [c for c, _ in mensajes] == ['info', 'info']
    assert login(app.test_client(), ('de_ad', 'Clave-Test-123')).status_code == 302


# ---------- LDAP, siempre simulado ----------

class DirectorioFalso:
    """Sustituye a ldap3: guarda cómo se llamó y responde lo que diga la prueba."""

    def __init__(self):
        self.usuarios = {}
        self.fallo = None
        self.conexiones = []
        self.servidor = None

    def alta(self, sam, password, mail=None, dn='CN=prueba,DC=ejemplo'):
        def attr(valor):
            return SimpleNamespace(value=valor) if valor else None
        self.usuarios[sam] = (password, SimpleNamespace(
            mail=attr(mail), distinguishedName=attr(dn)))

    def servir(self, host, **opciones):
        self.servidor = (host, opciones)
        return self.servidor

    def conectar(self, server, user, password, **opciones):
        if self.fallo:
            raise self.fallo
        sam = user.split('@')[0]
        clave, entrada = self.usuarios.get(sam, (None, None))
        conn = SimpleNamespace(
            user=user, bound=clave is not None and clave == password, result='simulado',
            entries=[], filtro=None, cerrada=False)

        def search(search_base, search_filter, attributes):
            conn.base, conn.filtro = search_base, search_filter
            conn.entries = [entrada] if entrada else []

        def unbind():
            conn.cerrada = True
        conn.search, conn.unbind = search, unbind
        self.conexiones.append(conn)
        return conn


@pytest.fixture
def ldap(app, monkeypatch):
    falso = DirectorioFalso()
    monkeypatch.setattr(ldap3, 'Tls', lambda **k: k)
    monkeypatch.setattr(ldap3, 'Server', falso.servir)
    monkeypatch.setattr(ldap3, 'Connection', falso.conectar)
    app.config.update(
        LDAP_ENABLED=True, LDAP_SERVER='dc.ejemplo.test', LDAP_PORT=636, LDAP_USE_SSL=True,
        LDAP_BASE_DN='DC=ejemplo,DC=test', LDAP_DOMAIN='ejemplo.test', LDAP_TIMEOUT=3)
    return falso


def test_ldap_desactivado_no_se_consulta(app, client, ldap):
    app.config['LDAP_ENABLED'] = False
    ldap.alta('ana', 'Clave-AD')
    assert login(client, ('ana', 'Clave-AD')).status_code == 200
    assert ldap.conexiones == []


@pytest.mark.parametrize('escrito', ['ana', 'ANA', ' ana ', 'EJEMPLO\\ana', 'ana@ejemplo.test'])
def test_ldap_primera_entrada_crea_el_usuario_como_operario(app, client, ldap, escrito):
    ldap.alta('ana', 'Clave-AD', mail='ana@ejemplo.test')
    assert login(client, (escrito, 'Clave-AD')).status_code == 302
    u = usuario(app, 'ana')
    assert (u.role, u.is_active, u.email) == ('operario', True, 'ana@ejemplo.test')
    assert u.is_ldap_user() and u.password_hash is None
    conn, = ldap.conexiones
    assert conn.user == 'ana@ejemplo.test'
    assert (conn.base, conn.filtro) == ('DC=ejemplo,DC=test', '(sAMAccountName=ana)')
    assert conn.cerrada
    host, opciones = ldap.servidor
    assert host == 'dc.ejemplo.test'
    assert (opciones['port'], opciones['use_ssl'], opciones['connect_timeout']) == (636, True, 3)


def test_ldap_escapa_el_filtro(app, client, ldap):
    ldap.alta('a*)(b', 'Clave-AD')
    login(client, ('a*)(b', 'Clave-AD'))
    assert ldap.conexiones[0].filtro == '(sAMAccountName=a\\2a\\29\\28b)'


def test_ldap_conserva_el_rol_y_actualiza_el_email(app, client, crear_usuario, ldap):
    crear_usuario('ana', role='comercial', password=None, ldap_dn='CN=viejo', email='vieja@x.test')
    ldap.alta('ana', 'Clave-AD', mail='nueva@x.test', dn='CN=nuevo')
    assert login(client, ('ana', 'Clave-AD')).status_code == 302
    u = usuario(app, 'ana')
    assert (u.role, u.email, u.ldap_dn) == ('comercial', 'nueva@x.test', 'CN=nuevo')


@pytest.mark.parametrize('correo_previo', [None, 'ana@x.test'])
def test_ldap_entra_aunque_su_correo_lo_tenga_otra_cuenta(
        app, client, crear_usuario, ldap, caplog, correo_previo):
    crear_usuario('otro', email='repetido@x.test')
    crear_usuario('ana', password=None, ldap_dn='CN=viejo', email=correo_previo)
    ldap.alta('ana', 'Clave-AD', mail='repetido@x.test', dn='CN=nuevo')
    assert login(client, ('ana', 'Clave-AD')).status_code == 302
    assert con_sesion(client)
    u = usuario(app, 'ana')
    assert (u.email, u.ldap_dn) == (correo_previo, 'CN=nuevo')
    assert usuario(app, 'otro').email == 'repetido@x.test'
    assert 'LDAP: el correo de ana ya lo usa otra cuenta; no se actualiza' in caplog.messages
    assert 'Clave-AD' not in caplog.text


def test_ldap_crea_sin_correo_al_usuario_nuevo_si_esta_ocupado(app, client, crear_usuario, ldap):
    crear_usuario('otro', email='repetido@x.test')
    ldap.alta('ana', 'Clave-AD', mail='repetido@x.test')
    assert login(client, ('ana', 'Clave-AD')).status_code == 302
    u = usuario(app, 'ana')
    assert (u.role, u.email, u.is_ldap_user()) == ('operario', None, True)


def test_ldap_copia_el_correo_libre_y_lo_conserva_al_volver_a_entrar(
        app, client, crear_usuario, ldap, caplog):
    crear_usuario('otro', email='otro@x.test')
    ldap.alta('ana', 'Clave-AD', mail='ana@x.test')
    for _ in range(2):   # la segunda vez el correo ya es suyo: no cuenta como repetido
        assert login(app.test_client(), ('ana', 'Clave-AD')).status_code == 302
        assert usuario(app, 'ana').email == 'ana@x.test'
    assert 'ya lo usa otra cuenta' not in caplog.text


def test_ldap_un_error_al_guardar_no_rompe_el_login(app, client, ldap, mensajes):
    ldap.alta('ana', 'Clave-AD', dn=['no', 'se', 'puede', 'guardar'])
    assert login(client, ('ana', 'Clave-AD')).status_code == 200
    assert mensajes == [MAL]
    assert usuario(app, 'ana') is None


@pytest.mark.parametrize('fallo', [
    None,
    ldap3.core.exceptions.LDAPSocketOpenError('sin red'),
    ldap3.core.exceptions.LDAPBindError('rechazado'),
    RuntimeError('inesperado'),
])
def test_si_ldap_falla_se_prueba_la_cuenta_local(app, client, ldap, fallo):
    ldap.fallo = fallo
    assert login(client, ADMIN).status_code == 302
    assert not usuario(app, ADMIN[0]).is_ldap_user()


def test_ldap_sin_ficha_en_el_directorio_no_entra(app, client, ldap):
    ldap.usuarios['ana'] = ('Clave-AD', None)
    assert login(client, ('ana', 'Clave-AD')).status_code == 200
    assert usuario(app, 'ana') is None
    assert ldap.conexiones[0].cerrada


def test_ldap_no_se_llama_sin_contrasena(client, ldap):
    login(client, ('ana', ''))
    assert ldap.conexiones == []


def test_ldap_no_reactiva_una_cuenta_desactivada(app, client, crear_usuario, ldap, mensajes):
    crear_usuario('ana', password=None, ldap_dn='CN=ana', is_active=False)
    ldap.alta('ana', 'Clave-AD')
    assert login(client, ('ana', 'Clave-AD')).status_code == 200
    assert mensajes == [MAL]
    assert usuario(app, 'ana').is_active is False
    assert ldap.conexiones[0].cerrada


@pytest.mark.parametrize('cuenta', [ADMIN, OPERARIO])
def test_ldap_no_entra_en_una_cuenta_local_del_mismo_nombre(app, client, ldap, cuenta):
    ldap.alta(cuenta[0], 'Clave-AD', mail='otro@x.test')
    assert login(client, (cuenta[0], 'Clave-AD')).status_code == 200
    assert login(client, cuenta).status_code == 302   # el dueño entra con su contraseña local
    u = usuario(app, cuenta[0])
    assert not u.is_ldap_user() and u.email is None


def test_ldap_sigue_entrando_en_una_cuenta_ya_vinculada_con_contrasena(client, crear_usuario, ldap):
    crear_usuario('ana', ldap_dn='CN=ana')
    ldap.alta('ana', 'Clave-AD')
    assert login(client, ('ana', 'Clave-AD')).status_code == 302


def test_create_local_admin(app):
    with app.app_context():
        assert AuthService.create_local_admin('jefe', 'Clave-123').role == 'admin'
        with pytest.raises(ValueError, match='El usuario jefe ya existe'):
            AuthService.create_local_admin('jefe', 'otra')

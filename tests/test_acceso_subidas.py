"""Los archivos de clientes y órdenes solo se abren con sesión y permiso."""
from datetime import date

import pytest

from app import db
from app.models import ArchivoAdjunto, EtiquetaFavorita, Order, Permiso

PDF = b'%PDF-1.4 prueba'


@pytest.fixture
def subidas(app, tmp_path):
    """Carpeta static/ temporal con uploads/ dentro, como en producción."""
    static = tmp_path / 'static'
    raiz = static / 'uploads'
    for ruta in ('favoritos/_blobs/abc.pdf', 'favoritos/448/viejo.pdf', 'ordenes/1/plano.pdf',
                 'ordenes/1/pagina.html', 'logo.png', 'login_bg.jpg', 'favicon.png', 'favicon.jpeg',
                 'suelto.pdf', 'logo.png.tmp'):
        destino = raiz / ruta
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(PDF)
    (static / 'css').mkdir()
    (static / 'css' / 'a.css').write_text('a{}')
    app.static_folder = str(static)
    app.config['UPLOAD_FOLDER'] = str(raiz)
    return raiz


@pytest.fixture
def favorito(app, cliente, subidas):
    with app.app_context():
        f = EtiquetaFavorita(client_id=cliente, nombre='Etiqueta', ancho_cm=5, alto_cm=5,
                             archivo_ruta='favoritos/_blobs/abc.pdf', archivo_nombre='abc.pdf',
                             archivo_tipo='application/pdf')
        db.session.add(f)
        db.session.commit()
        return f.id


@pytest.fixture
def adjunto(app, cliente, subidas):
    """Crea una línea de orden con la ruta indicada y devuelve su id."""
    def crear(ruta, nombre='plano.pdf'):
        with app.app_context():
            o = Order(date=date.today(), client_id=cliente, column='pendiente')
            db.session.add(o)
            db.session.flush()
            a = ArchivoAdjunto(orden_id=o.id, nombre_original=nombre, nombre_visible=nombre, ruta=ruta)
            db.session.add(a)
            db.session.commit()
            return a.id
    return crear


@pytest.mark.parametrize('ruta', [
    'uploads/favoritos/_blobs/abc.pdf', 'uploads/favoritos/448/viejo.pdf',
    'uploads/ordenes/1/plano.pdf', 'uploads/suelto.pdf', 'uploads/logo.png.tmp',
    'css/../uploads/favoritos/_blobs/abc.pdf', './uploads/ordenes/1/plano.pdf',
    'uploads/%66avoritos/_blobs/abc.pdf',
])
def test_enlace_directo_da_404(subidas, client, admin_client, ruta):
    # Ni siquiera con sesión: la única entrada es la ruta de la app.
    assert client.get(f'/static/{ruta}').status_code == 404
    assert admin_client.get(f'/static/{ruta}').status_code == 404


@pytest.mark.parametrize('ruta', [
    'uploads/logo.png', 'uploads/login_bg.jpg', 'uploads/favicon.png', 'uploads/favicon.jpeg', 'css/a.css',
])
def test_archivos_publicos_sin_sesion(subidas, client, ruta):
    assert client.get(f'/static/{ruta}').status_code == 200


def test_favorito_exige_sesion_y_permiso(app, client, admin_client, operario_client, favorito):
    url = f'/clientes/favorito/{favorito}/archivo'
    r = client.get(url)
    assert r.status_code == 302 and '/auth/login' in r.headers['Location']
    r = operario_client.get(url)  # el operario no ve clientes
    assert r.status_code == 302 and PDF not in r.data
    r = admin_client.get(url)
    assert r.status_code == 200 and r.data == PDF


def test_archivo_de_orden_exige_sesion_y_permiso(app, client, admin_client, operario_client, adjunto):
    url = f"/ordenes/archivo/{adjunto('ordenes/1/plano.pdf')}"
    r = client.get(url)
    assert r.status_code == 302 and '/auth/login' in r.headers['Location']
    assert admin_client.get(url).data == PDF
    assert operario_client.get(url).data == PDF  # ve el tablero
    with app.app_context():
        Permiso.reemplazar_permisos('operario', [('etiquetas', 'view')])
        db.session.commit()
    r = operario_client.get(url)
    assert r.status_code == 302 and PDF not in r.data


def test_archivo_de_orden_html_se_descarga(admin_client, adjunto):
    r = admin_client.get(f"/ordenes/archivo/{adjunto('ordenes/1/pagina.html', 'pagina.html')}")
    assert r.status_code == 200
    assert r.headers['Content-Disposition'].startswith('attachment')


@pytest.mark.parametrize('ruta', [
    None, '', 'ordenes/1/no-existe.pdf', 'favoritos/_blobs/abc.pdf',
    'ordenes/../favoritos/_blobs/abc.pdf', '/etc/passwd',
])
def test_archivo_de_orden_sin_archivo_valido_da_404(admin_client, adjunto, ruta):
    assert admin_client.get(f'/ordenes/archivo/{adjunto(ruta)}').status_code == 404

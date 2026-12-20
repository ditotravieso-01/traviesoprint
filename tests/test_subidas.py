"""Subida de imágenes y PDF: logo, fondo, favicon y favoritos de clientes."""
import io
import os

import pytest
from PIL import Image

from app import db
from app.models import EtiquetaFavorita


def imagen(formato, tamano=(300, 150), modo='RGB'):
    """Imagen válida en memoria, con ruido para que no se comprima a nada."""
    datos = os.urandom(tamano[0] * tamano[1] * len(modo))
    salida = io.BytesIO()
    Image.frombytes(modo, tamano, datos).save(salida, format=formato, dpi=(300, 300))
    salida.seek(0)
    return salida


def pdf_minimo():
    """PDF de una página de 10 x 5 cm hecho con reportlab."""
    from reportlab.pdfgen import canvas
    salida = io.BytesIO()
    c = canvas.Canvas(salida, pagesize=(283.46, 141.73))
    c.drawString(10, 10, 'Etiqueta')
    c.save()
    salida.seek(0)
    return salida


@pytest.mark.parametrize('campo,nombre,formato,guardado,formato_guardado', [
    ('logo', 'logo.png', 'PNG', 'logo.png', 'PNG'),
    ('logo', 'logo.jpg', 'JPEG', 'logo.png', 'PNG'),
    ('login_bg', 'fondo.webp', 'WEBP', 'login_bg.jpg', 'JPEG'),
    ('favicon', 'favicon.ico', 'ICO', 'favicon.png', 'PNG'),
])
def test_imagenes_de_apariencia(app, admin_client, campo, nombre, formato, guardado, formato_guardado):
    r = admin_client.post('/configuracion', data={
        'origen': 'apariencia', campo: (imagen(formato), nombre),
    })
    assert r.status_code == 302
    with Image.open(os.path.join(app.config['UPLOAD_FOLDER'], guardado)) as img:
        img.load()
        assert img.format == formato_guardado


def test_logo_que_no_es_imagen_se_rechaza(app, admin_client):
    admin_client.post('/configuracion', data={
        'origen': 'apariencia', 'logo': (io.BytesIO(b'esto no es una imagen'), 'logo.png'),
    })
    assert not os.path.exists(os.path.join(app.config['UPLOAD_FOLDER'], 'logo.png'))


@pytest.mark.parametrize('crear,nombre,mime,tipo_final', [
    (lambda: imagen('PNG'), 'a.png', 'image/png', 'image/png'),
    (lambda: imagen('JPEG'), 'a.jpg', 'image/jpeg', 'image/jpeg'),
    (lambda: imagen('GIF'), 'a.gif', 'image/gif', 'image/gif'),
    (lambda: imagen('WEBP'), 'a.webp', 'image/webp', 'image/webp'),
    # Más de 500 KB y con transparencia: se reduce a 2000 px y pasa a JPEG.
    (lambda: imagen('PNG', (2400, 600), 'RGBA'), 'grande.png', 'image/png', 'image/jpeg'),
    (pdf_minimo, 'a.pdf', 'application/pdf', 'application/pdf'),
])
def test_favorito_se_sube_y_se_abre(app, admin_client, cliente, crear, nombre, mime, tipo_final):
    # Sin medidas en el formulario: se leen del propio archivo.
    r = admin_client.post(f'/clientes/{cliente}/favoritos/crear', data={
        'nombre': 'Etiqueta', 'archivo': (crear(), nombre, mime),
    })
    assert r.status_code == 302
    with app.app_context():
        fav = db.session.query(EtiquetaFavorita).one()
        fav_id = fav.id
        assert fav.archivo_tipo == tipo_final
        assert fav.ancho_cm > fav.alto_cm > 0
    r = admin_client.get(f'/clientes/favorito/{fav_id}/archivo')
    assert r.status_code == 200
    assert r.mimetype == tipo_final
    if tipo_final == 'application/pdf':
        assert r.data[:4] == b'%PDF'
    else:
        with Image.open(io.BytesIO(r.data)) as img:
            img.load()
            assert max(img.size) <= 2000

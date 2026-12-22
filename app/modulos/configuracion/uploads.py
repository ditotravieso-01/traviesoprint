"""Validación y procesado de imágenes de apariencia.

Las imágenes subidas desde Configuración se validan por extensión, tamaño y
contenido real (con Pillow antes de guardar), se normalizan a formatos
seguros y se escriben de forma atómica en ``static/uploads``.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from io import BytesIO

from PIL import Image, ImageFile, ImageOps, UnidentifiedImageError


class UploadError(ValueError):
    """Error de validación de un archivo subido."""


@dataclass(frozen=True)
class PreparedUpload:
    campo: str
    setting_key: str
    filename: str
    relative_url: str
    data: bytes
    limpiar_favicons: bool = False


MAX_BYTES = {
    'logo': 5 * 1024 * 1024,
    'login_bg': 8 * 1024 * 1024,
    'favicon': 2 * 1024 * 1024,
}

MAX_PIXELS = 40_000_000

ETIQUETAS = {
    'logo': 'El logo',
    'login_bg': 'El fondo de inicio de sesión',
    'favicon': 'El favicon',
}

EXTENSIONES = {
    'logo': {'png', 'jpg', 'jpeg', 'webp'},
    'login_bg': {'png', 'jpg', 'jpeg', 'webp'},
    'favicon': {'ico', 'png', 'jpg', 'jpeg'},
}

FORMATOS = {
    'logo': {'PNG', 'JPEG', 'WEBP'},
    'login_bg': {'PNG', 'JPEG', 'WEBP'},
    'favicon': {'ICO', 'PNG', 'JPEG'},
}

DESCRIPCION_FORMATOS = {
    'logo': 'PNG, JPG o WEBP',
    'login_bg': 'JPG, PNG o WEBP',
    'favicon': 'ICO, PNG o JPG',
}


def _leer_bytes(file, campo: str) -> bytes:
    max_bytes = MAX_BYTES[campo]
    etiqueta = ETIQUETAS[campo]
    try:
        file.stream.seek(0)
        data = file.stream.read(max_bytes + 1)
    except Exception as exc:
        raise UploadError(f'No se pudo leer {etiqueta.lower()}.') from exc
    if not data:
        raise UploadError(f'{etiqueta} está vacío.')
    if len(data) > max_bytes:
        limite_mb = max_bytes // (1024 * 1024)
        raise UploadError(f'{etiqueta} no puede superar {limite_mb} MB.')
    return data


def _abrir_imagen(data: bytes, campo: str):
    etiqueta = ETIQUETAS[campo]
    try:
        imagen = Image.open(BytesIO(data))
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        raise UploadError(
            f'{etiqueta} no es una imagen válida. Usa {DESCRIPCION_FORMATOS[campo]}.'
        ) from exc

    formato = (imagen.format or '').upper()
    if formato not in FORMATOS[campo]:
        raise UploadError(
            f'{etiqueta} debe ser {DESCRIPCION_FORMATOS[campo]}. '
            f'El archivo recibido es {formato or "desconocido"}.'
        )
    if imagen.width * imagen.height > MAX_PIXELS:
        raise UploadError(f'{etiqueta} tiene una resolución demasiado grande.')

    # WeasyPrint activa esta opción de Pillow en todo el proceso, y con ella se
    # aceptarían imágenes cortadas. Se quita solo mientras se comprueba la subida.
    aceptar_cortadas = ImageFile.LOAD_TRUNCATED_IMAGES
    ImageFile.LOAD_TRUNCATED_IMAGES = False
    try:
        imagen.load()
    except Exception as exc:
        raise UploadError(
            f'{etiqueta} está dañado o no se pudo procesar. Usa {DESCRIPCION_FORMATOS[campo]}.'
        ) from exc
    finally:
        ImageFile.LOAD_TRUNCATED_IMAGES = aceptar_cortadas
    return imagen


def _a_rgba(imagen: Image.Image) -> Image.Image:
    if imagen.mode in ('RGBA', 'LA'):
        return imagen.convert('RGBA')
    if imagen.mode == 'P' and 'transparency' in imagen.info:
        return imagen.convert('RGBA')
    return imagen.convert('RGB').convert('RGBA')


def _a_rgb(imagen: Image.Image) -> Image.Image:
    if imagen.mode in ('RGBA', 'LA') or (imagen.mode == 'P' and 'transparency' in imagen.info):
        rgba = imagen.convert('RGBA')
        fondo = Image.new('RGB', rgba.size, (255, 255, 255))
        fondo.paste(rgba, mask=rgba.getchannel('A'))
        return fondo
    return imagen.convert('RGB')


def _redimensionar(imagen: Image.Image, lado_max: int) -> Image.Image:
    copia = imagen.copy()
    copia.thumbnail((lado_max, lado_max), Image.Resampling.LANCZOS)
    return copia


def _procesar_logo(data: bytes) -> bytes:
    imagen = _abrir_imagen(data, 'logo')
    rgba = _redimensionar(_a_rgba(imagen), 1200)
    salida = BytesIO()
    rgba.save(salida, format='PNG', optimize=True)
    return salida.getvalue()


def _procesar_login_bg(data: bytes) -> bytes:
    imagen = _abrir_imagen(data, 'login_bg')
    rgb = _redimensionar(_a_rgb(imagen), 1920)
    salida = BytesIO()
    rgb.save(salida, format='JPEG', quality=88, optimize=True, progressive=True)
    return salida.getvalue()


def _procesar_favicon(data: bytes) -> bytes:
    imagen = _abrir_imagen(data, 'favicon')
    rgba = _a_rgba(imagen)
    # Encajar en un lienzo cuadrado 64x64 sin recortar la imagen original.
    contenido = ImageOps.contain(rgba, (64, 64), Image.Resampling.LANCZOS)
    lienzo = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
    lienzo.paste(
        contenido,
        ((64 - contenido.width) // 2, (64 - contenido.height) // 2),
        contenido if contenido.mode == 'RGBA' else None,
    )
    salida = BytesIO()
    lienzo.save(salida, format='PNG', optimize=True)
    return salida.getvalue()


def preparar_upload(campo: str, file) -> PreparedUpload:
    """Valida y normaliza un ``FileStorage`` sin escribir todavía en disco."""
    if campo not in MAX_BYTES:
        raise UploadError('Campo de subida no soportado.')
    if file is None or not getattr(file, 'filename', ''):
        raise UploadError('No se recibió ningún archivo.')

    nombre_original = file.filename or ''
    extension = nombre_original.rsplit('.', 1)[-1].lower() if '.' in nombre_original else ''
    if extension not in EXTENSIONES[campo]:
        raise UploadError(
            f'{ETIQUETAS[campo]} debe ser una imagen {DESCRIPCION_FORMATOS[campo]}.'
        )

    data = _leer_bytes(file, campo)

    if campo == 'logo':
        salida = _procesar_logo(data)
        return PreparedUpload(
            campo=campo,
            setting_key='logo_url',
            filename='logo.png',
            relative_url='uploads/logo.png',
            data=salida,
        )
    if campo == 'login_bg':
        salida = _procesar_login_bg(data)
        return PreparedUpload(
            campo=campo,
            setting_key='login_bg_url',
            filename='login_bg.jpg',
            relative_url='uploads/login_bg.jpg',
            data=salida,
        )

    salida = _procesar_favicon(data)
    return PreparedUpload(
        campo='favicon',
        setting_key='favicon_url',
        filename='favicon.png',
        relative_url='uploads/favicon.png',
        data=salida,
        limpiar_favicons=True,
    )


def guardar_upload(preparado: PreparedUpload, upload_folder: str) -> str:
    """Escribe el archivo preparado de forma atómica y limpia favicons antiguos."""
    os.makedirs(upload_folder, exist_ok=True)
    destino = os.path.join(upload_folder, preparado.filename)
    temporal = f'{destino}.tmp'
    with open(temporal, 'wb') as fh:
        fh.write(preparado.data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(temporal, destino)

    if preparado.limpiar_favicons:
        for nombre in os.listdir(upload_folder):
            if nombre == preparado.filename or not nombre.startswith('favicon.'):
                continue
            ext = nombre.rsplit('.', 1)[-1].lower() if '.' in nombre else ''
            if ext not in {'ico', 'png', 'jpg', 'jpeg', 'webp'}:
                continue
            try:
                os.remove(os.path.join(upload_folder, nombre))
            except OSError:
                pass
    return preparado.relative_url

"""Protecciones que la aplicación aplica sola al arrancar y en cada respuesta.

Están aquí, y no en nginx ni en el .env, para que una instalación ya hecha las
reciba con solo actualizar: la actualización desde la web no tiene permisos de
administrador y no puede cambiar la configuración del servidor.
"""
import os

from flask import request
from flask.sessions import SecureCookieSessionInterface


class SesionSegura(SecureCookieSessionInterface):
    """Marca la cookie de sesión como Secure siempre que se entra por HTTPS.

    Con SESSION_COOKIE_SECURE=True es Secure siempre. Con False (o sin definir)
    lo es solo en las peticiones HTTPS, y por http:// se puede seguir entrando.
    """

    def get_cookie_secure(self, app):
        return super().get_cookie_secure(app) or request.is_secure


def cerrar_carpetas_privadas(app):
    """Deja las subcarpetas de uploads/ (favoritos, órdenes...) solo para la aplicación.

    nginx sirve /static/ directamente del disco, sin pasar por la aplicación. Con
    permisos 700 no puede entrar en esas carpetas. El logo, el fondo del login y
    el favicon están sueltos en uploads/ y siguen siendo públicos.
    """
    with os.scandir(app.config['UPLOAD_FOLDER']) as entradas:
        carpetas = [e.path for e in entradas if e.is_dir(follow_symlinks=False)]
    for carpeta in carpetas:
        try:
            if os.stat(carpeta).st_mode & 0o077:
                os.chmod(carpeta, 0o700)
        except OSError as exc:
            app.logger.warning('No se pudo cerrar la carpeta de archivos %s: %s', carpeta, exc)


def iniciar_proteccion(app):
    app.session_interface = SesionSegura()

    # Se crean ya cerradas: si las creara la primera subida, quedarían abiertas
    # a nginx hasta el siguiente arranque.
    for nombre in ('favoritos', 'ordenes'):
        os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], nombre), exist_ok=True)
    cerrar_carpetas_privadas(app)

    @app.after_request
    def cabeceras_de_seguridad(respuesta):
        respuesta.headers.setdefault('X-Content-Type-Options', 'nosniff')
        respuesta.headers.setdefault('X-Frame-Options', 'SAMEORIGIN')
        segundos = app.config.get('HSTS_SECONDS', 0)
        if segundos > 0 and request.is_secure:
            respuesta.headers.setdefault('Strict-Transport-Security', f'max-age={segundos}')
        # Resto de cookies (la de «recordarme»): por HTTPS, también Secure. La de
        # sesión se añade después de esta función; la cubre SesionSegura.
        if request.is_secure:
            cookies = respuesta.headers.getlist('Set-Cookie')
            if cookies:
                respuesta.headers.setlist('Set-Cookie', [
                    c if '; secure' in c.lower() else f'{c}; Secure' for c in cookies])
        return respuesta

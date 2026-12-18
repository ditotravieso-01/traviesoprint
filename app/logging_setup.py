"""Configuración de logs de TraviesoPrint.

Dónde van los mensajes:
  - Archivo  <LOG_FOLDER>/traviesoprint.log  (por defecto <proyecto>/logs).
    Se escribe con WatchedFileHandler, que es seguro con varios workers de
    Gunicorn: la rotación la hace logrotate (install.sh crea
    /etc/logrotate.d/traviesoprint) y cada worker reabre el archivo solo.
  - stderr: avisos y errores (WARNING o más). En producción Gunicorn lo pasa
    a journald:  journalctl -u traviesoprint
    En modo debug salen todos los niveles por consola.

Nivel: INFO en producción, DEBUG con FLASK_DEBUG=True. LOG_LEVEL en el .env
lo fuerza (DEBUG, INFO, WARNING, ERROR).

Cada línea lleva fecha, nivel, módulo, usuario, IP, método y ruta:
  2026-12-18 10:15:02 ERROR   [app.modulos.ordenes] eduardo 10.0.0.5 POST /ordenes/crear - No se pudo guardar...

Uso en el código:
  from flask import current_app
  current_app.logger.info('Orden %s creada', order.id)
  current_app.logger.exception('No se pudo guardar la orden')  # dentro de un except: añade el traceback
"""
import logging
import os
import sys
from logging.handlers import WatchedFileHandler

FORMATO = ('%(asctime)s %(levelname)-7s [%(name)s] '
           '%(usuario)s %(ip)s %(metodo)s %(ruta)s - %(message)s')
FORMATO_FECHA = '%Y-%m-%d %H:%M:%S'
NOMBRE_ARCHIVO = 'traviesoprint.log'


class ContextoPeticionFilter(logging.Filter):
    """Añade usuario, IP, método y ruta de la petición en curso (o '-')."""

    def filter(self, record):
        record.usuario = record.ip = record.metodo = record.ruta = '-'
        try:
            from flask import has_request_context, request
            if has_request_context():
                record.ip = request.remote_addr or '-'
                record.metodo = request.method
                record.ruta = request.path
                from flask_login import current_user
                if current_user and current_user.is_authenticated:
                    record.usuario = current_user.username
        except Exception:  # noqa: BLE001 - el log nunca debe romper la petición
            pass
        return True


def _nivel(app):
    nombre = (app.config.get('LOG_LEVEL') or '').upper()
    if nombre in ('DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'):
        return getattr(logging, nombre)
    return logging.DEBUG if app.debug else logging.INFO


def configurar_logs(app):
    """Configura el logger 'app' (app.logger y todos los logging.getLogger('app.…'))."""
    logger = app.logger
    nivel = _nivel(app)

    # Quitar el handler por defecto de Flask y los nuestros de una llamada
    # anterior (create_app se llama varias veces en las pruebas).
    from flask.logging import default_handler
    logger.removeHandler(default_handler)
    for h in list(logger.handlers):
        if getattr(h, '_traviesoprint', False):
            logger.removeHandler(h)
            h.close()

    formato = logging.Formatter(FORMATO, FORMATO_FECHA)
    filtro = ContextoPeticionFilter()

    consola = logging.StreamHandler(sys.stderr)
    consola.setLevel(logging.DEBUG if app.debug else logging.WARNING)
    consola.setFormatter(formato)
    consola.addFilter(filtro)
    consola._traviesoprint = True
    logger.addHandler(consola)

    carpeta = app.config.get('LOG_FOLDER') or os.path.join(os.path.dirname(app.root_path), 'logs')
    ruta = os.path.join(carpeta, NOMBRE_ARCHIVO)
    try:
        os.makedirs(carpeta, exist_ok=True)
        archivo = WatchedFileHandler(ruta, encoding='utf-8')
    except OSError as e:
        logger.setLevel(nivel)
        logger.warning('No se puede escribir el log en %s (%s): solo se registra por consola.', ruta, e)
        return
    archivo.setLevel(nivel)
    archivo.setFormatter(formato)
    archivo.addFilter(filtro)
    archivo._traviesoprint = True
    logger.addHandler(archivo)

    logger.setLevel(nivel)
    app.config['LOG_FILE'] = ruta

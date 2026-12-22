"""Comprobación y aplicación de actualizaciones desde Configuración.

- La comprobación hace ``git fetch`` y compara HEAD con ``origin/main``
  (canal estable) y ``origin/beta`` (canal beta).
- La aplicación ejecuta ``deploy.sh --web <rama>`` con el usuario de la
  aplicación: actualiza código, dependencias y migraciones. Después programa
  un SIGHUP al maestro de Gunicorn para recargar los workers sin necesitar
  root (el servicio systemd tiene NoNewPrivileges=true).
"""

from __future__ import annotations

import os
import shutil
import subprocess
from datetime import datetime

from flask import current_app

RAMA_POR_CANAL = {
    'estable': 'main',
    'beta': 'beta',
}
CANAL_POR_RAMA = {
    'main': 'estable',
    'beta': 'beta',
}
CANALES = tuple(RAMA_POR_CANAL.keys())
ETIQUETAS_CANAL = {
    'estable': 'Estable (main)',
    'beta': 'Beta',
}
LOG_FILENAME = 'actualizaciones.log'


class UpdateError(RuntimeError):
    """Error controlado al comprobar o aplicar una actualización."""


def normalizar_canal(canal):
    canal = (canal or '').strip().lower()
    return canal if canal in RAMA_POR_CANAL else 'estable'


def repo_dir() -> str:
    """Directorio raíz del repositorio (la aplicación vive en app/)."""
    return os.path.dirname(os.path.abspath(current_app.root_path))


def log_path() -> str:
    instance = current_app.instance_path
    os.makedirs(instance, exist_ok=True)
    return os.path.join(instance, LOG_FILENAME)


def _git(args, timeout=25):
    git = shutil.which('git')
    if not git:
        raise UpdateError('Git no está instalado en el servidor.')
    try:
        return subprocess.run(
            [git, '-C', repo_dir(), *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise UpdateError('La operación git tardó demasiado (¿sin conexión con el remoto?).')
    except OSError as exc:
        raise UpdateError(f'No se pudo ejecutar git: {exc}')


def _git_ok(args, timeout=25):
    resultado = _git(args, timeout=timeout)
    if resultado.returncode != 0:
        detalle = (resultado.stderr or resultado.stdout or '').strip()
        raise UpdateError(detalle or f'Error ejecutando git {" ".join(args)}.')
    return resultado.stdout.strip()


def _rama_actual():
    try:
        rama = _git_ok(['rev-parse', '--abbrev-ref', 'HEAD'])
    except UpdateError:
        return None
    return None if rama == 'HEAD' else rama


def _info_commit(ref):
    raw = _git(['log', '-1', '--format=%H%x00%h%x00%s%x00%ci', ref])
    if raw.returncode != 0 or not raw.stdout.strip():
        return None
    partes = raw.stdout.strip().split('\x00')
    if len(partes) < 4:
        return None
    return {
        'sha': partes[0],
        'short': partes[1],
        'titulo': partes[2],
        'fecha': partes[3],
    }


def estado_actual():
    """Estado local del repositorio, sin consultar el remoto."""
    if not os.path.isdir(os.path.join(repo_dir(), '.git')):
        return {
            'disponible': False,
            'error': 'La instalación no se está ejecutando desde un repositorio git.',
        }
    try:
        rama = _rama_actual()
        commit = _info_commit('HEAD')
    except UpdateError as exc:
        return {'disponible': False, 'error': str(exc)}
    return {
        'disponible': True,
        'rama': rama,
        'commit': commit,
        'canal_rama': CANAL_POR_RAMA.get(rama),
    }


def comprobar_actualizaciones(canal='estable', fetch=True):
    """Devuelve el estado local y las novedades disponibles en origin."""
    canal = normalizar_canal(canal)
    rama_objetivo = RAMA_POR_CANAL[canal]
    base = estado_actual()
    resultado = {
        **base,
        'canal': canal,
        'rama_objetivo': rama_objetivo,
        'etiqueta_canal': ETIQUETAS_CANAL[canal],
        'ramas': {},
        'objetivo': {'existe': False},
        'actualizacion_disponible': False,
        'cambio_de_rama': False,
        'al_dia': False,
        'por_delante': False,
        'commits_nuevos': [],
    }
    if not base.get('disponible'):
        return resultado

    if fetch:
        try:
            _git_ok(['fetch', '--all', '--prune', '--quiet'], timeout=30)
        except UpdateError as exc:
            resultado['error'] = f'No se pudieron comprobar novedades: {exc}'

    head = (base.get('commit') or {}).get('sha')
    for rama in ('main', 'beta'):
        ref = f'origin/{rama}'
        verificacion = _git(['rev-parse', '--verify', '--quiet', ref])
        if verificacion.returncode != 0:
            resultado['ramas'][rama] = {'existe': False}
            continue
        info = _info_commit(ref)
        counts = _git(['rev-list', '--left-right', '--count', f'HEAD...{ref}'])
        adelante = detras = 0
        if counts.returncode == 0:
            try:
                adelante_s, detras_s = counts.stdout.strip().split()
                adelante, detras = int(adelante_s), int(detras_s)
            except ValueError:
                pass
        resultado['ramas'][rama] = {
            'existe': info is not None,
            'commit': info,
            'adelante': adelante,
            'detras': detras,
            'es_actual': bool(head and info and info['sha'] == head),
        }

    objetivo = resultado['ramas'].get(rama_objetivo) or {'existe': False}
    resultado['objetivo'] = objetivo
    if objetivo.get('existe'):
        objetivo_sha = (objetivo.get('commit') or {}).get('sha')
        cambio_rama = base.get('rama') != rama_objetivo
        mismo_commit = bool(head and objetivo_sha and head == objetivo_sha)
        detras = objetivo.get('detras') or 0
        resultado['cambio_de_rama'] = cambio_rama
        # Solo hay actualización si la instalación va por detrás del remoto
        # (o hay que cambiar de rama). Si solo va por delante, actualizar
        # descartaría cambios locales: no se ofrece.
        resultado['actualizacion_disponible'] = bool(cambio_rama or (not mismo_commit and detras > 0))
        resultado['al_dia'] = not resultado['actualizacion_disponible']
        resultado['por_delante'] = bool(
            not cambio_rama and detras == 0 and (objetivo.get('adelante') or 0) > 0
        )
        if detras > 0:
            log = _git([
                'log',
                '--format=%h%x09%s',
                f'HEAD..origin/{rama_objetivo}',
                '-n',
                '8',
            ])
            if log.returncode == 0:
                resultado['commits_nuevos'] = [
                    linea for linea in log.stdout.splitlines() if linea.strip()
                ]
    return resultado


def leer_log(limite=40):
    path = log_path()
    if not os.path.exists(path):
        return ''
    try:
        with open(path, 'r', encoding='utf-8', errors='replace') as archivo:
            lineas = archivo.read().splitlines()
        return '\n'.join(lineas[-limite:])
    except OSError:
        return ''


def aplicar_actualizacion(canal):
    """Ejecuta deploy.sh en modo web para la rama del canal indicado."""
    canal = normalizar_canal(canal)
    rama = RAMA_POR_CANAL[canal]
    repo = repo_dir()
    script = os.path.join(repo, 'deploy.sh')
    if not os.path.isfile(script):
        raise UpdateError('No se encontró deploy.sh en la instalación.')

    path_log = log_path()
    encabezado = (
        f"\n===== {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} "
        f"Inicio de actualización desde la web: canal {canal} (rama {rama}) =====\n"
    )
    try:
        with open(path_log, 'a', encoding='utf-8') as log_file:
            log_file.write(encabezado)
            log_file.flush()
            resultado = subprocess.run(
                ['/bin/bash', script, '--web', rama],
                cwd=repo,
                stdin=subprocess.DEVNULL,
                stdout=log_file,
                stderr=subprocess.STDOUT,
                timeout=300,
                check=False,
            )
    except subprocess.TimeoutExpired:
        raise UpdateError('La actualización tardó demasiado y se canceló. Revisa el registro.')
    except OSError as exc:
        raise UpdateError(f'No se pudo ejecutar deploy.sh: {exc}')

    if resultado.returncode != 0:
        raise UpdateError(
            f'deploy.sh terminó con error (código {resultado.returncode}). '
            'Revisa el final del registro.'
        )
    return {'rama': rama, 'canal': canal}


def programar_recarga_gunicorn():
    """Envía SIGHUP al maestro de Gunicorn en segundo plano, si aplica."""
    master_pid = os.getppid()
    try:
        with open(f'/proc/{master_pid}/cmdline', 'rb') as archivo:
            cmdline = archivo.read().replace(b'\x00', b' ').decode('utf-8', 'replace')
    except OSError:
        return False
    if 'gunicorn' not in cmdline:
        return False
    try:
        subprocess.Popen(
            ['/bin/sh', '-c', f'sleep 2; kill -HUP {int(master_pid)}'],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
        )
    except OSError:
        return False
    return True

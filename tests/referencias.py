"""Compara un listado con su archivo de tests/referencia/ (o lo vuelve a escribir).

Con la variable de entorno ACTUALIZAR_REFERENCIAS=1 el archivo se reescribe.
Solo para cambios hechos a propósito, revisando después el diff.
"""
import difflib
import os
import pathlib

CARPETA = pathlib.Path(__file__).resolve().parent / 'referencia'


def comparar_con_referencia(nombre, lineas):
    archivo = CARPETA / nombre
    if os.environ.get('ACTUALIZAR_REFERENCIAS') == '1':
        CARPETA.mkdir(exist_ok=True)
        archivo.write_text('\n'.join(lineas) + '\n', encoding='utf-8')
        return
    guardadas = archivo.read_text(encoding='utf-8').splitlines()
    diferencias = list(difflib.unified_diff(guardadas, lineas, 'referencia', 'ahora', lineterm='', n=0))
    assert not diferencias, f'{nombre} ha cambiado:\n' + '\n'.join(diferencias)

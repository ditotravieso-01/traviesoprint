#!/usr/bin/env python3
"""
Crea las columnas necesarias para papel adhesivo UVJ si no existen.
Idempotente: seguro ejecutar múltiples veces.
"""
import sqlite3
import sys
import os

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'instance', 'traviesoprint.db')

COLUMNAS = [
    ('productos', 'formato', "VARCHAR(20) NOT NULL DEFAULT 'rollo'"),
    ('productos', 'area_por_hoja', 'FLOAT DEFAULT 0.0'),
    ('productos', 'ancho_util_hoja', 'FLOAT DEFAULT 0.0'),
    ('archivo_adjunto', 'impresion_tipo', "VARCHAR(20) NOT NULL DEFAULT 'normal'"),
]

def columna_existe(conn, tabla, columna):
    cursor = conn.execute(f"PRAGMA table_info({tabla})")
    return any(row[1] == columna for row in cursor.fetchall())

def main():
    if not os.path.exists(DB_PATH):
        print(f"❌ BD no encontrada: {DB_PATH}")
        sys.exit(1)
    
    conn = sqlite3.connect(DB_PATH)
    try:
        for tabla, col, tipo in COLUMNAS:
            if columna_existe(conn, tabla, col):
                print(f"✓ {tabla}.{col} ya existe")
            else:
                conn.execute(f"ALTER TABLE {tabla} ADD COLUMN {col} {tipo}")
                conn.commit()
                print(f"✓ {tabla}.{col} creada")
        print("\n✅ Columnas UVJ aseguradas")
    except Exception as e:
        print(f"❌ Error: {e}")
        conn.rollback()
        sys.exit(1)
    finally:
        conn.close()

if __name__ == '__main__':
    main()
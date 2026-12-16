"""Parte 35: columnas workflow por líneas en archivo_adjunto

Revision ID: parte35_workflow_lineas
Revises: b8f2c91a4d10   # ← CAMBIAR por el output de 'flask db heads'
Create Date: 2026-12-16
"""
from alembic import op
import sqlalchemy as sa

revision = 'parte35_workflow_lineas'
down_revision = 'b8f2c91a4d10'   # ← CAMBIAR
branch_labels = None
depends_on = None


def _columnas_existentes(tabla):
    """Inspecciona la BD real para saber qué columnas ya existen."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    return {c['name'] for c in inspector.get_columns(tabla)}


def upgrade():
    existentes = _columnas_existentes('archivo_adjunto')
    nuevas = [
        ('estado_linea',    sa.String(length=20), 'pendiente'),
        ('nota_linea',      sa.Text(), None),
        ('prioridad_linea', sa.String(length=20), 'normal'),
        ('es_manual',       sa.Boolean(), '0'),
    ]
    for nombre, tipo, default in nuevas:
        if nombre in existentes:
            continue  # idempotente: ya existe (local), no tocar
        if default is not None:
            op.add_column('archivo_adjunto',
                sa.Column(nombre, tipo, server_default=default))
        else:
            op.add_column('archivo_adjunto', sa.Column(nombre, tipo))


def downgrade():
    for nombre in ('es_manual', 'prioridad_linea', 'nota_linea', 'estado_linea'):
        op.drop_column('archivo_adjunto', nombre)

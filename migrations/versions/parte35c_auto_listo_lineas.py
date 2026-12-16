"""Parte 35c: líneas de órdenes en listo/entregados marcadas como listas

Revision ID: parte35c_auto_listo_lineas
Revises: parte35b_estado_por_defecto
Create Date: 2026-12-16
"""
from alembic import op

revision = 'parte35c_auto_listo_lineas'
down_revision = 'parte35b_estado_por_defecto'
branch_labels = None
depends_on = None


def upgrade():
    # Backfill: toda línea de una orden que ya está en listo/entregados
    # pasa a 'listo'. Idempotente: no toca las que ya lo son.
    op.execute(
        'UPDATE archivo_adjunto '
        "SET estado_linea = 'listo' "
        'WHERE orden_id IN ('
        "SELECT id FROM orders WHERE \"column\" IN ('listo', 'entregados')"
        ") AND (estado_linea IS NULL OR estado_linea != 'listo')"
    )


def downgrade():
    # No revertimos: no sabemos qué líneas eran 'listo' antes del backfill.
    pass

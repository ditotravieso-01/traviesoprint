"""Parte 35b: estado por defecto 'en-proceso' en líneas existentes

Revision ID: parte35b_estado_por_defecto
Revises: parte35_workflow_lineas
Create Date: 2026-12-16
"""
from alembic import op
import sqlalchemy as sa

revision = 'parte35b_estado_por_defecto'
down_revision = 'parte35_workflow_lineas'
branch_labels = None
depends_on = None


def upgrade():
    # Una sola vez: las líneas que nacieron 'pendiente' (o NULL) pasan a
    # 'en-proceso'. Las que el operario marcó 'listo' se respetan.
    # Idempotente: si no hay filas 'pendiente', no hace nada.
    op.execute(
        "UPDATE archivo_adjunto "
        "SET estado_linea = 'en-proceso' "
        "WHERE estado_linea = 'pendiente' OR estado_linea IS NULL"
    )


def downgrade():
    # Reversión de emergencia: devuelve el default anterior.
    op.execute(
        "UPDATE archivo_adjunto "
        "SET estado_linea = 'pendiente' "
        "WHERE estado_linea = 'en-proceso'"
    )

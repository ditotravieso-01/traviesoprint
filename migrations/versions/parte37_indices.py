"""Etapa 1, fase 1.2: índices en los campos por los que se busca, filtra y ordena

Idempotente: crea cada índice solo si no existe y el downgrade solo borra
los que existan. Los nombres siguen la convención de SQLAlchemy
(ix_<tabla>_<columna>), la misma que generan los index=True de models.py.

Revision ID: parte37_indices
Revises: parte36_roles_permisos
Create Date: 2026-12-17
"""
from alembic import op

revision = 'parte37_indices'
down_revision = 'parte36_roles_permisos'
branch_labels = None
depends_on = None

# (nombre, tabla, columnas)
INDICES = [
    # Órdenes: listado, filtros por cliente/creador/estado y orden por fecha
    ('ix_orders_client_id', 'orders', ['client_id']),
    ('ix_orders_created_at', 'orders', ['created_at']),
    ('ix_orders_created_by_id', 'orders', ['created_by_id']),
    ('ix_orders_column', 'orders', ['column']),          # estado de la orden (workflow)
    ('ix_orders_date', 'orders', ['date']),
    # Movimientos de inventario
    ('ix_movimientos_producto_id', 'movimientos', ['producto_id']),
    ('ix_movimientos_fecha', 'movimientos', ['fecha']),
    ('ix_movimientos_orden_id', 'movimientos', ['orden_id']),
    ('ix_movimientos_usuario_id', 'movimientos', ['usuario_id']),
    # Productos asignados a órdenes
    ('ix_orden_producto_orden_id', 'orden_producto', ['orden_id']),
    ('ix_orden_producto_producto_id', 'orden_producto', ['producto_id']),
    # Archivos (líneas) de las órdenes
    ('ix_archivo_adjunto_orden_id', 'archivo_adjunto', ['orden_id']),
    ('ix_archivo_adjunto_producto_id', 'archivo_adjunto', ['producto_id']),
    # Notificaciones: "no leídas del usuario" en cada página y orden por fecha
    ('ix_notificaciones_usuario_leida', 'notificaciones', ['usuario_id', 'leida']),
    ('ix_notificaciones_fecha_creacion', 'notificaciones', ['fecha_creacion']),
    # Asistencia de empleados
    ('ix_asistencias_empleado_id', 'asistencias', ['empleado_id']),
    ('ix_asistencias_timestamp', 'asistencias', ['timestamp']),
    # Clientes
    ('ix_clients_created_at', 'clients', ['created_at']),
    ('ix_clients_nombre', 'clients', ['nombre']),
    # Catálogos y calendario
    ('ix_categorias_parent_id', 'categorias', ['parent_id']),
    ('ix_productos_categoria_id', 'productos', ['categoria_id']),
    ('ix_eventos_fecha_inicio', 'eventos', ['fecha_inicio']),
]


def upgrade():
    for nombre, tabla, columnas in INDICES:
        op.create_index(nombre, tabla, columnas, unique=False, if_not_exists=True)


def downgrade():
    for nombre, tabla, _columnas in reversed(INDICES):
        op.drop_index(nombre, table_name=tabla, if_exists=True)

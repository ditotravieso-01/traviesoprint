"""Parte 36: modelo de roles y permisos gestionables desde la web

Revision ID: parte36_roles_permisos
Revises: parte35c_auto_listo_lineas
Create Date: 2026-12-16
"""
from alembic import op
import sqlalchemy as sa

revision = 'parte36_roles_permisos'
down_revision = 'parte35c_auto_listo_lineas'
branch_labels = None
depends_on = None

ROLES_SISTEMA = [
    ('admin', 'Administrador', 'Acceso total al sistema. No se puede renombrar, eliminar ni editar sus permisos.'),
    ('manager', 'Manager', 'Gestión operativa: órdenes, workflow, clientes, inventario, etiquetas y carteles.'),
    ('operario', 'Operario', 'Trabajo diario en workflow, etiquetas y carteles.'),
    ('disenador', 'Diseñador', 'Diseño y preparación de órdenes, workflow, etiquetas y carteles.'),
    ('comercial', 'Comercial', 'Atención a clientes, creación y seguimiento de órdenes.'),
    ('economico', 'Económico', 'Inventario, proveedores, nóminas y control económico.'),
]

# Permisos efectivos equivalentes al comportamiento previo (hardcodeado por rol).
PERMISOS_NUEVOS = {
    'manager': {
        'ordenes': ['view', 'edit'],
        'workflow': ['view', 'edit'],
        'clientes': ['view', 'edit'],
        'inventario': ['view', 'edit'],
        'etiquetas': ['view', 'edit'],
        'carteles': ['view', 'edit'],
    },
    'operario': {
        'workflow': ['view', 'edit'],
        'etiquetas': ['view'],
        'carteles': ['view'],
    },
    'disenador': {
        'ordenes': ['view'],
        'workflow': ['view', 'edit'],
        'etiquetas': ['view', 'edit'],
        'carteles': ['view', 'edit'],
    },
    'comercial': {
        'ordenes': ['view', 'edit'],
        'workflow': ['view', 'edit'],
        'clientes': ['view', 'edit'],
        'etiquetas': ['view'],
        'carteles': ['view'],
    },
    'economico': {
        'ordenes': ['view'],
        'workflow': ['view'],
        'clientes': ['view'],
        'inventario': ['view', 'edit'],
        'etiquetas': ['view'],
        'carteles': ['view'],
        'empleados': ['view', 'edit'],
    },
}

PERMISOS_ANTERIORES = {
    'manager': {
        'ordenes': ['view', 'edit'],
        'workflow': ['view', 'edit'],
        'clientes': ['view', 'edit'],
        'inventario': ['view', 'edit'],
        'etiquetas': ['view', 'edit'],
        'carteles': ['view', 'edit'],
    },
    'operario': {
        'ordenes': ['view', 'edit'],
        'workflow': ['view'],
        'clientes': ['view'],
        'inventario': ['view'],
        'etiquetas': ['view'],
        'carteles': ['view'],
    },
    'disenador': {
        'ordenes': ['view', 'edit'],
        'workflow': ['view', 'edit'],
        'clientes': ['view'],
        'inventario': ['view'],
        'etiquetas': ['view', 'edit'],
        'carteles': ['view', 'edit'],
    },
    'comercial': {
        'ordenes': ['view', 'edit'],
        'workflow': ['view'],
        'clientes': ['view', 'edit'],
        'inventario': ['view'],
        'etiquetas': ['view'],
        'carteles': ['view'],
    },
    'economico': {
        'ordenes': ['view'],
        'workflow': ['view'],
        'clientes': ['view'],
        'inventario': ['view', 'edit'],
        'etiquetas': ['view'],
        'carteles': ['view'],
        'empleados': ['view'],
    },
}


def _aplicar_permisos(bind, mapping):
    for rol, modulos in mapping.items():
        bind.execute(sa.text('DELETE FROM permisos WHERE rol = :rol'), {'rol': rol})
        for modulo, permisos in modulos.items():
            for permiso in permisos:
                bind.execute(
                    sa.text(
                        'INSERT INTO permisos (rol, modulo, permiso) '
                        'VALUES (:rol, :modulo, :permiso)'
                    ),
                    {'rol': rol, 'modulo': modulo, 'permiso': permiso},
                )


def upgrade():
    op.create_table(
        'roles',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('nombre', sa.String(length=20), nullable=False),
        sa.Column('etiqueta', sa.String(length=60), nullable=False),
        sa.Column('descripcion', sa.String(length=255), nullable=True),
        sa.Column('es_sistema', sa.Boolean(), nullable=False, server_default=sa.text('0')),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('nombre'),
    )

    bind = op.get_bind()

    # Sembrar roles de sistema
    for nombre, etiqueta, descripcion in ROLES_SISTEMA:
        bind.execute(
            sa.text(
                'INSERT INTO roles (nombre, etiqueta, descripcion, es_sistema, created_at, updated_at) '
                "VALUES (:nombre, :etiqueta, :descripcion, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
            ),
            {'nombre': nombre, 'etiqueta': etiqueta, 'descripcion': descripcion},
        )

    # Registrar roles ya existentes en usuarios o permisos que no sean de sistema
    nombres_sistema = {r[0] for r in ROLES_SISTEMA}
    usados = set()
    for tabla in ('users', 'permisos'):
        try:
            filas = bind.execute(sa.text(f'SELECT DISTINCT rol FROM {tabla}' if tabla == 'permisos' else 'SELECT DISTINCT role FROM users')).fetchall()
            usados.update(f[0] for f in filas if f[0])
        except Exception:
            pass
    for nombre in sorted(usados):
        if nombre in nombres_sistema:
            continue
        bind.execute(
            sa.text(
                'INSERT INTO roles (nombre, etiqueta, descripcion, es_sistema, created_at, updated_at) '
                "VALUES (:nombre, :etiqueta, :descripcion, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
            ),
            {
                'nombre': nombre,
                'etiqueta': nombre.replace('_', ' ').replace('-', ' ').title(),
                'descripcion': 'Rol existente importado automáticamente.',
            },
        )

    _aplicar_permisos(bind, PERMISOS_NUEVOS)


def downgrade():
    bind = op.get_bind()
    _aplicar_permisos(bind, PERMISOS_ANTERIORES)
    op.drop_table('roles')

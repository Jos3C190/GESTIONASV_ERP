"""Permiso del asistente de IA.

Revision ID: 0151
Revises: 0150

``POST /api/v1/ai/chat`` respondía sin sesión ni permiso. Ahora pide ``ai_assistant:use``, que se
da a ``SUPER_ADMIN``; los demás roles lo reciben desde la matriz de permisos.
"""

from alembic import op

revision = "0151"
down_revision = "0150"
branch_labels = None
depends_on = None

_CODE = "ai_assistant:use"


def upgrade() -> None:
    op.execute(f"""
        INSERT INTO permissions (id, code, description, module, created_at)
        VALUES (gen_random_uuid(), '{_CODE}', 'Consultar al asistente de IA', 'ai', now())
        ON CONFLICT DO NOTHING
    """)
    op.execute(f"""
        INSERT INTO role_permissions (role_id, permission_id, created_at)
        SELECT r.id, p.id, now() FROM roles r CROSS JOIN permissions p
        WHERE r.name = 'SUPER_ADMIN' AND r.is_system IS TRUE AND r.company_id IS NULL
          AND r.deleted_at IS NULL AND p.deleted_at IS NULL AND p.code = '{_CODE}'
        ON CONFLICT DO NOTHING
    """)


def downgrade() -> None:
    op.execute(f"""
        DELETE FROM role_permissions WHERE permission_id IN
          (SELECT id FROM permissions WHERE code = '{_CODE}');
        DELETE FROM permissions WHERE code = '{_CODE}';
    """)

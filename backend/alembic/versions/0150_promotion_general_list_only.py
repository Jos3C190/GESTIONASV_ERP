"""Promoción solo para la lista general.

Revision ID: 0150
Revises: 0149

Pedido del usuario (04/12/2026): una promoción puede limitarse a la venta con la lista predeterminada
(vitrina, consumidor final), sin tocar a los clientes con lista propia (mayoreo). Por defecto aplica a
todos, como hasta ahora.
"""

from alembic import op

revision = "0150"
down_revision = "0149"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE sales_branch_promotions "
        "ADD COLUMN general_list_only boolean NOT NULL DEFAULT false"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE sales_branch_promotions DROP COLUMN general_list_only")

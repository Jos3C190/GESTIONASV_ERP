"""Varias fotos por falla en la inspección antes de salir.

Revision ID: 0154
Revises: 0153

Cada punto de una inspección guardaba una sola foto en ``photo_url``. Una falla se entiende
mejor con varias (de cerca, de lejos, la placa): ``photo_urls`` guarda hasta cinco, en el orden
en que se tomaron. La foto que ya tenía un punto queda como la primera de la lista.
"""

from alembic import op
from sqlalchemy import text

revision = "0154"
down_revision = "0153"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE fleet_inspection_results
            ADD COLUMN photo_urls varchar(2048)[] NOT NULL DEFAULT '{}';
        UPDATE fleet_inspection_results
        SET photo_urls = ARRAY[photo_url]
        WHERE photo_url IS NOT NULL;
        ALTER TABLE fleet_inspection_results
            DROP COLUMN photo_url,
            ADD CONSTRAINT ck_fleet_inspection_results_photos
                CHECK (cardinality(photo_urls) <= 5);
    """)


def downgrade() -> None:
    several = (
        op.get_bind()
        .execute(
            text("SELECT count(*) FROM fleet_inspection_results WHERE cardinality(photo_urls) > 1")
        )
        .scalar()
    )
    if several:
        raise RuntimeError(
            f"Hay {several} fallas de inspección con más de una foto; la migración 0154 solo "
            "puede devolver una. Quita las fotos de más antes de revertir."
        )
    op.execute("""
        ALTER TABLE fleet_inspection_results ADD COLUMN photo_url varchar(2048);
        UPDATE fleet_inspection_results SET photo_url = photo_urls[1];
        ALTER TABLE fleet_inspection_results DROP COLUMN photo_urls;
    """)

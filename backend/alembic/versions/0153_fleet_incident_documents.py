"""Varias fotos o documentos por incidente de flota.

Revision ID: 0153
Revises: 0152

Un incidente guardaba un solo documento en ``fleet_incidents.document_id``. Un choque o un robo
llevan varias fotos, el parte policial y el reclamo al seguro: ``fleet_incident_documents`` liga
cada incidente con los documentos del vehículo que lo respaldan, en el orden en que se agregaron.
Los incidentes que ya tenían un documento lo conservan como su primer adjunto.
"""

from alembic import op
from sqlalchemy import text

revision = "0153"
down_revision = "0152"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE fleet_incident_documents (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            company_id uuid NOT NULL REFERENCES companies (id) ON DELETE RESTRICT,
            incident_id uuid NOT NULL REFERENCES fleet_incidents (id) ON DELETE CASCADE,
            document_id uuid NOT NULL REFERENCES document_records (id) ON DELETE CASCADE,
            position smallint NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_fleet_incident_documents_document UNIQUE (incident_id, document_id),
            CONSTRAINT ck_fleet_incident_documents_position CHECK (position >= 0)
        );
        CREATE INDEX ix_fleet_incident_documents_incident
            ON fleet_incident_documents (incident_id, position);
        INSERT INTO fleet_incident_documents (company_id, incident_id, document_id, position)
        SELECT company_id, id, document_id, 0
        FROM fleet_incidents
        WHERE document_id IS NOT NULL;
        ALTER TABLE fleet_incidents DROP COLUMN document_id;
    """)


def downgrade() -> None:
    several = (
        op.get_bind()
        .execute(
            text(
                "SELECT count(*) FROM (SELECT incident_id FROM fleet_incident_documents "
                "GROUP BY incident_id HAVING count(*) > 1) AS many"
            )
        )
        .scalar()
    )
    if several:
        raise RuntimeError(
            f"Hay {several} incidentes con más de un adjunto; la migración 0153 solo puede "
            "devolver uno. Quita los adjuntos de más antes de revertir."
        )
    op.execute("""
        ALTER TABLE fleet_incidents
            ADD COLUMN document_id uuid REFERENCES document_records (id) ON DELETE SET NULL;
        UPDATE fleet_incidents AS incident
        SET document_id = link.document_id
        FROM fleet_incident_documents AS link
        WHERE link.incident_id = incident.id;
        DROP TABLE fleet_incident_documents;
    """)

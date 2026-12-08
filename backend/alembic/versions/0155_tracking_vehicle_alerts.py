"""Alerta de vehículo sin reportar, fuera de un traslado.

Revision ID: 0155
Revises: 0154

Las alertas de seguimiento nacían solo de un traslado en curso. Un vehículo con GPS que deja de
reportar mientras está en su sucursal o en otra ruta también merece aviso: ``vehicle_id`` señala al
vehículo, ``transfer_id`` pasa a ser opcional y el tipo ``gps_silent`` se suma a los existentes. Cada
alerta tiene exactamente un dueño (traslado o vehículo) y a lo sumo una abierta por dueño y tipo.
"""

from alembic import op

revision = "0155"
down_revision = "0154"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE tracking_alerts
            ALTER COLUMN transfer_id DROP NOT NULL,
            ADD COLUMN vehicle_id uuid REFERENCES fleet_vehicles(id) ON DELETE CASCADE,
            DROP CONSTRAINT ck_tracking_alerts_kind,
            ADD CONSTRAINT ck_tracking_alerts_kind CHECK (
                kind IN ('arrived', 'delayed', 'long_stop', 'gps_lost', 'off_route', 'gps_silent')
            ),
            ADD CONSTRAINT ck_tracking_alerts_owner CHECK (
                (transfer_id IS NULL) <> (vehicle_id IS NULL)
            );
        CREATE UNIQUE INDEX uq_tracking_alerts_vehicle_open
            ON tracking_alerts (vehicle_id, kind)
            WHERE resolved_at IS NULL AND vehicle_id IS NOT NULL;
    """)


def downgrade() -> None:
    op.execute("""
        DELETE FROM tracking_alerts WHERE vehicle_id IS NOT NULL;
        DROP INDEX uq_tracking_alerts_vehicle_open;
        ALTER TABLE tracking_alerts
            DROP CONSTRAINT ck_tracking_alerts_owner,
            DROP CONSTRAINT ck_tracking_alerts_kind,
            ADD CONSTRAINT ck_tracking_alerts_kind CHECK (
                kind IN ('arrived', 'delayed', 'long_stop', 'gps_lost', 'off_route')
            ),
            DROP COLUMN vehicle_id,
            ALTER COLUMN transfer_id SET NOT NULL;
    """)

"""0155: una alerta de seguimiento pertenece a un traslado o a un vehículo, nunca a ambos."""

from __future__ import annotations

import uuid
from collections.abc import Callable

import pytest
from alembic import command
from psycopg import connect, errors

from tests.integration.test_fleet_inspection_photos_migration import _config

pytestmark = pytest.mark.integration

_ALERT = (
    "INSERT INTO tracking_alerts (id, company_id, transfer_id, vehicle_id, kind, severity, "
    "message, details) VALUES (%s, gen_random_uuid(), %s, %s, %s, 'warning', 'x', '{}')"
)


def test_alerts_have_exactly_one_owner(rebuild_test_database: Callable[..., None]) -> None:
    config, dsn = _config()
    rebuild_test_database()
    try:
        vehicle, transfer = uuid.uuid4(), uuid.uuid4()
        with connect(dsn, autocommit=True) as connection:
            connection.execute("SET session_replication_role = replica")
            connection.execute(_ALERT, (uuid.uuid4(), None, vehicle, "gps_silent"))
            connection.execute(_ALERT, (uuid.uuid4(), transfer, None, "gps_lost"))
            with pytest.raises(errors.CheckViolation):
                connection.execute(_ALERT, (uuid.uuid4(), None, None, "gps_silent"))
            with pytest.raises(errors.CheckViolation):
                connection.execute(_ALERT, (uuid.uuid4(), transfer, vehicle, "gps_silent"))
            # Una sola alerta abierta por vehículo y tipo.
            with pytest.raises(errors.UniqueViolation):
                connection.execute(_ALERT, (uuid.uuid4(), None, vehicle, "gps_silent"))

        command.downgrade(config, "0154")
        with connect(dsn, autocommit=True) as connection:
            kinds = connection.execute("SELECT kind FROM tracking_alerts").fetchall()
            assert kinds == [("gps_lost",)]

        command.upgrade(config, "head")
    finally:
        rebuild_test_database()

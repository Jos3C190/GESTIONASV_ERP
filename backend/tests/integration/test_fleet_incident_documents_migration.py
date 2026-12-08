"""0153: los adjuntos de un incidente pasan a su propia tabla y vuelven si solo hay uno."""

from __future__ import annotations

import os
import uuid
from collections.abc import Callable
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from psycopg import connect, errors

pytestmark = pytest.mark.integration

_COMPANY = (
    "INSERT INTO companies (id, name, commercial_name, nit, nrc, address, department_id, "
    "municipality_id, district_id) VALUES (%s, 'Empresa', 'Empresa', '06140101010010', '1234', "
    "'San Salvador', gen_random_uuid(), gen_random_uuid(), gen_random_uuid())"
)
_INCIDENT = (
    "INSERT INTO fleet_incidents (id, company_id, vehicle_id, kind, severity, occurred_at, "
    "description) VALUES (%s, %s, gen_random_uuid(), 'accident', 'minor', now(), 'Golpe')"
)
_DOCUMENT = (
    "INSERT INTO document_records (id, company_id, category_id, title, version_group_id) "
    "VALUES (%s, %s, gen_random_uuid(), 'Foto', gen_random_uuid())"
)
_LINK = (
    "INSERT INTO fleet_incident_documents (company_id, incident_id, document_id, position) "
    "VALUES (%s, %s, %s, %s)"
)


def _config() -> tuple[Config, str]:
    root = Path(__file__).resolve().parents[2]
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "alembic"))
    dsn = os.environ["DATABASE_URL_SYNC"].replace("postgresql+psycopg://", "postgresql://")
    assert dsn.rsplit("/", 1)[-1].split("?", 1)[0] == "erp_db_test"
    return config, dsn


def test_incident_documents_move_to_their_table_and_back(
    rebuild_test_database: Callable[..., None],
) -> None:
    config, dsn = _config()
    rebuild_test_database()
    try:
        company, incident = uuid.uuid4(), uuid.uuid4()
        photo, report = uuid.uuid4(), uuid.uuid4()
        with connect(dsn, autocommit=True) as connection:
            connection.execute("SET session_replication_role = replica")
            connection.execute(_COMPANY, (company,))
            connection.execute(_INCIDENT, (incident, company))
            for document in (photo, report):
                connection.execute(_DOCUMENT, (document, company))
            connection.execute(_LINK, (company, incident, photo, 0))
            connection.execute(_LINK, (company, incident, report, 1))
            with pytest.raises(errors.UniqueViolation):
                connection.execute(_LINK, (company, incident, photo, 2))
            with pytest.raises(errors.CheckViolation):
                connection.execute(_LINK, (company, incident, uuid.uuid4(), -1))

        with pytest.raises(RuntimeError, match="1 incidentes con más de un adjunto"):
            command.downgrade(config, "0152")

        with connect(dsn, autocommit=True) as connection:
            connection.execute(
                "DELETE FROM fleet_incident_documents WHERE document_id = %s", (report,)
            )
        command.downgrade(config, "0152")
        with connect(dsn, autocommit=True) as connection:
            kept = connection.execute(
                "SELECT document_id FROM fleet_incidents WHERE id = %s", (incident,)
            ).fetchone()
            assert kept == (photo,)

        command.upgrade(config, "head")
        with connect(dsn, autocommit=True) as connection:
            links = connection.execute(
                "SELECT document_id, position FROM fleet_incident_documents WHERE incident_id = %s",
                (incident,),
            ).fetchall()
            assert links == [(photo, 0)]
            column = connection.execute(
                "SELECT 1 FROM information_schema.columns "
                "WHERE table_name = 'fleet_incidents' AND column_name = 'document_id'"
            ).fetchone()
            assert column is None
    finally:
        rebuild_test_database()

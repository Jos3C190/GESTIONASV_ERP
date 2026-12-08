"""0154: la foto de cada falla pasa a una lista y vuelve si solo hay una."""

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

_RESULT = (
    "INSERT INTO fleet_inspection_results (id, company_id, inspection_id, vehicle_id, item_id, "
    "item_name, is_critical, passed, photo_urls) VALUES (%s, gen_random_uuid(), "
    "gen_random_uuid(), gen_random_uuid(), gen_random_uuid(), 'Espejos', false, false, %s)"
)


def _config() -> tuple[Config, str]:
    root = Path(__file__).resolve().parents[2]
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "alembic"))
    dsn = os.environ["DATABASE_URL_SYNC"].replace("postgresql+psycopg://", "postgresql://")
    assert dsn.rsplit("/", 1)[-1].split("?", 1)[0] == "erp_db_test"
    return config, dsn


def test_inspection_photos_become_a_list_and_back(
    rebuild_test_database: Callable[..., None],
) -> None:
    config, dsn = _config()
    rebuild_test_database()
    try:
        result = uuid.uuid4()
        near, far = "https://example.com/cerca.jpg", "https://example.com/lejos.jpg"
        with connect(dsn, autocommit=True) as connection:
            connection.execute("SET session_replication_role = replica")
            connection.execute(_RESULT, (result, [near, far]))
            with pytest.raises(errors.CheckViolation):
                connection.execute(_RESULT, (uuid.uuid4(), [near] * 6))

        with pytest.raises(RuntimeError, match="1 fallas de inspección con más de una foto"):
            command.downgrade(config, "0153")

        with connect(dsn, autocommit=True) as connection:
            connection.execute(
                "UPDATE fleet_inspection_results SET photo_urls = %s WHERE id = %s",
                ([near], result),
            )
        command.downgrade(config, "0153")
        with connect(dsn, autocommit=True) as connection:
            kept = connection.execute(
                "SELECT photo_url FROM fleet_inspection_results WHERE id = %s", (result,)
            ).fetchone()
            assert kept == (near,)

        command.upgrade(config, "head")
        with connect(dsn, autocommit=True) as connection:
            photos = connection.execute(
                "SELECT photo_urls FROM fleet_inspection_results WHERE id = %s", (result,)
            ).fetchone()
            assert photos == ([near],)
    finally:
        rebuild_test_database()

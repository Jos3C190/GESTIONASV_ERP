"""0152: CCF de los gastos de flota, sus restricciones y la guarda del downgrade."""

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

_INSERT = (
    "INSERT INTO fleet_fiscal_documents (company_id, fuel_log_id, cost_id, issued_on, "
    "document_class, document_type, document_number, control_number, seal, supplier_name, "
    "supplier_id_type, supplier_tax_id, exempt, taxed, vat, renta_operation_type, "
    "renta_classification, renta_sector, renta_cost_type, recorded_by) VALUES "
    "(%s, %s, %s, DATE '2026-12-07', %s, %s, '4521', %s, %s, 'Gasolinera, S.A.', 'nrc', '1234', "
    "3.00, %s, 4.37, 1, 2, 4, 2, gen_random_uuid())"
)


def _config() -> tuple[Config, str]:
    root = Path(__file__).resolve().parents[2]
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "alembic"))
    dsn = os.environ["DATABASE_URL_SYNC"].replace("postgresql+psycopg://", "postgresql://")
    assert dsn.rsplit("/", 1)[-1].split("?", 1)[0] == "erp_db_test"
    return config, dsn


def test_fleet_fiscal_documents_schema_and_downgrade_guard(
    rebuild_test_database: Callable[..., None],
) -> None:
    config, dsn = _config()
    rebuild_test_database()
    try:
        company = uuid.uuid4()
        with connect(dsn, autocommit=True) as connection:
            connection.execute("SET session_replication_role = replica")
            fuel, cost = uuid.uuid4(), uuid.uuid4()
            for values in (
                (company, None, None, 1, "03", None, None, "33.63"),  # sin gasto
                (company, fuel, cost, 1, "03", None, None, "33.63"),  # dos gastos
                (company, fuel, None, 1, "01", None, None, "33.63"),  # factura
                (company, fuel, None, 4, "03", None, None, "33.63"),  # DTE sin control ni sello
                (company, fuel, None, 1, "03", None, None, "0"),  # sin gravado
            ):
                with pytest.raises(errors.CheckViolation):
                    connection.execute(_INSERT, values)
            connection.execute(_INSERT, (company, fuel, None, 1, "03", None, None, "33.63"))
            with pytest.raises(errors.UniqueViolation):
                connection.execute(_INSERT, (company, fuel, None, 1, "03", None, None, "33.63"))
        with pytest.raises(RuntimeError, match="1 CCF de gastos de flota"):
            command.downgrade(config, "0151")
        with connect(dsn, autocommit=True) as connection:
            connection.execute("DELETE FROM fleet_fiscal_documents")
        command.downgrade(config, "0151")
        command.upgrade(config, "head")
    finally:
        rebuild_test_database()

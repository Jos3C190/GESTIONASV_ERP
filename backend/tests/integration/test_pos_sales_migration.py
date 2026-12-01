"""0148: canal del pedido, venta de caja, pagos y guarda del downgrade."""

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


def _config() -> tuple[Config, str]:
    root = Path(__file__).resolve().parents[2]
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "alembic"))
    dsn = os.environ["DATABASE_URL_SYNC"].replace("postgresql+psycopg://", "postgresql://")
    assert dsn.rsplit("/", 1)[-1].split("?", 1)[0] == "erp_db_test"
    return config, dsn


_SALE = (
    "INSERT INTO pos_sales (id, company_id, branch_id, shift_id, register_id, sale_id, "
    "fiscal_document_id, number, document_type, total, cash_received, change_given, "
    "created_by_id, idempotency_key, fingerprint) VALUES (%s, %s, %s, %s, %s, %s, %s, 1, '01', "
    "10, %s, %s, %s, %s, 'huella')"
)
_PAYMENT = "INSERT INTO pos_sale_payments VALUES (%s, %s, %s, %s, 10, %s, %s)"


def test_pos_sales_schema_and_guard(rebuild_test_database: Callable[..., None]) -> None:
    config, dsn = _config()
    rebuild_test_database()
    try:
        with connect(dsn, autocommit=True) as connection:
            [channel] = connection.execute(
                "SELECT column_default FROM information_schema.columns "
                "WHERE table_name = 'sales' AND column_name = 'channel'"
            ).fetchone()
            assert "standard" in channel
            ids = [uuid.uuid4() for _ in range(7)]
            company, branch, shift, register, sale, document, user = ids
            # Sin llaves foráneas: se prueban las reglas propias de las tablas.
            connection.execute("SET session_replication_role = replica")
            with pytest.raises(errors.CheckViolation):  # el vuelto no supera lo recibido
                connection.execute(
                    _SALE,
                    (
                        uuid.uuid4(),
                        company,
                        branch,
                        shift,
                        register,
                        sale,
                        document,
                        5,
                        6,
                        user,
                        "venta-0001",
                    ),
                )
            sale_id = uuid.uuid4()
            connection.execute(
                _SALE,
                (
                    sale_id,
                    company,
                    branch,
                    shift,
                    register,
                    sale,
                    document,
                    20,
                    10,
                    user,
                    "venta-0002",
                ),
            )
            for method, reference, last4 in (
                ("cash", "X", None),
                ("card", "12", "4242"),
                ("card", "AUT-1234", "42"),
                ("transfer", None, None),
            ):
                with pytest.raises(errors.CheckViolation):
                    connection.execute(_PAYMENT, (company, sale_id, 1, method, reference, last4))
            connection.execute(_PAYMENT, (company, sale_id, 1, "cash", None, None))
            connection.execute(_PAYMENT, (company, sale_id, 2, "card", "AUT-1234", "4242"))
            connection.execute("SET session_replication_role = origin")

            # Lo único que cambia es el recibo, una sola vez; nada se borra.
            with pytest.raises(errors.CheckViolation, match="only gains its receipt"):
                connection.execute("UPDATE pos_sales SET total = 11 WHERE id = %s", (sale_id,))
            connection.execute("SET session_replication_role = replica")
            connection.execute(
                "UPDATE pos_sales SET receipt_id = %s WHERE id = %s", (uuid.uuid4(), sale_id)
            )
            connection.execute("SET session_replication_role = origin")
            with pytest.raises(errors.CheckViolation):
                connection.execute(
                    "UPDATE pos_sales SET receipt_id = %s WHERE id = %s", (uuid.uuid4(), sale_id)
                )
            with pytest.raises(errors.CheckViolation):
                connection.execute("DELETE FROM pos_sales WHERE id = %s", (sale_id,))
            with pytest.raises(errors.CheckViolation, match="append-only"):
                connection.execute("UPDATE pos_sale_payments SET amount = 9")
        with pytest.raises(RuntimeError, match="1 ventas de caja"):
            command.downgrade(config, "0147")
        rebuild_test_database(seed=False)
        command.downgrade(config, "0147")
        command.upgrade(config, "head")
    finally:
        rebuild_test_database()

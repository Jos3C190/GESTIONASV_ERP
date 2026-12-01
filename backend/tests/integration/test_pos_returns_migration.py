"""0149: devolución en caja, sus reglas y la guarda del downgrade."""

from __future__ import annotations

import uuid
from collections.abc import Callable

import pytest
from alembic import command
from psycopg import connect, errors

from tests.integration.test_pos_sales_migration import _config

pytestmark = pytest.mark.integration

_RETURN = (
    "INSERT INTO pos_returns (id, company_id, branch_id, shift_id, register_id, pos_sale_id, "
    "sales_return_id, fiscal_note_id, fiscal_return_id, number, amount, method, reference, reason, "
    "authorized_by_id, created_by_id, idempotency_key, fingerprint) VALUES (%s, %s, %s, %s, %s, "
    "%s, %s, %s, %s, %s, 5, %s, %s, 'Producto dañado', %s, %s, %s, 'huella')"
)


def test_pos_returns_schema_and_guard(rebuild_test_database: Callable[..., None]) -> None:
    config, dsn = _config()
    rebuild_test_database()
    try:
        with connect(dsn, autocommit=True) as connection:
            company, branch, shift, register, sale, cashier, supervisor = (
                uuid.uuid4() for _ in range(7)
            )

            def insert(  # noqa: PLR0913
                number: int,
                *,
                note: uuid.UUID | None = None,
                event: uuid.UUID | None = None,
                method: str = "cash",
                reference: str | None = None,
                authorizer: uuid.UUID = supervisor,
            ) -> uuid.UUID:
                row_id = uuid.uuid4()
                connection.execute(
                    _RETURN,
                    (
                        row_id,
                        company,
                        branch,
                        shift,
                        register,
                        sale,
                        uuid.uuid4(),
                        note,
                        event,
                        number,
                        method,
                        reference,
                        authorizer,
                        cashier,
                        f"devolucion-{number:04d}",
                    ),
                )
                return row_id

            # Sin llaves foráneas: se prueban las reglas propias de la tabla.
            connection.execute("SET session_replication_role = replica")
            for kwargs in (
                {},  # sin ajuste fiscal
                {"note": uuid.uuid4(), "event": uuid.uuid4()},  # los dos ajustes
                {"event": uuid.uuid4(), "method": "card"},  # tarjeta sin referencia
                {"event": uuid.uuid4(), "reference": "X-1234"},  # efectivo con referencia
                {"event": uuid.uuid4(), "authorizer": cashier},  # se autoriza a sí mismo
            ):
                with pytest.raises(errors.CheckViolation):
                    insert(9, **kwargs)  # type: ignore[arg-type]
            returned = insert(1, event=uuid.uuid4())
            insert(2, note=uuid.uuid4(), method="transfer", reference="TRF-1234")
            connection.execute("SET session_replication_role = origin")

            # Lo único que cambia es el reintegro formal, una sola vez; nada se borra.
            with pytest.raises(errors.CheckViolation, match="only gains its refund"):
                connection.execute("UPDATE pos_returns SET amount = 4 WHERE id = %s", (returned,))
            connection.execute("SET session_replication_role = replica")
            connection.execute(
                "UPDATE pos_returns SET refund_id = %s WHERE id = %s", (uuid.uuid4(), returned)
            )
            connection.execute("SET session_replication_role = origin")
            with pytest.raises(errors.CheckViolation):
                connection.execute(
                    "UPDATE pos_returns SET refund_id = %s WHERE id = %s", (uuid.uuid4(), returned)
                )
            with pytest.raises(errors.CheckViolation):
                connection.execute("DELETE FROM pos_returns WHERE id = %s", (returned,))
        with pytest.raises(RuntimeError, match="2 devoluciones de caja"):
            command.downgrade(config, "0148")
        rebuild_test_database(seed=False)
        command.downgrade(config, "0148")
        command.upgrade(config, "head")
    finally:
        rebuild_test_database()

"""Network occupancy adds up only the warehouses with a complete measurement."""

import uuid
from decimal import Decimal

from app.application.inventory.capacity_network import aggregate_network


def _summary(
    *,
    status: str,
    complete: bool,
    weight: tuple[str | None, str | None],
    volume: tuple[str | None, str | None],
    effective: str | None,
) -> dict:
    def metric(values: tuple[str | None, str | None]) -> dict:
        operational, projected = values
        return {
            "operational": None if operational is None else Decimal(operational),
            "projected": None if projected is None else Decimal(projected),
        }

    return {
        "measurement_status": "complete" if complete else "incomplete",
        "status": status,
        "weight": metric(weight),
        "volume": metric(volume),
        "effective_utilization_pct": None if effective is None else Decimal(effective),
    }


def test_network_percentage_uses_sums_and_the_most_limiting_metric() -> None:
    a, b, c = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    result = aggregate_network(
        [
            (
                a,
                "Central",
                _summary(
                    status="available",
                    complete=True,
                    weight=("1000", "200"),
                    volume=("100", "50"),
                    effective="50",
                ),
            ),
            (
                b,
                "Tienda",
                _summary(
                    status="critical",
                    complete=True,
                    weight=("1000", "600"),
                    volume=("100", "95"),
                    effective="95",
                ),
            ),
            (
                c,
                "Sin medir",
                _summary(
                    status="incomplete",
                    complete=False,
                    weight=("500", "500"),
                    volume=("10", "10"),
                    effective=None,
                ),
            ),
        ]
    )
    assert result["warehouses"] == 3
    assert result["measured"] == 2
    assert result["attention"] == 1
    assert result["weight_utilization_pct"] == Decimal("40.00")
    assert result["volume_utilization_pct"] == Decimal("72.50")
    assert result["utilization_pct"] == Decimal("72.50")
    assert result["busiest"]["warehouse_id"] == b
    assert result["busiest"]["name"] == "Tienda"


def test_without_measurements_there_is_no_percentage() -> None:
    result = aggregate_network(
        [
            (
                uuid.uuid4(),
                "Sin medir",
                _summary(
                    status="incomplete",
                    complete=False,
                    weight=("1", None),
                    volume=(None, None),
                    effective=None,
                ),
            )
        ]
    )
    assert result["measured"] == 0
    assert result["utilization_pct"] is None
    assert result["busiest"] is None
    assert aggregate_network([])["warehouses"] == 0

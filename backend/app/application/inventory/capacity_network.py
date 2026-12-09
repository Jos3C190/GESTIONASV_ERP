"""Projected occupancy of the warehouse network, from each warehouse's capacity summary."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from app.domain.ports.capacity_network import CapacityNetworkRepository

ATTENTION_STATUSES = {"warning", "critical", "full", "over_operational", "over_certified"}
HUNDRED = Decimal("100")


def _pct(used: Decimal, limit: Decimal) -> Decimal | None:
    return (used * HUNDRED / limit).quantize(Decimal("0.01")) if limit > 0 else None


def aggregate_network(rows: list[tuple[uuid.UUID, str, dict[str, Any]]]) -> dict[str, Any]:
    """Only warehouses with a complete measurement count toward the network percentage."""
    measured = [
        (warehouse_id, name, summary)
        for warehouse_id, name, summary in rows
        if summary["measurement_status"] == "complete"
        and summary["effective_utilization_pct"] is not None
    ]
    totals: dict[str, Decimal | None] = {}
    for metric in ("weight", "volume"):
        used = Decimal(0)
        limit = Decimal(0)
        for _id, _name, summary in measured:
            values = summary[metric]
            if values["operational"] is not None and values["projected"] is not None:
                used += Decimal(values["projected"])
                limit += Decimal(values["operational"])
        totals[metric] = _pct(used, limit)
    candidates = [value for value in totals.values() if value is not None]
    busiest = max(measured, key=lambda row: row[2]["effective_utilization_pct"], default=None)
    return {
        "warehouses": len(rows),
        "measured": len(measured),
        "attention": sum(1 for row in measured if row[2]["status"] in ATTENTION_STATUSES),
        "weight_utilization_pct": totals["weight"],
        "volume_utilization_pct": totals["volume"],
        "utilization_pct": max(candidates) if candidates else None,
        "busiest": None
        if busiest is None
        else {
            "warehouse_id": busiest[0],
            "name": busiest[1],
            "utilization_pct": busiest[2]["effective_utilization_pct"],
            "status": busiest[2]["status"],
        },
    }


class NetworkCapacitySummary:
    def __init__(self, repository: CapacityNetworkRepository) -> None:
        self.repository = repository

    async def execute(
        self,
        *,
        company_id: uuid.UUID,
        branch_id: uuid.UUID | None,
        warehouse_ids: set[uuid.UUID] | None,
    ) -> dict[str, Any]:
        warehouses = await self.repository.eligible_warehouses(
            company_id=company_id, branch_id=branch_id, warehouse_ids=warehouse_ids
        )
        rows = [
            (
                warehouse_id,
                name,
                await self.repository.capacity_summary(
                    company_id=company_id, warehouse_id=warehouse_id
                ),
            )
            for warehouse_id, name in warehouses
        ]
        return aggregate_network(rows)

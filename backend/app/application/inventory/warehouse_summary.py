"""Inventory summary of a warehouse; money only for users allowed to see valuation."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from app.domain.ports.warehouse_inventory_summary import WarehouseInventorySummaryRepository

LOCAL_TZ = ZoneInfo("America/El_Salvador")


class WarehouseInventorySummary:
    def __init__(self, repository: WarehouseInventorySummaryRepository) -> None:
        self.repository = repository

    async def execute(
        self,
        *,
        company_id: uuid.UUID,
        warehouse_id: uuid.UUID,
        can_see_value: bool,
        today: date | None = None,
    ) -> dict[str, Any]:
        return await self.repository.summary(
            company_id=company_id,
            warehouse_id=warehouse_id,
            include_value=can_see_value,
            today=today or datetime.now(LOCAL_TZ).date(),
        )

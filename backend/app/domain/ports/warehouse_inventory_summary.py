"""Read contract for the inventory summary of a single warehouse."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any, Protocol


class WarehouseInventorySummaryRepository(Protocol):
    async def summary(
        self,
        *,
        company_id: uuid.UUID,
        warehouse_id: uuid.UUID,
        include_value: bool,
        today: date,
    ) -> dict[str, Any]: ...

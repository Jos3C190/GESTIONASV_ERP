"""Read contract for the purchasing activity of one supplier."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any, Protocol


class SupplierActivityRepository(Protocol):
    async def supplier_exists(self, *, company_id: uuid.UUID, supplier_id: int) -> bool: ...

    async def purchase_summary(
        self,
        *,
        company_id: uuid.UUID,
        supplier_id: int,
        branch_ids: set[uuid.UUID] | None,
        year_start: date,
    ) -> dict[str, Any]: ...

    async def order_summary(
        self,
        *,
        company_id: uuid.UUID,
        supplier_id: int,
        branch_ids: set[uuid.UUID] | None,
    ) -> dict[str, Any]: ...

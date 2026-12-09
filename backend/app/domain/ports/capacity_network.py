"""Read contract for the capacity of every storage warehouse in a scope."""

from __future__ import annotations

import uuid
from typing import Any, Protocol


class CapacityNetworkRepository(Protocol):
    async def eligible_warehouses(
        self,
        *,
        company_id: uuid.UUID,
        branch_id: uuid.UUID | None,
        warehouse_ids: set[uuid.UUID] | None,
    ) -> list[tuple[uuid.UUID, str]]: ...

    async def capacity_summary(
        self, *, company_id: uuid.UUID, warehouse_id: uuid.UUID
    ) -> dict[str, Any]: ...

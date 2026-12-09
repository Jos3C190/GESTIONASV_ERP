"""Read contract for the stock of one product in each warehouse the user can see."""

from __future__ import annotations

import uuid
from typing import Any, Protocol


class ProductStockRepository(Protocol):
    async def product_exists(self, *, company_id: uuid.UUID, product_id: int) -> bool: ...

    async def by_warehouse(
        self,
        *,
        company_id: uuid.UUID,
        product_id: int,
        branch_ids: set[uuid.UUID] | None,
        warehouse_ids: set[uuid.UUID] | None,
    ) -> list[dict[str, Any]]: ...

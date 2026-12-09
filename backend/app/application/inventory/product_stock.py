"""Stock of a product per warehouse, limited to the warehouses the user may consult."""

from __future__ import annotations

import uuid
from typing import Any

from app.domain.ports.product_stock import ProductStockRepository


class ProductStockByWarehouse:
    def __init__(self, repository: ProductStockRepository) -> None:
        self.repository = repository

    async def execute(
        self,
        *,
        company_id: uuid.UUID,
        product_id: int,
        branch_ids: set[uuid.UUID] | None,
        warehouse_ids: set[uuid.UUID] | None,
    ) -> list[dict[str, Any]] | None:
        """``None`` when the product does not belong to the company.

        ``branch_ids`` / ``warehouse_ids`` set to ``None`` mean no restriction of that kind.
        """
        if not await self.repository.product_exists(company_id=company_id, product_id=product_id):
            return None
        return await self.repository.by_warehouse(
            company_id=company_id,
            product_id=product_id,
            branch_ids=branch_ids,
            warehouse_ids=warehouse_ids,
        )

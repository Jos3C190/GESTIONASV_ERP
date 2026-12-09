"""Purchasing summary of a supplier for its detail page."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from app.domain.ports.supplier_activity import SupplierActivityRepository

LOCAL_TZ = ZoneInfo("America/El_Salvador")


class SupplierActivity:
    def __init__(self, repository: SupplierActivityRepository) -> None:
        self.repository = repository

    async def purchases(
        self,
        *,
        company_id: uuid.UUID,
        supplier_id: int,
        branch_ids: set[uuid.UUID] | None,
        today: date | None = None,
    ) -> dict[str, Any] | None:
        """``None`` when the supplier does not belong to the company."""
        if not await self.repository.supplier_exists(
            company_id=company_id, supplier_id=supplier_id
        ):
            return None
        day = today or datetime.now(LOCAL_TZ).date()
        return await self.repository.purchase_summary(
            company_id=company_id,
            supplier_id=supplier_id,
            branch_ids=branch_ids,
            year_start=day.replace(month=1, day=1),
        )

    async def orders(
        self,
        *,
        company_id: uuid.UUID,
        supplier_id: int,
        branch_ids: set[uuid.UUID] | None,
    ) -> dict[str, Any] | None:
        if not await self.repository.supplier_exists(
            company_id=company_id, supplier_id=supplier_id
        ):
            return None
        return await self.repository.order_summary(
            company_id=company_id, supplier_id=supplier_id, branch_ids=branch_ids
        )

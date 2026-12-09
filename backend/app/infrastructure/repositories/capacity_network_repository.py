"""Storage warehouses of a scope and their capacity summaries."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.models.organization import Warehouse
from app.infrastructure.repositories.inventory_repository import SqlAlchemyInventoryRepository


class SqlAlchemyCapacityNetworkRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.inventory = SqlAlchemyInventoryRepository(session)

    async def eligible_warehouses(
        self,
        *,
        company_id: uuid.UUID,
        branch_id: uuid.UUID | None,
        warehouse_ids: set[uuid.UUID] | None,
    ) -> list[tuple[uuid.UUID, str]]:
        statement = select(Warehouse.id, Warehouse.name).where(
            Warehouse.company_id == company_id,
            Warehouse.deleted_at.is_(None),
            Warehouse.is_active.is_(True),
            Warehouse.is_transit.is_(False),
            Warehouse.storage_eligible.is_(True),
        )
        if branch_id is not None:
            statement = statement.where(Warehouse.branch_id == branch_id)
        if warehouse_ids is not None:
            statement = statement.where(Warehouse.id.in_(warehouse_ids))
        rows = await self.session.execute(statement.order_by(Warehouse.name))
        return [(row.id, row.name) for row in rows]

    async def capacity_summary(
        self, *, company_id: uuid.UUID, warehouse_id: uuid.UUID
    ) -> dict[str, Any]:
        return await self.inventory.capacity_summary(
            company_id=company_id, warehouse_id=warehouse_id
        )

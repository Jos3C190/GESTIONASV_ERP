"""Stock of one product (all its variants) grouped by warehouse and base unit."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.models.catalog import ProductModel, UnitModel
from app.infrastructure.models.inventory import InventoryBalanceModel, InventoryItemModel
from app.infrastructure.models.organization import Branch, Warehouse
from app.infrastructure.models.product_variant import ProductVariantModel


class SqlAlchemyProductStockRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def product_exists(self, *, company_id: uuid.UUID, product_id: int) -> bool:
        found = await self.session.scalar(
            select(ProductModel.id_product).where(
                ProductModel.company_id == company_id, ProductModel.id_product == product_id
            )
        )
        return found is not None

    async def by_warehouse(
        self,
        *,
        company_id: uuid.UUID,
        product_id: int,
        branch_ids: set[uuid.UUID] | None,
        warehouse_ids: set[uuid.UUID] | None,
    ) -> list[dict[str, Any]]:
        b = InventoryBalanceModel
        item = InventoryItemModel
        variant = ProductVariantModel
        available = func.sum(b.quantity_base).filter(b.stock_status == "available")
        statement = (
            select(
                Warehouse.id.label("warehouse_id"),
                Warehouse.name.label("warehouse_name"),
                Warehouse.is_central.label("is_central"),
                Branch.name.label("branch_name"),
                func.coalesce(UnitModel.symbol, "u").label("base_unit_symbol"),
                func.sum(b.quantity_base).label("quantity_base"),
                func.coalesce(available, 0).label("available_base"),
                func.min(b.expiry_date).label("nearest_expiry"),
            )
            .select_from(b)
            .join(item, and_(item.company_id == b.company_id, item.id == b.inventory_item_id))
            .outerjoin(
                variant, and_(variant.company_id == item.company_id, variant.id == item.variant_id)
            )
            .join(Warehouse, Warehouse.id == b.warehouse_id)
            .outerjoin(Branch, Branch.id == Warehouse.branch_id)
            .outerjoin(UnitModel, UnitModel.id_unit == item.base_unit_id)
            .where(
                b.company_id == company_id,
                b.quantity_base > 0,
                Warehouse.deleted_at.is_(None),
                or_(item.product_id == product_id, variant.product_id == product_id),
            )
            .group_by(
                Warehouse.id, Warehouse.name, Warehouse.is_central, Branch.name, UnitModel.symbol
            )
            .order_by(Warehouse.is_central.desc(), Warehouse.name)
        )
        if branch_ids is not None:
            statement = statement.where(Warehouse.branch_id.in_(branch_ids))
        if warehouse_ids is not None:
            statement = statement.where(Warehouse.id.in_(warehouse_ids))
        return [dict(row) for row in (await self.session.execute(statement)).mappings()]

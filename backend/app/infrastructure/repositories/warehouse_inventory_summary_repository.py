"""Read-only inventory summary of one warehouse: stock, expiry, movement and, optionally, value."""

from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import and_, distinct, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.models.catalog import CategoryModel, ProductModel, UnitModel
from app.infrastructure.models.inventory import (
    InventoryBalanceModel,
    InventoryItemModel,
    InventoryMovementLineModel,
    InventoryMovementModel,
)
from app.infrastructure.models.inventory_valuation import (
    InventoryCostAverageModel,
    InventoryValuationSettingModel,
)
from app.infrastructure.models.organization import Location
from app.infrastructure.models.product_variant import ProductVariantModel

LOCAL_TZ = ZoneInfo("America/El_Salvador")
EXPIRY_WINDOW_DAYS = 30
TOP_CATEGORIES = 5
TOP_PRODUCTS = 8


def _start_of(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=LOCAL_TZ)


class SqlAlchemyWarehouseInventorySummaryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def summary(
        self,
        *,
        company_id: uuid.UUID,
        warehouse_id: uuid.UUID,
        include_value: bool,
        today: date,
    ) -> dict[str, Any]:
        b = InventoryBalanceModel
        in_stock = and_(
            b.company_id == company_id, b.warehouse_id == warehouse_id, b.quantity_base > 0
        )
        valuation_configured = (
            await self.session.get(InventoryValuationSettingModel, company_id)
        ) is not None
        value_visible = include_value and valuation_configured

        sku_count = await self.session.scalar(
            select(func.count(distinct(b.inventory_item_id))).where(in_stock)
        )
        occupied_locations = await self.session.scalar(
            select(func.count(distinct(b.location_id))).where(in_stock)
        )
        active_locations = await self.session.scalar(
            select(func.count(Location.id)).where(
                Location.warehouse_id == warehouse_id,
                Location.is_active.is_(True),
                Location.deleted_at.is_(None),
            )
        )
        expiring_soon = await self.session.scalar(
            select(func.count(distinct(b.inventory_item_id))).where(
                in_stock,
                b.expiry_date >= today,
                b.expiry_date <= today + timedelta(days=EXPIRY_WINDOW_DAYS),
            )
        )
        expired = await self.session.scalar(
            select(func.count(distinct(b.inventory_item_id))).where(in_stock, b.expiry_date < today)
        )

        product_join = and_(
            ProductModel.company_id == InventoryItemModel.company_id,
            ProductModel.id_product
            == func.coalesce(InventoryItemModel.product_id, ProductVariantModel.product_id),
        )
        item_join = and_(
            InventoryItemModel.company_id == b.company_id,
            InventoryItemModel.id == b.inventory_item_id,
        )
        variant_join = and_(
            ProductVariantModel.company_id == InventoryItemModel.company_id,
            ProductVariantModel.id == InventoryItemModel.variant_id,
        )

        categories = (
            await self.session.execute(
                select(
                    CategoryModel.name.label("name"),
                    func.count(distinct(b.inventory_item_id)).label("sku_count"),
                )
                .select_from(b)
                .join(InventoryItemModel, item_join)
                .outerjoin(ProductVariantModel, variant_join)
                .join(ProductModel, product_join)
                .join(CategoryModel, CategoryModel.id_category == ProductModel.id_category)
                .where(in_stock)
                .group_by(CategoryModel.name)
                .order_by(func.count(distinct(b.inventory_item_id)).desc(), CategoryModel.name)
                .limit(TOP_CATEGORIES)
            )
        ).mappings()

        cost = InventoryCostAverageModel
        quantity = func.sum(b.quantity_base)
        value = func.sum(b.quantity_base * cost.average_unit_cost)
        name = func.coalesce(
            ProductVariantModel.name_override, ProductModel.name, "Producto sin nombre"
        )
        products_statement = (
            select(
                b.inventory_item_id,
                ProductModel.id_product.label("product_id"),
                name.label("product_name"),
                func.coalesce(ProductVariantModel.sku, ProductModel.sku).label("sku"),
                func.coalesce(UnitModel.symbol, "u").label("base_unit_symbol"),
                quantity.label("quantity_base"),
                func.min(b.expiry_date).label("nearest_expiry"),
                value.label("value"),
            )
            .select_from(b)
            .join(InventoryItemModel, item_join)
            .outerjoin(ProductVariantModel, variant_join)
            .outerjoin(ProductModel, product_join)
            .outerjoin(UnitModel, UnitModel.id_unit == InventoryItemModel.base_unit_id)
            .outerjoin(
                cost,
                and_(
                    cost.company_id == b.company_id, cost.inventory_item_id == b.inventory_item_id
                ),
            )
            .where(in_stock)
            .group_by(
                b.inventory_item_id,
                ProductModel.id_product,
                ProductModel.name,
                ProductModel.sku,
                ProductVariantModel.name_override,
                ProductVariantModel.sku,
                UnitModel.symbol,
            )
            .order_by((value if value_visible else quantity).desc().nulls_last(), name)
            .limit(TOP_PRODUCTS)
        )
        products = [
            dict(row) for row in (await self.session.execute(products_statement)).mappings()
        ]
        for row in products:
            if not value_visible:
                row["value"] = None

        line = InventoryMovementLineModel
        movement = InventoryMovementModel
        origin, destination = line.from_warehouse_id, line.to_warehouse_id
        incoming = and_(destination == warehouse_id, or_(origin.is_(None), origin != warehouse_id))
        outgoing = and_(
            origin == warehouse_id, or_(destination.is_(None), destination != warehouse_id)
        )
        touches = or_(origin == warehouse_id, destination == warehouse_id)
        month_start = _start_of(today.replace(day=1))
        last_30 = _start_of(today - timedelta(days=29))

        def movement_count(condition: Any, since: datetime) -> Any:
            return (
                select(func.count(distinct(movement.id)))
                .select_from(movement)
                .join(
                    line,
                    and_(line.company_id == movement.company_id, line.movement_id == movement.id),
                )
                .where(movement.company_id == company_id, movement.posted_at >= since, condition)
            )

        incoming_month = await self.session.scalar(movement_count(incoming, month_start))
        outgoing_month = await self.session.scalar(movement_count(outgoing, month_start))
        movements_30d = await self.session.scalar(movement_count(touches, last_30))
        active_users_30d = await self.session.scalar(
            select(func.count(distinct(movement.posted_by)))
            .select_from(movement)
            .join(
                line, and_(line.company_id == movement.company_id, line.movement_id == movement.id)
            )
            .where(movement.company_id == company_id, movement.posted_at >= last_30, touches)
        )

        inventory_value: Decimal | None = None
        turnover_12m: Decimal | None = None
        if value_visible:
            inventory_value = await self.session.scalar(
                select(func.coalesce(func.sum(b.quantity_base * cost.average_unit_cost), 0))
                .select_from(b)
                .join(
                    cost,
                    and_(
                        cost.company_id == b.company_id,
                        cost.inventory_item_id == b.inventory_item_id,
                    ),
                )
                .where(in_stock)
            )
            outflow_cost = await self.session.scalar(
                select(func.coalesce(func.sum(line.quantity_base * cost.average_unit_cost), 0))
                .select_from(line)
                .join(
                    movement,
                    and_(movement.company_id == line.company_id, movement.id == line.movement_id),
                )
                .join(
                    cost,
                    and_(
                        cost.company_id == line.company_id,
                        cost.inventory_item_id == line.inventory_item_id,
                    ),
                )
                .where(
                    line.company_id == company_id,
                    movement.posted_at >= _start_of(today - timedelta(days=364)),
                    outgoing,
                )
            )
            if inventory_value and inventory_value > 0:
                turnover_12m = (Decimal(outflow_cost or 0) / Decimal(inventory_value)).quantize(
                    Decimal("0.01")
                )

        return {
            "sku_count": sku_count or 0,
            "occupied_locations": occupied_locations or 0,
            "active_locations": active_locations or 0,
            "expiry_window_days": EXPIRY_WINDOW_DAYS,
            "expiring_soon": expiring_soon or 0,
            "expired": expired or 0,
            "top_categories": [dict(row) for row in categories],
            "top_products": products,
            "incoming_movements_month": incoming_month or 0,
            "outgoing_movements_month": outgoing_month or 0,
            "movements_30d": movements_30d or 0,
            "daily_movements_avg": (Decimal(movements_30d or 0) / 30).quantize(Decimal("0.1")),
            "active_users_30d": active_users_30d or 0,
            # visible | restricted (sin `inventory:valuation`) | not_configured (sin apertura)
            "valuation_status": (
                "visible"
                if value_visible
                else ("restricted" if not include_value else "not_configured")
            ),
            "inventory_value": inventory_value,
            "turnover_12m": turnover_12m,
        }

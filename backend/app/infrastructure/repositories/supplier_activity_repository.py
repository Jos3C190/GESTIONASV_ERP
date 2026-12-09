"""Aggregates of purchases and purchase orders of one supplier."""

from __future__ import annotations

import uuid
from datetime import date, datetime, time
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.models.purchase import PurchaseModel
from app.infrastructure.models.purchase_order import PurchaseOrderModel
from app.infrastructure.models.supplier import SupplierModel

LOCAL_TZ = ZoneInfo("America/El_Salvador")
# Compras con mercancía recibida: el borrador y la anulada no cuentan.
EFFECTIVE_PURCHASES = ("received", "verified", "closed")
OPEN_ORDERS = ("pending_approval", "approved", "sent", "partially_received")


class SqlAlchemySupplierActivityRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def supplier_exists(self, *, company_id: uuid.UUID, supplier_id: int) -> bool:
        found = await self.session.scalar(
            select(SupplierModel.id_supplier).where(
                SupplierModel.company_id == company_id,
                SupplierModel.id_supplier == supplier_id,
            )
        )
        return found is not None

    async def purchase_summary(
        self,
        *,
        company_id: uuid.UUID,
        supplier_id: int,
        branch_ids: set[uuid.UUID] | None,
        year_start: date,
    ) -> dict[str, Any]:
        p = PurchaseModel
        scope = [
            p.company_id == company_id,
            p.supplier_id == supplier_id,
            p.status.in_(EFFECTIVE_PURCHASES),
        ]
        if branch_ids is not None:
            scope.append(p.branch_id.in_(branch_ids))
        since = datetime.combine(year_start, time.min, tzinfo=LOCAL_TZ)
        by_currency = (
            await self.session.execute(
                select(p.currency, func.count(p.id), func.coalesce(func.sum(p.total), 0))
                .where(*scope, p.purchase_date >= since)
                .group_by(p.currency)
                .order_by(p.currency)
            )
        ).all()
        totals = await self.session.execute(
            select(func.count(p.id), func.max(p.purchase_date)).where(*scope)
        )
        count, last = totals.one()
        return {
            "year": year_start.year,
            "year_totals": [
                {"currency": currency, "count": n, "total": total}
                for currency, n, total in by_currency
            ],
            "purchase_count": count or 0,
            "last_purchase_at": last,
        }

    async def order_summary(
        self,
        *,
        company_id: uuid.UUID,
        supplier_id: int,
        branch_ids: set[uuid.UUID] | None,
    ) -> dict[str, Any]:
        o = PurchaseOrderModel
        scope = [o.company_id == company_id, o.supplier_id == supplier_id]
        if branch_ids is not None:
            scope.append(o.branch_id.in_(branch_ids))
        open_rows = (
            await self.session.execute(
                select(o.currency, func.count(o.id), func.coalesce(func.sum(o.total), 0))
                .where(*scope, o.status.in_(OPEN_ORDERS))
                .group_by(o.currency)
                .order_by(o.currency)
            )
        ).all()
        totals = await self.session.execute(
            select(func.count(o.id), func.max(o.order_date)).where(*scope)
        )
        count, last = totals.one()
        return {
            "open_totals": [
                {"currency": currency, "count": n, "total": total}
                for currency, n, total in open_rows
            ],
            "order_count": count or 0,
            "last_order_at": last,
        }

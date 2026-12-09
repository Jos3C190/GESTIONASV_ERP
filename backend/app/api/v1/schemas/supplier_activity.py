"""DTOs of the purchasing activity of a supplier."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel


class CurrencyTotal(BaseModel):
    currency: str
    count: int
    total: Decimal


class SupplierPurchaseSummaryOut(BaseModel):
    year: int
    year_totals: list[CurrencyTotal]
    purchase_count: int
    last_purchase_at: datetime | None


class SupplierOrderSummaryOut(BaseModel):
    open_totals: list[CurrencyTotal]
    order_count: int
    last_order_at: datetime | None

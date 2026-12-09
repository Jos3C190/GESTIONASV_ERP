"""DTO of the stock of a product in each visible warehouse."""

import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class ProductWarehouseStockOut(BaseModel):
    warehouse_id: uuid.UUID
    warehouse_name: str
    is_central: bool
    branch_name: str | None
    base_unit_symbol: str
    quantity_base: Decimal
    available_base: Decimal
    nearest_expiry: date | None

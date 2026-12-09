"""DTOs of the projected occupancy of the warehouse network."""

import uuid
from decimal import Decimal

from pydantic import BaseModel


class BusiestWarehouseOut(BaseModel):
    warehouse_id: uuid.UUID
    name: str
    utilization_pct: Decimal
    status: str


class NetworkCapacityOut(BaseModel):
    warehouses: int
    measured: int
    attention: int
    weight_utilization_pct: Decimal | None
    volume_utilization_pct: Decimal | None
    utilization_pct: Decimal | None
    busiest: BusiestWarehouseOut | None

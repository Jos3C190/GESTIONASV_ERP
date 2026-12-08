"""CCF de los gastos de flota: lectura y guardado por gasto."""

from __future__ import annotations

import uuid
from typing import Literal, Protocol

from app.domain.entities.fiscal_books import FleetFiscalDocument, RentaPurchase

#: El gasto que respalda el CCF: carga de combustible, orden de taller cerrada u otro costo.
FleetExpenseKind = Literal["fuel", "maintenance", "cost"]


class FleetFiscalRepository(Protocol):
    async def renta_defaults(self, company_id: uuid.UUID) -> RentaPurchase: ...

    async def find(
        self, kind: FleetExpenseKind, expense_id: uuid.UUID
    ) -> FleetFiscalDocument | None: ...

    async def find_many(
        self, kind: FleetExpenseKind, expense_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, FleetFiscalDocument]: ...

    async def save(
        self,
        company_id: uuid.UUID,
        kind: FleetExpenseKind,
        expense_id: uuid.UUID,
        document: FleetFiscalDocument,
        actor_id: uuid.UUID,
    ) -> None: ...

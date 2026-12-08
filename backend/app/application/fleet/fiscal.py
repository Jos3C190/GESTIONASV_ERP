"""CCF de un gasto de flota: lo valida contra el gasto y el cierre de período, y lo guarda.

Solo el comprobante de crédito fiscal da crédito de IVA y entra al libro de compras; la
clasificación de renta es la que la empresa propone para sus compras.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.application.period_guard import require_open
from app.domain.entities.fiscal_books import (
    FLEET_DOCUMENT_TYPE,
    FleetFiscalDocument,
    PurchaseFiscalData,
    validate_fleet_fiscal,
)
from app.domain.ports.fiscal_period_repository import ClosedPeriods
from app.domain.ports.fleet_fiscal_repository import FleetExpenseKind, FleetFiscalRepository


@dataclass(frozen=True)
class FleetFiscalEntry:
    """Lo que se captura del CCF junto con el gasto."""

    issued_on: date
    document_class: int
    number: str
    control_number: str | None
    seal: str | None
    supplier_name: str
    supplier_id_type: str
    supplier_id: str
    exempt: Decimal
    taxed: Decimal
    vat: Decimal


class FleetFiscalUseCases:
    def __init__(self, repository: FleetFiscalRepository, periods: ClosedPeriods | None) -> None:
        self._repository = repository
        self._periods = periods

    async def find(
        self, kind: FleetExpenseKind, expense_id: uuid.UUID
    ) -> FleetFiscalDocument | None:
        return await self._repository.find(kind, expense_id)

    async def find_many(
        self, kind: FleetExpenseKind, expense_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, FleetFiscalDocument]:
        if not expense_ids:
            return {}
        return await self._repository.find_many(kind, expense_ids)

    async def record(
        self,
        company_id: uuid.UUID,
        kind: FleetExpenseKind,
        expense_id: uuid.UUID,
        entry: FleetFiscalEntry,
        expense_total: Decimal,
        actor_id: uuid.UUID,
        today: date,
    ) -> FleetFiscalDocument:
        renta = await self._repository.renta_defaults(company_id)
        document = validate_fleet_fiscal(
            FleetFiscalDocument(
                document=PurchaseFiscalData(
                    issued_on=entry.issued_on,
                    document_class=entry.document_class,
                    document_type=FLEET_DOCUMENT_TYPE,
                    number=entry.number,
                    control_number=entry.control_number,
                    seal=entry.seal,
                    supplier_name=entry.supplier_name,
                    supplier_id_type=entry.supplier_id_type,
                    supplier_id=entry.supplier_id,
                    renta=renta,
                ),
                exempt=entry.exempt,
                taxed=entry.taxed,
                vat=entry.vat,
            ),
            expense_total,
            today,
        )
        await require_open(self._periods, company_id, document.document.issued_on)
        await self._repository.save(company_id, kind, expense_id, document, actor_id)
        return document

    async def require_removable(
        self, company_id: uuid.UUID, kind: FleetExpenseKind, expense_id: uuid.UUID
    ) -> FleetFiscalDocument | None:
        """Anular o corregir el gasto lo saca del libro: no si su CCF es de un mes cerrado."""

        document = await self._repository.find(kind, expense_id)
        if document is not None:
            await require_open(self._periods, company_id, document.document.issued_on)
        return document

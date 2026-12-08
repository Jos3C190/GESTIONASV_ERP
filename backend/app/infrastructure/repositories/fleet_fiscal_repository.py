"""CCF de los gastos de flota en ``fleet_fiscal_documents`` (una fila por gasto)."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.domain.entities.fiscal_books import (
    FleetFiscalDocument,
    PurchaseFiscalData,
    RentaPurchase,
)
from app.domain.ports.fleet_fiscal_repository import FleetExpenseKind
from app.infrastructure.models.fleet import FleetFiscalDocumentModel
from app.infrastructure.repositories.fiscal_book_repository import (
    SqlAlchemyFiscalBookRepository,
)

_SOURCE: dict[FleetExpenseKind, InstrumentedAttribute[Any]] = {
    "fuel": FleetFiscalDocumentModel.fuel_log_id,
    "maintenance": FleetFiscalDocumentModel.maintenance_order_id,
    "cost": FleetFiscalDocumentModel.cost_id,
}


def to_entity(row: FleetFiscalDocumentModel) -> FleetFiscalDocument:
    return FleetFiscalDocument(
        document=PurchaseFiscalData(
            issued_on=row.issued_on,
            document_class=row.document_class,
            document_type=row.document_type,
            number=row.document_number,
            control_number=row.control_number,
            seal=row.seal,
            supplier_name=row.supplier_name,
            supplier_id_type=row.supplier_id_type,
            supplier_id=row.supplier_tax_id,
            renta=RentaPurchase(
                row.renta_operation_type,
                row.renta_classification,
                row.renta_sector,
                row.renta_cost_type,
            ),
        ),
        exempt=row.exempt,
        taxed=row.taxed,
        vat=row.vat,
    )


class SqlAlchemyFleetFiscalRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def renta_defaults(self, company_id: uuid.UUID) -> RentaPurchase:
        return await SqlAlchemyFiscalBookRepository(self._session).renta_defaults(company_id)

    async def _row(
        self, kind: FleetExpenseKind, expense_id: uuid.UUID
    ) -> FleetFiscalDocumentModel | None:
        row: FleetFiscalDocumentModel | None = await self._session.scalar(
            select(FleetFiscalDocumentModel).where(_SOURCE[kind] == expense_id)
        )
        return row

    async def find(
        self, kind: FleetExpenseKind, expense_id: uuid.UUID
    ) -> FleetFiscalDocument | None:
        row = await self._row(kind, expense_id)
        return to_entity(row) if row is not None else None

    async def find_many(
        self, kind: FleetExpenseKind, expense_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, FleetFiscalDocument]:
        column = _SOURCE[kind]
        rows = (
            await self._session.scalars(
                select(FleetFiscalDocumentModel).where(column.in_(expense_ids))
            )
        ).all()
        return {getattr(row, column.key): to_entity(row) for row in rows}

    async def save(
        self,
        company_id: uuid.UUID,
        kind: FleetExpenseKind,
        expense_id: uuid.UUID,
        document: FleetFiscalDocument,
        actor_id: uuid.UUID,
    ) -> None:
        row = await self._row(kind, expense_id)
        if row is None:
            row = FleetFiscalDocumentModel(company_id=company_id, **{_SOURCE[kind].key: expense_id})
            self._session.add(row)
        doc = document.document
        row.issued_on = doc.issued_on
        row.document_class = doc.document_class
        row.document_type = doc.document_type
        row.document_number = doc.number
        row.control_number = doc.control_number
        row.seal = doc.seal
        row.supplier_name = doc.supplier_name
        row.supplier_id_type = doc.supplier_id_type
        row.supplier_tax_id = doc.supplier_id
        row.exempt = document.exempt
        row.taxed = document.taxed
        row.vat = document.vat
        row.renta_operation_type = doc.renta.operation
        row.renta_classification = doc.renta.classification
        row.renta_sector = doc.renta.sector
        row.renta_cost_type = doc.renta.cost_type
        row.recorded_by = actor_id
        await self._session.flush()

"""Importación de Impor Repuestos (paso ``imports`` de la demostración).

Un pedido a un mayorista de la Zona Libre de Colón (Panamá) para la bodega central, de punta a punta
como las compras locales, pero con un retaceo de verdad: datos de la factura comercial y de la póliza
de importación, flete marítimo, DAI y gastos de seguro y agente aduanal que se prorratean al costo.
Llega a inicios de este mes, después de las compras locales.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select

from seed.impor_repuestos_data import CENTRAL_WAREHOUSE, COMPANY_ID, PARTS_BY_SKU, SupplierSeed
from seed.seed_impor_repuestos_operations import Purchasing, marker

CENT = Decimal("0.01")
KEY = "IMP-PANAMA-01"

IMPORT_SUPPLIER = SupplierSeed(
    "PROV-IR-EXT-01",
    "Pacific Auto Parts",
    "Pacific Auto Parts Trading, S.A.",
    "Zona Libre de Colón, calle 13, edificio 42, Colón, Panamá",
    "+507 431-5520",
    "",
    "",
    (),
    payment_terms="Transferencia anticipada 50 %, saldo contra documentos",
    delivery_days=21,
)
#: (SKU, cajas) del pedido de importación.
IMPORT_LINES: tuple[tuple[str, int], ...] = (
    ("FRE-PAS-001", 6),
    ("FRE-PAS-002", 6),
    ("MOT-BUJ-001", 5),
    ("MOT-BUJ-002", 5),
    ("FIL-ACE-001", 4),
)
FREIGHT = Decimal("385.00")
DAI_RATE = Decimal("0.10")
INSURANCE_RATE = Decimal("0.015")
CUSTOMS_AGENT = Decimal("125.00")


@dataclass(frozen=True, slots=True)
class LandedCosts:
    fob: Decimal
    freight: Decimal
    dai: Decimal
    insurance: Decimal
    agent: Decimal

    @property
    def freight_and_insurance(self) -> Decimal:
        """El retaceo lleva flete y seguro en un mismo campo."""
        return self.freight + self.insurance


def landed_costs() -> LandedCosts:
    """Valor FOB del pedido y los cargos de la importación."""
    fob = sum(
        (PARTS_BY_SKU[sku].cost * PARTS_BY_SKU[sku].pack * boxes for sku, boxes in IMPORT_LINES),
        Decimal("0"),
    )
    return LandedCosts(
        fob=fob,
        freight=FREIGHT,
        dai=(fob * DAI_RATE).quantize(CENT, ROUND_HALF_UP),
        insurance=(fob * INSURANCE_RATE).quantize(CENT, ROUND_HALF_UP),
        agent=CUSTOMS_AGENT,
    )


def arrival_day(today: date) -> date:
    """Segundo día hábil de este mes (o ayer, si el mes apenas empieza)."""
    day = today.replace(day=1) + timedelta(days=1)
    while day.weekday() == 6:
        day += timedelta(days=1)
    return min(day, today - timedelta(days=1))


class ImportPurchasing(Purchasing):
    """Igual que una compra local, con el retaceo de la importación."""

    def __init__(self, runtime: Any, day: date) -> None:
        super().__init__(runtime)
        self.day = day

    async def _retaceo(self, purchase_id: str, key: str) -> None:
        rt = self.runtime
        costs = landed_costs()
        rows = await rt.rows(
            "SELECT id, status FROM retaceos WHERE company_id = :c AND purchase_id = :p "
            "AND status <> 'cancelled'",
            c=COMPANY_ID,
            p=UUID(purchase_id),
        )
        [invoice] = await rt.rows(
            "SELECT supplier_invoice_number, supplier_invoice_date FROM purchases WHERE id = :p",
            p=UUID(purchase_id),
        )
        import_data = {
            "origin_country": "Panamá",
            # La factura comercial es la misma que se confirmó al recibir.
            "import_invoice_number": invoice.supplier_invoice_number,
            "import_invoice_date": invoice.supplier_invoice_date.isoformat(),
            "import_policy_number": "4-2026-118734",
            "import_policy_date": (self.day - timedelta(days=2)).isoformat(),
        }
        notes = (
            "Importación desde Zona Libre de Colón: flete marítimo a Acajutla con seguro de "
            f"carga (1.5 % FOB), DAI 10 % y agente aduanal. {marker('RET-' + key)}"
        )
        if rows:
            retaceo = await rt.call("GET", f"/retaceos/{rows[0].id}")
        else:
            retaceo = await rt.call(
                "POST",
                "/retaceos",
                json={
                    "purchase_id": purchase_id,
                    "import_data": import_data,
                    "total_freight": str(costs.freight_and_insurance),
                    "total_dai": str(costs.dai),
                    "total_expenses": "0",
                    "notes": notes,
                },
            )
            rt.report.add("retaceos")
        retaceo_id, status = retaceo["id"], retaceo["status"]
        active = [cost for cost in retaceo["costs"] if cost["is_active"]]
        if status == "draft" and not any(cost["classification"] == "expense" for cost in active):
            [agent] = await rt.rows(
                "SELECT id FROM expense_types WHERE company_id = :c AND name = 'Agente aduanal'",
                c=COMPANY_ID,
            )
            fixed = {"freight": costs.freight_and_insurance, "dai": costs.dai}
            await rt.call(
                "PUT",
                f"/retaceos/{retaceo_id}",
                json={
                    "import_data": import_data,
                    "total_freight": str(costs.freight_and_insurance),
                    "total_dai": str(costs.dai),
                    "total_expenses": str(costs.agent),
                    "notes": notes,
                    "costs": [
                        *(
                            {
                                "id": cost["id"],
                                "classification": cost["classification"],
                                "title": cost["title"],
                                "amount": str(
                                    fixed.get(cost["classification"], Decimal(cost["amount"]))
                                ),
                            }
                            for cost in active
                        ),
                        {
                            "classification": "expense",
                            "title": "Agente aduanal",
                            "description": "Honorarios del trámite en la aduana de Acajutla.",
                            "amount": str(costs.agent),
                            "expense_type_id": str(agent.id),
                            "incurred_on": self.day.isoformat(),
                        },
                    ],
                },
            )
        for current_status, action in (
            ("draft", "calculate"),
            ("calculated", "verify"),
            ("verified", "close"),
        ):
            if status == current_status:
                status = (await rt.call("POST", f"/retaceos/{retaceo_id}/{action}"))["status"]


async def _supplier() -> None:
    from app.infrastructure.db.session import session_scope
    from app.infrastructure.models.catalog import CountryModel
    from app.infrastructure.models.supplier import SupplierModel

    async with session_scope() as session:
        if await session.scalar(
            select(SupplierModel.id_supplier).where(
                SupplierModel.company_id == COMPANY_ID,
                SupplierModel.code == IMPORT_SUPPLIER.code,
            )
        ):
            return
        country = await session.scalar(
            select(CountryModel.id_country).where(CountryModel.iso_code_2 == "PA")
        )
        session.add(
            SupplierModel(
                company_id=COMPANY_ID,
                code=IMPORT_SUPPLIER.code,
                name=IMPORT_SUPPLIER.name,
                legal_name=IMPORT_SUPPLIER.legal_name,
                country_id=country,
                address=IMPORT_SUPPLIER.address,
                phone=IMPORT_SUPPLIER.phone,
                email="export@pacificautoparts.example",
                website="https://pacificautoparts.example",
                default_currency_code="USD",
                supplier_status="approved",
                external_reference="Proveedor del exterior de demostración",
            )
        )
        await session.commit()


async def seed() -> bool:
    from seed.seed_grupo_lorena_sales import on_day
    from seed.seed_impor_repuestos import impor_runtime

    today = datetime.now(UTC).date()
    day = arrival_day(today)
    await _supplier()
    async with impor_runtime() as runtime:
        purchasing = ImportPurchasing(runtime, day)
        await purchasing.load()
        parts = [
            (PARTS_BY_SKU[sku], Decimal(PARTS_BY_SKU[sku].pack * boxes))
            for sku, boxes in IMPORT_LINES
        ]
        with on_day(day - timedelta(days=26), time(9)):
            request_id = await purchasing.request(
                KEY,
                CENTRAL_WAREHOUSE,
                parts,
                "Importación trimestral de frenos y encendido japoneses para toda la red.",
            )
            quotation = await purchasing.quotation(
                KEY, IMPORT_SUPPLIER, request_id, {part.sku for part, _quantity in parts}
            )
            po = await purchasing.order(KEY, quotation, CENTRAL_WAREHOUSE, "sent")
        with on_day(day, time(10)):
            await purchasing.receive(KEY, po, "PAP-INV-2026-1187", day)
        print(f"[seed] Importación de Impor Repuestos: {dict(runtime.report.created)}")
    return True

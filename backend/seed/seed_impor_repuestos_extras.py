"""Lo que completa las pantallas de Impor Repuestos (paso ``extras`` de la demostración).

* Tipos de gasto de importación (flete, seguro, agente aduanal...) y el aviso de privacidad publicado.
* Cotizaciones de venta a talleres y flotas: vigentes, una aceptada, una rechazada y un borrador.
* Promociones por sucursal: vigentes este mes y una programada para el siguiente.
* Dos devoluciones de clientes, recibidas y aceptadas como aptas para reventa.

Todo por la API (o los casos de uso) y solo lo que falta, con la marca ``Ref. IRDEMO-…`` en las notas.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from seed.impor_repuestos_data import COMPANY_ID, HQ, REF

TZ = ZoneInfo("America/El_Salvador")

EXPENSE_TYPES = (
    ("Flete internacional", "Transporte marítimo o terrestre desde el proveedor del exterior."),
    ("Seguro de carga", "Póliza de la mercancía en tránsito."),
    ("Agente aduanal", "Honorarios del trámite de importación."),
    ("Derechos arancelarios (DAI)", "Derechos de importación pagados en aduana."),
    ("Manejo y descarga", "Manipulación y descarga en la bodega central."),
    ("Flete local", "Traslado desde la aduana o el proveedor local hasta la bodega."),
)


@dataclass(frozen=True, slots=True)
class QuotationSeed:
    key: str
    branch: str
    customer: str
    days_ago: int
    lines: tuple[tuple[str, int], ...]
    #: issued | accepted | rejected | draft
    outcome: str
    note: str


QUOTATIONS: tuple[QuotationSeed, ...] = (
    QuotationSeed(
        "COT-01",
        HQ,
        "CLI-IR-001",
        3,
        (("FIL-ACE-001", 24), ("FIL-AIR-001", 12), ("LUB-MOT-001", 12)),
        "issued",
        "Servicio de flota: filtros y aceite para 12 unidades.",
    ),
    QuotationSeed(
        "COT-02",
        HQ,
        "CLI-IR-003",
        6,
        (("FRE-PAS-001", 8), ("FRE-LIQ-001", 6)),
        "accepted",
        "Frenos para la temporada de diciembre.",
    ),
    QuotationSeed(
        "COT-03",
        "IR-SM-01",
        "CLI-IR-005",
        9,
        (("ELE-BOM-001", 4), ("ELE-BOM-002", 2)),
        "rejected",
        "Baterías para camiones de reparto.",
    ),
    QuotationSeed(
        "COT-04",
        "IR-USU-01",
        "CLI-IR-006",
        2,
        (("MOT-BUJ-001", 16), ("MOT-BAN-001", 2)),
        "issued",
        "Afinado completo para cuatro vehículos.",
    ),
    QuotationSeed(
        "COT-05",
        "IR-LU-01",
        "CLI-IR-008",
        1,
        (("LUB-MOT-002", 6), ("FIL-ACE-002", 6)),
        "draft",
        "Pendiente de confirmar cantidades con el cliente.",
    ),
)

#: (sucursal, SKU, % de descuento, nota); vigentes desde el inicio del mes.
PROMOTIONS: tuple[tuple[str, str, Decimal, str], ...] = (
    (HQ, "ELE-BOM-001", Decimal("8"), "Temporada de baterías: diciembre."),
    (HQ, "FIL-AIR-001", Decimal("10"), "Filtro de aire con el cambio de aceite."),
    ("IR-SM-01", "FRE-PAS-001", Decimal("12"), "Semana de frenos en San Miguel."),
    ("IR-USU-01", "MOT-BUJ-001", Decimal("10"), "Afinado de fin de año."),
)
#: Programada para el próximo mes (aparece como «programada»).
NEXT_PROMOTION: tuple[str, str, Decimal, str] = (
    "IR-LU-01",
    "LUB-MOT-001",
    Decimal("7"),
    "Arranque de año: aceite multigrado.",
)
#: Devoluciones: (clave, sucursal, motivo).
RETURNS: tuple[tuple[str, str, str], ...] = (
    ("DEV-01", HQ, "El cliente pidió otra medida; caja sin abrir."),
    ("DEV-02", "IR-SM-01", "Repuesto no correspondía al modelo del vehículo."),
)


def marker(key: str) -> str:
    return f"Ref. {REF}-{key}"


async def _expense_types(runtime: Any) -> None:
    for name, description in EXPENSE_TYPES:
        if await runtime.rows(
            "SELECT 1 FROM expense_types WHERE company_id = :c AND lower(name) = lower(:n)",
            c=COMPANY_ID,
            n=name,
        ):
            continue
        await runtime.call(
            "POST", "/expense-types", json={"name": name, "description": description}
        )
        runtime.report.add("expense_types")


async def _privacy(actor_id: Any) -> None:
    from app.application.privacy import PrivacyUseCases
    from app.domain.entities.privacy import NOTICE_ELEMENTS
    from app.infrastructure.db.session import session_scope
    from app.infrastructure.repositories.privacy_repository import SqlAlchemyPrivacyRepository

    async with session_scope() as session:
        privacy = PrivacyUseCases(SqlAlchemyPrivacyRepository(session))
        if await privacy.current_notice(COMPANY_ID) is not None:
            return
        await privacy.publish_notice(
            COMPANY_ID,
            title="Aviso de privacidad",
            body=await privacy.notice_template(COMPANY_ID),
            covered=list(NOTICE_ELEMENTS),
            actor_id=actor_id,
        )


class Lookup:
    def __init__(self, runtime: Any) -> None:
        self.runtime = runtime
        self.branches: dict[str, Any] = {}
        self.customers: dict[str, Any] = {}
        self.products: dict[str, int] = {}
        self.unit_id = 0

    async def load(self) -> None:
        rt = self.runtime
        self.branches = {
            row.code: row.id
            for row in await rt.rows(
                "SELECT id, code FROM branches WHERE company_id = :c", c=COMPANY_ID
            )
        }
        self.customers = {
            row.code: row.id
            for row in await rt.rows(
                "SELECT id, code FROM sales_customers WHERE company_id = :c", c=COMPANY_ID
            )
        }
        self.products = {
            row.sku: row.id_product
            for row in await rt.rows(
                "SELECT sku, id_product FROM products WHERE company_id = :c", c=COMPANY_ID
            )
        }
        [unit] = await rt.rows(
            "SELECT id_unit FROM units WHERE owner_company_id IS NULL AND code = 'UNIT'"
        )
        self.unit_id = unit.id_unit


async def _quotation(runtime: Any, lookup: Lookup, seed: QuotationSeed, today: date) -> None:
    from seed.seed_grupo_lorena_sales import on_day

    ref = marker(seed.key)
    found = await runtime.rows(
        "SELECT id FROM sales_quotations WHERE company_id = :c AND notes LIKE :r",
        c=COMPANY_ID,
        r=f"%{ref}%",
    )
    if found:
        return
    day = today - timedelta(days=seed.days_ago)
    with on_day(day, time(10, 30)):
        quotation = await runtime.call(
            "POST",
            "/sales/quotations",
            json={
                "branch_id": str(lookup.branches[seed.branch]),
                "customer_id": str(lookup.customers[seed.customer]),
                "document_type": None,
                "valid_until": (day + timedelta(days=15)).isoformat(),
                "notes": f"{seed.note} {ref}",
                "lines": [
                    {
                        "product_id": lookup.products[sku],
                        "unit_id": lookup.unit_id,
                        "quantity": str(quantity),
                    }
                    for sku, quantity in seed.lines
                ],
            },
            headers={"Idempotency-Key": f"irdemo-quote-{seed.key}"},
        )
        runtime.report.add("quotations")
        if seed.outcome == "draft":
            return
        qid = quotation["id"]
        quotation = await runtime.call(
            "POST",
            f"/sales/quotations/{qid}/issue",
            json={"expected_version": quotation["version"]},
        )
        if quotation["status"] == "pending_authorization":
            quotation = await runtime.call(
                "POST",
                f"/sales/quotations/{qid}/authorize",
                json={"expected_version": quotation["version"], "note": "Cliente frecuente."},
            )
    if seed.outcome in {"accepted", "rejected"}:
        with on_day(day + timedelta(days=2), time(15)):
            if seed.outcome == "accepted":
                await runtime.call(
                    "POST",
                    f"/sales/quotations/{qid}/accept",
                    json={"expected_version": quotation["version"]},
                )
            else:
                await runtime.call(
                    "POST",
                    f"/sales/quotations/{qid}/reject",
                    json={
                        "expected_version": quotation["version"],
                        "reason": "El cliente consiguió las baterías con otro proveedor.",
                    },
                )


async def _promotions(runtime: Any, lookup: Lookup, today: date) -> None:
    from seed.seed_grupo_lorena_sales import on_day

    first = today.replace(day=1)
    next_month = (first + timedelta(days=32)).replace(day=1)
    month_end = next_month - timedelta(days=1)
    plan = [(*item, first, month_end) for item in PROMOTIONS]
    plan.append((*NEXT_PROMOTION, next_month, next_month + timedelta(days=14)))
    for branch, sku, percent, note, start, end in plan:
        if await runtime.rows(
            "SELECT 1 FROM sales_branch_promotions WHERE company_id = :c AND branch_id = :b "
            "AND product_id = :p",
            c=COMPANY_ID,
            b=lookup.branches[branch],
            p=lookup.products[sku],
        ):
            continue
        # Una promoción rige desde el día en que se crea: se crea ese día.
        with on_day(min(start, today), time(8)):
            await runtime.call(
                "POST",
                "/sales/promotions",
                json={
                    "branch_id": str(lookup.branches[branch]),
                    "product_id": lookup.products[sku],
                    "discount_percent": str(percent),
                    "valid_from": start.isoformat(),
                    "valid_to": end.isoformat(),
                    "notes": note,
                },
            )
        runtime.report.add("promotions")


async def _return(runtime: Any, key: str, branch: str, reason: str, today: date) -> None:
    from seed.seed_grupo_lorena_sales import on_day

    ref = marker(key)
    done = await runtime.rows(
        "SELECT id, status FROM sales_returns WHERE company_id = :c AND notes LIKE :r",
        c=COMPANY_ID,
        r=f"%{ref}%",
    )
    day = today - timedelta(days=2)
    while day.weekday() == 6:
        day -= timedelta(days=1)
    with on_day(day, time(11)):
        if done:
            return_id = str(done[0].id)
        else:
            orders = await runtime.rows(
                "SELECT s.id FROM sales s JOIN branches b ON b.id = s.branch_id "
                "JOIN sales_customers c ON c.id = s.customer_id "
                "WHERE s.company_id = :c AND b.code = :b AND s.status = 'confirmed' "
                "AND s.notes LIKE '%Ref. IRVTA-%' AND c.code LIKE 'CLI-IR-%' "
                "AND NOT EXISTS (SELECT 1 FROM sales_returns r WHERE r.sale_id = s.id) "
                "ORDER BY s.created_at DESC LIMIT 5",
                c=COMPANY_ID,
                b=branch,
            )
            source = None
            sale_id = None
            for order in orders:
                sources = await runtime.call("GET", f"/sales/{order.id}/returnable-allocations")
                if sources:
                    source, sale_id = sources[0], order.id
                    break
            if source is None:
                return
            quantity = min(Decimal("1"), Decimal(str(source["quantity_returnable_base"])))
            created = await runtime.call(
                "POST",
                f"/sales/{sale_id}/returns",
                json={
                    "notes": f"Devolución en mostrador. {ref}",
                    "lines": [
                        {
                            "delivery_allocation_id": source["delivery_allocation_id"],
                            "quantity_base": str(quantity),
                            "reason": reason,
                            "declared_condition": "resalable",
                        }
                    ],
                },
                headers={"Idempotency-Key": f"irdemo-return-{key}"},
            )
            return_id = created["id"]
            runtime.report.add("returns")
        current = await runtime.call("GET", f"/sales/returns/{return_id}")
        if current["status"] == "draft":
            current = await runtime.call(
                "POST",
                f"/sales/returns/{return_id}/receive",
                headers={"Idempotency-Key": f"irdemo-receive-{key}"},
            )
        pending = [
            line for line in current["lines"] if Decimal(str(line["quantity_pending_base"])) > 0
        ]
        if pending:
            await runtime.call(
                "POST",
                f"/sales/returns/{return_id}/resolve",
                json={
                    "lines": [
                        {
                            "return_line_id": line["id"],
                            "decision": "accepted",
                            "quantity_base": str(line["quantity_pending_base"]),
                            "condition": "resalable",
                            "reason": "Revisado en bodega: sellado y apto para reventa.",
                        }
                        for line in pending
                    ]
                },
                headers={"Idempotency-Key": f"irdemo-resolve-{key}"},
            )
        await runtime.process_queue()


async def seed() -> bool:
    from seed.seed_grupo_lorena_sales import capture_queues
    from seed.seed_impor_repuestos import impor_runtime

    today = datetime.now(TZ).date()
    async with impor_runtime() as runtime:
        await _expense_types(runtime)
        await _privacy(runtime.actor_id)
        lookup = Lookup(runtime)
        await lookup.load()
        for quotation in QUOTATIONS:
            await _quotation(runtime, lookup, quotation, today)
        await _promotions(runtime, lookup, today)
        with capture_queues(runtime):
            for key, branch, reason in RETURNS:
                await _return(runtime, key, branch, reason, today)
        print(f"[seed] Extras de Impor Repuestos: {dict(runtime.report.created)}")
    return True

"""Venta de mostrador (bloque V6c).

Una venta de caja no es un circuito aparte: en una transacción crea el pedido (canal ``pos``, de
contado, confirmado), su entrega desde la vitrina (FEFO, por pieza, al costo promedio), su factura o
crédito fiscal en el punto de venta de la caja y la venta de caja con sus pagos. Así los libros, la
cartera, el kardex, las devoluciones y el análisis no tienen código paralelo.

El documento se emite asíncrono: queda pendiente hasta que el trabajador DTE lo sella o lo deja en
contingencia. Solo entonces es cobrable, y ahí se registra el recibo (``settle_pos_sale``).
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.customers import CustomerUseCases
from app.application.pos.showcase import Issue, PosShowcaseService
from app.application.pos.use_cases import PosUseCases, SupervisorApproval
from app.application.sales_documents.pricing import Actor, DraftLine
from app.application.sales_invoices.use_cases import SalesInvoiceUseCases
from app.application.sales_orders.use_cases import Delivery, OrderDraft, SalesOrderUseCases
from app.application.sales_receivables.use_cases import SalesReceivableUseCases
from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.domain.entities.customer import CustomerType
from app.domain.entities.pos import (
    PaymentMethod,
    SalePayment,
    SettledPayments,
    require_open,
    settle_payments,
)
from app.domain.entities.sales_order import DeliveryMode
from app.domain.entities.sales_receivables import ApplicationRequest, PaymentLine
from app.domain.entities.sales_receivables import PaymentMethod as ReceiptMethod
from app.domain.ports.sales_order_repository import Order
from app.infrastructure.models.inventory import InventoryMovementLineModel
from app.infrastructure.models.inventory_valuation import InventoryValuationEntryModel
from app.infrastructure.models.sales import SaleLineModel
from app.infrastructure.models.sales_delivery import (
    SalesDeliveryAllocationModel,
    SalesDeliveryCommandModel,
    SalesDeliveryLineModel,
    SalesDeliveryModel,
)

_TZ = ZoneInfo("America/El_Salvador")
ZERO = Decimal("0")
MIN_KEY = 8
MAX_LINES = 60
COST_QUANTUM = Decimal("0.000001")
SETTLED_STATUSES = ("issued", "simulated", "contingency")


def _today() -> date:
    return datetime.now(_TZ).date()


def sale_code(number: int) -> str:
    return f"VC-{number:06d}"


@dataclass(frozen=True)
class CartLine:
    product_id: int
    variant_id: uuid.UUID | None
    unit_id: int
    quantity: Decimal
    discount_percent: Decimal | None = None


@dataclass(frozen=True)
class SaleRequest:
    lines: tuple[CartLine, ...]
    customer_id: uuid.UUID | None
    payments: tuple[SalePayment, ...]
    approval: SupervisorApproval | None
    notes: str | None
    idempotency_key: str


@dataclass(frozen=True)
class PosSalePayment:
    method: PaymentMethod
    amount: Decimal
    reference: str | None
    card_last4: str | None


@dataclass(frozen=True)
class PosSale:
    id: uuid.UUID
    number: int
    code: str
    shift_id: uuid.UUID
    register_id: uuid.UUID
    branch_id: uuid.UUID
    sale_id: uuid.UUID
    order_code: str
    customer_id: uuid.UUID
    customer_name: str
    document_id: uuid.UUID
    document_type: str
    document_status: str
    control_number: str | None
    generation_code: str | None
    total: Decimal
    cash_received: Decimal
    change_given: Decimal
    receipt_id: uuid.UUID | None
    cashier_name: str
    authorized_by_name: str | None
    created_at: datetime
    payments: tuple[PosSalePayment, ...] = field(default_factory=tuple)


def _fingerprint(request: SaleRequest) -> str:
    payload = {
        "lines": [line.__dict__ for line in request.lines],
        "customer": request.customer_id,
        "payments": [payment.__dict__ for payment in request.payments],
        "notes": request.notes,
    }
    raw = json.dumps(payload, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


_SALES = """
    SELECT p.*, s.code AS order_code, s.customer_id, c.name AS customer_name,
           d.status AS document_status, d.control_number, d.generation_code,
           pos_user_name(p.created_by_id) AS cashier_name,
           CASE WHEN p.authorized_by_id IS NULL THEN NULL
                ELSE pos_user_name(p.authorized_by_id) END AS authorized_by_name
    FROM pos_sales p
    JOIN sales s ON s.company_id = p.company_id AND s.id = p.sale_id
    JOIN sales_customers c ON c.company_id = s.company_id AND c.id = s.customer_id
    JOIN sales_fiscal_documents d ON d.company_id = p.company_id AND d.id = p.fiscal_document_id
    WHERE p.company_id = :company
"""


class PosSaleService:
    def __init__(
        self,
        session: AsyncSession,
        pos: PosUseCases,
        orders: SalesOrderUseCases,
        invoices: SalesInvoiceUseCases,
        receivables: SalesReceivableUseCases,
        customers: CustomerUseCases,
    ) -> None:
        self.session = session
        self.pos = pos
        self.orders = orders
        self.invoices = invoices
        self.receivables = receivables
        self.customers = customers
        self.showcase = PosShowcaseService(session)

    # --- consulta --------------------------------------------------------------------------------

    async def _sales(
        self, company_id: uuid.UUID, where: str, params: dict[str, Any]
    ) -> list[PosSale]:
        rows = (
            await self.session.execute(
                text(_SALES + where + " ORDER BY p.created_at DESC, p.number DESC"),
                {"company": company_id, **params},
            )
        ).all()
        if not rows:
            return []
        payments: dict[uuid.UUID, list[PosSalePayment]] = {}
        for row in await self.session.execute(
            text(
                "SELECT pos_sale_id, method, amount, reference, card_last4 FROM pos_sale_payments "
                "WHERE company_id = :company AND pos_sale_id = ANY(:ids) ORDER BY line_number"
            ),
            {"company": company_id, "ids": [row.id for row in rows]},
        ):
            payments.setdefault(row.pos_sale_id, []).append(
                PosSalePayment(
                    PaymentMethod(row.method), Decimal(row.amount), row.reference, row.card_last4
                )
            )
        return [
            PosSale(
                id=row.id,
                number=row.number,
                code=sale_code(row.number),
                shift_id=row.shift_id,
                register_id=row.register_id,
                branch_id=row.branch_id,
                sale_id=row.sale_id,
                order_code=row.order_code,
                customer_id=row.customer_id,
                customer_name=row.customer_name,
                document_id=row.fiscal_document_id,
                document_type=row.document_type,
                document_status=row.document_status,
                control_number=row.control_number,
                generation_code=str(row.generation_code) if row.generation_code else None,
                total=Decimal(row.total),
                cash_received=Decimal(row.cash_received),
                change_given=Decimal(row.change_given),
                receipt_id=row.receipt_id,
                cashier_name=row.cashier_name,
                authorized_by_name=row.authorized_by_name,
                created_at=row.created_at,
                payments=tuple(payments.get(row.id, ())),
            )
            for row in rows
        ]

    async def sale(self, company_id: uuid.UUID, pos_sale_id: uuid.UUID) -> PosSale:
        found = await self._sales(company_id, " AND p.id = :id", {"id": pos_sale_id})
        if not found:
            raise NotFoundError("Venta de caja no encontrada.", code="pos_sale_not_found")
        return found[0]

    async def shift_sales(self, company_id: uuid.UUID, shift_id: uuid.UUID) -> list[PosSale]:
        return await self._sales(company_id, " AND p.shift_id = :shift", {"shift": shift_id})

    # --- precio --------------------------------------------------------------------------------

    async def _open_shift(self, company_id: uuid.UUID, cashier_id: uuid.UUID) -> Any:
        shift = await self.pos.current_shift(company_id, cashier_id)
        if shift is None:
            raise BusinessRuleError("Abre tu turno antes de vender.", code="pos_shift_required")
        require_open(shift.status)
        return shift

    async def _draft(
        self,
        company_id: uuid.UUID,
        branch_id: uuid.UUID,
        actor_id: uuid.UUID,
        lines: Sequence[CartLine],
        customer_id: uuid.UUID | None,
        notes: str | None,
    ) -> OrderDraft:
        if not lines or len(lines) > MAX_LINES:
            raise BusinessRuleError(
                "Agrega al menos un producto a la venta.", code="pos_sale_empty"
            )
        if customer_id is None:
            customer, _ = await self.customers.generic_customer(company_id, branch_id, actor_id)
            document_type = "01"
        else:
            customer = await self.customers.get_customer(company_id, customer_id)
            if not customer.is_active or customer.draft.customer_type != CustomerType.TAXPAYER:
                raise BusinessRuleError(
                    "El crédito fiscal es para un cliente contribuyente activo.",
                    code="pos_sale_taxpayer_required",
                )
            document_type = "03"
        return OrderDraft(
            branch_id=branch_id,
            customer_id=customer.id,
            lines=tuple(
                DraftLine(
                    product_id=line.product_id,
                    variant_id=line.variant_id,
                    unit_id=line.unit_id,
                    quantity=line.quantity,
                    discount_percent=line.discount_percent,
                )
                for line in lines
            ),
            delivery=Delivery(promised_date=_today(), mode=DeliveryMode.PICKUP),
            document_type=document_type,
            notes=" ".join((notes or "").split())[:300] or None,
        )

    async def preview(
        self,
        company_id: uuid.UUID,
        cashier_id: uuid.UUID,
        lines: Sequence[CartLine],
        customer_id: uuid.UUID | None,
    ) -> Order:
        shift = await self._open_shift(company_id, cashier_id)
        draft = await self._draft(company_id, shift.branch_id, cashier_id, lines, customer_id, None)
        return await self.orders.price_counter_sale(company_id, Actor(user_id=cashier_id), draft)

    # --- venta -----------------------------------------------------------------------------------

    async def sell(
        self, company_id: uuid.UUID, cashier_id: uuid.UUID, request: SaleRequest
    ) -> tuple[PosSale, bool]:
        key = request.idempotency_key.strip()
        if len(key) < MIN_KEY:
            raise BusinessRuleError("Falta la clave de idempotencia.", code="pos_idempotency_key")
        fingerprint = _fingerprint(request)
        await self.session.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
            {"key": f"pos_sale:{company_id}:{key}"},
        )
        repeated = await self._sales(company_id, " AND p.idempotency_key = :key", {"key": key})
        if repeated:
            stored = await self.session.scalar(
                text("SELECT fingerprint FROM pos_sales WHERE company_id = :c AND id = :id"),
                {"c": company_id, "id": repeated[0].id},
            )
            if stored != fingerprint:
                raise ConflictError(
                    "La clave de idempotencia ya se usó para otra venta.",
                    code="pos_idempotency_conflict",
                )
            return repeated[0], False

        # Todo o nada: un error de negocio confirma la sesión (así trabaja el proyecto), por eso la
        # venta entera va en un punto de guardado que se deshace si algo falla.
        async with self.session.begin_nested():
            shift = await self._open_shift(company_id, cashier_id)
            register = await self.pos.register(company_id, shift.register_id)
            if not register.is_active:
                raise BusinessRuleError("La caja está desactivada.", code="pos_register_inactive")
            showcase = await self.showcase.showcase(company_id, shift.branch_id, lock=True)
            approver = (
                await self.pos.authorize(company_id, shift.branch_id, cashier_id, request.approval)
                if request.approval is not None
                else None
            )
            draft = await self._draft(
                company_id,
                shift.branch_id,
                cashier_id,
                request.lines,
                request.customer_id,
                request.notes,
            )
            order = await self.orders.create_counter_sale(
                company_id, Actor(user_id=cashier_id), draft, approver_id=approver
            )
            await self.session.execute(
                text("UPDATE sales SET channel = 'pos' WHERE company_id = :c AND id = :id"),
                {"c": company_id, "id": order.id},
            )
            settled = settle_payments(order.totals.total, request.payments)
            await self._deliver(order, showcase, cashier_id)
            issued = await self.invoices.issue(
                company_id, order.id, cashier_id, register.point_of_sale_id
            )
            pos_sale_id = await self._record(
                company_id=company_id,
                shift=shift,
                order=order,
                document_id=issued.document.id,
                settled=settled,
                approver=approver,
                cashier_id=cashier_id,
                key=key,
                fingerprint=fingerprint,
            )
        return await self.sale(company_id, pos_sale_id), True

    async def _record(
        self,
        *,
        company_id: uuid.UUID,
        shift: Any,
        order: Order,
        document_id: uuid.UUID,
        settled: SettledPayments,
        approver: uuid.UUID | None,
        cashier_id: uuid.UUID,
        key: str,
        fingerprint: str,
    ) -> uuid.UUID:
        await self.session.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
            {"key": f"pos_sales_number:{company_id}"},
        )
        number = int(
            await self.session.scalar(
                text("SELECT COALESCE(max(number), 0) + 1 FROM pos_sales WHERE company_id = :c"),
                {"c": company_id},
            )
            or 1
        )
        pos_sale_id = uuid.uuid4()
        await self.session.execute(
            text(
                "INSERT INTO pos_sales (id, company_id, branch_id, shift_id, register_id, sale_id, "
                "fiscal_document_id, number, document_type, total, cash_received, change_given, "
                "authorized_by_id, created_by_id, idempotency_key, fingerprint, created_at) "
                "VALUES (:id, :company, :branch, :shift, :register, :sale, :document, :number, "
                ":type, :total, :cash, :change, :approver, :actor, :key, :fingerprint, :at)"
            ),
            {
                "id": pos_sale_id,
                "at": datetime.now(UTC),
                "company": company_id,
                "branch": shift.branch_id,
                "shift": shift.id,
                "register": shift.register_id,
                "sale": order.id,
                "document": document_id,
                "number": number,
                "type": order.document_type,
                "total": order.totals.total,
                "cash": settled.cash_received,
                "change": settled.change,
                "approver": approver,
                "actor": cashier_id,
                "key": key,
                "fingerprint": fingerprint,
            },
        )
        await self.session.execute(
            text(
                "INSERT INTO pos_sale_payments (company_id, pos_sale_id, line_number, method, "
                "amount, reference, card_last4) VALUES (:company, :sale, :line, :method, :amount, "
                ":reference, :last4)"
            ),
            [
                {
                    "company": company_id,
                    "sale": pos_sale_id,
                    "line": number_,
                    "method": payment.method.value,
                    "amount": payment.amount,
                    "reference": payment.reference,
                    "last4": payment.card_last4,
                }
                for number_, payment in enumerate(settled.lines, start=1)
            ],
        )
        return pos_sale_id

    async def _deliver(self, order: Order, showcase: Any, actor_id: uuid.UUID) -> None:
        """Entrega confirmada desde la vitrina: FEFO por artículo, repartida entre las líneas."""
        company_id = order.company_id
        lines = list(
            (
                await self.session.scalars(
                    select(SaleLineModel)
                    .where(
                        SaleLineModel.company_id == company_id, SaleLineModel.sale_id == order.id
                    )
                    .order_by(SaleLineModel.line_number)
                )
            ).all()
        )
        required: dict[uuid.UUID, Decimal] = {}
        for line in lines:
            required[line.inventory_item_id] = required.get(line.inventory_item_id, ZERO) + Decimal(
                line.quantity_base
            )
        pools: dict[uuid.UUID, list[Issue]] = {}
        for item_id in sorted(required, key=str):
            try:
                pools[item_id] = await self.showcase.allocate(
                    company_id, showcase, item_id, required[item_id], include_expired=False
                )
            except BusinessRuleError as error:
                name = next(
                    line.product_name for line in lines if line.inventory_item_id == item_id
                )
                raise BusinessRuleError(
                    f"No hay suficiente {name} en la vitrina.", code=error.code
                ) from error
        delivery = SalesDeliveryModel(
            company_id=company_id,
            branch_id=order.branch_id,
            sale_id=order.id,
            code=f"ENT-{datetime.now(UTC):%Y%m%d}-{uuid.uuid4().hex[:8].upper()}",
            created_by_id=actor_id,
            notes="Entrega en caja desde la vitrina.",
        )
        self.session.add(delivery)
        await self.session.flush()
        allocations: list[SalesDeliveryAllocationModel] = []
        for number, line in enumerate(lines, start=1):
            delivery_line = SalesDeliveryLineModel(
                company_id=company_id,
                delivery_id=delivery.id,
                sale_id=order.id,
                sale_line_id=line.id,
                inventory_item_id=line.inventory_item_id,
                line_number=number,
                quantity_base=line.quantity_base,
                unit_factor=line.unit_factor,
                product_sku=line.product_sku,
                product_name=line.product_name,
                unit_name=line.unit_name,
                base_unit_name=line.base_unit_name,
            )
            self.session.add(delivery_line)
            await self.session.flush()
            remaining = Decimal(line.quantity_base)
            pool = pools[line.inventory_item_id]
            while remaining > ZERO:
                issue = pool[0]
                take = min(remaining, issue.quantity)
                allocation = SalesDeliveryAllocationModel(
                    company_id=company_id,
                    delivery_line_id=delivery_line.id,
                    inventory_item_id=line.inventory_item_id,
                    handling_unit_id=issue.handling_unit_id,
                    warehouse_id=showcase.warehouse_id,
                    location_id=showcase.location_id,
                    quantity_base=take,
                )
                await self._unit_details(allocation)
                self.session.add(allocation)
                allocations.append(allocation)
                remaining -= take
                if take == issue.quantity:
                    pool.pop(0)
                else:
                    pool[0] = Issue(
                        issue.inventory_item_id,
                        issue.handling_unit_id,
                        issue.location_id,
                        issue.quantity - take,
                    )
        await self.session.flush()
        await self._post_delivery(order, delivery, allocations, actor_id)

    async def _unit_details(self, allocation: SalesDeliveryAllocationModel) -> None:
        row = (
            await self.session.execute(
                text(
                    "SELECT inventory_lot_detail_id, lot_code, expiry_date, packaging_snapshot "
                    "FROM inventory_handling_units WHERE company_id = :c AND id = :id"
                ),
                {"c": allocation.company_id, "id": allocation.handling_unit_id},
            )
        ).one()
        allocation.inventory_lot_detail_id = row.inventory_lot_detail_id
        allocation.lot_code = row.lot_code
        allocation.expiry_date = row.expiry_date
        allocation.packaging_snapshot = row.packaging_snapshot

    async def _post_delivery(
        self,
        order: Order,
        delivery: SalesDeliveryModel,
        allocations: list[SalesDeliveryAllocationModel],
        actor_id: uuid.UUID,
    ) -> None:
        from app.application.pos.showcase import _post_movement

        movement = await _post_movement(
            self.session,
            company_id=order.company_id,
            actor_id=actor_id,
            movement_type="shipment",
            idempotency_key=f"pos-sale-delivery:{delivery.id}",
            source_reference=f"sales_delivery:{delivery.id}",
            lines=[
                {
                    "inventory_item_id": allocation.inventory_item_id,
                    "handling_unit_id": allocation.handling_unit_id,
                    "from_location_id": allocation.location_id,
                    "from_stock_status": "available",
                    "to_location_id": None,
                    "to_stock_status": None,
                    "quantity_base": allocation.quantity_base,
                }
                for allocation in allocations
            ],
        )
        movement_id = uuid.UUID(str(movement["id"]))
        posted = list(
            (
                await self.session.scalars(
                    select(InventoryMovementLineModel)
                    .where(
                        InventoryMovementLineModel.company_id == order.company_id,
                        InventoryMovementLineModel.movement_id == movement_id,
                    )
                    .order_by(InventoryMovementLineModel.line_number)
                )
            ).all()
        )
        entries = {
            entry.movement_line_id: entry
            for entry in (
                await self.session.scalars(
                    select(InventoryValuationEntryModel).where(
                        InventoryValuationEntryModel.company_id == order.company_id,
                        InventoryValuationEntryModel.movement_line_id.in_(
                            [line.id for line in posted]
                        ),
                        InventoryValuationEntryModel.kind == "issue",
                    )
                )
            ).all()
        }
        if len(posted) != len(allocations) or len(entries) != len(posted):
            raise ConflictError(
                "La salida de la vitrina no registró todas las piezas con su costo.",
                code="pos_sale_movement_incomplete",
            )
        for allocation, line in zip(allocations, posted, strict=True):
            entry = entries[line.id]
            allocation.movement_line_id = line.id
            allocation.valuation_entry_id = entry.id
            allocation.applied_total_cost = max(ZERO, -Decimal(entry.inventory_delta))
            allocation.applied_unit_cost = Decimal(entry.average_unit_cost).quantize(
                COST_QUANTUM, rounding=ROUND_HALF_UP
            )
        await self.session.flush()
        delivery.status = "confirmed"
        delivery.confirmed_by_id = actor_id
        delivery.confirmed_at = datetime.now(UTC)
        delivery.version += 1
        self.session.add(
            SalesDeliveryCommandModel(
                company_id=order.company_id,
                action="confirm",
                idempotency_key=f"pos-sale:{order.id}",
                fingerprint=hashlib.sha256(str(order.id).encode()).hexdigest(),
                delivery_id=delivery.id,
                actor_id=actor_id,
            )
        )
        await self.session.flush()


async def settle_pos_sale(
    session: AsyncSession,
    receivables: SalesReceivableUseCases,
    company_id: uuid.UUID,
    *,
    pos_sale_id: uuid.UUID | None = None,
    document_id: uuid.UUID | None = None,
) -> uuid.UUID | None:
    """Cobra la venta de caja cuando su documento ya es válido. Devuelve el recibo, si lo hay.

    Idempotente: una venta ya cobrada no cambia; un documento pendiente o rechazado se deja para
    después.
    """
    condition = "p.id = :id" if pos_sale_id is not None else "p.fiscal_document_id = :id"
    row = (
        await session.execute(
            text(
                "SELECT p.id, p.branch_id, p.number, p.total, p.receipt_id, p.created_by_id, "
                "p.created_at, p.fiscal_document_id, d.status, s.customer_id "
                "FROM pos_sales p "
                "JOIN sales_fiscal_documents d ON d.company_id = p.company_id "
                "AND d.id = p.fiscal_document_id "
                "JOIN sales s ON s.company_id = p.company_id AND s.id = p.sale_id "
                "WHERE p.company_id = :company AND " + condition + " FOR UPDATE OF p"
            ),
            {"company": company_id, "id": pos_sale_id or document_id},
        )
    ).first()
    if row is None:
        return None
    if row.receipt_id is not None:
        return uuid.UUID(str(row.receipt_id))
    if row.status not in SETTLED_STATUSES:
        return None
    payments = (
        await session.execute(
            text(
                "SELECT method, amount, reference, card_last4 FROM pos_sale_payments "
                "WHERE company_id = :company AND pos_sale_id = :sale ORDER BY line_number"
            ),
            {"company": company_id, "sale": row.id},
        )
    ).all()
    received_on = row.created_at.astimezone(_TZ).date()
    receipt, _ = await receivables.register(
        company_id,
        branch_id=row.branch_id,
        customer_id=row.customer_id,
        received_on=received_on,
        payments=[
            PaymentLine(
                ReceiptMethod(payment.method),
                Decimal(payment.amount),
                (
                    f"{payment.reference} · ****{payment.card_last4}"
                    if payment.card_last4
                    else payment.reference
                ),
            )
            for payment in payments
        ],
        applications=[ApplicationRequest(row.fiscal_document_id, Decimal(row.total))],
        notes=f"Venta de caja {sale_code(row.number)}",
        idempotency_key=f"pos-sale:{row.id}",
        actor_id=row.created_by_id,
        today=max(received_on, _today()),
    )
    await session.execute(
        text("UPDATE pos_sales SET receipt_id = :receipt WHERE company_id = :c AND id = :id"),
        {"receipt": receipt.id, "c": company_id, "id": row.id},
    )
    return receipt.id


@dataclass(frozen=True)
class CatalogUnit:
    unit_id: int
    unit_name: str
    factor: Decimal
    is_base: bool
    list_price: Decimal | None


@dataclass(frozen=True)
class CatalogItem:
    inventory_item_id: uuid.UUID
    product_id: int
    variant_id: uuid.UUID | None
    sku: str
    name: str
    sellable: Decimal
    base_unit: str
    next_expiry: date | None
    units: tuple[CatalogUnit, ...]
    image_url: str | None = None
    category: str | None = None


async def _catalog_looks(
    session: AsyncSession, company_id: uuid.UUID, product_ids: set[int]
) -> dict[int, tuple[str | None, str | None]]:
    """Foto de portada y categoría (con subcategoría) de cada producto, para la caja."""
    if not product_ids:
        return {}
    rows = await session.execute(
        text(
            "SELECT p.id_product, "
            "  (SELECT i.url FROM product_images i WHERE i.product_id = p.id_product "
            "   ORDER BY i.is_cover DESC, i.position LIMIT 1) AS image_url, "
            "  COALESCE(s.name, c.name) AS category "
            "FROM products p "
            "LEFT JOIN categories c ON c.id_category = p.id_category AND c.deleted_at IS NULL "
            "LEFT JOIN sub_categories s ON s.id_sub_category = p.id_sub_category "
            "  AND s.deleted_at IS NULL "
            "WHERE p.company_id = :company AND p.id_product = ANY(:ids)"
        ),
        {"company": company_id, "ids": list(product_ids)},
    )
    return {row.id_product: (row.image_url, row.category) for row in rows}


async def counter_catalog(
    session: AsyncSession,
    company_id: uuid.UUID,
    branch_id: uuid.UUID,
    search: str | None,
) -> tuple[list[CatalogItem], bool]:
    """Lo que se puede vender en caja: productos con existencia en la vitrina y su precio de lista.

    La búsqueda acepta nombre, SKU o un código de barras (identificador del producto). Devuelve
    además si los precios de la lista incluyen IVA.
    """
    from app.domain.entities.price_list import pick_price
    from app.infrastructure.repositories.price_list_repository import SqlAlchemyPriceListRepository

    stock = {
        item.inventory_item_id: item
        for item in await PosShowcaseService(session).stock(company_id, branch_id)
        if item.sellable > ZERO
    }
    if not stock:
        return [], True
    prices = SqlAlchemyPriceListRepository(session)
    term = (search or "").strip()
    barcode_products: set[int] = set()
    if term:
        barcode_products = {
            int(product_id)
            for product_id in (
                await session.scalars(
                    text(
                        "SELECT DISTINCT COALESCE(i.product_id, v.product_id) FROM product_identifiers i "
                        "LEFT JOIN product_variants v ON v.company_id = i.company_id AND v.id = i.variant_id "
                        "WHERE i.company_id = :company AND i.is_active "
                        "AND (i.normalized_value = upper(:term) OR i.value = :term)"
                    ),
                    {"company": company_id, "term": term},
                )
            ).all()
            if product_id is not None
        }
    units = await prices.sellable_units(company_id, search=term or None, limit=500)
    for product_id in barcode_products:
        units.extend(await prices.sellable_units(company_id, product_id=product_id))
    units = [unit for unit in units if unit.inventory_item_id in stock]
    default = await prices.default_list(company_id)
    entries = (
        await prices.entries(company_id, default.id, product_ids={u.product_id for u in units})
        if default is not None and units
        else []
    )
    today = _today()
    grouped: dict[uuid.UUID, list[CatalogUnit]] = {}
    seen: set[tuple[uuid.UUID, int]] = set()
    identity: dict[uuid.UUID, Any] = {}
    for unit in units:
        assert unit.inventory_item_id is not None
        if (unit.inventory_item_id, unit.unit_id) in seen:
            continue
        seen.add((unit.inventory_item_id, unit.unit_id))
        mine = [
            entry
            for entry in entries
            if entry.key.product_id == unit.product_id
            and entry.key.variant_id == unit.variant_id
            and entry.key.unit_id == unit.unit_id
        ]
        current = pick_price(mine, branch_id, today)
        grouped.setdefault(unit.inventory_item_id, []).append(
            CatalogUnit(
                unit_id=unit.unit_id,
                unit_name=unit.unit_name,
                factor=unit.factor,
                is_base=unit.is_base,
                list_price=current.price if current else None,
            )
        )
        identity.setdefault(unit.inventory_item_id, unit)
    looks = await _catalog_looks(
        session, company_id, {identity[item_id].product_id for item_id in grouped}
    )
    items = [
        CatalogItem(
            inventory_item_id=item_id,
            product_id=identity[item_id].product_id,
            variant_id=identity[item_id].variant_id,
            sku=identity[item_id].sku,
            name=identity[item_id].name,
            sellable=stock[item_id].sellable,
            base_unit=stock[item_id].unit_symbol,
            next_expiry=stock[item_id].next_expiry,
            units=tuple(sorted(units_, key=lambda u: (not u.is_base, u.factor))),
            image_url=looks.get(identity[item_id].product_id, (None, None))[0],
            category=looks.get(identity[item_id].product_id, (None, None))[1],
        )
        for item_id, units_ in grouped.items()
    ]
    items.sort(key=lambda item: item.name)
    return items, default.prices_include_vat if default is not None else True

"""Devolución en caja (bloque V6e).

Tampoco es un circuito aparte: en un punto de guardado crea la devolución de Ventas (B08) de la venta de
caja, la registra recibida y la acepta como apta en la ubicación de la vitrina (en cuarentena: no vuelve
sola a la venta), emite su ajuste fiscal (evento de retorno de la factura o nota de crédito del crédito
fiscal, V8a) y anota el reintegro en el turno de quien devuelve, que resta en el arqueo por su medio.
Siempre la autoriza otra persona con su PIN de supervisor. Si el ajuste fiscal no se puede emitir, no
queda nada.

El saldo a favor del recibo aparece cuando el ajuste fiscal queda válido; entonces se registra el
reintegro formal (RI) contra el recibo de la venta (``settle_pos_return``), una sola vez.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.pos.sales import PosSale, PosSaleService, settle_pos_sale
from app.application.pos.use_cases import SupervisorApproval
from app.application.sales.return_fiscal import AcceptedLine, ReturnFiscalAdjuster
from app.application.sales.returns import SalesReturnService
from app.application.sales_receivables.use_cases import SalesReceivableUseCases
from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.domain.entities.pos import (
    PaymentMethod,
    ReturnRequestLine,
    ReturnSource,
    plan_return,
    require_open,
    return_code,
    validate_refund,
)
from app.domain.entities.sales_receivables import PaymentMethod as ReceiptMethod

_TZ = ZoneInfo("America/El_Salvador")
ZERO = Decimal("0")
MIN_KEY = 8
#: Estados del ajuste fiscal que ya dejan saldo a favor en el recibo.
_VALID_NOTE = ("issued", "simulated", "contingency")
_VALID_EVENT = ("issued", "simulated")


@dataclass(frozen=True)
class ReturnRequest:
    lines: tuple[ReturnRequestLine, ...]
    method: PaymentMethod
    reference: str | None
    reason: str
    approval: SupervisorApproval
    idempotency_key: str


@dataclass(frozen=True)
class ReturnableLine:
    delivery_line_id: uuid.UUID
    product_name: str
    base_unit_name: str
    sold_base: Decimal
    returnable_base: Decimal


@dataclass(frozen=True)
class PosReturn:
    id: uuid.UUID
    number: int
    code: str
    shift_id: uuid.UUID
    branch_id: uuid.UUID
    pos_sale_id: uuid.UUID
    sale_code: str
    sales_return_id: uuid.UUID
    sales_return_code: str
    adjustment_kind: str
    adjustment_status: str
    adjustment_control_number: str | None
    amount: Decimal
    method: PaymentMethod
    reference: str | None
    reason: str
    refund_code: str | None
    cashier_name: str
    authorized_by_name: str
    created_at: datetime


_RETURNS = """
    SELECT r.*, sr.code AS sales_return_code, ps.number AS sale_number,
           coalesce(n.status, e.status) AS adjustment_status,
           coalesce(n.control_number, e.generation_code::text) AS adjustment_control_number,
           f.number AS refund_number,
           pos_user_name(r.created_by_id) AS cashier_name,
           pos_user_name(r.authorized_by_id) AS authorized_by_name
    FROM pos_returns r
    JOIN pos_sales ps ON ps.company_id = r.company_id AND ps.id = r.pos_sale_id
    JOIN sales_returns sr ON sr.company_id = r.company_id AND sr.id = r.sales_return_id
    LEFT JOIN sales_fiscal_documents n ON n.company_id = r.company_id AND n.id = r.fiscal_note_id
    LEFT JOIN sales_fiscal_returns e ON e.company_id = r.company_id AND e.id = r.fiscal_return_id
    LEFT JOIN sales_refunds f ON f.id = r.refund_id
    WHERE r.company_id = :company
"""


def _fingerprint(pos_sale_id: uuid.UUID, request: ReturnRequest) -> str:
    payload = {
        "sale": str(pos_sale_id),
        "lines": [[str(line.delivery_line_id), str(line.quantity_base)] for line in request.lines],
        "method": request.method.value,
        "reference": request.reference,
        "reason": request.reason,
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _refund_code(number: int | None) -> str | None:
    return None if number is None else f"RI-{number:06d}"


class PosReturnService:
    def __init__(
        self,
        session: AsyncSession,
        sales: PosSaleService,
        returns: SalesReturnService,
        fiscal: ReturnFiscalAdjuster,
    ) -> None:
        self.session = session
        self.sales = sales
        self.pos = sales.pos
        self.returns = returns
        self.fiscal = fiscal

    # --- consulta --------------------------------------------------------------------------------

    async def _returns(
        self, company_id: uuid.UUID, where: str, params: dict[str, Any]
    ) -> list[PosReturn]:
        rows = (
            await self.session.execute(
                text(_RETURNS + where + " ORDER BY r.created_at DESC, r.number DESC"),
                {"company": company_id, **params},
            )
        ).all()
        return [
            PosReturn(
                id=row.id,
                number=row.number,
                code=return_code(row.number),
                shift_id=row.shift_id,
                branch_id=row.branch_id,
                pos_sale_id=row.pos_sale_id,
                sale_code=f"VC-{row.sale_number:06d}",
                sales_return_id=row.sales_return_id,
                sales_return_code=row.sales_return_code,
                adjustment_kind="credit_note" if row.fiscal_note_id else "return_event",
                adjustment_status=row.adjustment_status,
                adjustment_control_number=row.adjustment_control_number,
                amount=Decimal(row.amount),
                method=PaymentMethod(row.method),
                reference=row.reference,
                reason=row.reason,
                refund_code=_refund_code(row.refund_number),
                cashier_name=row.cashier_name,
                authorized_by_name=row.authorized_by_name,
                created_at=row.created_at,
            )
            for row in rows
        ]

    async def get(self, company_id: uuid.UUID, pos_return_id: uuid.UUID) -> PosReturn:
        found = await self._returns(company_id, " AND r.id = :id", {"id": pos_return_id})
        if not found:
            raise NotFoundError("Devolución de caja no encontrada.", code="pos_return_not_found")
        return found[0]

    async def shift_returns(self, company_id: uuid.UUID, shift_id: uuid.UUID) -> list[PosReturn]:
        return await self._returns(company_id, " AND r.shift_id = :shift", {"shift": shift_id})

    async def lookup(self, company_id: uuid.UUID, code: str) -> PosSale:
        digits = "".join(char for char in code if char.isdigit())
        if not digits:
            raise NotFoundError("Escribe el número de la venta (VC-…).", code="pos_sale_not_found")
        found = await self.sales._sales(
            company_id, " AND p.number = :number", {"number": int(digits)}
        )
        if not found:
            raise NotFoundError(
                "No hay una venta de caja con ese número.", code="pos_sale_not_found"
            )
        return found[0]

    async def returnable(self, company_id: uuid.UUID, sale: PosSale) -> list[ReturnableLine]:
        lines: dict[uuid.UUID, ReturnableLine] = {}
        for item in await self.returns.returnable_allocations(company_id, sale.sale_id):
            line_id = item["delivery_line_id"]
            current = lines.get(line_id)
            sold = Decimal(item["quantity_delivered_base"])
            free = Decimal(item["quantity_returnable_base"])
            lines[line_id] = ReturnableLine(
                delivery_line_id=line_id,
                product_name=item["product_name"],
                base_unit_name=item["base_unit_name"],
                sold_base=sold + (current.sold_base if current else ZERO),
                returnable_base=free + (current.returnable_base if current else ZERO),
            )
        return list(lines.values())

    # --- devolución ------------------------------------------------------------------------------

    async def create(
        self,
        company_id: uuid.UUID,
        actor_id: uuid.UUID,
        pos_sale_id: uuid.UUID,
        request: ReturnRequest,
        http_request: Any,
        receivables: SalesReceivableUseCases,
    ) -> tuple[PosReturn, bool, uuid.UUID | None, uuid.UUID | None]:
        """Devuelve (devolución, creada, nota a encolar, evento a encolar)."""

        key = request.idempotency_key.strip()
        if len(key) < MIN_KEY:
            raise BusinessRuleError("Falta la clave de idempotencia.", code="pos_idempotency_key")
        fingerprint = _fingerprint(pos_sale_id, request)
        await self.session.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
            {"key": f"pos_return:{company_id}:{key}"},
        )
        repeated = await self._returns(company_id, " AND r.idempotency_key = :key", {"key": key})
        if repeated:
            stored = await self.session.scalar(
                text("SELECT fingerprint FROM pos_returns WHERE company_id = :c AND id = :id"),
                {"c": company_id, "id": repeated[0].id},
            )
            if stored != fingerprint:
                raise ConflictError(
                    "La clave de idempotencia ya se usó para otra devolución.",
                    code="pos_idempotency_conflict",
                )
            return repeated[0], False, None, None

        # Todo o nada: un error de negocio confirma la sesión, por eso todo va en un punto de guardado.
        async with self.session.begin_nested():
            shift = await self.pos.current_shift(company_id, actor_id)
            if shift is None:
                raise BusinessRuleError(
                    "Abre tu turno antes de devolver.", code="pos_shift_required"
                )
            require_open(shift.status)
            sale = await self.sales.sale(company_id, pos_sale_id)
            if sale.branch_id != shift.branch_id:
                raise BusinessRuleError(
                    "Esa venta es de otra sucursal: devuélvela allá.",
                    code="pos_return_other_branch",
                )
            approver = await self.pos.authorize(
                company_id, shift.branch_id, actor_id, request.approval
            )
            if sale.receipt_id is None and await settle_pos_sale(
                self.session, receivables, company_id, pos_sale_id=pos_sale_id
            ):
                sale = await self.sales.sale(company_id, pos_sale_id)
            if sale.receipt_id is None:
                raise BusinessRuleError(
                    "La venta aún no está cobrada: espera a que su documento quede emitido.",
                    code="pos_return_sale_unsettled",
                )
            sources = [
                ReturnSource(
                    item["delivery_line_id"],
                    item["delivery_allocation_id"],
                    Decimal(item["quantity_returnable_base"]),
                )
                for item in await self.returns.returnable_allocations(company_id, sale.sale_id)
            ]
            plan = plan_return(request.lines, sources)
            destination = await self._destination(company_id, plan[0][0])
            reason = " ".join(request.reason.split())
            draft = await self.returns.create_draft(
                company_id=company_id,
                actor_id=actor_id,
                sale_id=sale.sale_id,
                lines=[
                    {
                        "delivery_allocation_id": allocation_id,
                        "quantity_base": quantity,
                        "reason": reason[:500] or "Devolución en caja",
                        "declared_condition": "resalable",
                    }
                    for allocation_id, quantity in plan
                ],
                document_ids=[],
                notes=f"Devolución en caja de {sale.code}",
                idempotency_key=f"pos-return:{key}:create",
                request=http_request,
            )
            sales_return_id = uuid.UUID(str(draft["id"]))
            received = await self.returns.receive(
                company_id=company_id,
                actor_id=actor_id,
                return_id=sales_return_id,
                idempotency_key=f"pos-return:{key}:receive",
                request=http_request,
            )
            resolved = [
                {
                    "return_line_id": line["id"],
                    "decision": "accepted",
                    "quantity_base": Decimal(line["quantity_pending_base"]),
                    "condition": "resalable",
                    "reason": reason[:500] or "Devolución en caja",
                    "destination_location_id": destination,
                }
                for line in received["lines"]
            ]
            await self.returns.resolve(
                company_id=company_id,
                actor_id=actor_id,
                return_id=sales_return_id,
                lines=resolved,
                idempotency_key=f"pos-return:{key}:resolve",
                request=http_request,
            )
            issued = await self.fiscal.adjust(
                company_id=company_id,
                return_id=sales_return_id,
                actor_id=actor_id,
                resolution_key=f"pos-return:{key}:resolve",
                accepted=[
                    AcceptedLine(item["return_line_id"], item["quantity_base"]) for item in resolved
                ],
                request=http_request,
            )
            if issued.fiscal_note_id is None and issued.fiscal_return_id is None:
                message = await self.session.scalar(
                    text(
                        "SELECT message FROM sales_return_fiscal_adjustments "
                        "WHERE company_id = :c AND return_id = :r ORDER BY created_at DESC LIMIT 1"
                    ),
                    {"c": company_id, "r": sales_return_id},
                )
                raise BusinessRuleError(
                    "No se puede devolver en caja: "
                    + (message or "no se pudo emitir el ajuste fiscal."),
                    code="pos_return_fiscal_unavailable",
                )
            amount = Decimal(
                await self.session.scalar(
                    text(
                        "SELECT total FROM sales_fiscal_documents WHERE company_id = :c AND id = :id"
                        if issued.fiscal_note_id
                        else "SELECT total FROM sales_fiscal_returns WHERE company_id = :c AND id = :id"
                    ),
                    {"c": company_id, "id": issued.fiscal_note_id or issued.fiscal_return_id},
                )
            )
            totals = (await self.pos.detail(company_id, shift.id)).totals
            reference, clean_reason = validate_refund(
                amount=amount,
                method=request.method,
                reference=request.reference,
                reason=request.reason,
                drawer_cash=totals.expected_cash,
            )
            pos_return_id = await self._record(
                company_id=company_id,
                shift=shift,
                sale=sale,
                sales_return_id=sales_return_id,
                note_id=issued.fiscal_note_id,
                event_id=issued.fiscal_return_id,
                amount=amount,
                method=request.method,
                reference=reference,
                reason=clean_reason,
                approver=approver,
                actor_id=actor_id,
                key=key,
                fingerprint=fingerprint,
            )
        return (
            await self.get(company_id, pos_return_id),
            True,
            issued.fiscal_note_id,
            issued.fiscal_return_id,
        )

    async def _destination(self, company_id: uuid.UUID, allocation_id: object) -> uuid.UUID:
        """Ubicación de la bodega de la vitrina donde queda lo devuelto: la de devoluciones primero."""

        location = await self.session.scalar(
            text(
                "SELECT l.id FROM sales_delivery_allocations a "
                "JOIN locations l ON l.warehouse_id = a.warehouse_id "
                "WHERE a.company_id = :c AND a.id = :a AND l.is_active "
                "AND l.lifecycle_status = 'active' AND l.deleted_at IS NULL "
                "AND l.location_type NOT IN ('virtual', 'showcase', 'vehicle') "
                "ORDER BY CASE l.location_type WHEN 'returns' THEN 0 WHEN 'quality' THEN 1 "
                "WHEN 'receiving' THEN 2 ELSE 3 END, l.code LIMIT 1"
            ),
            {"c": company_id, "a": allocation_id},
        )
        if location is None:
            raise BusinessRuleError(
                "La bodega de la vitrina no tiene una ubicación donde recibir lo devuelto "
                "(crea una de devoluciones).",
                code="pos_return_location_missing",
            )
        return uuid.UUID(str(location))

    async def _record(
        self,
        *,
        company_id: uuid.UUID,
        shift: Any,
        sale: PosSale,
        sales_return_id: uuid.UUID,
        note_id: uuid.UUID | None,
        event_id: uuid.UUID | None,
        amount: Decimal,
        method: PaymentMethod,
        reference: str | None,
        reason: str,
        approver: uuid.UUID,
        actor_id: uuid.UUID,
        key: str,
        fingerprint: str,
    ) -> uuid.UUID:
        await self.session.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
            {"key": f"pos_returns_number:{company_id}"},
        )
        number = int(
            await self.session.scalar(
                text("SELECT COALESCE(max(number), 0) + 1 FROM pos_returns WHERE company_id = :c"),
                {"c": company_id},
            )
            or 1
        )
        pos_return_id = uuid.uuid4()
        await self.session.execute(
            text(
                "INSERT INTO pos_returns (id, company_id, branch_id, shift_id, register_id, "
                "pos_sale_id, sales_return_id, fiscal_note_id, fiscal_return_id, number, amount, "
                "method, reference, reason, authorized_by_id, created_by_id, idempotency_key, "
                "fingerprint) VALUES (:id, :company, :branch, :shift, :register, :sale, :sr, "
                ":note, :event, :number, :amount, :method, :reference, :reason, :approver, :actor, "
                ":key, :fingerprint)"
            ),
            {
                "id": pos_return_id,
                "company": company_id,
                "branch": shift.branch_id,
                "shift": shift.id,
                "register": shift.register_id,
                "sale": sale.id,
                "sr": sales_return_id,
                "note": note_id,
                "event": event_id,
                "number": number,
                "amount": amount,
                "method": method.value,
                "reference": reference,
                "reason": reason,
                "approver": approver,
                "actor": actor_id,
                "key": key,
                "fingerprint": fingerprint,
            },
        )
        return pos_return_id


async def settle_pos_return(
    session: AsyncSession,
    receivables: SalesReceivableUseCases,
    company_id: uuid.UUID,
    pos_return_id: uuid.UUID,
) -> bool:
    """Registra el reintegro formal cuando el ajuste fiscal ya dejó saldo a favor. Idempotente."""

    row = (
        await session.execute(
            text(
                "SELECT r.id, r.number, r.amount, r.method, r.reference, r.reason, r.refund_id, "
                "r.created_by_id, r.created_at, ps.receipt_id, n.status AS note_status, "
                "e.status AS event_status "
                "FROM pos_returns r "
                "JOIN pos_sales ps ON ps.company_id = r.company_id AND ps.id = r.pos_sale_id "
                "LEFT JOIN sales_fiscal_documents n ON n.company_id = r.company_id "
                "AND n.id = r.fiscal_note_id "
                "LEFT JOIN sales_fiscal_returns e ON e.company_id = r.company_id "
                "AND e.id = r.fiscal_return_id "
                "WHERE r.company_id = :company AND r.id = :id FOR UPDATE OF r"
            ),
            {"company": company_id, "id": pos_return_id},
        )
    ).first()
    if row is None or row.refund_id is not None or row.receipt_id is None:
        return False
    if row.note_status not in _VALID_NOTE and row.event_status not in _VALID_EVENT:
        return False
    refunded_on: date = row.created_at.astimezone(_TZ).date()
    _receipt, refund, _created = await receivables.register_refund(
        company_id,
        row.receipt_id,
        refunded_on=refunded_on,
        amount=Decimal(row.amount),
        method=ReceiptMethod(row.method),
        reference=row.reference,
        reason=f"Devolución en caja {return_code(row.number)}: {row.reason}"[:300],
        idempotency_key=f"pos-return:{row.id}",
        actor_id=row.created_by_id,
        today=max(refunded_on, datetime.now(_TZ).date()),
    )
    await session.execute(
        text("UPDATE pos_returns SET refund_id = :refund WHERE company_id = :c AND id = :id"),
        {"refund": refund.id, "c": company_id, "id": row.id},
    )
    return True

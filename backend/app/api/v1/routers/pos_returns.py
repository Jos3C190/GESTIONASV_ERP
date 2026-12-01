"""Devolución en caja (bloque V6e).

Devolver pide ``pos:sell``, el turno abierto de quien devuelve y el PIN de un supervisor de la sucursal.
La venta puede ser de cualquier turno de la sucursal. Ver las devoluciones de un turno ajeno pide
``pos:supervise`` o ``pos:reports``.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request, Response, status
from pydantic import BaseModel, Field

from app.api.v1.company_access import resolve_branch_scope
from app.api.v1.deps import (
    CurrentUser,
    SessionDep,
    get_return_fiscal_adjuster,
    get_sales_return_service,
    require_any_permission,
    require_permission,
)
from app.api.v1.routers.pos_sales import (
    Audit,
    Checker,
    CompanyId,
    Receivables,
    SaleOut,
    Service,
    _sale,
)
from app.application.pos.returns import (
    PosReturn,
    PosReturnService,
    ReturnRequest,
    settle_pos_return,
)
from app.application.pos.use_cases import SupervisorApproval
from app.application.sales.return_fiscal import ReturnFiscalAdjuster
from app.application.sales.returns import SalesReturnService
from app.core.exceptions import AuthorizationError
from app.domain.entities.pos import PaymentMethod, ReturnRequestLine
from app.infrastructure.dte_worker import enqueue_fiscal_document, enqueue_fiscal_return

router = APIRouter(prefix="/pos", tags=["pos"])
_SELL = [Depends(require_permission("pos:sell"))]
_READ = [Depends(require_any_permission("pos:sell", "pos:supervise", "pos:reports"))]


def _service(
    sales: Service,
    session: SessionDep,
    returns: Annotated[SalesReturnService, Depends(get_sales_return_service)],
    fiscal: Annotated[ReturnFiscalAdjuster, Depends(get_return_fiscal_adjuster)],
) -> PosReturnService:
    return PosReturnService(session, sales, returns, fiscal)


Returns = Annotated[PosReturnService, Depends(_service)]


class ReturnableLineOut(BaseModel):
    delivery_line_id: uuid.UUID
    product_name: str
    base_unit_name: str
    sold_base: Decimal
    returnable_base: Decimal


class ReturnLineIn(BaseModel):
    delivery_line_id: uuid.UUID
    quantity_base: Decimal = Field(gt=0, max_digits=18, decimal_places=6)


class ApprovalIn(BaseModel):
    supervisor_id: uuid.UUID
    pin: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class ReturnIn(BaseModel):
    lines: list[ReturnLineIn] = Field(min_length=1, max_length=60)
    method: Literal["cash", "card", "transfer"] = "cash"
    reference: str | None = Field(default=None, max_length=60)
    reason: str = Field(min_length=5, max_length=300)
    approval: ApprovalIn
    idempotency_key: str = Field(min_length=8, max_length=120)


class ReturnOut(BaseModel):
    id: uuid.UUID
    number: int
    code: str
    shift_id: uuid.UUID
    branch_id: uuid.UUID
    pos_sale_id: uuid.UUID
    sale_code: str
    sales_return_id: uuid.UUID
    sales_return_code: str
    adjustment_kind: Literal["credit_note", "return_event"]
    adjustment_status: str
    adjustment_control_number: str | None
    amount: Decimal
    method: str
    reference: str | None
    reason: str
    refund_code: str | None
    cashier_name: str
    authorized_by_name: str
    created_at: datetime


def _out(item: PosReturn) -> ReturnOut:
    return ReturnOut(**{**item.__dict__, "method": item.method.value})


@router.get(
    "/sales/lookup",
    response_model=SaleOut,
    summary="Buscar una venta de caja de la sucursal por su número (VC-…) para devolverla",
    dependencies=_SELL,
)
async def lookup_sale(
    session: SessionDep,
    current: CurrentUser,
    company_id: CompanyId,
    returns: Returns,
    code: Annotated[str, Query(min_length=1, max_length=20)],
) -> SaleOut:
    sale = await returns.lookup(company_id, code)
    await resolve_branch_scope(session, current, company_id, sale.branch_id)
    return _sale(sale)


@router.get(
    "/sales/{pos_sale_id:uuid}/returnable",
    response_model=list[ReturnableLineOut],
    summary="Lo que aún puede volver de la venta, por línea entregada (unidad base)",
    dependencies=_SELL,
)
async def returnable(
    pos_sale_id: uuid.UUID,
    session: SessionDep,
    current: CurrentUser,
    company_id: CompanyId,
    sales: Service,
    returns: Returns,
) -> list[ReturnableLineOut]:
    sale = await sales.sale(company_id, pos_sale_id)
    await resolve_branch_scope(session, current, company_id, sale.branch_id)
    return [
        ReturnableLineOut(**line.__dict__) for line in await returns.returnable(company_id, sale)
    ]


@router.post(
    "/sales/{pos_sale_id:uuid}/returns",
    response_model=ReturnOut,
    status_code=status.HTTP_201_CREATED,
    summary="Devolver en caja con supervisor: devolución, ajuste fiscal y reintegro (idempotente)",
    dependencies=_SELL,
)
async def create_return(
    pos_sale_id: uuid.UUID,
    body: ReturnIn,
    request: Request,
    response: Response,
    session: SessionDep,
    current: CurrentUser,
    company_id: CompanyId,
    sales: Service,
    returns: Returns,
    receivables: Receivables,
    audit: Audit,
) -> ReturnOut:
    sale = await sales.sale(company_id, pos_sale_id)
    await resolve_branch_scope(session, current, company_id, sale.branch_id)
    item, created, note_id, event_id = await returns.create(
        company_id,
        current.id,
        pos_sale_id,
        ReturnRequest(
            lines=tuple(
                ReturnRequestLine(line.delivery_line_id, line.quantity_base) for line in body.lines
            ),
            method=PaymentMethod(body.method),
            reference=body.reference,
            reason=body.reason,
            approval=SupervisorApproval(body.approval.supervisor_id, body.approval.pin),
            idempotency_key=body.idempotency_key,
        ),
        request,
        receivables,
    )
    out = _out(item)
    if not created:
        response.status_code = status.HTTP_200_OK
        return out
    await audit.record(
        action="POS_RETURN",
        user_id=current.id,
        company_id=company_id,
        branch_id=item.branch_id,
        resource_type="pos_return",
        resource_id=str(item.id),
        before_state=None,
        after_state=out.model_dump(mode="json"),
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        required=True,
    )
    # Se confirma antes de encolar para que el trabajador DTE encuentre el ajuste.
    await session.commit()
    if note_id is not None:
        await enqueue_fiscal_document(note_id)
    if event_id is not None:
        await enqueue_fiscal_return(event_id)
    return out


async def _settled(
    session: SessionDep,
    receivables: Receivables,
    returns: PosReturnService,
    company_id: uuid.UUID,
    items: list[PosReturn],
) -> list[PosReturn]:
    """Registra el reintegro formal de las que ya tienen saldo a favor y las vuelve a leer."""

    changed = False
    for item in items:
        if item.refund_code is None:
            changed = await settle_pos_return(session, receivables, company_id, item.id) or changed
    if not changed:
        return items
    await session.commit()
    return [await returns.get(company_id, item.id) for item in items]


@router.get(
    "/returns/{pos_return_id:uuid}",
    response_model=ReturnOut,
    summary="Una devolución de caja; si su ajuste ya es válido, registra el reintegro formal",
    dependencies=_READ,
)
async def get_return(
    pos_return_id: uuid.UUID,
    session: SessionDep,
    current: CurrentUser,
    company_id: CompanyId,
    returns: Returns,
    receivables: Receivables,
    checker: Checker,
) -> ReturnOut:
    item = await returns.get(company_id, pos_return_id)
    await _require_shift_access(returns, session, current, company_id, checker, item.shift_id)
    [item] = await _settled(session, receivables, returns, company_id, [item])
    return _out(item)


@router.get(
    "/shifts/{shift_id:uuid}/returns",
    response_model=list[ReturnOut],
    summary="Devoluciones hechas en un turno, de la más reciente a la más antigua",
    dependencies=_READ,
)
async def shift_returns(
    shift_id: uuid.UUID,
    session: SessionDep,
    current: CurrentUser,
    company_id: CompanyId,
    returns: Returns,
    receivables: Receivables,
    checker: Checker,
) -> list[ReturnOut]:
    await _require_shift_access(returns, session, current, company_id, checker, shift_id)
    items = await _settled(
        session, receivables, returns, company_id, await returns.shift_returns(company_id, shift_id)
    )
    return [_out(item) for item in items]


async def _require_shift_access(
    returns: PosReturnService,
    session: SessionDep,
    current: CurrentUser,
    company_id: uuid.UUID,
    checker: Checker,
    shift_id: uuid.UUID,
) -> None:
    shift = await returns.pos.shift(company_id, shift_id)
    await resolve_branch_scope(session, current, company_id, shift.branch_id)
    if shift.cashier_id == current.id:
        return
    for code in ("pos:supervise", "pos:reports"):
        if (await checker.execute(current.id, company_id, code)).allowed:
            return
    raise AuthorizationError("No puedes ver ese turno.", code="pos_shift_forbidden")

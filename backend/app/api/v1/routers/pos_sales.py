"""Venta de mostrador (bloque V6c).

Todo pide ``pos:sell`` y el turno abierto de quien vende. Ver una venta de otro cajero pide
``pos:supervise`` o ``pos:reports``. La venta queda en la bitácora; después de confirmarla se encola
su documento fiscal.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, Request, Response, status
from pydantic import BaseModel, Field

from app.api.v1.company_access import request_company_id, resolve_branch_scope
from app.api.v1.deps import (
    CurrentUser,
    SessionDep,
    get_audit_service,
    get_check_permission_use_case,
    get_customer_use_cases,
    get_fiscal_settings_use_cases,
    get_pos_use_cases,
    get_sales_invoice_email_use_cases,
    get_sales_invoice_use_cases,
    get_sales_order_use_cases,
    get_sales_receivable_use_cases,
    require_any_permission,
    require_permission,
)
from app.application.audit.audit_service import AuditService
from app.application.customers import CustomerUseCases
from app.application.fiscal import FiscalSettingsUseCases
from app.application.pos.sales import (
    CartLine,
    PosSale,
    PosSaleService,
    SaleRequest,
    counter_catalog,
    settle_pos_sale,
)
from app.application.pos.ticket import ticket_fiscal
from app.application.pos.use_cases import PosUseCases, SupervisorApproval
from app.application.rbac.check_permission import CheckPermissionUseCase
from app.application.sales_invoices.emails import SalesInvoiceEmailUseCases
from app.application.sales_invoices.use_cases import SalesInvoiceUseCases
from app.application.sales_orders.use_cases import SalesOrderUseCases
from app.application.sales_receivables.use_cases import SalesReceivableUseCases
from app.core.exceptions import AuthorizationError
from app.domain.entities.customer import (
    CustomerDraft,
    CustomerType,
    Geography,
    IdentityDocument,
)
from app.domain.entities.fiscal import PersonType, TaxpayerCategory
from app.domain.entities.pos import PaymentMethod, SalePayment, ShiftStatus, shift_code
from app.domain.ports.customer_repository import CustomerFilters
from app.infrastructure.dte_worker import enqueue_fiscal_document, enqueue_fiscal_email

router = APIRouter(prefix="/pos", tags=["pos"])
Audit = Annotated[AuditService, Depends(get_audit_service)]
CompanyId = Annotated[uuid.UUID, Depends(request_company_id)]
Checker = Annotated[CheckPermissionUseCase, Depends(get_check_permission_use_case)]
Receivables = Annotated[SalesReceivableUseCases, Depends(get_sales_receivable_use_cases)]
Customers = Annotated[CustomerUseCases, Depends(get_customer_use_cases)]
Invoices = Annotated[SalesInvoiceUseCases, Depends(get_sales_invoice_use_cases)]
Emails = Annotated[SalesInvoiceEmailUseCases, Depends(get_sales_invoice_email_use_cases)]
_SELL = [Depends(require_permission("pos:sell"))]
_READ = [Depends(require_any_permission("pos:sell", "pos:supervise", "pos:reports"))]


def _service(
    session: SessionDep,
    pos: Annotated[PosUseCases, Depends(get_pos_use_cases)],
    orders: Annotated[SalesOrderUseCases, Depends(get_sales_order_use_cases)],
    invoices: Annotated[SalesInvoiceUseCases, Depends(get_sales_invoice_use_cases)],
    receivables: Receivables,
    customers: Customers,
) -> PosSaleService:
    return PosSaleService(session, pos, orders, invoices, receivables, customers)


Service = Annotated[PosSaleService, Depends(_service)]


# --- esquemas ------------------------------------------------------------------------------------


class CatalogUnitOut(BaseModel):
    unit_id: int
    unit_name: str
    factor: Decimal
    is_base: bool
    list_price: Decimal | None


class CatalogItemOut(BaseModel):
    inventory_item_id: uuid.UUID
    product_id: int
    variant_id: uuid.UUID | None
    sku: str
    name: str
    sellable: Decimal
    base_unit: str
    next_expiry: date | None
    units: list[CatalogUnitOut]
    image_url: str | None = None
    category: str | None = None


class CatalogOut(BaseModel):
    prices_include_vat: bool
    items: list[CatalogItemOut]


class CartLineIn(BaseModel):
    product_id: int
    variant_id: uuid.UUID | None = None
    unit_id: int
    quantity: Decimal = Field(gt=0, max_digits=18, decimal_places=6)
    discount_percent: Decimal | None = Field(default=None, ge=0, le=100, decimal_places=2)


class PreviewIn(BaseModel):
    lines: list[CartLineIn] = Field(min_length=1, max_length=60)
    customer_id: uuid.UUID | None = None


class PreviewLineOut(BaseModel):
    product_name: str
    unit_name: str
    quantity: Decimal
    unit_price: Decimal
    discount_percent: Decimal
    line_total: Decimal


class PreviewOut(BaseModel):
    document_type: str
    prices_include_vat: bool
    lines: list[PreviewLineOut]
    subtotal: Decimal
    total_discount: Decimal
    vat: Decimal
    vat_withheld: Decimal
    vat_perceived: Decimal
    total: Decimal
    requires_authorization: bool
    authorization_reasons: list[str]


class PaymentIn(BaseModel):
    method: Literal["cash", "card", "transfer"]
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)
    reference: str | None = Field(default=None, max_length=60)
    card_last4: str | None = Field(default=None, max_length=4)


class ApprovalIn(BaseModel):
    supervisor_id: uuid.UUID
    pin: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class SaleIn(PreviewIn):
    payments: list[PaymentIn] = Field(min_length=1, max_length=10)
    approval: ApprovalIn | None = None
    notes: str | None = Field(default=None, max_length=300)
    idempotency_key: str = Field(min_length=8, max_length=120)


class SalePaymentOut(BaseModel):
    method: str
    amount: Decimal
    reference: str | None
    card_last4: str | None


class SaleOut(BaseModel):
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
    settled: bool
    cashier_name: str
    authorized_by_name: str | None
    created_at: datetime
    payments: list[SalePaymentOut]


class TicketLineOut(BaseModel):
    description: str
    quantity: Decimal
    unit_price: Decimal
    discount: Decimal
    total: Decimal


class TicketTotalsOut(BaseModel):
    not_subject: Decimal
    exempt: Decimal
    taxed: Decimal
    discount: Decimal
    subtotal: Decimal
    vat: Decimal
    vat_withheld: Decimal
    vat_perceived: Decimal
    total: Decimal
    total_in_words: str


class TicketOut(BaseModel):
    """El tiquete de 80 mm: lo fiscal sale del DTE emitido; lo de caja, de la venta."""

    sale_id: uuid.UUID
    sale_code: str
    order_code: str
    branch_name: str
    register_code: str
    register_name: str
    shift_code: str
    cashier_name: str
    created_at: datetime
    reprint: bool
    document_type: str
    document_name: str
    status: str
    control_number: str
    generation_code: str
    seal: str | None
    issued_date: str
    issued_time: str
    environment: str
    qr_url: str | None
    contingency: bool
    issuer_name: str
    issuer_trade_name: str | None
    issuer_nit: str
    issuer_nrc: str
    issuer_activity: str
    issuer_address: str
    issuer_phone: str | None
    issuer_email: str | None
    receiver_name: str
    receiver_document: str | None
    receiver_nrc: str | None
    lines: list[TicketLineOut]
    totals: TicketTotalsOut
    payments: list[SalePaymentOut]
    cash_received: Decimal
    change_given: Decimal


class TicketEmailIn(BaseModel):
    recipients: list[str] | None = Field(default=None, max_length=5)


class TicketEmailOut(BaseModel):
    recipients: list[str]
    status: str


class TaxpayerOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    document_number: str | None
    nrc: str | None


class TaxpayerIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    commercial_name: str | None = Field(default=None, max_length=200)
    person_type: Literal["1", "2"] = "1"  # CAT-029: 1 natural, 2 jurídica
    # Grande, mediano u otro: define la retención y la percepción del crédito fiscal.
    taxpayer_category: Literal["large", "medium", "other"]
    nit: str = Field(min_length=9, max_length=20)
    nrc: str = Field(min_length=2, max_length=20)
    activity_code: str = Field(min_length=4, max_length=10)
    department_id: uuid.UUID
    municipality_id: uuid.UUID
    district_id: uuid.UUID
    address_line: str = Field(min_length=5, max_length=200)
    email: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=30)


def _sale(item: PosSale) -> SaleOut:
    return SaleOut(
        **{
            key: value
            for key, value in item.__dict__.items()
            if key not in {"payments", "receipt_id"}
        },
        settled=item.receipt_id is not None,
        payments=[
            SalePaymentOut(
                method=payment.method.value,
                amount=payment.amount,
                reference=payment.reference,
                card_last4=payment.card_last4,
            )
            for payment in item.payments
        ],
    )


def _cart(lines: list[CartLineIn]) -> tuple[CartLine, ...]:
    return tuple(
        CartLine(
            product_id=line.product_id,
            variant_id=line.variant_id,
            unit_id=line.unit_id,
            quantity=line.quantity,
            discount_percent=line.discount_percent,
        )
        for line in lines
    )


# --- catálogo y precio ---------------------------------------------------------------------------


@router.get(
    "/catalog",
    response_model=CatalogOut,
    summary="Productos de la vitrina con su precio de lista (nombre, SKU o código de barras)",
    dependencies=_SELL,
)
async def catalog(
    session: SessionDep,
    current: CurrentUser,
    company_id: CompanyId,
    service: Service,
    search: Annotated[str | None, Query(max_length=80)] = None,
) -> CatalogOut:
    shift = await service._open_shift(company_id, current.id)
    await resolve_branch_scope(session, current, company_id, shift.branch_id)
    items, include_vat = await counter_catalog(session, company_id, shift.branch_id, search)
    return CatalogOut(
        prices_include_vat=include_vat,
        items=[
            CatalogItemOut(
                **{key: value for key, value in item.__dict__.items() if key != "units"},
                units=[CatalogUnitOut(**unit.__dict__) for unit in item.units],
            )
            for item in items
        ],
    )


@router.post(
    "/sales/preview",
    response_model=PreviewOut,
    summary="Calcular la venta (precios, descuentos, IVA y total) sin guardarla",
    dependencies=_SELL,
)
async def preview(
    body: PreviewIn, current: CurrentUser, company_id: CompanyId, service: Service
) -> PreviewOut:
    order = await service.preview(company_id, current.id, _cart(body.lines), body.customer_id)
    totals = order.totals
    return PreviewOut(
        document_type=order.document_type,
        prices_include_vat=order.prices_include_vat,
        lines=[
            PreviewLineOut(
                product_name=item.line.identity.product_name,
                unit_name=item.line.identity.unit_name,
                quantity=item.line.quantity,
                unit_price=item.line.unit_price,
                discount_percent=item.line.discount_percent,
                line_total=item.line.line_total,
            )
            for item in order.lines
        ],
        subtotal=totals.subtotal,
        total_discount=totals.total_discount,
        vat=totals.vat,
        vat_withheld=totals.vat_withheld,
        vat_perceived=totals.vat_perceived,
        total=totals.total,
        requires_authorization=order.requires_authorization,
        authorization_reasons=list(order.authorization_reasons),
    )


# --- venta ---------------------------------------------------------------------------------------


@router.post(
    "/sales",
    response_model=SaleOut,
    status_code=status.HTTP_201_CREATED,
    summary="Vender en caja: pedido, salida de vitrina, documento fiscal y pagos (idempotente)",
    dependencies=_SELL,
)
async def sell(
    body: SaleIn,
    request: Request,
    response: Response,
    session: SessionDep,
    current: CurrentUser,
    company_id: CompanyId,
    service: Service,
    audit: Audit,
) -> SaleOut:
    shift = await service._open_shift(company_id, current.id)
    await resolve_branch_scope(session, current, company_id, shift.branch_id)
    sale, created = await service.sell(
        company_id,
        current.id,
        SaleRequest(
            lines=_cart(body.lines),
            customer_id=body.customer_id,
            payments=tuple(
                SalePayment(
                    PaymentMethod(payment.method),
                    payment.amount,
                    payment.reference,
                    payment.card_last4,
                )
                for payment in body.payments
            ),
            approval=(
                SupervisorApproval(body.approval.supervisor_id, body.approval.pin)
                if body.approval
                else None
            ),
            notes=body.notes,
            idempotency_key=body.idempotency_key,
        ),
    )
    out = _sale(sale)
    if not created:
        response.status_code = status.HTTP_200_OK
        return out
    await audit.record(
        action="POS_SALE",
        user_id=current.id,
        company_id=company_id,
        branch_id=sale.branch_id,
        resource_type="pos_sale",
        resource_id=str(sale.id),
        before_state=None,
        after_state=out.model_dump(mode="json"),
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    # Se confirma antes de encolar para que el trabajador DTE encuentre el documento.
    await session.commit()
    await enqueue_fiscal_document(sale.document_id)
    return out


async def _visible(
    service: PosSaleService,
    session: SessionDep,
    current: CurrentUser,
    company_id: uuid.UUID,
    checker: CheckPermissionUseCase,
    sale: PosSale,
) -> None:
    await resolve_branch_scope(session, current, company_id, sale.branch_id)
    shift = await service.pos.shift(company_id, sale.shift_id)
    if shift.cashier_id == current.id:
        return
    for code in ("pos:supervise", "pos:reports"):
        if (await checker.execute(current.id, company_id, code)).allowed:
            return
    raise AuthorizationError("No puedes ver esa venta.", code="pos_sale_forbidden")


@router.get(
    "/sales/{pos_sale_id:uuid}",
    response_model=SaleOut,
    summary="Una venta de caja; si su documento ya es válido y no está cobrada, la cobra",
    dependencies=_READ,
)
async def get_sale(
    pos_sale_id: uuid.UUID,
    session: SessionDep,
    current: CurrentUser,
    company_id: CompanyId,
    service: Service,
    receivables: Receivables,
    checker: Checker,
) -> SaleOut:
    sale = await service.sale(company_id, pos_sale_id)
    await _visible(service, session, current, company_id, checker, sale)
    if sale.receipt_id is None and await settle_pos_sale(
        session, receivables, company_id, pos_sale_id=pos_sale_id
    ):
        sale = await service.sale(company_id, pos_sale_id)
    return _sale(sale)


@router.get(
    "/shifts/{shift_id:uuid}/sales",
    response_model=list[SaleOut],
    summary="Ventas de un turno, de la más reciente a la más antigua",
    dependencies=_READ,
)
async def shift_sales(
    shift_id: uuid.UUID,
    session: SessionDep,
    current: CurrentUser,
    company_id: CompanyId,
    service: Service,
    checker: Checker,
) -> list[SaleOut]:
    shift = await service.pos.shift(company_id, shift_id)
    await resolve_branch_scope(session, current, company_id, shift.branch_id)
    if shift.cashier_id != current.id and not any(
        [
            (await checker.execute(current.id, company_id, code)).allowed
            for code in ("pos:supervise", "pos:reports")
        ]
    ):
        raise AuthorizationError("No puedes ver ese turno.", code="pos_shift_forbidden")
    return [_sale(item) for item in await service.shift_sales(company_id, shift_id)]


# --- tiquete -------------------------------------------------------------------------------------


def _slots(item: object, skip: tuple[str, ...] = ()) -> dict[str, Any]:
    return {
        name: getattr(item, name)
        for name in item.__slots__  # type: ignore[attr-defined]
        if name not in skip
    }


async def _ticket(
    service: PosSaleService,
    invoices: SalesInvoiceUseCases,
    company_id: uuid.UUID,
    sale: PosSale,
    *,
    reprint: bool,
) -> TicketOut:
    document = await invoices.get(company_id, sale.document_id)
    fiscal = ticket_fiscal(document.dte_json, status=document.status.value, seal=document.seal)
    shift = await service.pos.shift(company_id, sale.shift_id)
    return TicketOut(
        sale_id=sale.id,
        sale_code=sale.code,
        order_code=sale.order_code,
        branch_name=shift.branch_name,
        register_code=shift.register_code,
        register_name=shift.register_name,
        shift_code=shift_code(shift.number),
        cashier_name=sale.cashier_name,
        created_at=sale.created_at,
        reprint=reprint,
        **_slots(fiscal, ("lines", "totals")),
        lines=[TicketLineOut(**_slots(line)) for line in fiscal.lines],
        totals=TicketTotalsOut(**_slots(fiscal.totals)),
        payments=_sale(sale).payments,
        cash_received=sale.cash_received,
        change_given=sale.change_given,
    )


@router.get(
    "/sales/{pos_sale_id:uuid}/ticket",
    response_model=TicketOut,
    summary="Tiquete de 80 mm de la venta (la factura o el crédito fiscal en rollo)",
    dependencies=_READ,
)
async def sale_ticket(
    pos_sale_id: uuid.UUID,
    session: SessionDep,
    current: CurrentUser,
    company_id: CompanyId,
    service: Service,
    invoices: Invoices,
    checker: Checker,
) -> TicketOut:
    sale = await service.sale(company_id, pos_sale_id)
    await _visible(service, session, current, company_id, checker, sale)
    return await _ticket(service, invoices, company_id, sale, reprint=False)


@router.post(
    "/sales/{pos_sale_id:uuid}/reprint",
    response_model=TicketOut,
    summary="Reimprimir el tiquete: el cajero, en su turno abierto; el supervisor, cualquiera",
    dependencies=[Depends(require_any_permission("pos:reprint", "pos:supervise"))],
)
async def reprint_ticket(
    pos_sale_id: uuid.UUID,
    request: Request,
    session: SessionDep,
    current: CurrentUser,
    company_id: CompanyId,
    service: Service,
    invoices: Invoices,
    checker: Checker,
    audit: Audit,
) -> TicketOut:
    sale = await service.sale(company_id, pos_sale_id)
    await resolve_branch_scope(session, current, company_id, sale.branch_id)
    shift = await service.pos.shift(company_id, sale.shift_id)
    own_open_shift = shift.cashier_id == current.id and shift.status == ShiftStatus.OPEN
    allowed = (await checker.execute(current.id, company_id, "pos:supervise")).allowed or (
        own_open_shift and (await checker.execute(current.id, company_id, "pos:reprint")).allowed
    )
    if not allowed:
        raise AuthorizationError(
            "Solo reimprimes los tiquetes de tu turno abierto. Pide al supervisor los demás.",
            code="pos_reprint_forbidden",
        )
    ticket = await _ticket(service, invoices, company_id, sale, reprint=True)
    await audit.record(
        action="REPRINT_POS_TICKET",
        user_id=current.id,
        company_id=company_id,
        branch_id=sale.branch_id,
        resource_type="pos_sale",
        resource_id=str(sale.id),
        after_state={"sale_code": sale.code, "control_number": ticket.control_number},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        required=True,
    )
    await session.commit()
    return ticket


@router.post(
    "/sales/{pos_sale_id:uuid}/email",
    response_model=TicketEmailOut,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Enviar por correo el documento de la venta (PDF y JSON oficiales)",
    dependencies=_SELL,
)
async def email_ticket(
    pos_sale_id: uuid.UUID,
    body: TicketEmailIn,
    request: Request,
    session: SessionDep,
    current: CurrentUser,
    company_id: CompanyId,
    service: Service,
    emails: Emails,
    checker: Checker,
    audit: Audit,
) -> TicketEmailOut:
    sale = await service.sale(company_id, pos_sale_id)
    await _visible(service, session, current, company_id, checker, sale)
    document, email = await emails.request(
        company_id, sale.document_id, current.id, body.recipients
    )
    await audit.record(
        action="REQUEST_FISCAL_DOCUMENT_EMAIL",
        user_id=current.id,
        company_id=company_id,
        branch_id=document.branch_id,
        resource_type="sales_fiscal_document",
        resource_id=str(document.id),
        after_state={
            "email_id": str(email.id),
            "recipients": list(email.recipients),
            "pos_sale_id": str(sale.id),
        },
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        required=True,
    )
    await session.commit()
    await enqueue_fiscal_email(email.id)
    return TicketEmailOut(recipients=list(email.recipients), status=email.status)


# --- contribuyentes en caja ----------------------------------------------------------------------


@router.get(
    "/customers",
    response_model=list[TaxpayerOut],
    summary="Contribuyentes para emitir crédito fiscal en caja (NIT, NRC o nombre)",
    dependencies=_SELL,
)
async def taxpayers(
    company_id: CompanyId,
    customers: Customers,
    search: Annotated[str, Query(min_length=2, max_length=80)],
) -> list[TaxpayerOut]:
    found, _ = await customers.list_customers(
        company_id,
        CustomerFilters(search=search, customer_type=CustomerType.TAXPAYER, active=True),
        page=1,
        size=20,
    )
    return [
        TaxpayerOut(
            id=item.id,
            code=item.code,
            name=item.draft.name,
            document_number=item.draft.document_number,
            nrc=item.draft.nrc,
        )
        for item in found
    ]


@router.post(
    "/customers",
    response_model=TaxpayerOut,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar rápido un contribuyente para su crédito fiscal",
    dependencies=_SELL,
)
async def create_taxpayer(
    body: TaxpayerIn,
    request: Request,
    current: CurrentUser,
    company_id: CompanyId,
    customers: Customers,
    audit: Audit,
) -> TaxpayerOut:
    created = await customers.create_customer(
        company_id,
        CustomerDraft(
            customer_type=CustomerType.TAXPAYER,
            name=body.name,
            person_type=PersonType(body.person_type),
            taxpayer_category=TaxpayerCategory(body.taxpayer_category),
            commercial_name=body.commercial_name,
            document_type=IdentityDocument.NIT,
            document_number=body.nit,
            nrc=body.nrc,
            activity_code=body.activity_code,
            geography=Geography(body.department_id, body.municipality_id, body.district_id),
            address_line=body.address_line,
            email=body.email,
            phone=body.phone,
        ),
        current.id,
    )
    out = TaxpayerOut(
        id=created.id,
        code=created.code,
        name=created.draft.name,
        document_number=created.draft.document_number,
        nrc=created.draft.nrc,
    )
    await audit.record(
        action="CREATE_CUSTOMER_AT_POS",
        user_id=current.id,
        company_id=company_id,
        resource_type="sales_customer",
        resource_id=str(created.id),
        before_state=None,
        after_state=out.model_dump(mode="json"),
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return out


class ActivityOut(BaseModel):
    code: str
    name: str


@router.get(
    "/activities",
    response_model=list[ActivityOut],
    summary="Actividades económicas de Hacienda (CAT-019) para el alta rápida en caja",
    dependencies=_SELL,
)
async def activities(
    fiscal: Annotated[FiscalSettingsUseCases, Depends(get_fiscal_settings_use_cases)],
    search: Annotated[str, Query(min_length=2, max_length=120)],
) -> list[ActivityOut]:
    items = await fiscal.list_catalog("CAT-019", group_code=None, search=search, limit=30)
    return [ActivityOut(code=item.code, name=item.name) for item in items]

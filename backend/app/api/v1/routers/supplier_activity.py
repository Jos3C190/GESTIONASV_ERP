"""Purchasing summary of a supplier, each part behind its own permission."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.v1.company_access import effective_company_id, get_branch_context, resolve_branch_scope
from app.api.v1.deps import CurrentUser, SessionDep, require_permission
from app.api.v1.schemas.supplier_activity import (
    SupplierOrderSummaryOut,
    SupplierPurchaseSummaryOut,
)
from app.application.purchases.supplier_activity import SupplierActivity
from app.infrastructure.repositories.supplier_activity_repository import (
    SqlAlchemySupplierActivityRepository,
)

router = APIRouter(tags=["suppliers"])


async def _branch_ids(
    session: SessionDep, current: CurrentUser, company_id: uuid.UUID, branch_id: uuid.UUID | None
) -> set[uuid.UUID] | None:
    """A branch, every branch the user may see, or ``None`` for the whole company."""
    if branch_id is not None:
        await resolve_branch_scope(session, current, company_id, branch_id)
        return {branch_id}
    context = await get_branch_context(session, current, company_id)
    return None if context.access_all_branches else {branch.id for branch in context.branches}


@router.get(
    "/purchases/suppliers/{supplier_id}/summary",
    response_model=SupplierPurchaseSummaryOut,
    summary="Compras de un proveedor",
    dependencies=[Depends(require_permission("purchases:read"))],
)
async def supplier_purchase_summary(
    supplier_id: int,
    request: Request,
    session: SessionDep,
    current: CurrentUser,
    branch_id: uuid.UUID | None = None,
) -> SupplierPurchaseSummaryOut:
    company_id = effective_company_id(request)
    data = await SupplierActivity(SqlAlchemySupplierActivityRepository(session)).purchases(
        company_id=company_id,
        supplier_id=supplier_id,
        branch_ids=await _branch_ids(session, current, company_id, branch_id),
    )
    if data is None:
        raise HTTPException(404, "Proveedor no encontrado.")
    return SupplierPurchaseSummaryOut.model_validate(data)


@router.get(
    "/purchase-orders/suppliers/{supplier_id}/summary",
    response_model=SupplierOrderSummaryOut,
    summary="Órdenes de compra de un proveedor",
    dependencies=[Depends(require_permission("purchase_orders:read"))],
)
async def supplier_order_summary(
    supplier_id: int,
    request: Request,
    session: SessionDep,
    current: CurrentUser,
    branch_id: uuid.UUID | None = None,
) -> SupplierOrderSummaryOut:
    company_id = effective_company_id(request)
    data = await SupplierActivity(SqlAlchemySupplierActivityRepository(session)).orders(
        company_id=company_id,
        supplier_id=supplier_id,
        branch_ids=await _branch_ids(session, current, company_id, branch_id),
    )
    if data is None:
        raise HTTPException(404, "Proveedor no encontrado.")
    return SupplierOrderSummaryOut.model_validate(data)

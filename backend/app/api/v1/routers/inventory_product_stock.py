"""Stock of a product per warehouse, for the product detail page."""

from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.v1.company_access import (
    assigned_warehouse_ids,
    effective_company_id,
    get_branch_context,
)
from app.api.v1.deps import CurrentUser, SessionDep, require_permission
from app.api.v1.schemas.product_stock import ProductWarehouseStockOut
from app.application.inventory.product_stock import ProductStockByWarehouse
from app.infrastructure.repositories.product_stock_repository import (
    SqlAlchemyProductStockRepository,
)

router = APIRouter(prefix="/inventory", tags=["inventory"])


@router.get(
    "/products/{product_id}/stock",
    response_model=list[ProductWarehouseStockOut],
    summary="Existencias de un producto por almacén",
    dependencies=[Depends(require_permission("inventory:read"))],
)
async def product_stock(
    product_id: int,
    request: Request,
    session: SessionDep,
    current: CurrentUser,
) -> list[ProductWarehouseStockOut]:
    company_id = effective_company_id(request)
    context = await get_branch_context(session, current, company_id)
    assigned = await assigned_warehouse_ids(session, current, company_id)
    rows = await ProductStockByWarehouse(SqlAlchemyProductStockRepository(session)).execute(
        company_id=company_id,
        product_id=product_id,
        branch_ids=None
        if context.access_all_branches
        else {branch.id for branch in context.branches},
        warehouse_ids=set(assigned) if assigned is not None else None,
    )
    if rows is None:
        raise HTTPException(404, "Producto no encontrado.")
    return [ProductWarehouseStockOut.model_validate(row) for row in rows]

"""Projected occupancy of every storage warehouse the user can see."""

import uuid

from fastapi import APIRouter, Depends, Request

from app.api.v1.company_access import (
    assigned_warehouse_ids,
    effective_company_id,
    resolve_branch_scope,
)
from app.api.v1.deps import CurrentUser, SessionDep, require_permission
from app.api.v1.schemas.capacity_network import NetworkCapacityOut
from app.application.inventory.capacity_network import NetworkCapacitySummary
from app.infrastructure.repositories.capacity_network_repository import (
    SqlAlchemyCapacityNetworkRepository,
)

router = APIRouter(prefix="/inventory", tags=["inventory"])


@router.get(
    "/capacity/network-summary",
    response_model=NetworkCapacityOut,
    summary="Ocupación proyectada de la red de almacenes",
    dependencies=[Depends(require_permission("inventory:capacity"))],
)
async def network_capacity_summary(
    request: Request,
    session: SessionDep,
    current: CurrentUser,
    branch_id: uuid.UUID | None = None,
) -> NetworkCapacityOut:
    company_id = effective_company_id(request)
    # Mismo alcance que la lista de almacenes: sin sucursal exige acceso a todas.
    await resolve_branch_scope(session, current, company_id, branch_id)
    assigned = await assigned_warehouse_ids(session, current, company_id)
    data = await NetworkCapacitySummary(SqlAlchemyCapacityNetworkRepository(session)).execute(
        company_id=company_id,
        branch_id=branch_id,
        warehouse_ids=None if assigned is None else set(assigned),
    )
    return NetworkCapacityOut.model_validate(data)

"""Caja de Impor Repuestos en la casa matriz de Santa Rosa de Lima (paso ``pos`` de la demostración).

* Una cajera (rol CAJERO) y un supervisor de tienda (rol SUPERVISOR_TIENDA) con su ficha de empleado.
  Se crean con una clave aleatoria que nadie conoce; ``seed_impor_repuestos_access`` les pone la clave
  de la demostración local.
* La caja de mostrador (punto de venta fiscal P001 de la casa matriz) y la vitrina en la bodega de la
  tienda, con la caja más llena de cada repuesto de mostrador pasada a vitrina.
* El turno de hoy abierto por la cajera con algunas ventas (factura en rollo y cobro), para que la caja,
  los turnos y el Dashboard tengan movimiento del día.

Una nueva corrida no duplica nada: las ventas del día llevan llave de idempotencia.
"""

from __future__ import annotations

import secrets
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import func, select

from seed.impor_repuestos_data import (
    COMPANY_ID,
    EMAIL_DOMAIN,
    HQ,
    POS_CASHIER,
    POS_SUPERVISOR,
    PosPerson,
    store_warehouse,
)

TZ = ZoneInfo("America/El_Salvador")
REGISTER_CODE = "CAJA-01"
#: Repuestos de mostrador que se pasan a vitrina (la caja más llena de cada uno).
SHOWCASE_SKUS = (
    "FIL-ACE-001",
    "FIL-ACE-002",
    "FIL-ACE-003",
    "FIL-AIR-001",
    "FIL-CAB-001",
    "FRE-PAS-001",
    "FRE-PAS-002",
    "FRE-LIQ-001",
    "MOT-BUJ-001",
    "MOT-BUJ-002",
    "MOT-BAN-001",
    "ELE-BOM-001",
    "ELE-BOM-002",
    "LUB-MOT-001",
    "LUB-MOT-002",
    "LUB-MOT-003",
    "LUB-MOT-004",
    "LUB-TRA-001",
    "LUB-REF-001",
    "ACC-PLU-001",
    "ACC-PLU-002",
)
#: Ventas de hoy en caja: (SKU, cantidad), forma de pago.
TODAY_SALES: tuple[tuple[tuple[tuple[str, int], ...], str], ...] = (
    ((("LUB-MOT-001", 1), ("FIL-ACE-001", 1)), "cash"),
    ((("MOT-BUJ-001", 4),), "card"),
    ((("ACC-PLU-001", 2), ("FRE-LIQ-001", 1)), "cash"),
    ((("FRE-PAS-001", 1),), "transfer"),
    ((("ELE-BOM-001", 1), ("LUB-REF-001", 1)), "cash"),
)


async def ensure_person(session: Any, person: PosPerson, branch_id: UUID, actor_id: UUID) -> Any:
    """Crea la persona del POS si no existe (usuario, empresa, rol, sucursal y ficha)."""
    from app.core.security import hash_password
    from app.infrastructure.models.audit import AuditLog
    from app.infrastructure.models.employee import Employee, EmployeeBranchAssignment
    from app.infrastructure.models.organization import UserBranch, UserCompany
    from app.infrastructure.models.rbac import Role, UserRole
    from app.infrastructure.models.user import User

    user = await session.scalar(
        select(User).where(func.lower(User.username) == person.username.casefold())
    )
    if user is not None:
        return user
    role = await session.scalar(
        select(Role).where(
            Role.name == person.role, Role.company_id.is_(None), Role.deleted_at.is_(None)
        )
    )
    if role is None:
        raise RuntimeError(f"Falta el rol {person.role}: aplique las migraciones del POS.")
    user = User(
        username=person.username,
        email=f"{person.username}@{EMAIL_DOMAIN}",
        password_hash=hash_password(secrets.token_urlsafe(48)),
        is_active=True,
        is_superuser=False,
    )
    session.add(user)
    await session.flush()
    session.add(
        UserCompany(
            user_id=user.id,
            company_id=COMPANY_ID,
            is_default=True,
            access_all_branches=False,
            last_branch_id=branch_id,
        )
    )
    await session.flush()
    session.add_all(
        [
            UserRole(user_id=user.id, company_id=COMPANY_ID, role_id=role.id, assigned_by=actor_id),
            UserBranch(
                user_id=user.id,
                company_id=COMPANY_ID,
                branch_id=branch_id,
                assigned_by=actor_id,
                is_default=True,
                is_active=True,
            ),
        ]
    )
    today = datetime.now(TZ).date()
    employee = Employee(
        company_id=COMPANY_ID,
        user_id=user.id,
        employee_code=person.employee_code,
        first_name=person.first_name,
        last_name=person.last_name,
        position=person.position,
        hire_date=today.replace(year=today.year - 2),
        status="activo",
    )
    session.add(employee)
    await session.flush()
    session.add(
        EmployeeBranchAssignment(
            employee_id=employee.id,
            branch_id=branch_id,
            is_primary=True,
            assigned_from=employee.hire_date,
            position=person.position,
            is_active=True,
        )
    )
    session.add(
        AuditLog(
            user_id=actor_id,
            company_id=COMPANY_ID,
            branch_id=branch_id,
            action="CREATE",
            resource_type="users",
            resource_id=str(user.id),
            after_state={"username": person.username, "role": person.role},
            status="success",
            metadata_={"source": "seed_impor_repuestos_pos"},
        )
    )
    await session.flush()
    return user


async def _register(runtime: Any, branch_id: UUID) -> UUID:
    rows = await runtime.rows(
        "SELECT id FROM pos_registers WHERE company_id = :c AND branch_id = :b",
        c=COMPANY_ID,
        b=branch_id,
    )
    if rows:
        return UUID(str(rows[0].id))
    [point] = await runtime.rows(
        "SELECT p.id FROM fiscal_points_of_sale p JOIN fiscal_establishments e "
        "ON e.id = p.establishment_id WHERE p.company_id = :c AND e.branch_id = :b "
        "AND p.code = 'P002'",
        c=COMPANY_ID,
        b=branch_id,
    )
    created = await runtime.call(
        "POST",
        "/pos/registers",
        json={
            "point_of_sale_id": str(point.id),
            "code": REGISTER_CODE,
            "name": "Caja de mostrador",
            "opening_float": "75.00",
            "cash_out_approval_threshold": "40.00",
            "cash_drawer_limit": "600.00",
        },
    )
    runtime.report.add("registers")
    return UUID(str(created["id"]))


async def _showcase(runtime: Any, branch_id: UUID, warehouse_id: UUID) -> None:
    if not await runtime.rows(
        "SELECT 1 FROM pos_showcases WHERE company_id = :c AND branch_id = :b",
        c=COMPANY_ID,
        b=branch_id,
    ):
        await runtime.call(
            "POST",
            "/pos/showcases",
            json={"branch_id": str(branch_id), "warehouse_id": str(warehouse_id)},
        )
        runtime.report.add("showcases")
    in_showcase = {
        row.sku
        for row in await runtime.rows(
            "SELECT DISTINCT p.sku FROM inventory_handling_units hu "
            "JOIN locations l ON l.id = hu.location_id "
            "JOIN inventory_items i ON i.id = hu.inventory_item_id "
            "JOIN products p ON p.id_product = i.product_id "
            "WHERE hu.warehouse_id = :w AND l.location_type = 'showcase' AND hu.closed_at IS NULL "
            "AND hu.quantity_base > 0",
            w=warehouse_id,
        )
    }
    chosen: list[str] = []
    for sku in SHOWCASE_SKUS:
        if sku in in_showcase:
            continue
        rows = await runtime.rows(
            "SELECT hu.id, hu.measurement_status, hu.occupied_weight_kg, hu.occupied_volume_m3 "
            "FROM inventory_handling_units hu "
            "JOIN inventory_items i ON i.id = hu.inventory_item_id "
            "JOIN products p ON p.id_product = i.product_id "
            "JOIN locations l ON l.id = hu.location_id "
            "WHERE hu.warehouse_id = :w AND p.sku = :sku AND hu.stock_status = 'available' "
            "AND hu.closed_at IS NULL AND hu.quantity_base > 0 "
            "AND l.location_type <> 'showcase' ORDER BY hu.quantity_base DESC, hu.code LIMIT 1",
            w=warehouse_id,
            sku=sku,
        )
        if rows:
            unit = rows[0]
            if unit.measurement_status != "verified":
                # Caja ya abierta por las ventas: la sucursal confirma las medidas del resto.
                await runtime.call(
                    "PATCH",
                    f"/inventory/handling-units/{unit.id}/measurements",
                    json={
                        "measures": {
                            "gross_weight_kg": str(unit.occupied_weight_kg),
                            "volume_m3": str(unit.occupied_volume_m3),
                        },
                        "source": "manual",
                    },
                )
            chosen.append(str(unit.id))
    if chosen:
        today = datetime.now(TZ).date()
        await runtime.call(
            "POST",
            f"/pos/showcases/{branch_id}/open",
            json={"handling_unit_ids": chosen, "idempotency_key": f"irpos-open-{today:%Y%m%d}"},
        )
        runtime.report.add("showcase_boxes", len(chosen))


async def _as_user(runtime: Any, user: Any, method: str, path: str, **kwargs: Any) -> Any:
    from app.infrastructure.repositories.token_service import JwtTokenService

    token = JwtTokenService().issue_access_token(
        user_id=user.id, username=user.username, is_superuser=False
    )
    response = await runtime.client.request(
        method,
        f"/api/v1{path}",
        headers={"Authorization": f"Bearer {token}", "X-Company-ID": str(COMPANY_ID)},
        **kwargs,
    )
    if response.status_code not in (200, 201):
        raise RuntimeError(f"{method} {path}: {response.status_code} {response.text[:300]}")
    return response.json() if response.content else None


async def _open_shift(runtime: Any, cashier: Any, register_id: UUID, today: date) -> None:
    """Turno de hoy de la cajera, abierto con el fondo de caja."""
    await _as_user(
        runtime,
        cashier,
        "POST",
        "/pos/shifts",
        json={
            "register_id": str(register_id),
            "denominations": [
                {"form": "bill", "denomination": "20", "quantity": 2},
                {"form": "bill", "denomination": "10", "quantity": 2},
                {"form": "bill", "denomination": "5", "quantity": 2},
                {"form": "coin", "denomination": "1", "quantity": 5},
            ],
            "notes": "Apertura del turno de la mañana.",
            "idempotency_key": f"irpos-shift-{today:%Y%m%d}",
        },
    )


async def _today_sales(runtime: Any, cashier: Any, today: date) -> None:
    """Ventas del día en la caja; cada una con su clave de idempotencia, así se retoman."""
    products = {
        row.sku: row.id_product
        for row in await runtime.rows(
            "SELECT sku, id_product FROM products WHERE company_id = :c", c=COMPANY_ID
        )
    }
    [unit] = await runtime.rows(
        "SELECT id_unit FROM units WHERE owner_company_id IS NULL AND code = 'UNIT'"
    )
    for number, (lines, method) in enumerate(TODAY_SALES, start=1):
        cart = [
            {"product_id": products[sku], "unit_id": unit.id_unit, "quantity": str(quantity)}
            for sku, quantity in lines
        ]
        preview = await _as_user(
            runtime, cashier, "POST", "/pos/sales/preview", json={"lines": cart}
        )
        total = Decimal(str(preview["total"]))
        payment: dict[str, Any] = {"method": method, "amount": str(total)}
        if method == "cash":
            payment["amount"] = str((total / 5).to_integral_value(rounding="ROUND_CEILING") * 5)
        elif method == "card":
            payment |= {"reference": f"AUT{number:04d}", "card_last4": "4821"}
        else:
            payment["reference"] = f"TRF-SRL-{today:%m%d}{number:02d}"
        await _as_user(
            runtime,
            cashier,
            "POST",
            "/pos/sales",
            json={
                "lines": cart,
                "payments": [payment],
                "notes": "Venta de mostrador.",
                "idempotency_key": f"irpos-sale-{today:%Y%m%d}-{number:02d}",
            },
        )
        runtime.report.add("pos_sales")
        await runtime.process_queue()


async def seed() -> bool:
    from app.infrastructure.db.session import session_scope

    from seed.seed_grupo_lorena_sales import capture_queues
    from seed.seed_impor_repuestos import impor_runtime

    today = datetime.now(TZ).date()
    async with impor_runtime() as runtime:
        [store] = await runtime.rows(
            "SELECT id FROM branches WHERE company_id = :c AND code = :code", c=COMPANY_ID, code=HQ
        )
        [warehouse] = await runtime.rows(
            "SELECT id FROM warehouses WHERE company_id = :c AND code = :code",
            c=COMPANY_ID,
            code=store_warehouse(HQ),
        )
        async with session_scope() as session:
            cashier = await ensure_person(session, POS_CASHIER, store.id, runtime.actor_id)
            await ensure_person(session, POS_SUPERVISOR, store.id, runtime.actor_id)
        register_id = await _register(runtime, store.id)
        await _showcase(runtime, store.id, warehouse.id)
        open_shift = await runtime.rows(
            "SELECT 1 FROM pos_shifts WHERE company_id = :c AND register_id = :r "
            "AND status = 'open'",
            c=COMPANY_ID,
            r=register_id,
        )
        if not open_shift:
            await _open_shift(runtime, cashier, register_id, today)
        [sold] = await runtime.rows(
            "SELECT count(*) AS n FROM pos_sales WHERE company_id = :c AND register_id = :r",
            c=COMPANY_ID,
            r=register_id,
        )
        if sold.n < len(TODAY_SALES):
            with capture_queues(runtime), _pos_queue(runtime):
                await _today_sales(runtime, cashier, today)
        print(f"[seed] Caja de Impor Repuestos: {dict(runtime.report.created)}")
    return True


def _pos_queue(runtime: Any) -> Any:
    """La caja encola su documento para el trabajador: aquí se procesa en el momento."""
    from unittest import mock

    async def document(document_id: UUID) -> None:
        runtime.queued_documents.append(document_id)

    async def ignore(*_: Any) -> None:
        return None

    stack = mock.patch("app.api.v1.routers.pos_sales.enqueue_fiscal_document", document)
    email = mock.patch("app.api.v1.routers.pos_sales.enqueue_fiscal_email", ignore)

    class _Both:
        def __enter__(self) -> None:
            stack.__enter__()
            email.__enter__()

        def __exit__(self, *exc: Any) -> None:
            email.__exit__(*exc)
            stack.__exit__(*exc)

    return _Both()

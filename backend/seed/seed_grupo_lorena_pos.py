"""Caja de demostración de Grupo Lorena en la Pastelería Lorena Roosevelt (bloque V6f).

Paso opcional de la siembra (``SEED_DEMO_POS=true``, nunca en producción):

* Una cajera (rol CAJERO) y un supervisor de tienda (rol SUPERVISOR_TIENDA) de Roosevelt, con su ficha
  de empleado. Sus contraseñas salen de ``SEED_POS_CASHIER_PASSWORD`` y ``SEED_POS_SUPERVISOR_PASSWORD``;
  si faltan, una clave aleatoria que nadie conoce y el administrador la restablece desde Usuarios. El PIN
  del supervisor sale de ``SEED_POS_SUPERVISOR_PIN`` (solo si también está su contraseña).
* La caja de mostrador de la tienda y su vitrina en la bodega de la tienda.
* La producción del día (pan y pasteles por ajuste de entrada) abierta en la vitrina para vender.

Una nueva corrida no duplica nada: las personas solo reciben clave al crearse, y la producción del día se
hace una vez por día. Ejecutar dentro del contenedor del backend:
``uv run --no-sync python -m seed.seed_grupo_lorena_pos``.
"""

from __future__ import annotations

import asyncio
import os
import secrets
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import func, select

from seed.grupo_lorena_media import COMPANY_ID

TZ = ZoneInfo("America/El_Salvador")
#: La tienda de la demostración: Pastelería Lorena Roosevelt y su bodega de tienda.
BRANCH_CODE = "LOR-SM-01"
WAREHOUSE_CODE = "BOD-SM-01"
REGISTER_CODE = "CAJA-01"
#: Bandejas o cajas que se hornean cada día para la vitrina.
DAILY_BOXES: dict[str, int] = {
    "PRD-PAN-101": 2,
    "PRD-PAN-102": 2,
    "PRD-PAN-103": 1,
    "PRD-PAN-104": 1,
    "PRD-PAS-105": 3,
    "PRD-PAS-106": 3,
}
#: Cajas de bebidas que entran una sola vez como existencia inicial de la tienda.
DRINK_BOXES: dict[str, int] = {"PRD-BEB-201": 2, "PRD-BEB-202": 2, "PRD-BEB-203": 2}


@dataclass(frozen=True, slots=True)
class Person:
    username: str
    role: str
    first_name: str
    last_name: str
    position: str
    employee_code: str
    password_env: str


CASHIER = Person(
    "caja.roosevelt",
    "CAJERO",
    "Carla",
    "Méndez",
    "Cajera",
    "GL-POS-01",
    "SEED_POS_CASHIER_PASSWORD",
)
SUPERVISOR = Person(
    "supervisor.roosevelt",
    "SUPERVISOR_TIENDA",
    "Roberto",
    "Alvarado",
    "Supervisor de tienda",
    "GL-POS-02",
    "SEED_POS_SUPERVISOR_PASSWORD",
)


def production() -> bool:
    is_production = (
        os.environ.get("ENVIRONMENT", "development").strip().casefold() == "production"
    )
    allow_qa = os.environ.get("ALLOW_PRODUCTION_DEMO_SEEDS", "").strip().casefold() in {
        "1",
        "true",
        "yes",
        "on",
    }
    return is_production and not allow_qa


def configured_secret(name: str) -> str | None:
    value = os.environ.get(name, "").strip()
    return value or None


async def _person(
    session: Any, person: Person, branch_id: UUID, actor_id: UUID
) -> tuple[Any, bool]:
    """Crea la persona si no existe. Devuelve (usuario, creado)."""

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
        password = configured_secret(person.password_env)
        reset_credentials = os.environ.get(
            "SEED_POS_RESET_DEMO_CREDENTIALS", ""
        ).strip().casefold() in {"1", "true", "yes", "on"}
        if password and reset_credentials:
            user.password_hash = hash_password(password)
        return user, False
    role = await session.scalar(
        select(Role).where(Role.name == person.role, Role.deleted_at.is_(None))
    )
    if role is None:
        raise RuntimeError(f"Falta el rol {person.role}: aplique las migraciones del POS.")
    password = configured_secret(person.password_env) or secrets.token_urlsafe(48)
    user = User(
        username=person.username,
        email=f"{person.username}@grupo-lorena.example",
        password_hash=hash_password(password),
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
    employee = await session.scalar(
        select(Employee).where(
            Employee.company_id == COMPANY_ID, Employee.employee_code == person.employee_code
        )
    )
    if employee is None:
        employee = Employee(
            company_id=COMPANY_ID,
            user_id=user.id,
            employee_code=person.employee_code,
            first_name=person.first_name,
            last_name=person.last_name,
            position=person.position,
            hire_date=today,
            status="activo",
        )
        session.add(employee)
        await session.flush()
        session.add(
            EmployeeBranchAssignment(
                employee_id=employee.id,
                branch_id=branch_id,
                is_primary=True,
                assigned_from=today,
                position=person.position,
                is_active=True,
            )
        )
    elif employee.user_id is None:
        employee.user_id = user.id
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
            metadata_={"source": "seed_grupo_lorena_pos"},
        )
    )
    await session.flush()
    return user, True


async def _set_pin(runtime: Any, user: Any) -> bool:
    """PIN del supervisor con la misma API que usa él (pide su contraseña)."""

    from app.infrastructure.repositories.token_service import JwtTokenService

    password = configured_secret(SUPERVISOR.password_env)
    pin = configured_secret("SEED_POS_SUPERVISOR_PIN")
    if password is None or pin is None:
        return False
    pin_exists = bool(
        await runtime.rows("SELECT 1 FROM pos_supervisor_pins WHERE user_id = :u", u=user.id)
    )
    reset_credentials = os.environ.get(
        "SEED_POS_RESET_DEMO_CREDENTIALS", ""
    ).strip().casefold() in {"1", "true", "yes", "on"}
    if pin_exists and not reset_credentials:
        return False
    token = JwtTokenService().issue_access_token(
        user_id=user.id, username=user.username, is_superuser=False
    )
    response = await runtime.client.put(
        "/api/v1/pos/me/pin",
        json={"password": password, "pin": pin},
        headers={"Authorization": f"Bearer {token}", "X-Company-ID": str(COMPANY_ID)},
    )
    if response.status_code != 204:
        raise RuntimeError(f"No se pudo definir el PIN del supervisor: {response.text[:300]}")
    return True


async def _register(runtime: Any, branch_id: UUID) -> None:
    if await runtime.rows(
        "SELECT 1 FROM pos_registers WHERE company_id = :c AND branch_id = :b",
        c=COMPANY_ID,
        b=branch_id,
    ):
        return
    points = await runtime.rows(
        "SELECT p.id FROM fiscal_points_of_sale p JOIN fiscal_establishments e "
        "ON e.id = p.establishment_id WHERE p.company_id = :c AND e.branch_id = :b AND p.is_active "
        "AND NOT EXISTS (SELECT 1 FROM pos_registers r WHERE r.point_of_sale_id = p.id) "
        "ORDER BY p.code",
        c=COMPANY_ID,
        b=branch_id,
    )
    if not points:
        raise RuntimeError("La tienda no tiene un punto de venta fiscal libre para la caja.")
    await runtime.call(
        "POST",
        "/pos/registers",
        json={
            "point_of_sale_id": str(points[0].id),
            "code": REGISTER_CODE,
            "name": "Caja de mostrador",
            "opening_float": "50.00",
            "cash_out_approval_threshold": "20.00",
            "cash_drawer_limit": "300.00",
        },
    )
    runtime.report.add("registers")


async def _showcase(runtime: Any, branch_id: UUID, warehouse_id: UUID) -> None:
    if await runtime.rows(
        "SELECT 1 FROM pos_showcases WHERE company_id = :c AND branch_id = :b",
        c=COMPANY_ID,
        b=branch_id,
    ):
        return
    await runtime.call(
        "POST",
        "/pos/showcases",
        json={"branch_id": str(branch_id), "warehouse_id": str(warehouse_id)},
    )
    runtime.report.add("showcases")


async def _daily_production(runtime: Any, branch_id: UUID, warehouse_id: UUID, today: date) -> None:
    from seed.grupo_lorena_bakery import OPENING_DRINKS, produce

    released = await produce(
        runtime,
        warehouse_id=warehouse_id,
        boxes=DAILY_BOXES,
        key=f"GLPOS-PROD-{today:%Y%m%d}",
        day=today,
    )
    released += await produce(
        runtime,
        warehouse_id=warehouse_id,
        boxes=DRINK_BOXES,
        key="GLPOS-BEB-INICIAL",
        day=today,
        purpose=OPENING_DRINKS,
    )
    still_closed = [
        str(unit_id)
        for _, unit_id in released
        if await runtime.rows(
            "SELECT 1 FROM inventory_handling_units WHERE id = :id AND opened_at IS NULL "
            "AND stock_status = 'available' AND closed_at IS NULL",
            id=unit_id,
        )
    ]
    if still_closed:
        await runtime.call(
            "POST",
            f"/pos/showcases/{branch_id}/open",
            json={
                "handling_unit_ids": still_closed,
                "idempotency_key": f"glpos-open-{today:%Y%m%d}",
            },
        )
        runtime.report.add("showcase_units", len(still_closed))


async def seed() -> bool:
    if production():
        raise RuntimeError("La caja de demostración nunca se siembra en producción.")
    from app.infrastructure.db.session import session_scope

    from seed.seed_grupo_lorena_sales import Report, inprocess_runtime

    report = Report()
    today = datetime.now(TZ).date()
    async with inprocess_runtime(report) as runtime:
        [store] = await runtime.rows(
            "SELECT id FROM branches WHERE company_id = :c AND code = :code",
            c=COMPANY_ID,
            code=BRANCH_CODE,
        )
        [warehouse] = await runtime.rows(
            "SELECT id FROM warehouses WHERE company_id = :c AND code = :code",
            c=COMPANY_ID,
            code=WAREHOUSE_CODE,
        )
        async with session_scope() as session:
            await _person(session, CASHIER, store.id, runtime.actor_id)
            supervisor, _ = await _person(session, SUPERVISOR, store.id, runtime.actor_id)
        if await _set_pin(runtime, supervisor):
            report.add("supervisor_pin")
        await _register(runtime, store.id)
        await _showcase(runtime, store.id, warehouse.id)
        await _daily_production(runtime, store.id, warehouse.id, today)
    print(f"[seed] Caja de demostración: {dict(report.created)}")
    return True


def main() -> None:
    asyncio.run(seed())


if __name__ == "__main__":
    main()

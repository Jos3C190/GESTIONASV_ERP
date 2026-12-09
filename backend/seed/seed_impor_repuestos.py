"""Semilla de demostración de Impor Repuestos (repuestos automotrices, Oriente de El Salvador).

Empresa nueva para la demostración del 09/12/2026, independiente de Grupo Lorena (que no cambia).
Cada paso tiene su marca ``seed.impor_repuestos.<paso>`` en ``app_meta`` y solo crea lo que falta:

1. ``organization``: empresa con logo, casa matriz en Santa Rosa de Lima y sucursales en Usulután,
   San Miguel y La Unión, departamentos, personal con usuarios y roles, bodega central y bodegas
   de tienda con sus ubicaciones.
2. ``commercial``: catálogo de repuestos con marcas reales y fotos, proveedores con NIT y NRC,
   emisor de DTE simulado, clientes, listas de precios y topes de descuento.
3. ``purchases``: compras de punta a punta (``seed_impor_repuestos_operations``).
4. ``sales``: un mes de ventas con DTE simulado, cobros y crédito (``seed_impor_repuestos_sales``).
5. ``pos``: caja de Santa Rosa de Lima con cajero, supervisor, vitrina y ventas del día.
6. ``fleet``: vehículos de reparto con conductor, combustible y mantenimiento.
   ``fleet_documents``: tarjeta, póliza y revisión técnica de cada vehículo y licencia de cada
   conductor (imágenes de demostración por el almacenamiento y el antivirus): quedan aptos.
7. ``extras``: tipos de gasto, aviso de privacidad, cotizaciones de venta, promociones y devoluciones
   (``seed_impor_repuestos_extras``).

Al final, sin marca, ``access`` (``seed_impor_repuestos_access``) pone las claves del personal y el PIN
del supervisor desde ``SEED_IMPOR_CREDENTIALS_FILE`` (JSON fuera del repositorio); sin ese archivo
todos quedan con una clave aleatoria que el administrador restablece desde Usuarios.

Solo corre con ``SEED_DEMO_IMPOR=true`` y nunca en producción. Ejecutar dentro del contenedor del
backend: ``python -m seed.seed_impor_repuestos [paso ...]``.
"""

from __future__ import annotations

import asyncio
import os
import secrets
from collections.abc import Awaitable, Callable
from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from seed.impor_repuestos_data import (
    ACCOUNTING_ROLE,
    BRANCHES,
    CATEGORIES,
    CENTRAL_WAREHOUSE,
    COMMERCIAL_NAME,
    COMPANY_EMAIL,
    COMPANY_ID,
    COMPANY_NAME,
    COMPANY_NIT,
    COMPANY_NRC,
    COMPANY_PHONE,
    CUSTOMERS,
    DEPARTMENTS,
    DESCRIPTION,
    EMAIL_DOMAIN,
    EMPLOYEES,
    FLEET_SUPPLIERS,
    HQ,
    LOGO_URL,
    PARTS,
    SALES_ROLE,
    SLOGAN,
    SUPPLIERS,
    BranchSeed,
    store_warehouse,
    wholesale_price,
)

SOURCE = "seed_impor_repuestos"
MARKER_PREFIX = "seed.impor_repuestos"
_TRUTHY = frozenset({"1", "true", "yes", "on"})


def _flag(name: str) -> bool:
    return os.environ.get(name, "").strip().casefold() in _TRUTHY


def production() -> bool:
    return os.environ.get("ENVIRONMENT", "development").strip().casefold() == "production"


def enabled() -> bool:
    """La demostración de Impor Repuestos es opcional y nunca se siembra en producción."""
    return _flag("SEED_DEMO_IMPOR") and not production()


def _schedule(branch: BranchSeed) -> list[dict[str, str | None]]:
    days: list[dict[str, str | None]] = [
        {"day": day, "open": branch.opening, "close": branch.closing}
        for day in ("Lunes", "Martes", "Miércoles", "Jueves", "Viernes")
    ]
    days.append({"day": "Sábado", "open": branch.opening, "close": branch.saturday_closing})
    days.append({"day": "Domingo", "open": None, "close": None})
    return days


async def _audit(
    session: AsyncSession,
    actor_id: UUID,
    resource_type: str,
    resource_id: Any,
    after: dict[str, Any],
    branch_id: UUID | None = None,
) -> None:
    from app.infrastructure.models.audit import AuditLog

    session.add(
        AuditLog(
            user_id=actor_id,
            company_id=COMPANY_ID,
            branch_id=branch_id,
            action="CREATE",
            resource_type=resource_type,
            resource_id=str(resource_id),
            after_state=after,
            status="success",
            metadata_={"source": SOURCE},
        )
    )


async def _superadmin_id(session: AsyncSession) -> UUID:
    from app.infrastructure.models.user import User

    from seed.seed_grupo_lorena import SUPER_ADMIN_USERNAME

    actor = await session.scalar(
        select(User.id).where(
            func.lower(User.username) == SUPER_ADMIN_USERNAME.casefold(),
            User.deleted_at.is_(None),
        )
    )
    if actor is None:
        raise RuntimeError("Falta el superadministrador: ejecute primero la semilla base.")
    return actor


# ===================================================================================== organización


async def _geography(session: AsyncSession) -> dict[str, tuple[Any, Any]]:
    from app.infrastructure.models.organization import District, Municipality

    rows = (
        await session.execute(
            select(District, Municipality)
            .join(Municipality, Municipality.id == District.municipality_id)
            .where(District.name.in_({branch.district for branch in BRANCHES}))
        )
    ).all()
    geography = {district.name: (district, municipality) for district, municipality in rows}
    missing = {branch.district for branch in BRANCHES} - geography.keys()
    if missing:
        raise RuntimeError(f"Faltan distritos oficiales: {sorted(missing)}")
    return geography


async def _company(session: AsyncSession, actor_id: UUID, geography: dict[str, Any]) -> Any:
    from app.infrastructure.document_categories import ensure_default_document_categories
    from app.infrastructure.media_assets import attach_media_by_url
    from app.infrastructure.models.organization import Company

    company = await session.get(Company, COMPANY_ID)
    if company is not None:
        return company
    district, municipality = geography["Santa Rosa de Lima"]
    company = Company(
        id=COMPANY_ID,
        nit=COMPANY_NIT,
        nrc=COMPANY_NRC,
        name=COMPANY_NAME,
        commercial_name=COMMERCIAL_NAME,
        commercial_line_1="Venta de repuestos automotrices",
        commercial_line_2="Lubricantes, llantas y baterías",
        commercial_line_3=SLOGAN,
        address=next(branch.address for branch in BRANCHES if branch.code == HQ),
        department_id=municipality.department_id,
        municipality_id=municipality.id,
        district_id=district.id,
        phone=COMPANY_PHONE,
        email=COMPANY_EMAIL,
        web_site=None,
        logo=LOGO_URL,
        description=DESCRIPTION,
        is_active=True,
    )
    session.add(company)
    await session.flush()
    await ensure_default_document_categories(session, COMPANY_ID, actor_id)
    await attach_media_by_url(
        session,
        secure_url=LOGO_URL,
        company_id=COMPANY_ID,
        owner_type="company",
        owner_id=COMPANY_ID,
        replace_single=True,
    )
    await _audit(session, actor_id, "companies", COMPANY_ID, {"name": COMPANY_NAME})
    return company


async def _roles(session: AsyncSession, actor_id: UUID) -> dict[str, Any]:
    """Roles propios de la empresa con los mismos permisos que la plantilla de la demostración."""
    from app.application.rbac.catalogue import BASE_ROLES
    from app.infrastructure.models.rbac import Permission, Role, RolePermission

    from seed.grupo_lorena_operations_data import ROLES as PURCHASING_ROLES
    from seed.seed_grupo_lorena import ROLE_PERMISSIONS

    permissions = {
        row.code.casefold(): row
        for row in await session.scalars(select(Permission).where(Permission.deleted_at.is_(None)))
    }
    specs: dict[str, tuple[str, tuple[str, ...]]] = {
        name: (description, codes)
        for name, description, is_system, codes in BASE_ROLES
        if not is_system
    }
    specs |= dict(ROLE_PERMISSIONS)
    specs |= dict(PURCHASING_ROLES)
    specs[SALES_ROLE[0]] = (SALES_ROLE[1], SALES_ROLE[2])
    specs[ACCOUNTING_ROLE[0]] = (ACCOUNTING_ROLE[1], ACCOUNTING_ROLE[2])
    roles: dict[str, Any] = {}
    for name, (description, codes) in specs.items():
        role = await session.scalar(
            select(Role).where(
                Role.company_id == COMPANY_ID,
                func.lower(Role.name) == name.casefold(),
                Role.deleted_at.is_(None),
            )
        )
        if role is None:
            role = Role(name=name, description=description, is_system=False, company_id=COMPANY_ID)
            session.add(role)
            await session.flush()
            for code in dict.fromkeys(codes):
                permission = permissions.get(code.casefold())
                if permission is None:
                    raise RuntimeError(f"No existe el permiso {code} del rol {name}.")
                session.add(RolePermission(role_id=role.id, permission_id=permission.id))
            await _audit(session, actor_id, "roles", role.id, {"name": name})
        roles[name] = role
    for name in ("SUPER_ADMIN", "CAJERO", "SUPERVISOR_TIENDA"):
        system = await session.scalar(
            select(Role).where(
                Role.name == name, Role.company_id.is_(None), Role.deleted_at.is_(None)
            )
        )
        if system is None:
            raise RuntimeError(f"Falta el rol de sistema {name}: aplique las migraciones.")
        roles[name] = system
    await session.flush()
    return roles


async def _departments(session: AsyncSession, actor_id: UUID) -> dict[str, Any]:
    from app.infrastructure.models.employee import Department

    departments: dict[str, Any] = {}
    for name, _parent, description in DEPARTMENTS:
        department = await session.scalar(
            select(Department).where(
                Department.company_id == COMPANY_ID,
                func.lower(Department.name) == name.casefold(),
                Department.deleted_at.is_(None),
            )
        )
        if department is None:
            department = Department(company_id=COMPANY_ID, name=name, description=description)
            session.add(department)
            await session.flush()
            await _audit(session, actor_id, "departments", department.id, {"name": name})
        departments[name] = department
    for name, parent, _description in DEPARTMENTS:
        if parent and departments[name].parent_department_id is None:
            departments[name].parent_department_id = departments[parent].id
    return departments


async def _branches(
    session: AsyncSession, actor_id: UUID, geography: dict[str, Any]
) -> dict[str, Any]:
    from app.infrastructure.models.organization import Branch

    branches: dict[str, Any] = {}
    for seed in BRANCHES:
        branch = await session.scalar(
            select(Branch).where(
                Branch.company_id == COMPANY_ID,
                func.lower(Branch.code) == seed.code.casefold(),
                Branch.deleted_at.is_(None),
            )
        )
        if branch is None:
            district, municipality = geography[seed.district]
            branch = Branch(
                company_id=COMPANY_ID,
                code=seed.code,
                name=seed.name,
                address=seed.address,
                department_id=municipality.department_id,
                municipality_id=municipality.id,
                district_id=district.id,
                phone=seed.phone,
                latitude=seed.latitude,
                longitude=seed.longitude,
                operational_status="active",
                description=(
                    "Casa matriz: tienda principal, bodega central, compras e importaciones."
                    if seed.is_headquarters
                    else "Tienda de repuestos automotrices con mostrador y bodega."
                ),
                schedule=_schedule(seed),
                zone="Zona oriental",
                services=[
                    "Venta de repuestos",
                    "Asesoría técnica",
                    "Pedidos por encargo",
                    "Entrega a talleres",
                ],
                facilities=["Mostrador", "Exhibición de llantas", "Bodega de tienda", "Parqueo"],
                accessibility=["Acceso a nivel"],
                property_type="propio" if seed.is_headquarters else "alquilado",
                building_condition="bueno",
                internet_type="fibra",
                water_source="red_publica",
                ac_system="mini_split",
                lighting="led",
                access_control="sin_control",
                fire_system=["Extintores", "Señalización de evacuación"],
                has_alarm=True,
                floor_material="concreto",
                exterior_material="mixta",
                parking=12 if seed.is_headquarters else 4,
                is_active=True,
                is_headquarters=seed.is_headquarters,
            )
            session.add(branch)
            await session.flush()
            await _audit(
                session,
                actor_id,
                "branches",
                branch.id,
                {"code": seed.code, "name": seed.name},
                branch.id,
            )
        branches[seed.code] = branch
    return branches


def _warehouse_values(index: int, central: bool) -> dict[str, Any]:
    from seed.seed_grupo_lorena import _store_warehouse_configuration

    values = _store_warehouse_configuration(index)
    values |= {
        "temperature_range": "20 °C a 32 °C",
        "humidity_range": "40 % a 75 %",
        "cooling": "ventilacion_natural",
    }
    if central:
        values |= {
            "area": 650,
            "height": 6,
            "shelves_total": 60,
            "certified_max_weight_kg": 120_000,
            "operational_max_weight_kg": 100_000,
            "certified_usable_volume_m3": 2_400,
            "operational_usable_volume_m3": 2_000,
            "cameras": 6,
        }
    return values


#: Ubicaciones de cada bodega: recepción, estantes de almacenamiento y despacho.
STORE_SHELVES = 6
CENTRAL_SHELVES = 16


def _location_specs(central: bool) -> list[tuple[str, str, str, bool, str]]:
    """(código, pasillo, tipo, almacenable, nota)."""
    shelves = CENTRAL_SHELVES if central else STORE_SHELVES
    specs = [("REC-01", "REC", "receiving", False, "Andén de recepción")]
    specs += [
        (f"EST-{number:02d}", "EST", "standard", True, f"Estante {number} de repuestos")
        for number in range(1, shelves + 1)
    ]
    specs.append(("DES-01", "DES", "packing", False, "Área de despacho"))
    return specs


async def _warehouses(
    session: AsyncSession,
    actor_id: UUID,
    branches: dict[str, Any],
    managers: dict[str, Any],
) -> dict[str, Any]:
    from app.infrastructure.models.organization import Location, Warehouse, WarehouseCategory

    categories: dict[str, Any] = {}
    for name, description in (
        ("Bodega central", "Recibe compras e importaciones y abastece a las tiendas."),
        ("Bodega de tienda", "Repuestos para la venta diaria en mostrador."),
    ):
        category = await session.scalar(
            select(WarehouseCategory).where(
                WarehouseCategory.company_id == COMPANY_ID, WarehouseCategory.name == name
            )
        )
        if category is None:
            category = WarehouseCategory(company_id=COMPANY_ID, name=name, description=description)
            session.add(category)
            await session.flush()
        categories[name] = category

    plan: list[tuple[str, str, str, bool, str]] = [
        (CENTRAL_WAREHOUSE, HQ, "Bodega Central Santa Rosa de Lima", True, "Bodega central"),
    ]
    plan += [
        (
            store_warehouse(seed.code),
            seed.code,
            f"Bodega de tienda {seed.district}",
            False,
            "Bodega de tienda",
        )
        for seed in BRANCHES
    ]
    warehouses: dict[str, Any] = {}
    for index, (code, branch_code, name, central, category_name) in enumerate(plan):
        branch = branches[branch_code]
        warehouse = await session.scalar(
            select(Warehouse).where(Warehouse.company_id == COMPANY_ID, Warehouse.code == code)
        )
        if warehouse is None:
            warehouse = Warehouse(
                company_id=COMPANY_ID,
                branch_id=branch.id,
                code=code,
                name=name,
                warehouse_category_id=categories[category_name].id,
                is_central=central,
                is_active=True,
                physical_location=(
                    "Nave posterior de la casa matriz" if central else "Área posterior de la tienda"
                ),
                description=(
                    "Centro de distribución: recibe compras e importaciones y abastece tiendas."
                    if central
                    else "Repuestos de alta rotación para el mostrador y la vitrina."
                ),
                manager_employee_id=managers[branch_code].id,
            )
            for attribute, value in _warehouse_values(index, central).items():
                setattr(warehouse, attribute, value)
            session.add(warehouse)
            await session.flush()
            await _audit(session, actor_id, "warehouses", warehouse.id, {"code": code}, branch.id)
        warehouses[code] = warehouse
        existing = set(
            await session.scalars(
                select(Location.code).where(Location.warehouse_id == warehouse.id)
            )
        )
        for position, (loc_code, aisle, kind, eligible, note) in enumerate(
            _location_specs(central), start=1
        ):
            if loc_code in existing:
                continue
            location = Location(
                warehouse_id=warehouse.id,
                code=loc_code,
                aisle=aisle,
                rack="R01",
                level="N01",
                position=f"P{position:02d}",
                location_type=kind,
                storage_eligible=eligible,
                certified_max_weight_kg=6_000 if eligible else None,
                operational_max_weight_kg=5_000 if eligible else None,
                certified_usable_volume_m3=40 if eligible else None,
                operational_usable_volume_m3=32 if eligible else None,
                capacity_profile="general_mixed" if eligible else "transit",
                capacity_enforcement_mode="enforce" if eligible else "disabled",
                notes=note,
                is_active=True,
            )
            session.add(location)
    await session.flush()
    return warehouses


async def _people(  # noqa: C901 - orquestación explícita por persona
    session: AsyncSession,
    actor_id: UUID,
    branches: dict[str, Any],
    departments: dict[str, Any],
    roles: dict[str, Any],
) -> dict[str, Any]:
    from app.core.security import hash_password
    from app.infrastructure.models.employee import (
        DepartmentBranchAssignment,
        Employee,
        EmployeeBranchAssignment,
    )
    from app.infrastructure.models.organization import UserBranch, UserCompany
    from app.infrastructure.models.rbac import UserRole
    from app.infrastructure.models.user import User

    unusable = hash_password(secrets.token_urlsafe(48))
    employees: dict[str, Any] = {}
    for number, seed in enumerate(EMPLOYEES):
        branch = branches[seed.branch]
        employee = await session.scalar(
            select(Employee).where(
                Employee.company_id == COMPANY_ID, Employee.employee_code == seed.code
            )
        )
        if employee is None:
            hired = date(2019 + number % 6, number % 12 + 1, 1 + number % 27)
            employee = Employee(
                company_id=COMPANY_ID,
                employee_code=seed.code,
                first_name=seed.first,
                last_name=seed.last,
                department_id=departments[seed.department].id,
                position=seed.position,
                hire_date=hired,
                status="activo",
            )
            session.add(employee)
            await session.flush()
            session.add(
                EmployeeBranchAssignment(
                    employee_id=employee.id,
                    branch_id=branch.id,
                    is_primary=True,
                    assigned_from=hired,
                    position=seed.position,
                    shift="mañana",
                    is_active=True,
                )
            )
            await _audit(
                session,
                actor_id,
                "employees",
                employee.id,
                {"employee_code": seed.code, "name": f"{seed.first} {seed.last}"},
                branch.id,
            )
        employees[seed.code] = employee
        if seed.username is None or employee.user_id is not None:
            continue
        user = await session.scalar(select(User).where(User.username == seed.username))
        if user is None:
            user = User(
                username=seed.username,
                email=f"{seed.username}@{EMAIL_DOMAIN}",
                password_hash=unusable,
                is_active=True,
                is_superuser=False,
            )
            session.add(user)
            await session.flush()
            await _audit(
                session,
                actor_id,
                "users",
                user.id,
                {"username": seed.username, "password_reset_required": True},
                branch.id,
            )
        employee.user_id = user.id
        session.add(
            UserCompany(
                user_id=user.id,
                company_id=COMPANY_ID,
                is_default=True,
                access_all_branches=seed.all_branches,
                last_branch_id=branch.id,
            )
        )
        await session.flush()
        session.add(
            UserRole(
                user_id=user.id,
                company_id=COMPANY_ID,
                role_id=roles[str(seed.role)].id,
                assigned_by=actor_id,
            )
        )
        if not seed.all_branches:
            session.add(
                UserBranch(
                    user_id=user.id,
                    company_id=COMPANY_ID,
                    branch_id=branch.id,
                    assigned_by=actor_id,
                    is_default=True,
                    is_active=True,
                )
            )
    await session.flush()

    managers = {
        seed.branch: employees[seed.code]
        for seed in EMPLOYEES
        if seed.position == "Gerente de Sucursal"
    }
    for code, manager in managers.items():
        branch = branches[code]
        if branch.manager_employee_id is None:
            branch.manager_employee_id = manager.id
        for name in ("Ventas y Mostrador", "Bodega y Logística"):
            opening = await session.scalar(
                select(DepartmentBranchAssignment).where(
                    DepartmentBranchAssignment.department_id == departments[name].id,
                    DepartmentBranchAssignment.branch_id == branch.id,
                )
            )
            if opening is None:
                session.add(
                    DepartmentBranchAssignment(
                        department_id=departments[name].id,
                        branch_id=branch.id,
                        manager_employee_id=manager.id,
                        is_active=True,
                    )
                )
    hq_branch = branches[HQ]
    for name in (
        "Gerencia General",
        "Compras e Importaciones",
        "Finanzas y Contabilidad",
        "Talento Humano",
        "Tecnología",
    ):
        opening = await session.scalar(
            select(DepartmentBranchAssignment).where(
                DepartmentBranchAssignment.department_id == departments[name].id,
                DepartmentBranchAssignment.branch_id == hq_branch.id,
            )
        )
        if opening is None:
            session.add(
                DepartmentBranchAssignment(
                    department_id=departments[name].id, branch_id=hq_branch.id, is_active=True
                )
            )
    await session.flush()
    return employees


async def _superadmin_membership(
    session: AsyncSession, actor_id: UUID, hq_branch: Any, roles: dict[str, Any]
) -> None:
    from app.infrastructure.models.organization import UserCompany
    from app.infrastructure.models.rbac import UserRole

    if await session.get(UserCompany, (actor_id, COMPANY_ID)) is None:
        session.add(
            UserCompany(
                user_id=actor_id,
                company_id=COMPANY_ID,
                is_default=False,
                access_all_branches=True,
                last_branch_id=hq_branch.id,
            )
        )
        await session.flush()
    role = roles["SUPER_ADMIN"]
    if await session.get(UserRole, (actor_id, COMPANY_ID, role.id)) is None:
        session.add(
            UserRole(user_id=actor_id, company_id=COMPANY_ID, role_id=role.id, assigned_by=actor_id)
        )


async def seed_organization() -> bool:
    from app.infrastructure.db.session import session_scope

    async with session_scope() as session:
        actor_id = await _superadmin_id(session)
        geography = await _geography(session)
        await _company(session, actor_id, geography)
        roles = await _roles(session, actor_id)
        departments = await _departments(session, actor_id)
        branches = await _branches(session, actor_id, geography)
        await _superadmin_membership(session, actor_id, branches[HQ], roles)
        employees = await _people(session, actor_id, branches, departments, roles)
        managers = {
            seed.branch: employees[seed.code]
            for seed in EMPLOYEES
            if seed.position == "Gerente de Sucursal"
        }
        managers[HQ] = employees[
            "IR-0005"
        ]  # el jefe de bodega central lleva las bodegas de la matriz
        await _warehouses(session, actor_id, branches, managers)
    return True


# ======================================================================================= comercial


async def _catalog(runtime: Any) -> dict[str, int]:
    """Categorías, marcas y repuestos por la API (con su bitácora). Devuelve SKU → id."""
    from seed.seed_impor_repuestos_photos import cover

    existing = {
        row.sku: row.id_product
        for row in await runtime.rows(
            "SELECT sku, id_product FROM products WHERE company_id = :c AND deleted_at IS NULL",
            c=COMPANY_ID,
        )
    }
    categories = {
        row.name: row.id_category
        for row in await runtime.rows(
            "SELECT name, id_category FROM categories WHERE company_id = :c AND deleted_at IS NULL",
            c=COMPANY_ID,
        )
    }
    subcategories: dict[tuple[str, str], int] = {}
    for name, (description, children) in CATEGORIES.items():
        if name not in categories:
            created = await runtime.call(
                "POST", "/catalog/categories", json={"name": name, "description": description}
            )
            categories[name] = int(created["id_category"])
        found = {
            row.name: row.id_sub_category
            for row in await runtime.rows(
                "SELECT name, id_sub_category FROM sub_categories WHERE id_category = :id "
                "AND deleted_at IS NULL",
                id=categories[name],
            )
        }
        for child, child_description in children.items():
            if child not in found:
                created = await runtime.call(
                    "POST",
                    "/catalog/sub-categories",
                    json={
                        "id_category": categories[name],
                        "name": child,
                        "description": child_description,
                    },
                )
                found[child] = int(created["id_sub_category"])
            subcategories[(name, child)] = found[child]
    brands = {
        row.name: row.id
        for row in await runtime.rows(
            "SELECT name, id FROM product_brands WHERE company_id = :c", c=COMPANY_ID
        )
    }
    for brand in sorted({part.brand for part in PARTS}):
        if brand not in brands:
            code = brand.upper().replace(" ", "-").replace("Ó", "O")[:60]
            created = await runtime.call(
                "POST", "/catalog/brands", json={"code": code, "name": brand}
            )
            brands[brand] = created["id"]
    [unit] = await runtime.rows(
        "SELECT id_unit FROM units WHERE owner_company_id IS NULL AND code = 'UNIT'"
    )
    for part in PARTS:
        if part.sku in existing:
            continue
        images = [cover(part.name, part.image_url)] if part.image_url else None
        created = await runtime.call(
            "POST",
            "/catalog/products",
            json={
                "id_category": categories[part.category],
                "id_sub_category": subcategories[(part.category, part.subcategory)],
                "sku": part.sku,
                "name": part.name,
                "purchase_unit": unit.id_unit,
                "sale_unit": unit.id_unit,
                "original_code": part.original_code,
                "description": f"{part.name}. Aplica a: {part.fits}.",
                "sales_description": f"Marca {part.brand}. Aplica a: {part.fits}.",
                "presentation": "Unidad",
                "weight": str(part.weight_kg),
                "weight_unit": "kg",
                "keywords": list(part.keywords),
                "brand_id": str(brands[part.brand]),
                "storage_condition": "ambient",
                "keep_dry": True,
                "images": images,
            },
        )
        existing[part.sku] = int(created["id_product"])
        runtime.report.add("products")
    return existing


async def _inventory_items(runtime: Any, product_ids: dict[str, int]) -> None:
    [unit] = await runtime.rows(
        "SELECT id_unit FROM units WHERE owner_company_id IS NULL AND code = 'UNIT'"
    )
    have = {
        row.product_id
        for row in await runtime.rows(
            "SELECT product_id FROM inventory_items WHERE company_id = :c AND variant_id IS NULL",
            c=COMPANY_ID,
        )
    }
    for product_id in product_ids.values():
        if product_id in have:
            continue
        await runtime.call(
            "POST",
            "/inventory/items",
            json={"product_id": product_id, "base_unit_id": unit.id_unit},
        )
        runtime.report.add("inventory_items")


async def _valuation_opening(runtime: Any) -> None:
    overview = await runtime.call("GET", "/inventory/valuation")
    if overview.get("setting") is not None or overview.get("physical_stock"):
        return
    await runtime.call(
        "POST",
        "/inventory/valuation/opening",
        json={
            "currency": "USD",
            "reference": "Apertura de la valuación (empresa nueva, sin existencias)",
            "snapshot_fingerprint": overview["snapshot_fingerprint"],
            "approved": True,
            "lines": [],
        },
    )


async def _suppliers(session: AsyncSession) -> None:
    from app.infrastructure.models.catalog import CountryModel
    from app.infrastructure.models.supplier import SupplierModel
    from app.infrastructure.models.supplier_master_data import SupplierTaxIdentifierModel

    country = await session.scalar(
        select(CountryModel.id_country).where(func.upper(CountryModel.iso_code_2) == "SV")
    )
    for item in (*SUPPLIERS, *FLEET_SUPPLIERS):
        supplier = await session.scalar(
            select(SupplierModel).where(
                SupplierModel.company_id == COMPANY_ID, SupplierModel.code == item.code
            )
        )
        if supplier is not None:
            continue
        supplier = SupplierModel(
            company_id=COMPANY_ID,
            code=item.code,
            name=item.name,
            legal_name=item.legal_name,
            country_id=country,
            address=item.address,
            phone=item.phone,
            email=f"ventas@{item.code.lower()}.example",
            default_currency_code="USD",
            supplier_status="approved",
            external_reference="Proveedor de demostración",
        )
        session.add(supplier)
        await session.flush()
        for kind, value, primary in (("NIT", item.nit, True), ("NRC", item.nrc, False)):
            normalized = value.replace("-", "")
            session.add(
                SupplierTaxIdentifierModel(
                    supplier_id=supplier.id_supplier,
                    country_id=country,
                    identifier_type=kind,
                    value=normalized,
                    normalized_value=normalized,
                    is_primary=primary,
                )
            )


#: Actividades económicas del emisor (CAT-019) y su clasificación de renta (F-07).
RETAIL_ACTIVITY = "45301"  # Venta de partes, piezas y accesorios nuevos para vehículos
ENABLED_DOCUMENTS = ("01", "03", "04", "05", "06")


async def _fiscal(session: AsyncSession, actor_id: UUID) -> None:  # noqa: C901
    from app.application.fiscal import FiscalSettingsUseCases
    from app.domain.entities.fiscal import (
        EstablishmentType,
        OperatingMode,
        PersonType,
        TaxpayerCategory,
        establishment_code,
    )
    from app.domain.ports.fiscal_repository import ProfileValues
    from app.infrastructure.models.organization import Branch
    from app.infrastructure.repositories.fiscal_repository import SqlAlchemyFiscalRepository

    fiscal = FiscalSettingsUseCases(SqlAlchemyFiscalRepository(session))
    if not (await fiscal.get_profile(COMPANY_ID)).configured:
        await fiscal.update_profile(
            COMPANY_ID,
            ProfileValues(
                taxpayer_category=TaxpayerCategory.MEDIUM,
                person_type=PersonType.LEGAL,
                operating_mode=OperatingMode.SIMULATED,
                dte_email=COMPANY_EMAIL,
                dte_phone=COMPANY_PHONE,
            ),
            actor_id,
        )
    activities = {a.code: a for a in await fiscal.list_activities(COMPANY_ID)}
    if RETAIL_ACTIVITY not in activities:
        activities[RETAIL_ACTIVITY] = await fiscal.add_activity(
            COMPANY_ID, RETAIL_ACTIVITY, is_primary=True, actor_id=actor_id
        )
    activity = activities[RETAIL_ACTIVITY]
    if getattr(activity, "renta_operation_type", None) is None:
        await fiscal.set_activity_renta(COMPANY_ID, activity.id, 1, 3)

    branches = {
        branch.code: branch
        for branch in (
            await session.scalars(
                select(Branch).where(Branch.company_id == COMPANY_ID, Branch.deleted_at.is_(None))
            )
        ).all()
    }
    existing = {e.branch_id: e for e in await fiscal.list_establishments(COMPANY_ID)}
    position = 0
    for seed in BRANCHES:
        branch = branches[seed.code]
        if seed.is_headquarters:
            kind, code = EstablishmentType.HEADQUARTERS, "M001"
        else:
            position += 1
            kind = EstablishmentType.BRANCH
            code = establishment_code(EstablishmentType.BRANCH, position)
        establishment = existing.get(branch.id) or await fiscal.create_establishment(
            COMPANY_ID,
            branch_id=branch.id,
            establishment_type=kind,
            code=code,
            activity_id=activity.id,
            actor_id=actor_id,
        )
        points = {p.code for p in establishment.points_of_sale}
        wanted = [("P001", "Mostrador")]
        if seed.is_headquarters:
            wanted.append(("P002", "Caja rápida"))
        for point_code, name in wanted:
            if point_code not in points:
                await fiscal.create_point_of_sale(
                    COMPANY_ID, establishment.id, code=point_code, name=name, actor_id=actor_id
                )
    saved = {d.document_type: d for d in await fiscal.list_document_types(COMPANY_ID)}
    for document_type in ENABLED_DOCUMENTS:
        if not saved[document_type].is_enabled:
            await fiscal.update_document_type(
                COMPANY_ID,
                document_type,
                is_enabled=True,
                certification_status=saved[document_type].certification_status,
                notes=None,
                actor_id=actor_id,
            )


async def _customers(session: AsyncSession, actor_id: UUID) -> None:
    from app.application.customers import CustomerUseCases
    from app.domain.entities.customer import (
        CustomerDraft,
        CustomerType,
        Geography,
        IdentityDocument,
    )
    from app.domain.entities.fiscal import PersonType, TaxpayerCategory
    from app.infrastructure.models.organization import Branch, District, Municipality
    from app.infrastructure.models.sales import SalesCustomerModel
    from app.infrastructure.repositories.customer_repository import SqlAlchemyCustomerRepository

    customers = CustomerUseCases(SqlAlchemyCustomerRepository(session))
    existing = set(
        await session.scalars(
            select(SalesCustomerModel.code).where(SalesCustomerModel.company_id == COMPANY_ID)
        )
    )
    for item in CUSTOMERS:
        if item.code in existing:
            continue
        district, municipality = (
            await session.execute(
                select(District, Municipality)
                .join(Municipality, Municipality.id == District.municipality_id)
                .where(District.name == item.district)
            )
        ).one()
        geography = Geography(municipality.department_id, municipality.id, district.id)
        if item.kind == "taxpayer":
            draft = CustomerDraft(
                customer_type=CustomerType.TAXPAYER,
                name=item.name,
                person_type=PersonType.LEGAL,
                taxpayer_category=TaxpayerCategory.OTHER,
                commercial_name=item.commercial_name,
                document_type=IdentityDocument.NIT,
                document_number=item.document,
                nrc=item.nrc,
                activity_code=item.activity,
                address_line=item.address,
                phone=item.phone,
                email=item.email,
                credit_days=item.credit_days,
                credit_limit=item.credit_limit,
                geography=geography,
            )
        else:
            draft = CustomerDraft(
                customer_type=CustomerType.FINAL_CONSUMER,
                name=item.name,
                document_type=IdentityDocument.DUI,
                document_number=item.document,
                phone=item.phone,
                email=item.email,
                geography=geography,
            )
        await customers.create_customer(COMPANY_ID, draft, actor_id, code=item.code)
    for branch_id in await session.scalars(
        select(Branch.id).where(Branch.company_id == COMPANY_ID, Branch.deleted_at.is_(None))
    ):
        await customers.generic_customer(COMPANY_ID, branch_id, actor_id)
    for item in CUSTOMERS:
        if item.discount:
            await session.execute(
                text(
                    "UPDATE sales_customers SET discount_percent = :d WHERE company_id = :c "
                    "AND code = :code AND discount_percent = 0"
                ),
                {"d": item.discount, "c": COMPANY_ID, "code": item.code},
            )


async def _prices(session: AsyncSession, actor_id: UUID) -> None:
    from app.application.price_lists import PriceListUseCases, today_in_el_salvador
    from app.application.sales_discounts import SalesDiscountUseCases
    from app.domain.entities.price_list import PriceKey, PriceListDraft
    from app.domain.entities.sales_margin import DiscountPolicy
    from app.infrastructure.repositories.price_list_repository import (
        SqlAlchemyPriceListRepository,
    )
    from app.infrastructure.repositories.sales_discount_repository import (
        SqlAlchemySalesDiscountRepository,
    )

    repo = SqlAlchemyPriceListRepository(session)
    prices = PriceListUseCases(repo)
    lists = {item.code: item for item in await prices.list_lists(COMPANY_ID)}
    drafts = (
        PriceListDraft(
            code="MOSTRADOR",
            name="Mostrador",
            description="Precios al público, con IVA incluido.",
            prices_include_vat=True,
            is_default=True,
            target_margin_percent=Decimal("35"),
        ),
        PriceListDraft(
            code="TALLERES",
            name="Talleres y flotas",
            description="Talleres, lubricentros y flotas con cuenta; precios sin IVA.",
            prices_include_vat=False,
            target_margin_percent=Decimal("22"),
        ),
    )
    for draft in drafts:
        if draft.code not in lists:
            lists[draft.code] = await prices.create_list(COMPANY_ID, draft, actor_id)
    by_sku = {part.sku: part for part in PARTS}
    today = today_in_el_salvador()
    for unit in await prices.sellable_units(COMPANY_ID, None):
        part = by_sku.get(unit.sku)
        if part is None or not unit.is_base:
            continue
        for code, price in (("MOSTRADOR", part.price), ("TALLERES", wholesale_price(part))):
            price_list = lists[code]
            key = PriceKey(unit.product_id, unit.variant_id, unit.unit_id, None)
            history = await prices.history(
                COMPANY_ID, price_list.id, unit.product_id, unit.variant_id, unit.unit_id
            )
            if any(entry.key == key for entry in history):
                continue
            await prices.set_price(COMPANY_ID, price_list.id, key, price, today, actor_id)
    # La demostración trae ventas desde el mes anterior: los precios rigen desde entonces
    # (el ERP no admite precios con fecha pasada; es un dato maestro de demostración).
    await session.execute(
        text(
            "UPDATE sales_price_list_items SET valid_from = :start "
            "WHERE company_id = :c AND valid_from = :today AND created_by = :actor"
        ),
        {"start": price_start(today), "c": COMPANY_ID, "today": today, "actor": actor_id},
    )
    await session.execute(
        text(
            "UPDATE sales_customers SET price_list_id = :l WHERE company_id = :c AND code = ANY(:codes) "
            "AND price_list_id IS NULL"
        ),
        {
            "l": lists["TALLERES"].id,
            "c": COMPANY_ID,
            "codes": [item.code for item in CUSTOMERS if item.wholesale],
        },
    )
    discounts = SalesDiscountUseCases(SqlAlchemySalesDiscountRepository(session), repo)
    policies = {
        "GERENTE DE SUCURSAL": DiscountPolicy(Decimal("10"), Decimal("5")),
        "VENDEDOR DE MOSTRADOR": DiscountPolicy(Decimal("5"), Decimal("3")),
        "CAJERO": DiscountPolicy(Decimal("3"), Decimal("0")),
        "SUPERVISOR_TIENDA": DiscountPolicy(Decimal("10"), Decimal("5")),
        "EMPLEADO": DiscountPolicy(Decimal("3"), Decimal("0")),
    }
    for role in await discounts.role_policies(COMPANY_ID):
        policy = policies.get(role.role_name)
        if policy is not None and role.policy is None:
            await discounts.save_policy(COMPANY_ID, role.role_id, policy, actor_id)


def price_start(today: date) -> date:
    """Primer día del mes anterior: desde ahí rigen los precios de la demostración."""
    return (today.replace(day=1) - timedelta(days=1)).replace(day=1)


async def seed_commercial() -> bool:
    from app.infrastructure.db.session import session_scope

    async with impor_runtime() as runtime:
        product_ids = await _catalog(runtime)
        await _inventory_items(runtime, product_ids)
        await _valuation_opening(runtime)
    async with session_scope() as session:
        actor_id = await _superadmin_id(session)
        await _suppliers(session)
        await _fiscal(session, actor_id)
        await _customers(session, actor_id)
    async with session_scope() as session:
        await _prices(session, actor_id)
    return True


# =========================================================================================== runtime


class ImporRuntime:
    """La API en proceso como el superadministrador, en el contexto de Impor Repuestos."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)

    async def call(self, method: str, path: str, **kwargs: Any) -> Any:
        headers = {"X-Company-ID": str(COMPANY_ID), **(kwargs.pop("headers", None) or {})}
        return await self._inner.call(method, path, headers=headers, **kwargs)


class _RuntimeContext:
    def __init__(self, report: Any = None) -> None:
        from seed.seed_grupo_lorena_sales import inprocess_runtime

        self._context = inprocess_runtime(report)

    async def __aenter__(self) -> Any:  # ImporRuntime: se usa como el Runtime de Lorena
        return ImporRuntime(await self._context.__aenter__())

    async def __aexit__(self, *exc: Any) -> Any:
        return await self._context.__aexit__(*exc)


def impor_runtime(report: Any = None) -> _RuntimeContext:
    return _RuntimeContext(report)


# ============================================================================================ pasos


async def _operations() -> bool:
    from seed.seed_impor_repuestos_operations import seed as seed_operations

    return await seed_operations()


async def _sales() -> bool:
    from seed.seed_impor_repuestos_sales import seed as seed_sales

    return await seed_sales()


async def _pos() -> bool:
    from seed.seed_impor_repuestos_pos import seed as seed_pos

    return await seed_pos()


async def _fleet_documents() -> bool:
    from seed.seed_impor_repuestos_fleet import seed_documents

    return await seed_documents()


async def _imports() -> bool:
    from seed.seed_impor_repuestos_imports import seed as imports

    return await imports()


async def _photos() -> bool:
    from seed.seed_impor_repuestos_photos import seed as photos

    return await photos()


async def _profiles() -> bool:
    from seed.seed_impor_repuestos_profiles import seed as profiles

    return await profiles()


async def _logistics() -> bool:
    from seed.seed_impor_repuestos_logistics import seed as logistics

    return await logistics()


async def _extras() -> bool:
    from seed.seed_impor_repuestos_extras import seed as seed_extras

    return await seed_extras()


async def _pos_history() -> bool:
    from seed.seed_impor_repuestos_pos_history import seed as seed_pos_history

    return await seed_pos_history()


async def _fleet() -> bool:
    from seed.seed_impor_repuestos_fleet import seed as seed_fleet

    return await seed_fleet()


STEPS: tuple[tuple[str, str, Callable[[], Awaitable[bool]]], ...] = (
    ("organization", "2026-12-08-v1", seed_organization),
    ("commercial", "2026-12-08-v1", seed_commercial),
    ("purchases", "2026-12-08-v1", _operations),
    ("sales", "2026-12-08-v1", _sales),
    ("pos", "2026-12-08-v1", _pos),
    ("fleet", "2026-12-08-v1", _fleet),
    ("fleet_documents", "2026-12-09-v1", _fleet_documents),
    ("extras", "2026-12-08-v1", _extras),
    ("imports", "2026-12-09-v1", _imports),
    ("logistics", "2026-12-09-v1", _logistics),
    ("profiles", "2026-12-09-v1", _profiles),
    ("photos", "2026-12-09-v1", _photos),
    ("pos_history", "2026-12-09-v1", _pos_history),
)


async def run(*, only: set[str] | None = None) -> list[str]:
    """Corre los pasos pendientes en orden. Devuelve los que quedaron sin terminar."""
    from app.infrastructure.db.session import session_scope

    pending: list[str] = []
    for name, version, step in STEPS:
        if only is not None and name not in only:
            continue
        key = f"{MARKER_PREFIX}.{name}"
        async with session_scope() as session:
            marker = await session.scalar(
                text("SELECT value FROM app_meta WHERE key = :k"), {"k": key}
            )
        if marker is not None:
            continue
        try:
            done = await step()
        except Exception as exc:  # se informa y se reintenta en la próxima corrida
            print(f"[seed] {key} falló ({type(exc).__name__}: {exc}); se reintenta después.")
            done = False
        if not done:
            pending.append(name)
            print(f"[seed] {key} incompleto; se reintenta en la próxima corrida.")
            break
        async with session_scope() as session:
            await session.execute(
                text(
                    "INSERT INTO app_meta (key, value, updated_at) VALUES (:k, :v, now()) "
                    "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now()"
                ),
                {"k": key, "v": version},
            )
        print(f"[seed] {key} completo ({version}).")
    if only is None or "access" in only:
        # Sin marca: se repite en cada corrida y solo cambia lo que no coincide con el archivo.
        from seed.seed_impor_repuestos_access import seed as seed_access

        try:
            await seed_access()
        except Exception as exc:  # los accesos nunca tumban la siembra
            print(f"[seed] Accesos de Impor Repuestos fallaron ({type(exc).__name__}: {exc}).")
    return pending


async def seed() -> bool:
    if production():
        raise RuntimeError("La demostración de Impor Repuestos nunca se siembra en producción.")
    return not await run()


def main() -> None:
    import sys

    from app.infrastructure.db.session import dispose_engine

    only = set(sys.argv[1:]) or None

    async def _main() -> None:
        try:
            await run(only=only)
        finally:
            await dispose_engine()

    asyncio.run(_main())


if __name__ == "__main__":
    main()

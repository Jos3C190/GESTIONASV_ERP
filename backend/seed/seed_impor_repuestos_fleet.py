"""Flota de reparto de Impor Repuestos (paso ``fleet`` de la demostración).

* Una pickup de reparto a talleres y un camión de abastecimiento en la casa matriz, y una motocicleta
  de entregas rápidas en San Miguel, cada uno con su conductor (empleado del personal) asignado.
  La asignación queda con la excepción de cumplimiento registrada, porque la demostración no sube
  licencias ni tarjetas de circulación.
* Cargas de combustible del mes anterior y de este mes en la gasolinera de la Ruta Militar, con su
  crédito fiscal (FOVIAL y COTRANS como no sujetos), y un mantenimiento preventivo terminado por
  vehículo en el taller, así que los costos de flota y el libro de compras tienen movimiento.

Los registros de combustible y taller pasan por la API con el reloj movido a su fecha.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select

from seed.impor_repuestos_data import COMPANY_ID, FLEET_SUPPLIERS, HQ, VEHICLES, VehicleSeed

TZ = ZoneInfo("America/El_Salvador")
CENT = Decimal("0.01")
LITERS_PER_GALLON = Decimal("3.785")
#: FOVIAL ($0.20) y COTRANS ($0.10) por galón: no forman parte de la base gravada.
CONTRIBUTIONS_PER_GALLON = Decimal("0.30")
SOURCE = "seed_impor_repuestos_fleet"


def fuel_fiscal(gallons: Decimal, price: Decimal) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    """Total, no sujeto (contribuciones), gravado y IVA de una carga de combustible."""
    total = (gallons * price).quantize(CENT, ROUND_HALF_UP)
    exempt = (gallons * CONTRIBUTIONS_PER_GALLON).quantize(CENT, ROUND_HALF_UP)
    taxed = ((total - exempt) / Decimal("1.13")).quantize(CENT, ROUND_HALF_UP)
    return total, exempt, taxed, total - exempt - taxed


def fuel_days(today: date, every: int) -> list[date]:
    """Días de carga desde el inicio del mes anterior hasta ayer, cada ``every`` días hábiles."""
    start = (today.replace(day=1) - timedelta(days=1)).replace(day=1) + timedelta(days=2)
    days = [
        d
        for d in (start + timedelta(days=n) for n in range((today - start).days))
        if d.weekday() != 6
    ]
    return days[::every]


async def _vehicles(session: Any, actor_id: Any) -> dict[str, tuple[Any, Any]]:
    """Vehículos, conductores y su asignación (solo lo que falta)."""
    from app.api.v1.routers.fleet import ensure_inventory_vehicle
    from app.infrastructure.models.audit import AuditLog
    from app.infrastructure.models.employee import Employee
    from app.infrastructure.models.fleet import (
        DriverModel,
        FleetVehicleModel,
        OdometerReadingModel,
        VehicleDriverAssignmentModel,
    )
    from app.infrastructure.models.organization import Branch

    pairs: dict[str, tuple[Any, Any]] = {}
    for seed in VEHICLES:
        branch = await session.scalar(
            select(Branch).where(Branch.company_id == COMPANY_ID, Branch.code == seed.branch)
        )
        vehicle = await session.scalar(
            select(FleetVehicleModel).where(
                FleetVehicleModel.company_id == COMPANY_ID, FleetVehicleModel.code == seed.code
            )
        )
        start_km = Decimal(seed.odometer_km - 3_000)
        if vehicle is None:
            vehicle = FleetVehicleModel(
                company_id=COMPANY_ID,
                branch_id=branch.id,
                code=seed.code,
                plate=seed.plate,
                kind=seed.kind,
                brand=seed.brand,
                model=seed.model,
                year=seed.year,
                color="Blanco" if seed.kind != "motorcycle" else "Rojo",
                capacity_kg=Decimal(seed.capacity_kg),
                fuel_type=seed.fuel_type,
                odometer_km=start_km,
                notes=seed.notes,
                status="active",
                created_by=actor_id,
                updated_by=actor_id,
            )
            vehicle.inventory_vehicle_id = await ensure_inventory_vehicle(
                session, vehicle, actor_id
            )
            session.add(vehicle)
            await session.flush()
            session.add(
                OdometerReadingModel(
                    company_id=COMPANY_ID,
                    vehicle_id=vehicle.id,
                    reading_km=start_km,
                    read_at=datetime.now(UTC) - timedelta(days=45),
                    source="manual",
                    notes="Lectura inicial al registrar el vehículo.",
                    recorded_by=actor_id,
                )
            )
            session.add(
                AuditLog(
                    user_id=actor_id,
                    company_id=COMPANY_ID,
                    branch_id=branch.id,
                    action="CREATE",
                    resource_type="fleet_vehicles",
                    resource_id=str(vehicle.id),
                    after_state={"code": seed.code, "plate": seed.plate, "kind": seed.kind},
                    status="success",
                    metadata_={"source": SOURCE},
                )
            )
        employee = await session.scalar(
            select(Employee).where(
                Employee.company_id == COMPANY_ID, Employee.employee_code == seed.driver_code
            )
        )
        driver = await session.scalar(
            select(DriverModel).where(
                DriverModel.company_id == COMPANY_ID,
                DriverModel.employee_id == employee.id,
                DriverModel.deleted_at.is_(None),
            )
        )
        if driver is None:
            driver = DriverModel(
                company_id=COMPANY_ID,
                employee_id=employee.id,
                branch_id=branch.id,
                license_class=seed.license_class,
                status="active",
                created_by=actor_id,
                updated_by=actor_id,
            )
            session.add(driver)
            await session.flush()
        busy = await session.scalar(
            select(func.count())
            .select_from(VehicleDriverAssignmentModel)
            .where(
                VehicleDriverAssignmentModel.ends_at.is_(None),
                (VehicleDriverAssignmentModel.vehicle_id == vehicle.id)
                | (VehicleDriverAssignmentModel.driver_id == driver.id),
            )
        )
        if not busy:
            link = VehicleDriverAssignmentModel(
                company_id=COMPANY_ID,
                vehicle_id=vehicle.id,
                driver_id=driver.id,
                starts_at=datetime.now(UTC) - timedelta(days=40),
                assigned_by=actor_id,
            )
            session.add(link)
            await session.flush()
            session.add(
                AuditLog(
                    user_id=actor_id,
                    company_id=COMPANY_ID,
                    branch_id=branch.id,
                    action="ASSIGN_DRIVER",
                    resource_type="fleet_vehicles",
                    resource_id=str(vehicle.id),
                    after_state={"driver_id": str(driver.id), "assignment_id": str(link.id)},
                    status="success",
                    metadata_={
                        "source": SOURCE,
                        "compliance_override": "Demostración: documentos pendientes de subir.",
                    },
                )
            )
        pairs[seed.code] = (vehicle, driver)
    await session.commit()
    return pairs


def _ccf(
    supplier: Any, issued: date, number: str, exempt: Decimal, taxed: Decimal, vat: Decimal
) -> dict[str, Any]:
    return {
        "issued_on": issued.isoformat(),
        "document_class": 1,
        "number": number,
        "supplier_name": supplier.legal_name,
        "supplier_id_type": "nrc",
        "supplier_id": supplier.nrc.replace("-", ""),
        "exempt": str(exempt),
        "taxed": str(taxed),
        "vat": str(vat),
    }


async def _fuel(
    runtime: Any, seed: VehicleSeed, vehicle_id: Any, driver_id: Any, today: date
) -> None:
    from seed.seed_grupo_lorena_sales import on_day

    if await runtime.rows("SELECT 1 FROM fleet_fuel_logs WHERE vehicle_id = :v", v=vehicle_id):
        return
    station = next(item for item in FLEET_SUPPLIERS if item.code == "FLOTA-IR-GAS")
    [supplier] = await runtime.rows(
        "SELECT id_supplier FROM suppliers WHERE company_id = :c AND code = :code",
        c=COMPANY_ID,
        code=station.code,
    )
    gallons, price, km = seed.fuel
    every = 3 if seed.kind == "motorcycle" else 4
    odometer = Decimal(seed.odometer_km - 3_000)
    for number, day in enumerate(fuel_days(today, every), start=1):
        odometer += km
        total, exempt, taxed, vat = fuel_fiscal(gallons, price)
        with on_day(day, time(7, 15)):
            await runtime.call(
                "POST",
                f"/fleet/vehicles/{vehicle_id}/fuel-logs",
                json={
                    "filled_at": datetime.combine(day, time(7, 15), tzinfo=TZ).isoformat(),
                    "liters": str((gallons * LITERS_PER_GALLON).quantize(Decimal("0.001"))),
                    "total_amount": str(total),
                    "odometer_km": str(odometer),
                    "full_tank": True,
                    "station": station.name,
                    "supplier_id": supplier.id_supplier,
                    "driver_id": str(driver_id),
                    "fiscal_document": _ccf(
                        station,
                        day,
                        f"CCF-GAS-{day:%m%d}{seed.code[-2:]}{number:02d}",
                        exempt,
                        taxed,
                        vat,
                    ),
                },
            )
        runtime.report.add("fuel_logs")


async def _maintenance(runtime: Any, seed: VehicleSeed, vehicle_id: Any, today: date) -> None:
    from seed.seed_grupo_lorena_sales import on_day

    if await runtime.rows(
        "SELECT 1 FROM fleet_maintenance_orders WHERE vehicle_id = :v", v=vehicle_id
    ):
        return
    workshop = next(item for item in FLEET_SUPPLIERS if item.code == "FLOTA-IR-TAL")
    [supplier] = await runtime.rows(
        "SELECT id_supplier FROM suppliers WHERE company_id = :c AND code = :code",
        c=COMPANY_ID,
        code=workshop.code,
    )
    day = (today.replace(day=1) - timedelta(days=1)).replace(day=20)
    while day.weekday() == 6:
        day += timedelta(days=1)
    cost = Decimal("38.00") if seed.kind == "motorcycle" else Decimal("145.00")
    taxed = (cost / Decimal("1.13")).quantize(CENT, ROUND_HALF_UP)
    [reading] = await runtime.rows(
        "SELECT max(reading_km) AS km FROM fleet_odometer_readings WHERE vehicle_id = :v "
        "AND read_at <= :at",
        v=vehicle_id,
        at=datetime.combine(day, time(16), tzinfo=TZ),
    )
    odometer = Decimal(reading.km or seed.odometer_km - 3_000) + 15
    with on_day(day, time(8)):
        order = await runtime.call(
            "POST",
            f"/fleet/vehicles/{vehicle_id}/maintenance-orders",
            json={
                "kind": "preventive",
                "title": "Servicio de 5,000 km: aceite, filtros y revisión de frenos",
                "description": "Cambio de aceite y filtros con repuestos de la casa; revisión "
                "de frenos, suspensión y luces.",
                "workshop": workshop.name,
                "supplier_id": supplier.id_supplier,
                "scheduled_on": day.isoformat(),
            },
        )
        await runtime.call(
            "POST", f"/fleet/vehicles/{vehicle_id}/maintenance-orders/{order['id']}/start"
        )
    with on_day(day, time(16)):
        await runtime.call(
            "POST",
            f"/fleet/vehicles/{vehicle_id}/maintenance-orders/{order['id']}/complete",
            json={
                "odometer_km": str(odometer),
                "cost": str(cost),
                "workshop": workshop.name,
                "supplier_id": supplier.id_supplier,
                "notes": "Servicio completo sin hallazgos mayores.",
                "fiscal_document": _ccf(
                    workshop,
                    day,
                    f"CCF-TAL-{day:%m%d}{seed.code[-2:]}",
                    Decimal("0"),
                    taxed,
                    cost - taxed,
                ),
            },
        )
    runtime.report.add("maintenance_orders")


async def seed() -> bool:
    from app.infrastructure.db.session import session_scope

    from seed.seed_impor_repuestos import impor_runtime

    today = datetime.now(TZ).date()
    async with impor_runtime() as runtime:
        async with session_scope() as session:
            pairs = await _vehicles(session, runtime.actor_id)
        for seed_vehicle in VEHICLES:
            vehicle, driver = pairs[seed_vehicle.code]
            # Primero las cargas: el taller toma el odómetro de la última lectura antes de su fecha.
            await _fuel(runtime, seed_vehicle, vehicle.id, driver.id, today)
            await _maintenance(runtime, seed_vehicle, vehicle.id, today)
        print(f"[seed] Flota de Impor Repuestos: {dict(runtime.report.created)}")
    return HQ is not None


async def seed_documents() -> bool:
    """Tarjeta de circulación, póliza y revisión técnica de cada vehículo y licencia de cada
    conductor: imágenes marcadas como de demostración que pasan por el almacenamiento y el
    antivirus como las de un usuario, así el cumplimiento los cuenta y quedan aptos."""
    from app.application.fleet.settings import settings_from
    from app.core.config import settings
    from app.infrastructure.db.session import session_scope
    from app.infrastructure.models.employee import Employee
    from app.infrastructure.models.fleet import FleetSettingsModel, FleetVehicleModel

    from seed.grupo_lorena_documents import (
        document_pipeline_ready,
        driver_documents,
        ensure_documents,
        vehicle_documents,
    )
    from seed.impor_repuestos_data import EMPLOYEES
    from seed.seed_impor_repuestos import impor_runtime

    if not settings.OBJECT_STORAGE_ENABLED or not await document_pipeline_ready():
        print("[seed] Documentos de flota: sin almacenamiento o antivirus; se reintenta después.")
        return False
    people = {item.code: f"{item.first} {item.last}" for item in EMPLOYEES}
    today = datetime.now(TZ).date()
    added = 0
    async with impor_runtime() as runtime:
        actor_id = runtime.actor_id
    async with session_scope() as session:
        warning_days = settings_from(
            await session.get(FleetSettingsModel, COMPANY_ID)
        ).document_warning_days
        for seed_vehicle in VEHICLES:
            vehicle = await session.scalar(
                select(FleetVehicleModel).where(
                    FleetVehicleModel.company_id == COMPANY_ID,
                    FleetVehicleModel.code == seed_vehicle.code,
                )
            )
            employee = await session.scalar(
                select(Employee).where(
                    Employee.company_id == COMPANY_ID,
                    Employee.employee_code == seed_vehicle.driver_code,
                )
            )
            if vehicle is None or employee is None:
                return False
            added += await ensure_documents(
                session,
                company_id=COMPANY_ID,
                actor_id=actor_id,
                module="fleet",
                owner_type="vehicle",
                owner_id=vehicle.id,
                documents=vehicle_documents(
                    seed_vehicle.code,
                    vehicle.plate or seed_vehicle.plate,
                    seed_vehicle.brand,
                    seed_vehicle.model,
                    today,
                ),
                today=today,
                warning_days=warning_days,
            )
            added += await ensure_documents(
                session,
                company_id=COMPANY_ID,
                actor_id=actor_id,
                module="employees",
                owner_type="employee",
                owner_id=employee.id,
                documents=driver_documents(
                    seed_vehicle.driver_code,
                    people[seed_vehicle.driver_code],
                    seed_vehicle.license_class,
                    today,
                ),
                today=today,
                warning_days=warning_days,
            )
    print(f"[seed] Documentos de flota de Impor Repuestos: {added} nuevos.")
    return True

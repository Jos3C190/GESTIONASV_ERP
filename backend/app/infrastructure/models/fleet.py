"""Fleet, drivers and vehicle operations, scoped to a company and a home branch.

Every table carries ``company_id`` and references its parents through composite
``(company_id, id)`` keys so a row can never point at another tenant's data,
even if application code had a bug. Vehicles and drivers belong to exactly one
home branch; branch users only see their own branch (see ``fleet_scope``).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    select,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, column_property, mapped_column

from app.infrastructure.db.base import Base, SoftDeleteMixin, TimestampMixin, UUIDPKMixin
from app.infrastructure.models.employee import Employee

VEHICLE_STATUSES = ("active", "maintenance", "out_of_service", "retired")
FUEL_TYPES = ("diesel", "gasoline", "lpg", "electric", "hybrid", "none")
LICENSE_CLASSES = ("particular", "liviana", "pesada", "pesada_t", "motocicleta")
DRIVER_STATUSES = ("active", "suspended", "inactive")
ODOMETER_SOURCES = ("manual", "fuel", "maintenance", "gps", "meter_replacement")
MAINTENANCE_KINDS = ("preventive", "corrective")
MAINTENANCE_STATUSES = ("scheduled", "in_progress", "completed", "cancelled")
OWNERSHIP_KINDS = ("owned", "leased", "rented", "third_party")
COST_CATEGORIES = ("insurance", "tax", "washing", "fee", "toll", "other")
INCIDENT_KINDS = ("accident", "theft", "fine", "damage", "other")
INCIDENT_SEVERITIES = ("minor", "moderate", "severe")
INCIDENT_RESPONSIBLES = ("company", "driver", "third_party", "unknown")
INCIDENT_STATUSES = ("open", "in_review", "closed")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({','.join(repr(value) for value in values)})"


def _company_fk() -> Mapped[uuid.UUID]:
    return mapped_column(
        PGUUID(as_uuid=True), ForeignKey("companies.id", ondelete="RESTRICT"), nullable=False
    )


def _user_fk(nullable: bool = True) -> Mapped[uuid.UUID | None]:
    return mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=nullable
    )


class FleetVehicleTypeModel(UUIDPKMixin, TimestampMixin, Base):
    """What a company calls its units and the rules each kind of unit follows."""

    __tablename__ = "fleet_vehicle_types"

    company_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(24), nullable=False)
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    plural: Mapped[str] = mapped_column(String(60), nullable=False)
    #: Empty means no license is needed: forklifts inside a yard, trailers.
    license_classes: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, server_default="{}"
    )
    base_image: Mapped[str | None] = mapped_column(String(24))
    #: A unit without a plate does not use public roads, so road documents do not apply.
    requires_plate: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    requires_capacity: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    #: ``odometer_km`` and the plan intervals hold hours for units measured in ``hours``.
    meter_unit: Mapped[str] = mapped_column(String(8), nullable=False, server_default="km")
    fuel_applicable: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    can_tow: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    is_towable: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="100")

    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_fleet_vehicle_types_company_code"),
        CheckConstraint("meter_unit IN ('km', 'hours')", name="ck_fleet_vehicle_types_meter"),
        CheckConstraint("NOT (can_tow AND is_towable)", name="ck_fleet_vehicle_types_tow"),
        Index(
            "uq_fleet_vehicle_types_company_name",
            "company_id",
            text("lower(name)"),
            unique=True,
        ),
    )


class FleetVehicleModel(UUIDPKMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "fleet_vehicles"

    company_id: Mapped[uuid.UUID] = _company_fk()
    branch_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    plate: Mapped[str | None] = mapped_column(String(16))
    vin: Mapped[str | None] = mapped_column(String(32))
    chassis_number: Mapped[str | None] = mapped_column(String(32))
    engine_number: Mapped[str | None] = mapped_column(String(32))
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    brand: Mapped[str] = mapped_column(String(60), nullable=False)
    model: Mapped[str] = mapped_column(String(80), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    color: Mapped[str | None] = mapped_column(String(40))
    capacity_kg: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    tank_liters: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    fuel_type: Mapped[str] = mapped_column(String(16), nullable=False, server_default="diesel")
    odometer_km: Mapped[Decimal] = mapped_column(Numeric(12, 1), nullable=False, server_default="0")
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default="active")
    #: Status to go back to when the last order in progress ends.
    status_before_maintenance: Mapped[str | None] = mapped_column(String(16))
    gps_device_unique_id: Mapped[str | None] = mapped_column(String(64))
    traccar_device_id: Mapped[int | None] = mapped_column(Integer)
    inventory_vehicle_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True))
    notes: Mapped[str | None] = mapped_column(Text)
    ownership: Mapped[str] = mapped_column(String(16), nullable=False, server_default="owned")
    owner_supplier_id: Mapped[int | None] = mapped_column(Integer)
    contract_reference: Mapped[str | None] = mapped_column(String(80))
    contract_ends_on: Mapped[date | None] = mapped_column(Date)
    #: Reference for recording the fee as a cost; nothing is charged automatically.
    monthly_fee: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    created_by: Mapped[uuid.UUID | None] = _user_fk()
    updated_by: Mapped[uuid.UUID | None] = _user_fk()

    __table_args__ = (
        UniqueConstraint("company_id", "id", name="uq_fleet_vehicles_company_id"),
        ForeignKeyConstraint(
            ["company_id", "owner_supplier_id"],
            ["suppliers.company_id", "suppliers.id_supplier"],
            name="fk_fleet_vehicles_owner_supplier",
            ondelete="RESTRICT",
        ),
        CheckConstraint(_in("ownership", OWNERSHIP_KINDS), name="ck_fleet_vehicles_ownership"),
        CheckConstraint(
            "ownership <> 'owned' OR (owner_supplier_id IS NULL AND contract_reference IS NULL "
            "AND contract_ends_on IS NULL AND monthly_fee IS NULL)",
            name="ck_fleet_vehicles_owned_no_contract",
        ),
        CheckConstraint(
            "monthly_fee IS NULL OR monthly_fee >= 0", name="ck_fleet_vehicles_monthly_fee"
        ),
        ForeignKeyConstraint(
            ["branch_id", "company_id"],
            ["branches.id", "branches.company_id"],
            name="fk_fleet_vehicles_branch_company",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "inventory_vehicle_id"],
            ["inventory_vehicles.company_id", "inventory_vehicles.id"],
            name="fk_fleet_vehicles_inventory_vehicle_company",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "kind"],
            ["fleet_vehicle_types.company_id", "fleet_vehicle_types.code"],
            name="fk_fleet_vehicles_kind_company",
            ondelete="RESTRICT",
        ),
        CheckConstraint(_in("status", VEHICLE_STATUSES), name="ck_fleet_vehicles_status"),
        CheckConstraint(_in("fuel_type", FUEL_TYPES), name="ck_fleet_vehicles_fuel_type"),
        CheckConstraint("year BETWEEN 1950 AND 2100", name="ck_fleet_vehicles_year"),
        CheckConstraint("capacity_kg > 0", name="ck_fleet_vehicles_capacity"),
        CheckConstraint("tank_liters IS NULL OR tank_liters > 0", name="ck_fleet_vehicles_tank"),
        CheckConstraint("odometer_km >= 0", name="ck_fleet_vehicles_odometer"),
        CheckConstraint(
            "(gps_device_unique_id IS NULL) = (traccar_device_id IS NULL)",
            name="ck_fleet_vehicles_gps_pair",
        ),
        Index(
            "uq_fleet_vehicles_company_code_visible",
            "company_id",
            func.lower(code),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "uq_fleet_vehicles_company_plate_visible",
            "company_id",
            func.upper(plate),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "uq_fleet_vehicles_company_vin_visible",
            "company_id",
            func.upper(vin),
            unique=True,
            postgresql_where=text("vin IS NOT NULL AND deleted_at IS NULL"),
        ),
        Index(
            "uq_fleet_vehicles_gps_device_visible",
            "gps_device_unique_id",
            unique=True,
            postgresql_where=text("gps_device_unique_id IS NOT NULL AND deleted_at IS NULL"),
        ),
        Index(
            "uq_fleet_vehicles_inventory_vehicle",
            "inventory_vehicle_id",
            unique=True,
            postgresql_where=text("inventory_vehicle_id IS NOT NULL"),
        ),
        Index("ix_fleet_vehicles_company_branch_status", "company_id", "branch_id", "status"),
        {"comment": "Fleet vehicles with a single home branch."},
    )


class FleetVehicleCouplingModel(UUIDPKMixin, TimestampMixin, Base):
    """A trailer hitched to a tractor; the open row is the current combination."""

    __tablename__ = "fleet_vehicle_couplings"

    company_id: Mapped[uuid.UUID] = _company_fk()
    tractor_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    trailer_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = _user_fk()
    ended_by: Mapped[uuid.UUID | None] = _user_fk()

    __table_args__ = (
        ForeignKeyConstraint(
            ["company_id", "tractor_id"],
            ["fleet_vehicles.company_id", "fleet_vehicles.id"],
            name="fk_fleet_couplings_tractor",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "trailer_id"],
            ["fleet_vehicles.company_id", "fleet_vehicles.id"],
            name="fk_fleet_couplings_trailer",
            ondelete="RESTRICT",
        ),
        CheckConstraint("tractor_id <> trailer_id", name="ck_fleet_couplings_distinct"),
        Index(
            "uq_fleet_couplings_open_tractor",
            "tractor_id",
            unique=True,
            postgresql_where=text("ended_at IS NULL"),
        ),
        Index(
            "uq_fleet_couplings_open_trailer",
            "trailer_id",
            unique=True,
            postgresql_where=text("ended_at IS NULL"),
        ),
    )


class FleetVehiclePhotoModel(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "fleet_vehicle_photos"

    company_id: Mapped[uuid.UUID] = _company_fk()
    vehicle_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    public_id: Mapped[str] = mapped_column(String(512), nullable=False)
    caption: Mapped[str | None] = mapped_column(String(200))
    position: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    uploaded_by: Mapped[uuid.UUID | None] = _user_fk()

    __table_args__ = (
        ForeignKeyConstraint(
            ["company_id", "vehicle_id"],
            ["fleet_vehicles.company_id", "fleet_vehicles.id"],
            name="fk_fleet_vehicle_photos_vehicle_company",
            ondelete="CASCADE",
        ),
        Index("ix_fleet_vehicle_photos_vehicle", "vehicle_id", "position"),
    )


class DriverModel(UUIDPKMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "drivers"

    company_id: Mapped[uuid.UUID] = _company_fk()
    employee_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    branch_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    license_class: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default="active")
    status_reason: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID | None] = _user_fk()
    updated_by: Mapped[uuid.UUID | None] = _user_fk()
    #: Employee's full name, for listings such as the trash.
    display_name: Mapped[str] = column_property(
        select(func.concat(Employee.first_name, " ", Employee.last_name))
        .where(Employee.id == employee_id)
        .correlate_except(Employee)
        .scalar_subquery()
    )

    __table_args__ = (
        UniqueConstraint("company_id", "id", name="uq_drivers_company_id"),
        ForeignKeyConstraint(
            ["company_id", "employee_id"],
            ["employees.company_id", "employees.id"],
            name="fk_drivers_employee_company",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["branch_id", "company_id"],
            ["branches.id", "branches.company_id"],
            name="fk_drivers_branch_company",
            ondelete="RESTRICT",
        ),
        CheckConstraint(_in("license_class", LICENSE_CLASSES), name="ck_drivers_license_class"),
        CheckConstraint(_in("status", DRIVER_STATUSES), name="ck_drivers_status"),
        Index(
            "uq_drivers_company_employee_visible",
            "company_id",
            "employee_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index("ix_drivers_company_branch_status", "company_id", "branch_id", "status"),
        {"comment": "Driver profiles; every driver is an employee of the same company."},
    )


class VehicleDriverAssignmentModel(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "vehicle_driver_assignments"

    company_id: Mapped[uuid.UUID] = _company_fk()
    vehicle_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    driver_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    assigned_by: Mapped[uuid.UUID | None] = _user_fk()
    ended_by: Mapped[uuid.UUID | None] = _user_fk()
    end_reason: Mapped[str | None] = mapped_column(Text)
    #: A cover for someone: when it should end, and whom the vehicle goes back to.
    expected_end_on: Mapped[date | None] = mapped_column(Date)
    covers_driver_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True))

    __table_args__ = (
        ForeignKeyConstraint(
            ["company_id", "covers_driver_id"],
            ["drivers.company_id", "drivers.id"],
            name="fk_vehicle_driver_assignments_covers",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "vehicle_id"],
            ["fleet_vehicles.company_id", "fleet_vehicles.id"],
            name="fk_vehicle_driver_assignments_vehicle_company",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "driver_id"],
            ["drivers.company_id", "drivers.id"],
            name="fk_vehicle_driver_assignments_driver_company",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "ends_at IS NULL OR ends_at >= starts_at", name="ck_vehicle_driver_assignments_dates"
        ),
        Index(
            "uq_vehicle_driver_assignments_open_vehicle",
            "vehicle_id",
            unique=True,
            postgresql_where=text("ends_at IS NULL"),
        ),
        Index(
            "uq_vehicle_driver_assignments_open_driver",
            "driver_id",
            unique=True,
            postgresql_where=text("ends_at IS NULL"),
        ),
        Index("ix_vehicle_driver_assignments_driver", "driver_id", "starts_at"),
    )


class OdometerReadingModel(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "fleet_odometer_readings"

    company_id: Mapped[uuid.UUID] = _company_fk()
    vehicle_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    reading_km: Mapped[Decimal] = mapped_column(Numeric(12, 1), nullable=False)
    read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source: Mapped[str] = mapped_column(String(24), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    recorded_by: Mapped[uuid.UUID | None] = _user_fk()
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    voided_by: Mapped[uuid.UUID | None] = _user_fk()
    void_reason: Mapped[str | None] = mapped_column(String(500))

    __table_args__ = (
        ForeignKeyConstraint(
            ["company_id", "vehicle_id"],
            ["fleet_vehicles.company_id", "fleet_vehicles.id"],
            name="fk_fleet_odometer_readings_vehicle_company",
            ondelete="CASCADE",
        ),
        CheckConstraint("reading_km >= 0", name="ck_fleet_odometer_readings_positive"),
        CheckConstraint(_in("source", ODOMETER_SOURCES), name="ck_fleet_odometer_readings_source"),
        Index("ix_fleet_odometer_readings_vehicle_time", "vehicle_id", "read_at"),
    )


class MaintenancePlanModel(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "fleet_maintenance_plans"

    company_id: Mapped[uuid.UUID] = _company_fk()
    vehicle_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    interval_km: Mapped[int | None] = mapped_column(Integer)
    interval_days: Mapped[int | None] = mapped_column(Integer)
    last_service_km: Mapped[Decimal | None] = mapped_column(Numeric(12, 1))
    last_service_on: Mapped[date | None] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    created_by: Mapped[uuid.UUID | None] = _user_fk()

    __table_args__ = (
        UniqueConstraint("company_id", "id", name="uq_fleet_maintenance_plans_company_id"),
        ForeignKeyConstraint(
            ["company_id", "vehicle_id"],
            ["fleet_vehicles.company_id", "fleet_vehicles.id"],
            name="fk_fleet_maintenance_plans_vehicle_company",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "interval_km IS NOT NULL OR interval_days IS NOT NULL",
            name="ck_fleet_maintenance_plans_interval",
        ),
        CheckConstraint(
            "(interval_km IS NULL OR interval_km > 0) AND (interval_days IS NULL OR interval_days > 0)",
            name="ck_fleet_maintenance_plans_positive",
        ),
        Index(
            "uq_fleet_maintenance_plans_vehicle_name",
            "vehicle_id",
            func.lower(name),
            unique=True,
            postgresql_where=text("is_active IS TRUE"),
        ),
    )


class MaintenanceOrderModel(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "fleet_maintenance_orders"

    company_id: Mapped[uuid.UUID] = _company_fk()
    vehicle_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    plan_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True))
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default="scheduled")
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    workshop: Mapped[str | None] = mapped_column(String(160))
    supplier_id: Mapped[int | None] = mapped_column(Integer)
    receipt_document_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("document_records.id", ondelete="SET NULL")
    )
    scheduled_on: Mapped[date | None] = mapped_column(Date)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    odometer_km: Mapped[Decimal | None] = mapped_column(Numeric(12, 1))
    cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    cancel_reason: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID | None] = _user_fk()
    closed_by: Mapped[uuid.UUID | None] = _user_fk()

    __table_args__ = (
        ForeignKeyConstraint(
            ["company_id", "vehicle_id"],
            ["fleet_vehicles.company_id", "fleet_vehicles.id"],
            name="fk_fleet_maintenance_orders_vehicle_company",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "plan_id"],
            ["fleet_maintenance_plans.company_id", "fleet_maintenance_plans.id"],
            name="fk_fleet_maintenance_orders_plan_company",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "supplier_id"],
            ["suppliers.company_id", "suppliers.id_supplier"],
            name="fk_fleet_maintenance_orders_supplier",
            ondelete="RESTRICT",
        ),
        CheckConstraint(_in("kind", MAINTENANCE_KINDS), name="ck_fleet_maintenance_orders_kind"),
        CheckConstraint(
            _in("status", MAINTENANCE_STATUSES), name="ck_fleet_maintenance_orders_status"
        ),
        CheckConstraint("cost IS NULL OR cost >= 0", name="ck_fleet_maintenance_orders_cost"),
        CheckConstraint(
            "status <> 'completed' OR (completed_at IS NOT NULL AND odometer_km IS NOT NULL)",
            name="ck_fleet_maintenance_orders_completion",
        ),
        Index("ix_fleet_maintenance_orders_vehicle_status", "vehicle_id", "status"),
    )


class FuelLogModel(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "fleet_fuel_logs"

    company_id: Mapped[uuid.UUID] = _company_fk()
    vehicle_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    driver_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True))
    filled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    liters: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    odometer_km: Mapped[Decimal] = mapped_column(Numeric(12, 1), nullable=False)
    full_tank: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    station: Mapped[str | None] = mapped_column(String(160))
    supplier_id: Mapped[int | None] = mapped_column(Integer)
    receipt_document_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("document_records.id", ondelete="SET NULL")
    )
    recorded_by: Mapped[uuid.UUID | None] = _user_fk()
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    voided_by: Mapped[uuid.UUID | None] = _user_fk()
    void_reason: Mapped[str | None] = mapped_column(String(500))

    __table_args__ = (
        ForeignKeyConstraint(
            ["company_id", "vehicle_id"],
            ["fleet_vehicles.company_id", "fleet_vehicles.id"],
            name="fk_fleet_fuel_logs_vehicle_company",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "driver_id"],
            ["drivers.company_id", "drivers.id"],
            name="fk_fleet_fuel_logs_driver_company",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "supplier_id"],
            ["suppliers.company_id", "suppliers.id_supplier"],
            name="fk_fleet_fuel_logs_supplier",
            ondelete="RESTRICT",
        ),
        CheckConstraint("liters > 0", name="ck_fleet_fuel_logs_liters"),
        CheckConstraint("total_amount >= 0", name="ck_fleet_fuel_logs_amount"),
        CheckConstraint("odometer_km >= 0", name="ck_fleet_fuel_logs_odometer"),
        Index("ix_fleet_fuel_logs_vehicle_time", "vehicle_id", "filled_at"),
    )


class FleetCostModel(UUIDPKMixin, TimestampMixin, Base):
    """What a vehicle costs besides fuel and workshop orders: insurance, taxes, fees."""

    __tablename__ = "fleet_costs"

    company_id: Mapped[uuid.UUID] = _company_fk()
    vehicle_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    category: Mapped[str] = mapped_column(String(16), nullable=False)
    incurred_on: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    description: Mapped[str | None] = mapped_column(String(300))
    supplier_id: Mapped[int | None] = mapped_column(Integer)
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("document_records.id", ondelete="SET NULL")
    )
    recorded_by: Mapped[uuid.UUID | None] = _user_fk()
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    voided_by: Mapped[uuid.UUID | None] = _user_fk()
    void_reason: Mapped[str | None] = mapped_column(String(500))

    __table_args__ = (
        ForeignKeyConstraint(
            ["company_id", "vehicle_id"],
            ["fleet_vehicles.company_id", "fleet_vehicles.id"],
            name="fk_fleet_costs_vehicle_company",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "supplier_id"],
            ["suppliers.company_id", "suppliers.id_supplier"],
            name="fk_fleet_costs_supplier",
            ondelete="RESTRICT",
        ),
        CheckConstraint(_in("category", COST_CATEGORIES), name="ck_fleet_costs_category"),
        CheckConstraint("amount > 0", name="ck_fleet_costs_amount"),
        Index("ix_fleet_costs_vehicle_date", "vehicle_id", "incurred_on"),
        Index("ix_fleet_costs_company_date", "company_id", "incurred_on"),
    )


class FleetFiscalDocumentModel(UUIDPKMixin, TimestampMixin, Base):
    """CCF que respalda un gasto de flota y lo lleva al libro de compras (migración 0152)."""

    __tablename__ = "fleet_fiscal_documents"

    company_id: Mapped[uuid.UUID] = _company_fk()
    fuel_log_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("fleet_fuel_logs.id", ondelete="RESTRICT"), unique=True
    )
    maintenance_order_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("fleet_maintenance_orders.id", ondelete="RESTRICT"),
        unique=True,
    )
    cost_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("fleet_costs.id", ondelete="RESTRICT"), unique=True
    )
    issued_on: Mapped[date] = mapped_column(Date, nullable=False)
    document_class: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    document_type: Mapped[str] = mapped_column(String(2), nullable=False)
    document_number: Mapped[str] = mapped_column(String(100), nullable=False)
    control_number: Mapped[str | None] = mapped_column(String(31))
    seal: Mapped[str | None] = mapped_column(String(100))
    supplier_name: Mapped[str] = mapped_column(String(250), nullable=False)
    supplier_id_type: Mapped[str] = mapped_column(String(3), nullable=False)
    supplier_tax_id: Mapped[str] = mapped_column(String(14), nullable=False)
    exempt: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, server_default="0")
    taxed: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    vat: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    renta_operation_type: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    renta_classification: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    renta_sector: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    renta_cost_type: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    recorded_by: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "num_nonnulls(fuel_log_id, maintenance_order_id, cost_id) = 1",
            name="ck_fleet_fiscal_documents_source",
        ),
        Index("ix_fleet_fiscal_documents_company_issued", "company_id", "issued_on"),
    )


class FleetSettingsModel(TimestampMixin, Base):
    """A company's fleet rules; everything that changes dispatch starts turned off."""

    __tablename__ = "fleet_settings"

    company_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), primary_key=True
    )
    block_overdue_maintenance: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    require_inspection: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    block_overweight: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    inspection_valid_hours: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="24"
    )
    document_warning_days: Mapped[int] = mapped_column(Integer, nullable=False, server_default="30")
    maintenance_warning_km: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="500"
    )
    maintenance_warning_days: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="7"
    )
    updated_by: Mapped[uuid.UUID | None] = _user_fk()

    __table_args__ = (
        CheckConstraint(
            "inspection_valid_hours BETWEEN 1 AND 720", name="ck_fleet_settings_inspection_hours"
        ),
        CheckConstraint(
            "document_warning_days BETWEEN 0 AND 365", name="ck_fleet_settings_document_days"
        ),
        CheckConstraint(
            "maintenance_warning_km BETWEEN 0 AND 100000", name="ck_fleet_settings_maintenance_km"
        ),
        CheckConstraint(
            "maintenance_warning_days BETWEEN 0 AND 365",
            name="ck_fleet_settings_maintenance_days",
        ),
    )


class FleetVehicleLoanModel(UUIDPKMixin, TimestampMixin, Base):
    """A vehicle working for another branch for a while; its home branch does not change."""

    __tablename__ = "fleet_vehicle_loans"

    company_id: Mapped[uuid.UUID] = _company_fk()
    vehicle_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    from_branch_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    to_branch_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    starts_on: Mapped[date] = mapped_column(Date, nullable=False)
    expected_return_on: Mapped[date] = mapped_column(Date, nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    returned_by: Mapped[uuid.UUID | None] = _user_fk()
    created_by: Mapped[uuid.UUID | None] = _user_fk()

    __table_args__ = (
        ForeignKeyConstraint(
            ["company_id", "vehicle_id"],
            ["fleet_vehicles.company_id", "fleet_vehicles.id"],
            name="fk_fleet_loans_vehicle",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["from_branch_id", "company_id"],
            ["branches.id", "branches.company_id"],
            name="fk_fleet_loans_from",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["to_branch_id", "company_id"],
            ["branches.id", "branches.company_id"],
            name="fk_fleet_loans_to",
            ondelete="RESTRICT",
        ),
        CheckConstraint("from_branch_id <> to_branch_id", name="ck_fleet_loans_branches"),
        CheckConstraint("expected_return_on >= starts_on", name="ck_fleet_loans_dates"),
        Index(
            "uq_fleet_loans_open_vehicle",
            "vehicle_id",
            unique=True,
            postgresql_where=text("returned_at IS NULL"),
        ),
        Index(
            "ix_fleet_loans_open_to_branch",
            "to_branch_id",
            postgresql_where=text("returned_at IS NULL"),
        ),
    )


class FleetReservationModel(UUIDPKMixin, TimestampMixin, Base):
    """Overlaps are refused by an exclusion constraint on the table (migration 0111)."""

    __tablename__ = "fleet_reservations"

    company_id: Mapped[uuid.UUID] = _company_fk()
    vehicle_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str] = mapped_column(String(300), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default="active")
    reserved_by: Mapped[uuid.UUID | None] = _user_fk()
    cancelled_by: Mapped[uuid.UUID | None] = _user_fk()
    cancel_reason: Mapped[str | None] = mapped_column(String(500))

    __table_args__ = (
        ForeignKeyConstraint(
            ["company_id", "vehicle_id"],
            ["fleet_vehicles.company_id", "fleet_vehicles.id"],
            name="fk_fleet_reservations_vehicle",
            ondelete="RESTRICT",
        ),
        CheckConstraint("status IN ('active', 'cancelled')", name="ck_fleet_reservations_status"),
        CheckConstraint("ends_at > starts_at", name="ck_fleet_reservations_dates"),
    )


class FleetIncidentModel(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "fleet_incidents"

    company_id: Mapped[uuid.UUID] = _company_fk()
    vehicle_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    driver_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True))
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    responsible: Mapped[str] = mapped_column(String(16), nullable=False, server_default="unknown")
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default="open")
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    location: Mapped[str | None] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, nullable=False)
    cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    insurance_claim: Mapped[str | None] = mapped_column(String(80))
    resolution: Mapped[str | None] = mapped_column(String(1000))
    reported_by: Mapped[uuid.UUID | None] = _user_fk()
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_by: Mapped[uuid.UUID | None] = _user_fk()

    __table_args__ = (
        ForeignKeyConstraint(
            ["company_id", "vehicle_id"],
            ["fleet_vehicles.company_id", "fleet_vehicles.id"],
            name="fk_fleet_incidents_vehicle_company",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "driver_id"],
            ["drivers.company_id", "drivers.id"],
            name="fk_fleet_incidents_driver_company",
            ondelete="RESTRICT",
        ),
        CheckConstraint(_in("kind", INCIDENT_KINDS), name="ck_fleet_incidents_kind"),
        CheckConstraint(_in("severity", INCIDENT_SEVERITIES), name="ck_fleet_incidents_severity"),
        CheckConstraint(
            _in("responsible", INCIDENT_RESPONSIBLES), name="ck_fleet_incidents_responsible"
        ),
        CheckConstraint(_in("status", INCIDENT_STATUSES), name="ck_fleet_incidents_status"),
        CheckConstraint("cost IS NULL OR cost >= 0", name="ck_fleet_incidents_cost"),
        CheckConstraint(
            "status <> 'closed' OR (closed_at IS NOT NULL AND resolution IS NOT NULL)",
            name="ck_fleet_incidents_closed",
        ),
        Index("ix_fleet_incidents_vehicle", "vehicle_id", "occurred_at"),
        Index("ix_fleet_incidents_driver", "driver_id", "occurred_at"),
        Index("ix_fleet_incidents_company", "company_id", "occurred_at"),
    )


class FleetIncidentDocumentModel(UUIDPKMixin, Base):
    """Una foto o un documento del vehículo que respalda un incidente (migración 0153)."""

    __tablename__ = "fleet_incident_documents"

    company_id: Mapped[uuid.UUID] = _company_fk()
    incident_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("fleet_incidents.id", ondelete="CASCADE"), nullable=False
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("document_records.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        UniqueConstraint("incident_id", "document_id", name="uq_fleet_incident_documents_document"),
        CheckConstraint("position >= 0", name="ck_fleet_incident_documents_position"),
        Index("ix_fleet_incident_documents_incident", "incident_id", "position"),
    )


class FleetInspectionItemModel(UUIDPKMixin, TimestampMixin, Base):
    """A point of a company's pre-departure checklist."""

    __tablename__ = "fleet_inspection_items"

    company_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_critical: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="100")

    __table_args__ = (
        UniqueConstraint("company_id", "id", name="uq_fleet_inspection_items_company_id"),
        Index(
            "uq_fleet_inspection_items_company_name",
            "company_id",
            text("lower(name)"),
            unique=True,
        ),
    )


class FleetInspectionModel(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "fleet_inspections"

    company_id: Mapped[uuid.UUID] = _company_fk()
    vehicle_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    driver_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True))
    inspected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    #: False when a critical point failed; other failures are recorded without stopping the unit.
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    notes: Mapped[str | None] = mapped_column(String(1000))
    inspected_by: Mapped[uuid.UUID | None] = _user_fk()

    __table_args__ = (
        UniqueConstraint("company_id", "id", name="uq_fleet_inspections_company_id"),
        ForeignKeyConstraint(
            ["company_id", "vehicle_id"],
            ["fleet_vehicles.company_id", "fleet_vehicles.id"],
            name="fk_fleet_inspections_vehicle_company",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["company_id", "driver_id"],
            ["drivers.company_id", "drivers.id"],
            name="fk_fleet_inspections_driver_company",
            ondelete="RESTRICT",
        ),
        Index("ix_fleet_inspections_vehicle", "vehicle_id", "inspected_at"),
    )


class FleetInspectionResultModel(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "fleet_inspection_results"

    company_id: Mapped[uuid.UUID] = _company_fk()
    inspection_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    vehicle_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    item_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    #: A copy of the point as it was: renaming it later must not rewrite past inspections.
    item_name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_critical: Mapped[bool] = mapped_column(Boolean, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    notes: Mapped[str | None] = mapped_column(String(500))
    #: Fotos de la falla, en el orden en que se tomaron (hasta 5, migración 0154).
    photo_urls: Mapped[list[str]] = mapped_column(
        ARRAY(String(2048)), nullable=False, server_default="{}"
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_by: Mapped[uuid.UUID | None] = _user_fk()
    resolution: Mapped[str | None] = mapped_column(String(500))

    __table_args__ = (
        ForeignKeyConstraint(
            ["company_id", "inspection_id"],
            ["fleet_inspections.company_id", "fleet_inspections.id"],
            name="fk_fleet_inspection_results_inspection",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["company_id", "item_id"],
            ["fleet_inspection_items.company_id", "fleet_inspection_items.id"],
            name="fk_fleet_inspection_results_item",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "resolved_at IS NULL OR (NOT passed AND resolution IS NOT NULL)",
            name="ck_fleet_inspection_results_resolved",
        ),
        Index(
            "ix_fleet_inspection_results_open_critical",
            "vehicle_id",
            postgresql_where=text("is_critical AND NOT passed AND resolved_at IS NULL"),
        ),
    )

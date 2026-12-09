"""Logística de Impor Repuestos (paso ``logistics`` de la demostración).

- Traslados de la bodega central a las sucursales en el camión de abastecimiento: dos recibidos,
  uno en tránsito hoy y uno en preparación. Al despachar se emite la nota de remisión (DTE 04).
- Un ajuste de salida por daño en San Miguel, con su acta de demostración adjunta.
- Inspecciones de los tres vehículos (una falla menor ya resuelta) y una multa de tránsito cerrada.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from unittest import mock
from uuid import UUID
from zoneinfo import ZoneInfo

from seed.impor_repuestos_data import (
    CENTRAL_WAREHOUSE,
    COMPANY_ID,
    PARTS_BY_SKU,
    VEHICLES,
    store_warehouse,
)
from seed.seed_impor_repuestos_operations import marker

TZ = ZoneInfo("America/El_Salvador")
TRUCK = "VEH-IR-02"


@dataclass(frozen=True, slots=True)
class TransferSeed:
    key: str
    branch: str
    #: SKU de cada tarima completa que sale de la central (no se despacha una parte).
    lines: tuple[str, ...]
    #: received, in_transit o preparation
    state: str
    #: Días antes de hoy en que sale el camión.
    days_ago: int
    notes: str


TRANSFERS: tuple[TransferSeed, ...] = (
    TransferSeed(
        "TRA-USU-01",
        "IR-USU-01",
        ("FRE-PAS-001", "MOT-BUJ-001"),
        "received",
        5,
        "Reparto de la importación de Panamá: pastillas de freno y bujías para Usulután.",
    ),
    TransferSeed(
        "TRA-SM-01",
        "IR-SM-01",
        ("FRE-PAS-002", "MOT-BUJ-002"),
        "received",
        4,
        "Reparto de la importación de Panamá para San Miguel.",
    ),
    TransferSeed(
        "TRA-LU-01",
        "IR-LU-01",
        ("FIL-ACE-001",),
        "in_transit",
        0,
        "Reposición semanal de La Unión: el camión salió esta mañana.",
    ),
    TransferSeed(
        "TRA-SRL-01",
        "IR-SRL-01",
        ("ELE-BOM-001",),
        "preparation",
        0,
        "Reposición de la tienda de Santa Rosa de Lima: en preparación en la central.",
    ),
)
#: (vehículo, días atrás, ítem que falla o None, nota de la falla)
INSPECTIONS: tuple[tuple[str, int, str | None, str], ...] = (
    ("VEH-IR-01", 2, None, ""),
    ("VEH-IR-02", 3, "Espejos y limpiaparabrisas", "Plumilla del lado del conductor rajada."),
    ("VEH-IR-03", 1, None, ""),
)
DAMAGE_SKU = "ELE-BOM-001"
DAMAGE_UNITS = Decimal(2)


@contextmanager
def _remission_queue(runtime: Any) -> Iterator[None]:
    """La nota de remisión se encola al despachar: aquí se procesa en el mismo día."""

    async def document(document_id: UUID) -> None:
        runtime.queued_documents.append(document_id)

    with ExitStack() as stack:
        stack.enter_context(
            mock.patch("app.api.v1.routers.inventory_transfers.enqueue_fiscal_document", document)
        )
        yield


class Logistics:
    def __init__(self, runtime: Any) -> None:
        self.runtime = runtime
        self.warehouses: dict[str, Any] = {}
        self.items: dict[str, UUID] = {}
        self.vehicles: dict[str, Any] = {}

    async def load(self) -> None:
        rt = self.runtime
        self.warehouses = {
            row.code: row
            for row in await rt.rows(
                "SELECT id, code, branch_id FROM warehouses WHERE company_id = :c", c=COMPANY_ID
            )
        }
        self.items = {
            row.sku: row.id
            for row in await rt.rows(
                "SELECT p.sku, i.id FROM inventory_items i JOIN products p "
                "ON p.id_product = i.product_id WHERE i.company_id = :c",
                c=COMPANY_ID,
            )
        }
        self.vehicles = {
            row.code: row
            for row in await rt.rows(
                "SELECT v.id, v.code, v.inventory_vehicle_id, a.driver_id "
                "FROM fleet_vehicles v LEFT JOIN vehicle_driver_assignments a "
                "ON a.vehicle_id = v.id AND a.ends_at IS NULL WHERE v.company_id = :c",
                c=COMPANY_ID,
            )
        }

    async def _unit(self, warehouse_id: UUID, sku: str, quantity: Decimal) -> Any:
        rows = await self.runtime.rows(
            "SELECT id, location_id, quantity_base FROM inventory_handling_units "
            "WHERE company_id = :c AND warehouse_id = :w AND inventory_item_id = :i "
            "AND stock_status = 'available' AND inventory_posted_at IS NOT NULL "
            "AND closed_at IS NULL AND quantity_base >= :q ORDER BY quantity_base, code LIMIT 1",
            c=COMPANY_ID,
            w=warehouse_id,
            i=self.items[sku],
            q=quantity,
        )
        if not rows:
            raise RuntimeError(f"No hay una caja de {sku} con {quantity} unidades.")
        return rows[0]

    async def _pallet(self, warehouse_id: UUID, sku: str) -> Any:
        """La tarima disponible más llena de la central que no va ya en otro traslado."""
        rows = await self.runtime.rows(
            "SELECT h.id, h.quantity_base, h.measurement_status, h.occupied_weight_kg, "
            "h.occupied_volume_m3 FROM inventory_handling_units h "
            "WHERE h.company_id = :c AND h.warehouse_id = :w AND h.inventory_item_id = :i "
            "AND h.stock_status = 'available' AND h.inventory_posted_at IS NOT NULL "
            "AND h.closed_at IS NULL AND h.quantity_base > 0 AND NOT EXISTS ("
            "SELECT 1 FROM inventory_transfer_details d JOIN inventory_transfers t "
            "ON t.id = d.transfer_id WHERE d.source_handling_unit_id = h.id "
            "AND t.status <> 'cancelled') "
            "ORDER BY h.measurement_status = 'verified' DESC, h.quantity_base DESC, h.code LIMIT 1",
            c=COMPANY_ID,
            w=warehouse_id,
            i=self.items[sku],
        )
        if not rows:
            raise RuntimeError(f"No hay una tarima de {sku} en la central.")
        unit = rows[0]
        if unit.measurement_status != "verified":
            # Tarima ya abierta: la central confirma las medidas del resto antes de despacharla.
            await self.runtime.call(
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
        return unit

    async def _reception_location(self, warehouse_id: UUID) -> UUID:
        rows = await self.runtime.rows(
            "SELECT id FROM locations WHERE warehouse_id = :w AND is_active "
            "AND location_type IN ('standard', 'bulk', 'reserve') AND storage_eligible "
            "AND capacity_profile <> 'cold' AND lifecycle_status = 'active' "
            "AND deleted_at IS NULL ORDER BY code LIMIT 1",
            w=warehouse_id,
        )
        if not rows:
            raise RuntimeError("La tienda no tiene una ubicación de almacenamiento activa.")
        return UUID(str(rows[0].id))

    # ----------------------------------------------------------------- traslados
    async def transfer(self, seed: TransferSeed, today: date) -> None:
        from seed.seed_grupo_lorena_sales import on_day

        rt = self.runtime
        tag = marker(seed.key)
        central = self.warehouses[CENTRAL_WAREHOUSE]
        destination = self.warehouses[store_warehouse(seed.branch)]
        truck = self.vehicles[TRUCK]
        key = f"irdemo-{seed.key}".lower()
        day = today - timedelta(days=seed.days_ago)
        found = await rt.rows(
            "SELECT id FROM inventory_transfers WHERE company_id = :c AND notes LIKE :m "
            "AND status <> 'cancelled'",
            c=COMPANY_ID,
            m=f"%{tag}%",
        )
        clock = on_day(day, time(7, 30)) if seed.days_ago else _now()
        with clock:
            transfer = None
            if found:
                transfer = await rt.call("GET", f"/inventory/transfers/{found[0].id}")
                if transfer["status"] == "preparation" and len(transfer["lines"]) != len(
                    seed.lines
                ):
                    # Preparado por una versión anterior que despachaba parte de una tarima.
                    await rt.call(
                        "POST",
                        f"/inventory/transfers/{transfer['id']}/cancel",
                        json={"idempotency_key": f"{key}-cancel-v1"},
                    )
                    transfer = None
            if transfer is None:
                lines = []
                for sku in seed.lines:
                    unit = await self._pallet(central.id, sku)
                    lines.append(
                        {
                            "handling_unit_id": str(unit.id),
                            "quantity_base": str(unit.quantity_base),
                            "demand_allocations": [],
                            "excess_reason": f"Reposición programada de la bodega central. {tag}",
                        }
                    )
                transfer = await rt.call(
                    "POST",
                    "/inventory/transfers",
                    json={
                        "idempotency_key": f"{key}-create-v2",
                        "origin_warehouse_id": str(central.id),
                        "destination_warehouse_id": str(destination.id),
                        "vehicle_id": str(truck.inventory_vehicle_id),
                        "driver_id": str(truck.driver_id),
                        "notes": f"{seed.notes} {tag}",
                        "lines": lines,
                    },
                )
                rt.report.add("transfers")
            if seed.state == "preparation":
                return
            path = f"/inventory/transfers/{transfer['id']}"
            if transfer["status"] in {"preparation", "approved"}:
                transfer = await rt.call(
                    "POST",
                    f"{path}/dispatch",
                    json={
                        "idempotency_key": f"{key}-dispatch-v2",
                        "vehicle_id": str(truck.inventory_vehicle_id),
                    },
                )
                await rt.process_queue()
        if seed.state != "received" or transfer["status"] != "in_transit":
            return
        location = await self._reception_location(destination.id)
        with on_day(day, time(13, 15)):
            await rt.call(
                "POST",
                f"{path}/receive",
                json={
                    "idempotency_key": f"{key}-receive",
                    "lines": [
                        {
                            "transfer_detail_id": line["id"],
                            "destination_location_id": str(location),
                            "quantity_base": line["quantity_in_transit"],
                        }
                        for line in transfer["lines"]
                    ],
                },
            )

    # ------------------------------------------------------------ ajuste por daño
    async def damage(self, today: date) -> None:
        from seed.seed_grupo_lorena_sales import real_time

        rt = self.runtime
        reference = "ACTA-DANO-SM-01"
        day = today - timedelta(days=6)
        warehouse = self.warehouses[store_warehouse("IR-SM-01")]
        found = await rt.rows(
            "SELECT id FROM inventory_adjustments WHERE company_id = :c AND document_reference = :r "
            "AND status <> 'cancelled'",
            c=COMPANY_ID,
            r=reference,
        )
        if found:
            adjustment = await rt.call("GET", f"/inventory/adjustments/{found[0].id}")
        else:
            unit = await self._unit(warehouse.id, DAMAGE_SKU, DAMAGE_UNITS)
            adjustment = await rt.call(
                "POST",
                "/inventory/adjustments",
                json={
                    "idempotency_key": "irdemo-damage-sm-01",
                    "warehouse_id": str(warehouse.id),
                    "operational_date": day.isoformat(),
                    "accounting_date": day.isoformat(),
                    "reason": "Bombillos quebrados al caer un estante de exhibición en San Miguel.",
                    "document_reference": reference,
                    "notes": f"Salida por daño con acta firmada. {marker('AJU-SM-01')}",
                    "lines": [
                        {
                            "inventory_item_id": str(self.items[DAMAGE_SKU]),
                            "location_id": str(unit.location_id),
                            "direction": "decrease",
                            "quantity_base": str(DAMAGE_UNITS),
                            "stock_status": "available",
                            "handling_unit_id": str(unit.id),
                        }
                    ],
                },
            )
            rt.report.add("adjustments")
        if adjustment["status"] == "draft":
            documents = await rt.rows(
                "SELECT 1 FROM inventory_adjustment_documents WHERE adjustment_id = :id "
                "AND upload_completed_at IS NOT NULL",
                id=adjustment["id"],
            )
            if not documents:
                await real_time(lambda: _attach_report(rt, adjustment, day, reference))
            adjustment = await rt.call("GET", f"/inventory/adjustments/{adjustment['id']}")
            adjustment = await rt.call(
                "POST",
                f"/inventory/adjustments/{adjustment['id']}/approve",
                json={"expected_version": adjustment["version"]},
            )
        if adjustment["status"] == "approved":
            await rt.call(
                "POST",
                f"/inventory/adjustments/{adjustment['id']}/apply",
                json={"idempotency_key": "irdemo-damage-sm-01-apply"},
            )

    # ------------------------------------------------------------------- flota
    async def inspections(self, today: date) -> None:
        from seed.seed_grupo_lorena_sales import on_day

        rt = self.runtime
        items = await rt.rows(
            "SELECT id, name FROM fleet_inspection_items WHERE company_id = :c AND is_active",
            c=COMPANY_ID,
        )
        for code, days_ago, failing, note in INSPECTIONS:
            vehicle = self.vehicles[code]
            if await rt.rows(
                "SELECT 1 FROM fleet_inspections WHERE company_id = :c AND vehicle_id = :v",
                c=COMPANY_ID,
                v=vehicle.id,
            ):
                continue
            with on_day(today - timedelta(days=days_ago), time(6, 45)):
                inspection = await rt.call(
                    "POST",
                    f"/fleet/vehicles/{vehicle.id}/inspections",
                    json={
                        "driver_id": str(vehicle.driver_id) if vehicle.driver_id else None,
                        "notes": "Inspección previa a la salida de ruta.",
                        "results": [
                            {
                                "item_id": str(item.id),
                                "passed": item.name != failing,
                                "notes": note if item.name == failing else None,
                            }
                            for item in items
                        ],
                    },
                )
                rt.report.add("inspections")
                for result in inspection["results"]:
                    if not result["passed"]:
                        await rt.call(
                            "POST",
                            f"/fleet/vehicles/{vehicle.id}/inspection-results/{result['id']}/resolve",
                            json={"reason": "Se cambió la plumilla en el taller de la central."},
                        )

    async def incident(self, today: date) -> None:
        from seed.seed_grupo_lorena_sales import on_day

        rt = self.runtime
        vehicle = self.vehicles["VEH-IR-01"]
        if await rt.rows(
            "SELECT 1 FROM fleet_incidents WHERE company_id = :c AND vehicle_id = :v",
            c=COMPANY_ID,
            v=vehicle.id,
        ):
            return
        occurred = datetime.combine(today - timedelta(days=12), time(10, 40), tzinfo=TZ)
        with on_day(occurred.date(), time(16)):
            incident = await rt.call(
                "POST",
                f"/fleet/vehicles/{vehicle.id}/incidents",
                json={
                    "kind": "fine",
                    "severity": "minor",
                    "responsible": "driver",
                    "occurred_at": occurred.isoformat(),
                    "location": "Carretera Panamericana, desvío a El Amatillo",
                    "description": "Esquela por estacionar en zona de carga y descarga.",
                    "driver_id": str(vehicle.driver_id) if vehicle.driver_id else None,
                    "cost": "57.14",
                },
            )
            rt.report.add("incidents")
        with on_day(occurred.date() + timedelta(days=3), time(11)):
            await rt.call(
                "PATCH",
                f"/fleet/vehicles/{vehicle.id}/incidents/{incident['id']}",
                json={
                    "status": "closed",
                    "resolution": "Multa pagada; se descontó al conductor según reglamento.",
                },
            )


@contextmanager
def _now() -> Iterator[None]:
    yield


async def _attach_report(runtime: Any, adjustment: dict[str, Any], day: date, key: str) -> None:
    """Acta de daño (PNG de demostración) como comprobante del ajuste."""
    from app.core.config import settings
    from app.infrastructure.object_storage import S3ObjectStorage

    from seed.grupo_lorena_documents import (
        CONTENT_TYPE,
        DocumentSeed,
        _put,
        render_demo_document,
    )

    payload = render_demo_document(
        DocumentSeed(
            category_code="adjustment_report",
            title="Acta de producto dañado",
            reference_code=key,
            issuer="Impor Repuestos · San Miguel",
            issued_on=day,
            lines=(
                f"Producto: {PARTS_BY_SKU[DAMAGE_SKU].name}",
                f"Unidades dañadas: {DAMAGE_UNITS}",
                "Causa: caída de estante de exhibición.",
            ),
        )
    )
    checksum = hashlib.sha256(payload).hexdigest()
    ticket = await runtime.call(
        "POST",
        f"/inventory/adjustments/{adjustment['id']}/documents",
        json={
            "file_name": f"acta-{key.lower()}.png",
            "content_type": CONTENT_TYPE,
            "size_bytes": len(payload),
            "checksum_sha256": checksum,
        },
    )
    document_id = UUID(ticket["document_id"])
    [asset] = await runtime.rows(
        "SELECT object_key FROM document_assets WHERE id = :id", id=document_id
    )
    await _put(S3ObjectStorage(settings), asset.object_key, document_id, checksum, payload)
    await runtime.call(
        "POST", f"/inventory/adjustments/{adjustment['id']}/documents/{document_id}/complete"
    )


async def seed() -> bool:
    from seed.grupo_lorena_documents import document_pipeline_ready
    from seed.seed_impor_repuestos import impor_runtime

    today = datetime.now(TZ).date()
    async with impor_runtime() as runtime:
        logistics = Logistics(runtime)
        await logistics.load()
        if any(code not in logistics.vehicles for code in (item.code for item in VEHICLES)):
            return False
        with _remission_queue(runtime):
            for transfer in TRANSFERS:
                await logistics.transfer(transfer, today)
        if await document_pipeline_ready():
            await logistics.damage(today)
        await logistics.inspections(today)
        await logistics.incident(today)
        print(f"[seed] Logística de Impor Repuestos: {dict(runtime.report.created)}")
    return True

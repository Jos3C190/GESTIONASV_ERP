"""Watch every active vehicle with GPS outside a transfer and alert when it goes silent.

The tracking monitor calls :func:`watch_vehicles` each cycle. A vehicle on the road with a
transfer is left out: the transfer already raises its own «Sin señal GPS». One open
``gps_silent`` alert per vehicle; it resolves itself once the device reports again.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.traccar_access import traccar
from app.api.v1.transfer_tracking import on_road_clause
from app.application.tracking.alerts import Condition
from app.application.tracking.traccar import _parse_time
from app.application.tracking.vehicle_signal import (
    ALARM_WINDOW,
    Alarm,
    VehicleSignal,
    evaluate_vehicle_signal,
)
from app.infrastructure.models.fleet import FleetVehicleModel
from app.infrastructure.models.inventory_transfer import InventoryTransferModel
from app.infrastructure.models.tracking import TrackingAlertModel, TrackingSimulationModel

KIND = "gps_silent"


async def watched_vehicles(session: AsyncSession, company_id: uuid.UUID) -> list[FleetVehicleModel]:
    """Active vehicles with a real GPS that are not on a transfer nor in a simulation."""
    on_road = (
        select(FleetVehicleModel.id)
        .join(
            InventoryTransferModel,
            (InventoryTransferModel.company_id == FleetVehicleModel.company_id)
            & (InventoryTransferModel.vehicle_id == FleetVehicleModel.inventory_vehicle_id),
        )
        .where(on_road_clause())
    )
    simulated = select(TrackingSimulationModel.vehicle_id).where(
        TrackingSimulationModel.state != "ended"
    )
    return list(
        await session.scalars(
            select(FleetVehicleModel).where(
                FleetVehicleModel.company_id == company_id,
                FleetVehicleModel.status == "active",
                FleetVehicleModel.traccar_device_id.is_not(None),
                FleetVehicleModel.id.not_in(on_road),
                FleetVehicleModel.id.not_in(simulated),
            )
        )
    )


def _ignition(position: dict[str, Any] | None) -> bool | None:
    value = ((position or {}).get("attributes") or {}).get("ignition")
    return value if isinstance(value, bool) else None


async def _alarms(device_id: int, since: datetime, now: datetime) -> list[Alarm]:
    query = urlencode(
        {
            "deviceId": device_id,
            "type": "alarm",
            "from": since.isoformat().replace("+00:00", "Z"),
            "to": now.isoformat().replace("+00:00", "Z"),
        }
    )
    alarms: list[Alarm] = []
    for event in await traccar(f"/api/reports/events?{query}") or []:
        at = _parse_time(event.get("eventTime"))
        code = (event.get("attributes") or {}).get("alarm")
        if at is not None and isinstance(code, str):
            # Traccar puede juntar varias alarmas en una: «powerCut,tampering».
            alarms += [Alarm(at, part.strip()) for part in code.split(",") if part.strip()]
    return alarms


async def vehicle_signals(
    vehicles: list[FleetVehicleModel], now: datetime
) -> dict[uuid.UUID, VehicleSignal]:
    """What Traccar knows about each vehicle's device (raises ``HTTPException`` if unreachable)."""
    devices = {device["id"]: device for device in await traccar("/api/devices") or []}
    positions = {item.get("deviceId"): item for item in await traccar("/api/positions") or []}
    signals: dict[uuid.UUID, VehicleSignal] = {}
    for vehicle in vehicles:
        device = devices.get(vehicle.traccar_device_id)
        if device is None:
            continue
        signal = VehicleSignal(
            now=now,
            last_update=_parse_time(device.get("lastUpdate")),
            ignition=_ignition(positions.get(vehicle.traccar_device_id)),
        )
        if evaluate_vehicle_signal(signal) is not None and signal.last_update is not None:
            # Solo se piden las alarmas de los equipos callados: explican el silencio.
            alarms = await _alarms(
                int(device["id"]), signal.last_update - ALARM_WINDOW, signal.last_update
            )
            signal = VehicleSignal(now, signal.last_update, signal.ignition, alarms)
        signals[vehicle.id] = signal
    return signals


async def apply_vehicle_condition(
    session: AsyncSession, vehicle: FleetVehicleModel, condition: Condition | None
) -> None:
    """Open, refresh or resolve the vehicle's ``gps_silent`` alert."""
    now = datetime.now(UTC)
    alert = await session.scalar(
        select(TrackingAlertModel)
        .where(
            TrackingAlertModel.vehicle_id == vehicle.id,
            TrackingAlertModel.kind == KIND,
            TrackingAlertModel.resolved_at.is_(None),
        )
        .with_for_update()
    )
    if condition is None:
        if alert is not None:
            alert.resolved_at = now
    elif alert is None:
        session.add(
            TrackingAlertModel(
                company_id=vehicle.company_id,
                vehicle_id=vehicle.id,
                origin_branch_id=vehicle.branch_id,
                kind=KIND,
                severity=condition.severity,
                message=condition.message,
                details=condition.details,
                opened_at=now,
                last_seen_at=now,
            )
        )
    else:
        if alert.severity != condition.severity:
            # Si la causa cambia (p. ej. llegó la alarma de corte), se vuelve a avisar.
            alert.acknowledged_at = None
            alert.acknowledged_by = None
        alert.severity = condition.severity
        alert.message = condition.message
        alert.details = condition.details
        alert.origin_branch_id = vehicle.branch_id
        alert.last_seen_at = now
    await session.flush()


async def resolve_unwatched(
    session: AsyncSession, company_id: uuid.UUID, watched: set[uuid.UUID]
) -> None:
    """A vehicle that left the watch (on a transfer, unlinked, retired) has nothing to alert."""
    now = datetime.now(UTC)
    for alert in await session.scalars(
        select(TrackingAlertModel).where(
            TrackingAlertModel.company_id == company_id,
            TrackingAlertModel.vehicle_id.is_not(None),
            TrackingAlertModel.resolved_at.is_(None),
        )
    ):
        if alert.vehicle_id not in watched:
            alert.resolved_at = now
    await session.flush()

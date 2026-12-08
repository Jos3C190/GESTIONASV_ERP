"""«Vehículo sin reportar»: the monitor alerts on a silent GPS outside a transfer."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from app.infrastructure import tracking_monitor
from app.infrastructure.db.session import async_session_factory
from app.infrastructure.models.tracking import TrackingAlertModel
from fastapi import HTTPException
from sqlalchemy import select

from tests.e2e import test_fleet_tracking
from tests.e2e.test_fleet_tracking import FakeTraccar, _admin, _branches, _linked_vehicle

pytestmark = pytest.mark.e2e

traccar = test_fleet_tracking.traccar


def _iso(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _with_alarms(
    fake: FakeTraccar,
    alarms: dict[int, list[dict[str, Any]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Let the fake answer alarm reports and the latest positions of every device."""
    original = fake.call

    async def call(base: str, user: str, password: str, path: str, **kwargs: Any) -> Any:
        if path.startswith("/api/reports/events") and "type=alarm" in path:
            device_id = int(path.split("deviceId=")[1].split("&")[0])
            return alarms.get(device_id, [])
        if path == "/api/positions":
            return [
                {**trail[-1], "deviceId": device_id}
                for device_id, trail in fake.positions.items()
                if trail
            ]
        return await original(base, user, password, path, **kwargs)

    monkeypatch.setattr("app.api.v1.traccar_access.traccar_call", call)


async def _open_alerts(vehicle_id: str) -> list[TrackingAlertModel]:
    async with async_session_factory() as session:
        return list(
            await session.scalars(
                select(TrackingAlertModel).where(
                    TrackingAlertModel.vehicle_id == uuid.UUID(vehicle_id),
                    TrackingAlertModel.resolved_at.is_(None),
                )
            )
        )


async def test_silent_vehicle_alerts_with_its_likely_cause(
    e2e_client: Any, traccar: FakeTraccar, monkeypatch: pytest.MonkeyPatch
) -> None:
    admin = await _admin(e2e_client)
    branch = (await _branches(e2e_client, admin))[0]["id"]
    imei = uuid.uuid4().hex[:14]
    cut = await _linked_vehicle(e2e_client, admin, branch, f"C{imei}")
    parked = await _linked_vehicle(e2e_client, admin, branch, f"P{imei}")
    fine = await _linked_vehicle(e2e_client, admin, branch, f"F{imei}")
    devices = {d["uniqueId"]: d["id"] for d in traccar.devices.values()}
    now = datetime.now(UTC)
    last = now - timedelta(minutes=45)
    for unique, minutes_ago, ignition in (
        (f"C{imei}", 45, True),
        (f"P{imei}", 45, False),
        (f"F{imei}", 2, True),
    ):
        device_id = devices[unique]
        seen = now - timedelta(minutes=minutes_ago)
        traccar.devices[device_id]["lastUpdate"] = _iso(seen)
        traccar.positions[device_id] = [
            {
                "fixTime": _iso(seen),
                "latitude": 13.7,
                "longitude": -89.2,
                "speed": 0,
                "attributes": {"ignition": ignition},
            }
        ]
    _with_alarms(
        traccar,
        {
            devices[f"C{imei}"]: [
                {
                    "type": "alarm",
                    "eventTime": _iso(last - timedelta(minutes=1)),
                    "attributes": {"alarm": "powerCut"},
                }
            ]
        },
        monkeypatch,
    )

    await tracking_monitor.run_once()
    [cut_alert] = await _open_alerts(cut["id"])
    assert cut_alert.kind == "gps_silent"
    assert cut_alert.severity == "critical"
    assert "corte de energía" in cut_alert.message
    assert cut_alert.origin_branch_id == uuid.UUID(branch)
    [parked_alert] = await _open_alerts(parked["id"])
    assert parked_alert.severity == "info"
    assert "motor estaba apagado" in parked_alert.message
    assert await _open_alerts(fine["id"]) == []
    status = await e2e_client.get(f"/api/v1/fleet/vehicles/{cut['id']}/gps-status", headers=admin)
    assert status.status_code == 200, status.text
    assert status.json()["state"] == "silent"
    assert status.json()["silent_alert"]["severity"] == "critical"
    healthy = await e2e_client.get(f"/api/v1/fleet/vehicles/{fine['id']}/gps-status", headers=admin)
    assert healthy.json()["silent_alert"] is None

    # Un segundo ciclo no duplica; la campana la muestra con el código del vehículo.
    await tracking_monitor.run_once()
    assert len(await _open_alerts(cut["id"])) == 1
    listed = await e2e_client.get("/api/v1/tracking/alerts", headers=admin)
    assert listed.status_code == 200, listed.text
    item = next(a for a in listed.json()["items"] if a["id"] == str(cut_alert.id))
    assert item["vehicle_id"] == cut["id"]
    assert item["transfer_id"] is None
    assert item["vehicle_code"] == cut["code"]
    acked = await e2e_client.post(
        f"/api/v1/tracking/alerts/{cut_alert.id}/acknowledge", headers=admin
    )
    assert acked.status_code == 200, acked.text

    # Vuelve a reportar: la alerta se resuelve sola.
    traccar.devices[devices[f"C{imei}"]]["lastUpdate"] = _iso(datetime.now(UTC))
    await tracking_monitor.run_once()
    assert await _open_alerts(cut["id"]) == []

    # Sin servidor GPS no se toca nada: la alerta del estacionado sigue abierta.
    async def unreachable(*args: Any, **kwargs: Any) -> Any:
        raise HTTPException(502, "GPS no disponible")

    monkeypatch.setattr("app.api.v1.traccar_access.traccar_call", unreachable)
    await tracking_monitor.run_once()
    assert len(await _open_alerts(parked["id"])) == 1

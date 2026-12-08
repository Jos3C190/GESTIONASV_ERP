"""When a vehicle's GPS stops reporting outside a transfer, and the likely cause.

Pure rule: the monitor gives the last report time, the last known ignition and the
alarms the device sent; the rule decides whether to alert and how strongly. A device
cannot say why it went quiet, so the message states what it reported before falling
silent instead of guessing.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.application.tracking.alerts import Condition

#: Trackers report every few minutes even while parked; this long without a report is news.
VEHICLE_SILENCE = timedelta(minutes=30)
#: An alarm this close to the last report explains the silence that followed.
ALARM_WINDOW = timedelta(minutes=15)
#: Traccar alarm codes that mean the unit was cut off from power or handled.
DISCONNECT_ALARMS = {
    "powerCut": "corte de energía",
    "powerOff": "equipo apagado",
    "tampering": "manipulación del equipo",
}
_LOCAL = ZoneInfo("America/El_Salvador")
#: Up to these, the silence reads in minutes and then in hours; beyond, in days.
_MINUTES_SHOWN = 120
_HOURS_SHOWN = 48


@dataclass(frozen=True, slots=True)
class Alarm:
    at: datetime
    code: str


@dataclass(frozen=True, slots=True)
class VehicleSignal:
    now: datetime
    last_update: datetime | None
    #: Ignition in the last position, when the device reports it.
    ignition: bool | None = None
    alarms: Sequence[Alarm] = ()


def _clock(value: datetime) -> str:
    return value.astimezone(_LOCAL).strftime("%H:%M")


def _silence(delta: timedelta) -> str:
    minutes = max(int(delta.total_seconds() // 60), 0)
    if minutes < _MINUTES_SHOWN:
        return f"{minutes} min"
    hours = minutes // 60
    return f"{hours} h" if hours < _HOURS_SHOWN else f"{hours // 24} días"


def evaluate_vehicle_signal(signal: VehicleSignal) -> Condition | None:
    """The ``gps_silent`` condition, or ``None`` while the device reports (or never did)."""
    last = signal.last_update
    if last is None or signal.now - last < VEHICLE_SILENCE:
        return None
    local = last.astimezone(_LOCAL)
    moment = (
        f"desde las {local:%H:%M}"
        if signal.now - last < timedelta(days=1)
        else f"desde el {local:%d/%m/%Y} a las {local:%H:%M}"
    )
    since = f"Sin reportar {moment} ({_silence(signal.now - last)})"
    details: dict[str, object] = {"last_update": last.isoformat(), "ignition": signal.ignition}
    disconnects = [
        alarm
        for alarm in signal.alarms
        if alarm.code in DISCONNECT_ALARMS and alarm.at >= last - ALARM_WINDOW
    ]
    if disconnects:
        alarm = max(disconnects, key=lambda item: item.at)
        return Condition(
            "gps_silent",
            "critical",
            f"{since}. Antes de callar avisó «{DISCONNECT_ALARMS[alarm.code]}» a las "
            f"{_clock(alarm.at)}: posible desconexión del equipo.",
            {**details, "cause": "disconnected", "alarm": alarm.code},
        )
    if signal.ignition is False:
        return Condition(
            "gps_silent",
            "info",
            f"{since}. El motor estaba apagado: puede ser normal si el equipo ahorra batería.",
            {**details, "cause": "parked"},
        )
    return Condition(
        "gps_silent",
        "warning",
        f"{since}"
        + (" con el motor encendido" if signal.ignition else "")
        + ": perdió la cobertura o el equipo se apagó.",
        {**details, "cause": "lost"},
    )

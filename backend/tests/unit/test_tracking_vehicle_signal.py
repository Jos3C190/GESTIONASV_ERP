from datetime import UTC, datetime, timedelta

from app.application.tracking.vehicle_signal import (
    Alarm,
    VehicleSignal,
    evaluate_vehicle_signal,
)

#: 15:00 UTC is 09:00 in El Salvador.
NOW = datetime(2026, 12, 8, 15, 0, tzinfo=UTC)


def _signal(minutes_ago: int | None, **extra: object) -> VehicleSignal:
    last = None if minutes_ago is None else NOW - timedelta(minutes=minutes_ago)
    return VehicleSignal(now=NOW, last_update=last, **extra)  # type: ignore[arg-type]


def test_reporting_or_never_reported_does_not_alert() -> None:
    assert evaluate_vehicle_signal(_signal(None)) is None
    assert evaluate_vehicle_signal(_signal(29)) is None


def test_silence_with_engine_on_reads_as_lost_coverage() -> None:
    condition = evaluate_vehicle_signal(_signal(40, ignition=True))
    assert condition is not None
    assert condition.kind == "gps_silent"
    assert condition.severity == "warning"
    assert condition.message == (
        "Sin reportar desde las 08:20 (40 min) con el motor encendido: "
        "perdió la cobertura o el equipo se apagó."
    )
    assert condition.details["cause"] == "lost"


def test_silence_without_ignition_data_does_not_claim_the_engine_state() -> None:
    condition = evaluate_vehicle_signal(_signal(30))
    assert condition is not None
    assert "motor" not in condition.message
    assert condition.severity == "warning"


def test_engine_off_is_informative() -> None:
    condition = evaluate_vehicle_signal(_signal(180, ignition=False))
    assert condition is not None
    assert condition.severity == "info"
    assert condition.message.startswith("Sin reportar desde las 06:00 (3 h).")
    assert condition.details["cause"] == "parked"


def test_power_cut_before_the_silence_points_to_a_disconnection() -> None:
    last = NOW - timedelta(minutes=50)
    condition = evaluate_vehicle_signal(
        _signal(
            50,
            ignition=False,
            alarms=[
                Alarm(last - timedelta(hours=5), "tampering"),  # vieja: no explica nada
                Alarm(last - timedelta(minutes=2), "powerCut"),
                Alarm(last - timedelta(minutes=1), "overspeed"),  # no es de desconexión
            ],
        )
    )
    assert condition is not None
    assert condition.severity == "critical"
    assert "«corte de energía» a las 08:08" in condition.message
    assert condition.details["alarm"] == "powerCut"


def test_long_silence_shows_the_date() -> None:
    condition = evaluate_vehicle_signal(_signal(3 * 24 * 60, ignition=True))
    assert condition is not None
    assert condition.message.startswith("Sin reportar desde el 05/12/2026 a las 09:00 (3 días)")

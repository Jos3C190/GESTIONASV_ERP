"""The dashboard counts days in El Salvador time, not in UTC."""

from datetime import UTC, date, datetime

from app.api.v1.routers.dashboard import SERIES_DAYS, local_day_window


def test_evening_in_el_salvador_is_still_today() -> None:
    # 03:00 UTC del 8 de diciembre = 21:00 del 7 de diciembre en El Salvador.
    today, start, end, series_start, series_start_ts = local_day_window(
        datetime(2026, 12, 8, 3, 0, tzinfo=UTC)
    )
    assert today == date(2026, 12, 7)
    assert start.astimezone(UTC) == datetime(2026, 12, 7, 6, 0, tzinfo=UTC)
    assert end.astimezone(UTC) == datetime(2026, 12, 8, 6, 0, tzinfo=UTC)
    assert (today - series_start).days == SERIES_DAYS - 1
    assert series_start_ts.astimezone(UTC) == datetime(2026, 9, 9, 6, 0, tzinfo=UTC)


def test_morning_utc_matches_local_day() -> None:
    today, start, _end, _series_start, _ts = local_day_window(
        datetime(2026, 12, 8, 15, 0, tzinfo=UTC)
    )
    assert today == date(2026, 12, 8)
    assert start.astimezone(UTC) == datetime(2026, 12, 8, 6, 0, tzinfo=UTC)

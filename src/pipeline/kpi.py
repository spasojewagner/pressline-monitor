"""Time-weighted shift attribution and explicit OEE math."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("Europe/Belgrade")


def shift_key(ts: datetime) -> tuple[str, str]:
    local = ts.astimezone(ZONE)
    hour = local.hour
    if hour < 6:
        return (local - timedelta(days=1)).date().isoformat(), "C"
    return local.date().isoformat(), "A" if hour < 14 else "B" if hour < 22 else "C"


def split_interval(start: datetime, end: datetime) -> Iterator[tuple[str, str, float]]:
    while start < end:
        day, shift = shift_key(start)
        local = start.astimezone(ZONE)
        hour = {"A": 14, "B": 22, "C": 6}[shift]
        boundary = local.replace(hour=hour, minute=0, second=0, microsecond=0)
        if boundary <= local:
            boundary += timedelta(days=1)
        stop = min(end, boundary.astimezone(UTC))
        yield day, shift, (stop - start).total_seconds()
        start = stop


def oee(planned_s: float, run_s: float, ideal_s: float, good: int, scrap: int) -> dict[str, float]:
    total = good + scrap
    availability = run_s / planned_s if planned_s > 0 else 0.0
    performance = ideal_s / run_s if run_s > 0 else 0.0
    quality = good / total if total > 0 else 0.0
    # Do not hide upstream timing/count problems by clamping performance to 100%.
    return {
        "availability": availability,
        "performance": performance,
        "quality": quality,
        "oee": availability * performance * quality,
    }

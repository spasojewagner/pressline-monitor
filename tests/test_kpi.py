from datetime import datetime, timedelta

import pytest

from src.pipeline.kpi import oee, shift_key, split_interval


@pytest.mark.parametrize(
    "planned,run,ideal,good,scrap,expected",
    [
        (100, 80, 60, 90, 10, 0.54),
        (100, 100, 100, 100, 0, 1),
        (100, 0, 0, 0, 0, 0),
        (0, 0, 0, 0, 0, 0),
        (100, 80, 60, 0, 100, 0),
        (100, 80, 120, 100, 0, 1.2),
        (100, 50, 40, 75, 25, 0.3),
        (3600, 3000, 2400, 990, 10, 0.66),
    ],
)
def test_oee(planned, run, ideal, good, scrap, expected):
    assert oee(planned, run, ideal, good, scrap)["oee"] == pytest.approx(expected)


@pytest.mark.parametrize("scale", [1, 2, 5, 10, 60])
def test_time_unit_invariance(scale):
    assert oee(100 * scale, 80 * scale, 60 * scale, 90, 10)["oee"] == pytest.approx(0.54)


@pytest.mark.parametrize(
    "hour,day,shift",
    [
        (0, "2026-11-01", "C"),
        (5, "2026-11-01", "C"),
        (6, "2026-11-02", "A"),
        (13, "2026-11-02", "A"),
        (14, "2026-11-02", "B"),
        (21, "2026-11-02", "B"),
        (22, "2026-11-02", "C"),
        (23, "2026-11-02", "C"),
    ],
)
def test_shift_attribution(hour, day, shift):
    assert shift_key(datetime.fromisoformat(f"2026-11-02T{hour:02}:00:00+01:00")) == (day, shift)


@pytest.mark.parametrize("hours", [1, 8, 12, 24, 48, 72])
def test_interval_conservation(hours):
    start = datetime.fromisoformat("2026-11-01T04:30:00+00:00")
    result = list(split_interval(start, start + timedelta(hours=hours)))
    assert sum(r[2] for r in result) == hours * 3600
    assert all(0 < r[2] <= 8 * 3600 for r in result)


@pytest.mark.parametrize(
    "start,end,seconds",
    [
        ("2026-10-24T22:00:00Z", "2026-10-25T06:00:00Z", 28800),
        ("2026-03-28T22:00:00Z", "2026-03-29T06:00:00Z", 28800),
    ],
)
def test_dst_elapsed_seconds(start, end, seconds):
    assert (
        sum(
            r[2] for r in split_interval(datetime.fromisoformat(start), datetime.fromisoformat(end))
        )
        == seconds
    )

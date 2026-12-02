import json
from datetime import UTC, datetime

import pytest

from src.pipeline.validation import validate

BASE = {
    "kind": "stroke",
    "message_id": "test",
    "timestamp": "2026-11-01T05:10:00+00:00",
    "line": "L1",
    "die_id": "D100",
    "part_no": "P100",
    "stroke_counter": 5,
    "stroke_count": 2,
    "strokes_since_sharpening": 5,
    "episode": 0,
    "tonnage_kN": 11000.0,
    "cycle_time_s": 31.2,
    "vibration_mm_s": 2.0,
}


def check(event):
    return validate(json.dumps(event).encode(), datetime(2026, 12, 1, tzinfo=UTC))


@pytest.mark.parametrize("field", list(BASE))
def test_missing_required_field(field):
    obj = dict(BASE)
    obj.pop(field)
    assert check(obj)[1] == "R01"


@pytest.mark.parametrize(
    "field,value",
    [
        ("tonnage_kN", -1),
        ("tonnage_kN", 0),
        ("tonnage_kN", 20001),
        ("tonnage_kN", float("nan")),
        ("tonnage_kN", float("inf")),
        ("cycle_time_s", 0),
        ("cycle_time_s", -3),
        ("cycle_time_s", 301),
        ("vibration_mm_s", -1),
        ("vibration_mm_s", 51),
        ("stroke_count", 0),
        ("stroke_count", -1),
        ("stroke_counter", 1),
        ("strokes_since_sharpening", 1),
        ("episode", -1),
    ],
)
def test_range_failures(field, value):
    assert check({**BASE, field: value})[1] == "R02"


@pytest.mark.parametrize(
    "field,value",
    [
        ("line", "L9"),
        ("die_id", "D999"),
        ("part_no", "P999"),
        ("die_id", "D101"),
        ("part_no", "P200"),
        ("line", "L2"),
    ],
)
def test_identity_mismatches(field, value):
    assert check({**BASE, field: value})[1] == "R03"


@pytest.mark.parametrize(
    "timestamp",
    [
        "yesterday",
        "2026-11-01T05:10:00",
        "2019-01-01T00:00:00Z",
        "2099-01-01T00:00:00Z",
        "",
        "2026-99-99",
    ],
)
def test_timestamp_failures(timestamp):
    assert check({**BASE, "timestamp": timestamp})[1] == "R04"


@pytest.mark.parametrize("field", ["stroke_count", "stroke_counter", "episode"])
@pytest.mark.parametrize("value", ["1", 1.5, True, None])
def test_strict_types(field, value):
    assert check({**BASE, field: value})[1] == "R01"


@pytest.mark.parametrize("raw", [b"not json", b"[]", b"null", b"{}", b"\xff", b"42"])
def test_unparseable(raw):
    assert validate(raw)[1] == "R01"


@pytest.mark.parametrize(
    "good,scrap,defect,rule",
    [
        (2, 0, None, ""),
        (1, 1, "BURR", ""),
        (-1, 1, "BURR", "R02"),
        (2, -1, None, "R02"),
        (0, 0, None, "R02"),
        (1, 1, None, "R02"),
        (1, 1, "UNKNOWN", "R02"),
        (2, 0, "BURR", "R02"),
    ],
)
def test_quality_counts(good, scrap, defect, rule):
    event = {k: BASE[k] for k in ("message_id", "timestamp", "line", "die_id", "part_no")}
    assert (
        check(
            {
                **event,
                "kind": "quality",
                "good_count": good,
                "scrap_count": scrap,
                "defect_code": defect,
            }
        )[1]
        == rule
    )


@pytest.mark.parametrize(
    "state,reason,rule",
    [
        ("RUNNING", None, ""),
        ("RUNNING", "DIE_CHANGE", "R02"),
        ("DOWN", "BREAKDOWN_MECH", ""),
        ("IDLE", "PLANNED_BREAK", ""),
        ("DOWN", None, "R02"),
        ("DOWN", "ALIEN", "R02"),
        ("BROKEN", None, "R01"),
    ],
)
def test_states(state, reason, rule):
    event = {k: BASE[k] for k in ("message_id", "timestamp", "line")}
    assert check({**event, "kind": "state", "state": state, "reason": reason})[1] == rule


def test_timezone_normalization():
    result, rule, _ = check({**BASE, "timestamp": "2026-11-01T06:10:00+01:00"})
    assert not rule
    assert result["timestamp"] == BASE["timestamp"]

import json
from datetime import UTC, datetime

import pytest

from src.simulator.engine import Simulator


@pytest.mark.parametrize("seed", [0, 1, 7, 42, 99])
def test_replay(seed):
    assert list(Simulator(seed).events(0.02)) == list(Simulator(seed).events(0.02))


@pytest.mark.parametrize("seed", range(10))
def test_conservation(seed):
    rows = [json.loads(raw) for _, raw in Simulator(seed, 0).events(0.03)]
    strokes = sum(r["stroke_count"] for r in rows if r["kind"] == "stroke")
    produced = sum(r["good_count"] + r["scrap_count"] for r in rows if r["kind"] == "quality")
    assert strokes == produced > 0
    assert {r["line"] for r in rows} == {"L1", "L2", "L3"}


@pytest.mark.parametrize("seed", range(5))
def test_faults_and_truth(seed):
    sim = Simulator(seed, 0.4)
    rows = list(sim.events(0.2))
    raws = [raw for _, raw in rows]
    assert len(raws) > len(set(raws))
    assert any('"die_id":"UNKNOWN"' in r for r in raws)


def test_naive_start_refused():
    with pytest.raises(ValueError):
        list(Simulator().events(1, datetime(2026, 1, 1)))


def test_shift_breaks():
    rows = [
        json.loads(raw)
        for _, raw in Simulator(problem_rate=0).events(0.15, datetime(2026, 11, 1, 5, tzinfo=UTC))
    ]
    assert any(r.get("reason") == "PLANNED_BREAK" for r in rows)
    assert any(r.get("reason") == "DIE_CHANGE" for r in rows)

import base64
import json

from deltalake import DeltaTable
from sqlalchemy import func, insert, select

from src.api.queries import data_quality, read
from src.maintenance.service import transition
from src.pipeline.jobs import gold_job, ingest_batch, run_pipeline, silver_job, sync_lake
from src.simulator.engine import Simulator
from src.storage import audit, bronze, dies, engine, orders, rejects, silver


def count(table):
    with engine().connect() as conn:
        return conn.execute(select(func.count()).select_from(table)).scalar_one()


def test_raw_bytes_delta_replay(db, tmp_path):
    raw = b' {"not_valid": "retained exactly"} \n'
    ingest_batch([("plant/L1/events", raw), ("plant/L1/events", b"\xff")])
    sync_lake()
    assert sync_lake() == 0
    lake = DeltaTable(str(tmp_path / "lake/bronze/events")).to_pyarrow_table()
    assert base64.b64decode(lake.to_pylist()[0]["payload_b64"]) in {raw, b"\xff"}
    # Crash after Delta commit, before outbox mark: replay must merge without duplicates.
    with engine().begin() as conn:
        conn.execute(bronze.update().values(lake_written=0))
    sync_lake()
    assert DeltaTable(str(tmp_path / "lake/bronze/events")).count() == 2


def test_dedup_and_invalid_accounting(db):
    rows = list(Simulator(problem_rate=0).events(0.01))
    ingest_batch(rows + rows + [("plant/L1/events", "bad")])
    silver_job()
    assert count(silver) == len(rows)
    assert count(rejects) == len(rows) + 1
    report = data_quality("2020-01-01", "2030-01-01")
    assert sum(r["accepted"] + r["rejected"] for r in report) == count(bronze)


def test_two_day_integration(db):
    rows = list(Simulator(42).events(2))
    ingest_batch(rows)
    run_pipeline()
    assert count(bronze) == len(rows)
    assert count(silver) + count(rejects) == len(rows)
    before = read("v_oee", "ORDER BY line, day, shift")
    assert len(before) == 18
    assert all(0 < r["oee"] < 1 for r in before)
    run_pipeline()
    assert read("v_oee", "ORDER BY line, day, shift") == before
    assert count(dies) == 6
    # Golden two-day seed, including the deliberate telemetry faults.
    expected = {
        "L1": (4651, 57, 0.889006083682096),
        "L2": (6392, 86, 0.8608621316592913),
        "L3": (8219, 95, 0.8393433237019998),
    }
    import pytest

    from src.api.queries import summarize

    for line, (good, scrap, score) in expected.items():
        summary = summarize([r for r in before if r["line"] == line])
        assert summary["good"] == good
        assert summary["scrap"] == scrap
        assert summary["oee"] == pytest.approx(score)


def test_late_events_repair_gold(db):
    rows = list(Simulator(42, 0).events(0.1))
    ingest_batch(rows[100:])
    silver_job()
    gold_job()
    ingest_batch(rows[:100])
    silver_job()
    gold_job()
    result = read("v_oee")
    expected_good = sum(json.loads(raw).get("good_count", 0) for _, raw in rows)
    assert sum(r["good"] for r in result) == expected_good


def test_work_order_audit_and_reset(db):
    with engine().begin() as conn:
        conn.execute(
            insert(dies).values(
                die_id="D100", total_strokes=4000, since_maintenance=3900, remaining_pct=2.5
            )
        )
        conn.execute(insert(orders).values(id=1, die_id="D100", trigger_key="test", status="OPEN"))
    transition(1, "approve", "tech", "maintenance")
    transition(1, "start", "tech", "maintenance")
    assert transition(1, "close", "tech", "maintenance")["closed_counter"] == 4000
    assert count(audit) == 3
    assert read("v_dies")[0]["since_maintenance"] == 0

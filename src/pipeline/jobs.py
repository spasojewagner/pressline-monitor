"""Durable ingestion with replayable Delta outbox and incremental silver cursor."""

import base64
import json
import os
from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import duckdb
import pyarrow as pa
from deltalake import DeltaTable, write_deltalake
from sqlalchemy import RowMapping, delete, insert, select, update

from src.pipeline.kpi import oee, shift_key, split_interval
from src.pipeline.validation import validate
from src.settings import plant
from src.storage import bronze, engine, metrics, pareto, rejects, silver, watermarks


def ingest_batch(items: Sequence[tuple[str, str | bytes]]) -> int:
    if not items:
        return 0
    received = datetime.now(UTC).isoformat()
    with engine().begin() as conn:
        conn.execute(
            insert(bronze),
            [
                {
                    "topic": topic,
                    "payload": raw.encode() if isinstance(raw, str) else raw,
                    "received_at": received,
                    "lake_written": 0,
                }
                for topic, raw in items
            ],
        )
    return len(items)


def sync_lake() -> int:
    """Single worker only. Merge by bronze id repairs crash after Delta commit.

    Incoming payload bytes are base64 encoded, never parsed or rewritten in bronze.
    Partition metadata comes from the topic and receipt/event date where parseable.
    """
    path = Path(os.getenv("LAKE_DIR", "lake")) / "bronze" / "events"
    total = 0
    while True:
        with engine().connect() as conn:
            rows: list[RowMapping] = list(
                conn.execute(
                    select(bronze)
                    .where(bronze.c.lake_written == 0)
                    .order_by(bronze.c.id)
                    .limit(10000)
                )
                .mappings()
                .all()
            )
        if not rows:
            break
        records = []
        for row in rows:
            day = row["received_at"][:10]
            try:
                obj = json.loads(row["payload"])
                day = datetime.fromisoformat(obj["timestamp"]).date().isoformat()
            except (ValueError, KeyError, TypeError, UnicodeDecodeError):
                pass
            segments = row["topic"].split("/")
            records.append(
                {
                    "bronze_id": row["id"],
                    "topic": row["topic"],
                    "payload_b64": base64.b64encode(row["payload"]).decode(),
                    "received_at": row["received_at"],
                    "date": day,
                    "line": segments[1] if len(segments) == 3 else "unknown",
                }
            )
        arrow = pa.Table.from_pylist(records)
        if (path / "_delta_log").exists():
            DeltaTable(str(path)).merge(
                arrow,
                "target.bronze_id = source.bronze_id",
                source_alias="source",
                target_alias="target",
            ).when_not_matched_insert_all().execute()
        else:
            write_deltalake(str(path), arrow, partition_by=["date", "line"])
        with engine().begin() as conn:
            conn.execute(
                update(bronze)
                .where(bronze.c.id.in_([r["id"] for r in rows]))
                .values(lake_written=1)
            )
        total += len(rows)
    return total


def silver_job() -> set[str]:
    affected: set[str] = set()
    while True:
        with engine().begin() as conn:
            cursor = (
                conn.execute(
                    select(watermarks.c.value).where(watermarks.c.name == "silver")
                ).scalar_one_or_none()
                or 0
            )
            batch = (
                conn.execute(
                    select(bronze).where(bronze.c.id > cursor).order_by(bronze.c.id).limit(10000)
                )
                .mappings()
                .all()
            )
            if not batch:
                break
            known = set(
                conn.execute(select(silver.c.message_id, silver.c.line, silver.c.timestamp))
                .tuples()
                .all()
            )
            accepted, rejected = [], []
            for row in batch:
                event, rule, detail = validate(row["payload"])
                segments = row["topic"].split("/")
                line = segments[1] if len(segments) == 3 else "unknown"
                day = row["received_at"][:10]
                try:
                    day = str(json.loads(row["payload"]).get("timestamp", day))[:10]
                except (ValueError, AttributeError, UnicodeDecodeError):
                    pass
                if event is not None:
                    key = (event["message_id"], event["line"], event["timestamp"])
                    if key in known:
                        rule, detail = "R05", "Duplicate message id + line + timestamp"
                    elif event["line"] != line:
                        rule, detail = "R03", "Topic line does not match payload"
                    else:
                        known.add(key)
                        accepted.append(
                            {
                                "bronze_id": row["id"],
                                "message_id": key[0],
                                "line": key[1],
                                "timestamp": key[2],
                                "kind": event["kind"],
                                "payload": event,
                            }
                        )
                        affected.add(key[1])
                if rule:
                    rejected.append(
                        {
                            "bronze_id": row["id"],
                            "line": line,
                            "day": day,
                            "rule_id": rule,
                            "detail": detail,
                        }
                    )
            if accepted:
                conn.execute(insert(silver), accepted)
            if rejected:
                conn.execute(insert(rejects), rejected)
            conn.execute(delete(watermarks).where(watermarks.c.name == "silver"))
            conn.execute(insert(watermarks).values(name="silver", value=batch[-1]["id"]))
    return affected


def gold_job() -> None:
    """Rebuild only dirty lines atomically; event-time replay repairs late arrivals.

    Dirty-line watermarks use silver IDs, not timestamps, so late data is not lost.
    A crash before commit leaves the gold watermark unchanged.
    """
    parts = {p["part_no"]: p for p in plant()["parts"]}
    with engine().begin() as conn:
        cursor = (
            conn.execute(
                select(watermarks.c.value).where(watermarks.c.name == "gold")
            ).scalar_one_or_none()
            or 0
        )
        latest = conn.execute(select(silver.c.id).order_by(silver.c.id.desc()).limit(1)).scalar()
        lines: list[str] = list(
            conn.execute(select(silver.c.line).where(silver.c.id > cursor).distinct()).scalars()
        )
        for line in list(lines):
            rows: list[dict[str, Any]] = list(
                conn.execute(
                    select(silver.c.payload)
                    .where(silver.c.line == line)
                    .order_by(silver.c.timestamp, silver.c.id)
                )
                .scalars()
                .all()
            )
            events: list[dict[str, Any]] = list(rows)
            if not events:
                continue
            groups: dict[tuple[str, str], dict[str, Any]] = defaultdict(
                lambda: {
                    "planned_s": 0.0,
                    "run_s": 0.0,
                    "repair_s": 0.0,
                    "breakdowns": 0,
                    "good": 0,
                    "scrap": 0,
                    "ideal_s": 0.0,
                }
            )
            losses: dict[tuple[str, str, str], float] = defaultdict(float)
            end = datetime.fromisoformat(events[-1]["timestamp"]) + timedelta(minutes=1)
            states = [e for e in events if e["kind"] == "state"]
            for i, state in enumerate(states):
                start = datetime.fromisoformat(state["timestamp"])
                stop = (
                    datetime.fromisoformat(states[i + 1]["timestamp"])
                    if i + 1 < len(states)
                    else end
                )
                failure = str(state["reason"]).startswith("BREAKDOWN")
                for day, shift, seconds in split_interval(start, stop):
                    group = groups[day, shift]
                    if state["reason"] != "PLANNED_BREAK":
                        group["planned_s"] += seconds
                    if state["state"] == "RUNNING":
                        group["run_s"] += seconds
                    elif state["reason"] != "PLANNED_BREAK":
                        losses[day, "downtime", state["reason"]] += seconds
                    if failure:
                        group["repair_s"] += seconds
                if failure:
                    groups[shift_key(start)]["breakdowns"] += 1
            # DuckDB performs SQL aggregation of quality batches in the lakehouse job.
            quality_rows = []
            for e in events:
                if e["kind"] == "quality":
                    day, shift = shift_key(datetime.fromisoformat(e["timestamp"]))
                    quality_rows.append(
                        {
                            "day": day,
                            "shift": shift,
                            "good": e["good_count"],
                            "scrap": e["scrap_count"],
                            "ideal_s": (e["good_count"] + e["scrap_count"])
                            * parts[e["part_no"]]["ideal_cycle_s"],
                        }
                    )
                    if e["scrap_count"]:
                        losses[day, "scrap", e["defect_code"]] += e["scrap_count"]
            if quality_rows:
                with duckdb.connect() as db:
                    db.register("quality_batches", pa.Table.from_pylist(quality_rows))
                    totals = db.execute(
                        "SELECT day, shift, sum(good), sum(scrap), sum(ideal_s) "
                        "FROM quality_batches GROUP BY day, shift"
                    ).fetchall()
                for day, shift, good, scrap, ideal in totals:
                    groups[day, shift].update(good=good, scrap=scrap, ideal_s=ideal)
            conn.execute(delete(metrics).where(metrics.c.line == line))
            conn.execute(delete(pareto).where(pareto.c.line == line))
            for (day, shift), g in groups.items():
                values = oee(g["planned_s"], g["run_s"], g["ideal_s"], g["good"], g["scrap"])
                conn.execute(
                    insert(metrics).values(
                        line=line,
                        day=day,
                        shift=shift,
                        **g,
                        **values,
                        mtbf_s=g["run_s"] / g["breakdowns"] if g["breakdowns"] else None,
                        mttr_s=g["repair_s"] / g["breakdowns"] if g["breakdowns"] else None,
                    )
                )
            if losses:
                conn.execute(
                    insert(pareto),
                    [
                        {"line": line, "day": d, "kind": k, "reason": r, "value": v}
                        for (d, k, r), v in losses.items()
                    ],
                )
        if latest:
            conn.execute(delete(watermarks).where(watermarks.c.name == "gold"))
            conn.execute(insert(watermarks).values(name="gold", value=latest))


def run_pipeline() -> None:
    sync_lake()
    silver_job()
    gold_job()
    from src.maintenance.service import maintain

    maintain()

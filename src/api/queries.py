"""Bound, allow-listed SQL over read-only views. No caller supplied SQL."""

from typing import Any

from sqlalchemy import text

from src.pipeline.kpi import oee
from src.settings import plant
from src.storage import engine, qualified


def read(view: str, suffix: str = "", **params: Any) -> list[dict[str, Any]]:
    allowed = {
        "v_oee",
        "v_pareto",
        "v_dies",
        "v_events",
        "v_rejects",
        "v_work_orders",
        "v_audit",
        "v_alerts",
    }
    if view not in allowed:
        raise ValueError("Unknown view")
    with engine().connect() as conn:
        # A database read-only transaction protects even against accidental query mutations.
        if engine().dialect.name == "postgresql":
            conn.execute(text("SET TRANSACTION READ ONLY"))
        result = conn.execute(text(f"SELECT * FROM {qualified('app', view)} {suffix}"), params)
        return [dict(row) for row in result.mappings()]


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    sums = {
        key: sum(float(r[key] or 0) for r in rows)
        for key in ("planned_s", "run_s", "ideal_s", "good", "scrap", "breakdowns", "repair_s")
    }
    return {
        **sums,
        **oee(
            sums["planned_s"], sums["run_s"], sums["ideal_s"], int(sums["good"]), int(sums["scrap"])
        ),
        "mtbf_s": sums["run_s"] / sums["breakdowns"] if sums["breakdowns"] else None,
        "mttr_s": sums["repair_s"] / sums["breakdowns"] if sums["breakdowns"] else None,
    }


def lines() -> list[dict[str, Any]]:
    rows = read("v_oee", "ORDER BY day DESC")
    latest_day = rows[0]["day"] if rows else None
    events = read("v_events", "WHERE kind = :kind ORDER BY timestamp DESC", kind="state")
    latest_state: dict[str, Any] = {}
    import json

    for e in events:
        latest_state.setdefault(
            e["line"], json.loads(e["payload"]) if isinstance(e["payload"], str) else e["payload"]
        )
    return [
        {
            **line,
            "day": latest_day,
            "summary": summarize(
                [r for r in rows if r["line"] == line["id"] and r["day"] == latest_day]
            ),
            "state": latest_state.get(line["id"], {}).get("state", "UNKNOWN"),
            "last_seen": latest_state.get(line["id"], {}).get("timestamp"),
        }
        for line in plant()["lines"]
    ]


def pareto_rows(kind: str, line: str | None, start: str, end: str) -> list[dict[str, Any]]:
    rows = read(
        "v_pareto",
        "WHERE kind = :kind AND day >= :start AND day <= :end"
        + (" AND line = :line" if line is not None else ""),
        kind=kind,
        start=start,
        end=end,
        line=line,
    )
    grouped: dict[str, float] = {}
    for row in rows:
        grouped[row["reason"]] = grouped.get(row["reason"], 0.0) + row["value"]
    return [
        {"reason": reason, "value": value}
        for reason, value in sorted(grouped.items(), key=lambda kv: -kv[1])
    ]


def data_quality(start: str, end: str) -> list[dict[str, Any]]:
    # Aggregate in SQL to keep the raw event payload off dashboard responses.
    with engine().connect() as conn:
        if engine().dialect.name == "postgresql":
            conn.execute(text("SET TRANSACTION READ ONLY"))
        accepted = (
            conn.execute(
                text(
                    f"SELECT line, substr(timestamp, 1, 10) AS day, COUNT(*) AS accepted "
                    f"FROM {qualified('app', 'v_events')} WHERE substr(timestamp, 1, 10) "
                    "BETWEEN :start AND :end GROUP BY line, substr(timestamp, 1, 10)"
                ),
                {"start": start, "end": end},
            )
            .mappings()
            .all()
        )
        rejected = (
            conn.execute(
                text(
                    "SELECT line, day, rule_id, COUNT(*) AS count "
                    f"FROM {qualified('app', 'v_rejects')} "
                    "WHERE day BETWEEN :start AND :end GROUP BY line, day, rule_id"
                ),
                {"start": start, "end": end},
            )
            .mappings()
            .all()
        )
    groups: dict[tuple[str, str], dict[str, Any]] = {}
    for row in accepted:
        groups[row["line"], row["day"]] = {**row, "rejected": 0, "rules": {}}
    for row in rejected:
        group = groups.setdefault(
            (row["line"], row["day"]),
            {"line": row["line"], "day": row["day"], "accepted": 0, "rejected": 0, "rules": {}},
        )
        group["rejected"] += row["count"]
        group["rules"][row["rule_id"]] = row["count"]
    return sorted(groups.values(), key=lambda r: (r["day"], r["line"]))

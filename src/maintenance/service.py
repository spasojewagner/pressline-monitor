"""Transactional work-order state transitions with optimistic concurrency."""

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete, insert, select, update

from src.maintenance.detection import detect
from src.settings import plant
from src.storage import alerts, audit, dies, engine, orders, silver

TRANSITIONS = {"OPEN": "APPROVED", "APPROVED": "IN_PROGRESS", "IN_PROGRESS": "DONE"}


def next_status(current: str, action: str, role: str) -> str:
    if role not in {"maintenance", "admin"}:
        raise PermissionError("Maintenance or admin role required")
    target = {"approve": "APPROVED", "start": "IN_PROGRESS", "close": "DONE"}.get(action)
    if target is None or TRANSITIONS.get(current) != target:
        raise ValueError(f"Cannot {action} work order in {current}")
    return target


def maintain() -> None:
    with engine().begin() as conn:
        events: list[dict[str, Any]] = list(
            conn.execute(
                select(silver.c.payload)
                .where(silver.c.kind == "stroke")
                .order_by(silver.c.timestamp, silver.c.id)
            ).scalars()
        )
        if not events:
            return
        detected = detect(events)
        existing = set(conn.execute(select(alerts.c.die_id, alerts.c.episode)).tuples())
        new = [a for a in detected if (a["die_id"], a["episode"]) not in existing]
        if new:
            conn.execute(insert(alerts), new)
        latest: dict[str, Any] = {}
        first: dict[str, dict[str, Any]] = {}
        for event in events:
            die = event["die_id"]
            first.setdefault(die, event)
            # Never let a timestamp fault move a physical counter backwards.
            if die not in latest or event["stroke_counter"] > latest[die]["stroke_counter"]:
                latest[die] = event
        parts = {p["die_id"]: p for p in plant()["parts"]}
        conn.execute(delete(dies))
        all_orders = list(conn.execute(select(orders)).mappings())
        for die, e in latest.items():
            p = parts[die]
            closed = max(
                (
                    o["closed_counter"] or 0
                    for o in all_orders
                    if o["die_id"] == die and o["status"] == "DONE"
                ),
                default=0,
            )
            # Physical sharpening in simulator and human closing both establish baselines.
            physical_baseline = e["stroke_counter"] - e["strokes_since_sharpening"]
            since = max(0, e["stroke_counter"] - max(closed, physical_baseline))
            elapsed = (
                datetime.fromisoformat(e["timestamp"])
                - datetime.fromisoformat(first[die]["timestamp"])
            ).total_seconds() / 86400
            daily_rate = (e["stroke_counter"] - first[die]["stroke_counter"]) / max(elapsed, 1)
            remaining = max(0, p["stroke_limit"] - since)
            forecast = (
                (
                    datetime.fromisoformat(e["timestamp"]) + timedelta(days=remaining / daily_rate)
                ).isoformat()
                if daily_rate > 0
                else None
            )
            current_alert = next(
                (
                    a
                    for a in detected
                    if a["die_id"] == die
                    and a["episode"] == e["episode"]
                    and a["stroke_counter"] > closed
                ),
                None,
            )
            conn.execute(
                insert(dies).values(
                    die_id=die,
                    part_no=p["part_no"],
                    line=e["line"],
                    stroke_limit=p["stroke_limit"],
                    total_strokes=e["stroke_counter"],
                    since_maintenance=since,
                    remaining_pct=100 * remaining / p["stroke_limit"],
                    forecast_at=forecast,
                    wear_alert=int(current_alert is not None),
                    last_seen=e["timestamp"],
                )
            )
            if current_alert or since >= 0.9 * p["stroke_limit"]:
                # At most one active order per die, and no repeat after a completed episode.
                trigger = f"{die}:{e['episode']}:{max(closed, physical_baseline)}"
                active = any(o["die_id"] == die and o["status"] != "DONE" for o in all_orders)
                if not active and not any(o["trigger_key"] == trigger for o in all_orders):
                    created = e["timestamp"]
                    result = conn.execute(
                        insert(orders).values(
                            die_id=die,
                            trigger_key=trigger,
                            reason="WEAR_ALERT" if current_alert else "STROKE_LIMIT_90",
                            status="OPEN",
                            created_at=created,
                            updated_at=created,
                        )
                    )
                    primary_key = result.inserted_primary_key
                    assert primary_key is not None
                    conn.execute(
                        insert(audit).values(
                            order_id=primary_key[0],
                            actor="pipeline",
                            from_status=None,
                            to_status="OPEN",
                            timestamp=created,
                        )
                    )


def transition(order_id: int, action: str, actor: str, role: str) -> dict[str, Any]:
    with engine().begin() as conn:
        row = conn.execute(select(orders).where(orders.c.id == order_id)).mappings().first()
        if row is None:
            raise LookupError("Work order not found")
        target = next_status(row["status"], action, role)
        now = datetime.now(UTC).isoformat()
        values: dict[str, Any] = {"status": target, "updated_at": now}
        if target == "DONE":
            die = conn.execute(select(dies).where(dies.c.die_id == row["die_id"])).mappings().one()
            values["closed_counter"] = die["total_strokes"]
        result = conn.execute(
            update(orders)
            .where(orders.c.id == order_id, orders.c.status == row["status"])
            .values(**values)
        )
        if result.rowcount != 1:
            raise ValueError("Work order changed concurrently; refresh and retry")
        conn.execute(
            insert(audit).values(
                order_id=order_id,
                actor=actor,
                from_status=row["status"],
                to_status=target,
                timestamp=now,
            )
        )
        if target == "DONE":
            conn.execute(
                update(dies)
                .where(dies.c.die_id == row["die_id"])
                .values(since_maintenance=0, remaining_pct=100.0, wear_alert=0, forecast_at=None)
            )
        return dict(conn.execute(select(orders).where(orders.c.id == order_id)).mappings().one())

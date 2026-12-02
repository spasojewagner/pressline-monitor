"""Live MQTT publishing and fast bronze backfill."""

import argparse
import json
import time
from datetime import UTC, datetime, timedelta
from typing import Any

import paho.mqtt.client as mqtt
from paho.mqtt.enums import CallbackAPIVersion

from src.settings import data_dir
from src.simulator.engine import Simulator


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=float, default=14)
    parser.add_argument("--speed", default="600x")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--backfill", help="Duration, e.g. 30d")
    parser.add_argument("--start", help="ISO timestamp; fixed November start for backfill")
    parser.add_argument("--host", default="localhost")
    parser.add_argument(
        "--resume", action="store_true", help="Continue counters and time from silver"
    )
    args = parser.parse_args()
    sim = Simulator(args.seed)
    start = datetime.fromisoformat(args.start) if args.start else None
    if args.days <= 0 or (args.backfill and float(args.backfill.removesuffix("d")) <= 0):
        parser.error("duration must be positive")
    if args.resume:
        from sqlalchemy import select

        from src.storage import engine, silver

        with engine().connect() as conn:
            history: list[dict[str, Any]] = list(
                conn.execute(
                    select(silver.c.payload)
                    .where(silver.c.kind == "stroke")
                    .order_by(silver.c.timestamp)
                ).scalars()
            )
        parts = {p["die_id"]: p for p in sim.config["parts"]}
        for event in history:
            die = event["die_id"]
            sim.total[die] = max(sim.total.get(die, 0), event["stroke_counter"])
            sim.counters[die] = event["strokes_since_sharpening"]
            sim.episodes[die] = event["episode"]
            sim.failure_limits[die] = int(parts[die]["stroke_limit"])
        if history and start is None:
            start = datetime.fromisoformat(history[-1]["timestamp"]) + timedelta(minutes=1)
    if args.backfill:
        from src.pipeline.jobs import ingest_batch, run_pipeline
        from src.storage import initialize

        initialize()
        batch: list[tuple[str, str]] = []
        for item in sim.events(float(args.backfill.removesuffix("d")), start):
            batch.append(item)
            if len(batch) >= 5000:
                ingest_batch(batch)
                batch.clear()
        if batch:
            ingest_batch(batch)
        run_pipeline()
    else:
        start = start or (datetime.now(UTC) - timedelta(days=args.days)).replace(
            second=0, microsecond=0
        )
        duration = args.days
        if args.resume:
            duration = min(duration, (datetime.now(UTC) - start).total_seconds() / 86400)
            if duration < 1 / 1440:
                print("No historical interval available; waiting for plant time to advance.")
                return
        speed = float(args.speed.removesuffix("x"))
        if speed <= 0:
            parser.error("speed must be positive")
        client = mqtt.Client(CallbackAPIVersion.VERSION2)
        client.connect(args.host)
        client.loop_start()
        previous: datetime | None = None
        try:
            for topic, raw in sim.events(duration, start):
                ts = datetime.fromisoformat(json.loads(raw)["timestamp"])
                if previous and ts > previous:
                    time.sleep((ts - previous).total_seconds() / speed)
                previous = max(previous, ts) if previous else ts
                client.publish(topic, raw, qos=1).wait_for_publish()
        finally:
            client.disconnect()
            client.loop_stop()
    truth_name = "ground-truth-live.json" if args.resume else "ground-truth.json"
    (data_dir() / truth_name).write_text(json.dumps(sim.truth, indent=2))


if __name__ == "__main__":
    main()

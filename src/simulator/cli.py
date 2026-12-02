"""Live MQTT publishing and fast bronze backfill."""

import argparse
import json
import time
from datetime import UTC, datetime

import paho.mqtt.client as mqtt

from src.settings import data_dir
from src.simulator.engine import Simulator


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=float, default=14)
    parser.add_argument("--speed", default="600x")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--backfill", help="Duration, e.g. 30d")
    parser.add_argument("--start", help="ISO timestamp (default: reproducible 2026-11-01)")
    parser.add_argument("--host", default="localhost")
    args = parser.parse_args()
    sim = Simulator(args.seed)
    start = datetime.fromisoformat(args.start) if args.start else None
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
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        client.connect(args.host)
        client.loop_start()
        speed = float(args.speed.removesuffix("x"))
        if speed <= 0:
            parser.error("speed must be positive")
        previous: datetime | None = None
        try:
            for topic, raw in sim.events(
                args.days, start or datetime.now(UTC).replace(second=0, microsecond=0)
            ):
                ts = datetime.fromisoformat(json.loads(raw)["timestamp"])
                if previous and ts > previous:
                    time.sleep((ts - previous).total_seconds() / speed)
                previous = max(previous, ts) if previous else ts
                client.publish(topic, raw, qos=1).wait_for_publish()
        finally:
            client.disconnect()
            client.loop_stop()
    (data_dir() / "ground-truth.json").write_text(json.dumps(sim.truth, indent=2))


if __name__ == "__main__":
    main()

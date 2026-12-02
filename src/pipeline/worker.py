"""Single-writer MQTT consumer and scheduler. Delivery ACK follows durable bronze commit."""

import logging
import os
import queue
import time
from pathlib import Path
from typing import Any

import paho.mqtt.client as mqtt
from paho.mqtt.enums import CallbackAPIVersion

from src.pipeline.jobs import ingest_batch, run_pipeline
from src.storage import initialize

log = logging.getLogger(__name__)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    initialize()
    inbox: queue.Queue[tuple[str, bytes, int, int]] = queue.Queue(maxsize=20000)
    client = mqtt.Client(
        CallbackAPIVersion.VERSION2,
        client_id="pressline-worker",
        clean_session=False,
        manual_ack=True,
    )

    def connected(c: Any, userdata: Any, flags: Any, reason: Any, properties: Any) -> None:
        c.subscribe("plant/+/events", qos=1)

    def message(c: Any, userdata: Any, msg: Any) -> None:
        inbox.put((msg.topic, bytes(msg.payload), msg.mid, msg.qos))

    client.on_connect = connected

    def subscribed(c: Any, userdata: Any, mid: Any, reasons: Any, properties: Any) -> None:
        Path("/tmp/worker-ready").touch()

    client.on_subscribe = subscribed
    client.on_message = message
    client.connect(os.getenv("MQTT_HOST", "localhost"))
    client.loop_start()
    last = 0.0
    try:
        while True:
            batch = []
            try:
                batch.append(inbox.get(timeout=1))
                while len(batch) < 5000:
                    batch.append(inbox.get_nowait())
            except queue.Empty:
                pass
            if batch:
                ingest_batch([(t, p) for t, p, _, _ in batch])
                for _, _, mid, qos in batch:
                    client.ack(mid, qos)
            if time.monotonic() - last >= 15:
                try:
                    run_pipeline()
                except Exception:
                    log.exception("Pipeline failed; durable watermarks allow retry")
                last = time.monotonic()
    finally:
        client.disconnect()
        client.loop_stop()


if __name__ == "__main__":
    main()

"""Operational commands."""

import argparse

from src.storage import initialize


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["init", "pipeline", "demo"])
    args = parser.parse_args()
    initialize()
    if args.command == "pipeline":
        from src.pipeline.jobs import run_pipeline

        run_pipeline()
    if args.command == "demo":
        import json

        from sqlalchemy import func, select

        from src.pipeline.jobs import ingest_batch, run_pipeline
        from src.settings import data_dir
        from src.simulator.engine import Simulator
        from src.storage import bronze, engine

        with engine().connect() as conn:
            exists = conn.execute(select(func.count()).select_from(bronze)).scalar_one()
        if not exists:
            sim = Simulator()
            batch: list[tuple[str, str | bytes]] = []
            for item in sim.events(30):
                batch.append(item)
                if len(batch) >= 5000:
                    ingest_batch(batch)
                    batch.clear()
            if batch:
                ingest_batch(batch)
            (data_dir() / "ground-truth.json").write_text(json.dumps(sim.truth, indent=2))
        run_pipeline()


if __name__ == "__main__":
    main()

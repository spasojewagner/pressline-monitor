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

        from sqlalchemy import insert, select

        from src.pipeline.jobs import ingest_batch, run_pipeline
        from src.settings import data_dir
        from src.simulator.engine import Simulator
        from src.storage import engine, watermarks

        with engine().connect() as conn:
            complete = conn.execute(
                select(watermarks.c.value).where(watermarks.c.name == "demo_seed_complete")
            ).scalar_one_or_none()
        if complete is not None:
            print("Demo seed already complete; preserving existing plant history.")
            return
        if complete is None:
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
        with engine().begin() as conn:
            conn.execute(insert(watermarks).values(name="demo_seed_complete", value=1))
        print("Demo seed complete: 30 simulated days, seed 42.")


if __name__ == "__main__":
    main()

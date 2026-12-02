"""Independent seeded held-out simulation; nonzero exit if detection gate fails."""

import argparse
import json
from typing import Any

from src.maintenance.detection import detect
from src.simulator.engine import Simulator


def evaluate(days: int = 14, seed: int = 42) -> dict[str, Any]:
    sim = Simulator(seed)
    strokes = []
    from src.pipeline.validation import validate

    for _, raw in sim.events(days):
        event, _, _ = validate(raw.encode())
        if event and event["kind"] == "stroke":
            strokes.append(event)
    predicted = detect(strokes)
    # Right-censored episodes still count as true positives when onset is known.
    truth = {(t["die_id"], t["episode"]): t for t in sim.truth}
    matches = [
        a
        for a in predicted
        if (a["die_id"], a["episode"]) in truth
        and a["stroke_counter"] >= truth[a["die_id"], a["episode"]]["wear_start_counter"]
        and (
            truth[a["die_id"], a["episode"]]["failure_counter"] is None
            or a["stroke_counter"] < truth[a["die_id"], a["episode"]]["failure_counter"]
        )
    ]
    # Only onset episodes with enough observable samples to satisfy persistence are eligible.
    max_counter: dict[tuple[str, int], int] = {}
    for e in strokes:
        key = e["die_id"], e["episode"]
        max_counter[key] = max(max_counter.get(key, 0), e["stroke_counter"])
    eligible = [
        t for key, t in truth.items() if max_counter.get(key, 0) - t["wear_start_counter"] >= 150
    ]
    eligible_keys = {(t["die_id"], t["episode"]) for t in eligible}
    matched_keys = {(a["die_id"], a["episode"]) for a in matches}
    leads = [
        truth[a["die_id"], a["episode"]]["failure_counter"] - a["stroke_counter"]
        for a in matches
        if truth[a["die_id"], a["episode"]]["failure_counter"] is not None
    ]
    precision = len(matches) / len(predicted) if predicted else 0.0
    recall = len(matched_keys & eligible_keys) / len(eligible) if eligible else 0.0
    return {
        "seed": seed,
        "days": days,
        "alerts": len(predicted),
        "eligible_episodes": len(eligible),
        "true_positives": len(matches),
        "precision": precision,
        "recall": recall,
        "completed_episode_leads": len(leads),
        "mean_lead_strokes": sum(leads) / len(leads) if leads else None,
        "passed": precision >= 0.7 and recall >= 0.8,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    result = evaluate(args.days, args.seed)
    print(json.dumps(result, indent=2))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

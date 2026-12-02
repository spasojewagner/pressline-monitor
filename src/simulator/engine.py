"""One-minute telemetry batches; all physical strokes are counted in stroke_count.

Virtual timestamps, identifiers, failures and injected faults depend only on the seed
and start time. Delivery can be replayed without changing the simulated process.
"""

import json
import random
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from src.settings import plant

DEFECTS = ("CRACK", "BURR", "SPLIT", "DIMENSION", "SURFACE")
REASONS = (
    "DIE_CHANGE",
    "MATERIAL_SHORTAGE",
    "BREAKDOWN_MECH",
    "BREAKDOWN_ELEC",
    "QUALITY_HOLD",
    "PLANNED_BREAK",
)


class Simulator:
    def __init__(self, seed: int = 42, problem_rate: float | None = None) -> None:
        self.seed = seed
        self.rng = random.Random(seed)
        self.config = plant()
        self.problem_rate = self.config["problem_rate"] if problem_rate is None else problem_rate
        self.truth: list[dict[str, Any]] = []
        self.sequence = 0
        self.counters: dict[str, int] = {}
        self.total: dict[str, int] = {}
        self.episodes: dict[str, int] = {}
        self.failure_limits: dict[str, int] = {}

    def _event(self, kind: str, ts: datetime, line: str, **fields: Any) -> dict[str, Any]:
        self.sequence += 1
        return {
            "message_id": f"{self.seed}-{ts:%Y%m%d}-{self.sequence}",
            "kind": kind,
            "timestamp": ts.isoformat(),
            "line": line,
            **fields,
        }

    def _inject(self, event: dict[str, Any]) -> Iterator[str]:
        raw = json.dumps(event, separators=(",", ":"))
        if self.rng.random() >= self.problem_rate:
            yield raw
            return
        fault = self.rng.randrange(6)
        if fault == 0:
            yield raw
            yield raw
            return
        dirty = dict(event)
        if fault == 1:
            dirty.pop("line")
        elif fault == 2 and event["kind"] == "stroke":
            dirty["tonnage_kN"] = -10
        elif fault == 3 and event["kind"] == "stroke":
            dirty["cycle_time_s"] = 0
        elif fault == 4 and "die_id" in event:
            dirty["die_id"] = "UNKNOWN"
        else:
            dirty["timestamp"] = (
                datetime.fromisoformat(event["timestamp"]) - timedelta(minutes=3)
            ).isoformat()
        yield json.dumps(dirty, separators=(",", ":"))

    def events(self, days: float, start: datetime | None = None) -> Iterator[tuple[str, str]]:
        start = start or datetime(2026, 11, 1, 5, tzinfo=UTC)
        if start.tzinfo is None:
            raise ValueError("start must be timezone-aware")
        parts = {p["part_no"]: p for p in self.config["parts"]}
        previous: dict[str, tuple[str, str | None]] = {}
        for minute in range(int(days * 1440)):
            ts = start + timedelta(minutes=minute)
            local = ts.astimezone(ZoneInfo(self.config["timezone"]))
            shift_minute = ((local.hour - 6) % 8) * 60 + local.minute
            shift_index = int((ts - start).total_seconds() // (8 * 3600))
            for index, line in enumerate(self.config["lines"]):
                lid = str(line["id"])
                part = parts[line["parts"][shift_index % 2]]
                die = str(part["die_id"])
                state, reason = "RUNNING", None
                if shift_minute < self.config["die_change_minutes"]:
                    state, reason = "IDLE", "DIE_CHANGE"
                elif any(
                    b["start_minute"] <= shift_minute < b["start_minute"] + b["duration_minutes"]
                    for b in self.config["breaks"]
                ):
                    state, reason = "IDLE", "PLANNED_BREAK"
                elif 250 + index * 12 <= shift_minute < 260 + index * 14:
                    state, reason = "DOWN", ("BREAKDOWN_MECH" if index != 1 else "BREAKDOWN_ELEC")
                elif 400 <= shift_minute < 405 + index * 3:
                    state, reason = "IDLE", ("MATERIAL_SHORTAGE" if index != 2 else "QUALITY_HOLD")
                if previous.get(lid) != (state, reason) or shift_minute == 0:
                    yield from self._deliver(
                        self._event("state", ts, lid, state=state, reason=reason)
                    )
                    previous[lid] = (state, reason)
                if state != "RUNNING":
                    continue
                count = self.counters.get(die, 0)
                limit = self.failure_limits.setdefault(
                    die, int(part["stroke_limit"] * self.rng.uniform(0.94, 1.06))
                )
                wear = max(0.0, (count / limit - 0.55) / 0.45)
                cycle = float(part["ideal_cycle_s"]) * (1.04 + index * 0.025)
                # Fractional rates are accumulated, avoiding systematic rounding losses.
                strokes = int((minute + 1) * 60 / cycle) - int(minute * 60 / cycle)
                self.counters[die] = count + strokes
                self.total[die] = self.total.get(die, 0) + strokes
                episode = self.episodes.get(die, 0)
                if count < int(limit * 0.55) <= count + strokes:
                    self.truth.append(
                        {
                            "die_id": die,
                            "episode": episode,
                            "wear_start_counter": self.total[die],
                            "wear_started_at": ts.isoformat(),
                            "failure_counter": None,
                        }
                    )
                yield from self._deliver(
                    self._event(
                        "stroke",
                        ts,
                        lid,
                        die_id=die,
                        part_no=part["part_no"],
                        stroke_counter=self.total[die],
                        strokes_since_sharpening=count + strokes,
                        episode=episode,
                        stroke_count=strokes,
                        tonnage_kN=round(
                            part["nominal_tonnage"] * (1 + 0.20 * wear + self.rng.gauss(0, 0.008)),
                            2,
                        ),
                        cycle_time_s=cycle,
                        vibration_mm_s=round(2.0 + 2.5 * wear + self.rng.gauss(0, 0.06), 3),
                    )
                )
                scrap = sum(self.rng.random() < 0.012 + wear * 0.10 for _ in range(strokes))
                yield from self._deliver(
                    self._event(
                        "quality",
                        ts,
                        lid,
                        die_id=die,
                        part_no=part["part_no"],
                        good_count=strokes - scrap,
                        scrap_count=scrap,
                        defect_code=self.rng.choice(DEFECTS) if scrap else None,
                    )
                )
                if count + strokes >= limit:
                    for truth in reversed(self.truth):
                        if truth["die_id"] == die and truth["episode"] == episode:
                            truth["failure_counter"] = self.total[die]
                            truth["failure_at"] = ts.isoformat()
                            break
                    self.counters[die] = 0
                    self.episodes[die] = episode + 1
                    self.failure_limits[die] = int(
                        part["stroke_limit"] * self.rng.uniform(0.94, 1.06)
                    )
                    yield from self._deliver(
                        self._event(
                            "state",
                            ts + timedelta(seconds=59),
                            lid,
                            state="DOWN",
                            reason="BREAKDOWN_MECH",
                        )
                    )
                    previous[lid] = ("DOWN", "BREAKDOWN_MECH")

    def _deliver(self, event: dict[str, Any]) -> Iterator[tuple[str, str]]:
        for raw in self._inject(event):
            yield f"plant/{event['line']}/events", raw

"""Baseline-normalized EWMA with persistence, independent of simulator truth."""

from dataclasses import dataclass
from typing import Any

from src.settings import plant


@dataclass
class EWMA:
    alpha: float = 0.12
    threshold: float = 0.075
    required: int = 5
    value: float = 0.0
    consecutive: int = 0

    def push(self, relative_tonnage: float, relative_vibration: float) -> bool:
        score = (relative_tonnage + relative_vibration) / 2
        self.value = self.alpha * score + (1 - self.alpha) * self.value
        self.consecutive = self.consecutive + 1 if self.value > self.threshold else 0
        return self.consecutive >= self.required


def detect(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    nominal = {p["die_id"]: p["nominal_tonnage"] for p in plant()["parts"]}
    detectors: dict[tuple[str, int], EWMA] = {}
    fired: set[tuple[str, int]] = set()
    alerts = []
    for event in sorted(events, key=lambda e: (e["timestamp"], e["stroke_counter"])):
        key = event["die_id"], event["episode"]
        if key in fired:
            continue
        detector = detectors.setdefault(key, EWMA())
        if detector.push(
            event["tonnage_kN"] / nominal[key[0]] - 1, event["vibration_mm_s"] / 2 - 1
        ):
            alerts.append(
                {
                    "die_id": key[0],
                    "episode": key[1],
                    "timestamp": event["timestamp"],
                    "stroke_counter": event["stroke_counter"],
                    "score": detector.value,
                }
            )
            fired.add(key)
    return alerts

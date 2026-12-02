# ADR 0004: Use a transparent EWMA wear detector

Status: accepted.

Problem: detect gradual sensor drift and evaluate alerts against seeded labels.
Decision: normalize load and vibration against known healthy baselines; smooth
with EWMA and require persistent threshold exceedance. Reset on physical
sharpening episode boundaries. Keep truth completely outside the detector.
Consequence: interpretable behavior and deterministic tests, but hand-chosen
baselines and synthetic evaluation do not establish real-plant model validity.

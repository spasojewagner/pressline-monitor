# Wear detection evaluation

The detector uses an EWMA of the mean relative tonnage drift and relative
vibration drift. Baselines are configured nominal tonnage and 2.0 mm/s vibration.
Alpha = **0.12**; alert threshold = **0.075**; persistence = **5** consecutive
observations above threshold. It emits one alert per die/physical sharpening
episode. Those constants are defined in `src/maintenance/detection.py`.

The simulator begins physical drift after 55% of a seeded failure threshold,
which varies uniformly within ±6% of each die's nominal limit. Drift increases
load and vibration, while independent noise remains present. Synthetic sharpening
resets the physical episode after reaching the threshold. Thresholds are demo
engineering choices; there is no claim of validation on real plant labels.

## Observed seeded results

Run on December 2, 2026, Python 3.12, default 2.5% fault injection, 14 days:

| Seed | Alerts | Eligible episodes | Precision | Recall | Mean lead, strokes | Completed leads |
|---|---:|---:|---:|---:|---:|---:|
| 42 | 24 | 24 | 1.000 | 1.000 | 2283.90 | 21 |
| 77 | 24 | 24 | 1.000 | 1.000 | 2299.86 | 21 |

```sh
uv run python -m src.maintenance.evaluate --seed 42
uv run python -m src.maintenance.evaluate --seed 77
```

Both commands return JSON and exit nonzero if recall <0.8 or precision <0.7.
CI runs both scenarios. Unit tests also check healthy data, transient spikes,
persistent drift and one alert per episode.

## Matching and censoring

An alert is a true positive if the matching die/episode has known onset, its
counter is at/after onset and before the observed failure (when present).
Predictions from right-censored episodes can be true positives when onset is
observed. Recall eligibility requires at least 150 observed strokes after onset,
avoiding an impossible detection deadline at the scenario boundary. Every
prediction remains in the precision denominator. Lead time is failure counter
minus first alert counter; only completed failures enter its mean.

The detector sees sensor observations and physical reset boundaries, never onset
or failure-counter labels. The evaluation alone reads simulator truth. This
synthetic benchmark is intentionally clean in signal separation; perfect scores
are evidence that the implementation recovers this seeded model, not evidence
of perfect predictive maintenance in a real factory.

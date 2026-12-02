# KPI definitions

All durations are seconds. A planned break is excluded from planned production
time. Die changes, breakdowns, material shortages and quality holds consume
planned time and reduce availability. The default full shift is 480 minutes,
with 30 minutes of breaks, so its planned production time is **27,000 seconds**.
Partial observed shifts use their observed interval only; no unobserved time is
silently filled with RUNNING.

```
Availability = operating seconds / planned production seconds
Performance  = sum(total parts × part ideal cycle seconds) / operating seconds
Quality      = good parts / (good parts + scrap parts)
OEE          = Availability × Performance × Quality
```

Zero denominators produce zero components. Performance is deliberately not
clamped: values over 100% expose counter/timing anomalies. Quality counts come
from accepted quality batches, not from stroke telemetry, so rejecting a quality
batch can reduce apparent performance. Losses in state telemetry can propagate
until the next accepted state boundary. Data quality therefore matters to KPIs;
this demo does not impute rejected observations.

An example: planned 100 seconds, operating 80, ideal production time 60,
90 good and 10 scrap gives 0.8 × 0.75 × 0.9 = **54% OEE**.

Line range summaries sum numerators and denominators, then recompute components;
they never average shift OEE percentages. The overview's plant OEE is explicitly
the planned-time-weighted mean of line OEE values for the latest plant day.
For mixed products this is a visualization convention, not a universal plant KPI.

## Reliability and loss analysis

```
MTBF = operating seconds / count of breakdown entries
MTTR = breakdown seconds / count of breakdown entries
```

Breakdowns are state entries with BREAKDOWN_MECH or BREAKDOWN_ELEC. A failure is
counted in the shift containing its entry; duration is split at shift boundaries.
This exposure-based MTBF estimate is suitable for the bounded demo, not a survival
analysis estimator. No observed breakdowns yields `null` MTBF/MTTR, not infinity.
Incomplete ongoing repairs contribute their observed duration.

Downtime Pareto sums non-running intervals except PLANNED_BREAK. Units are seconds
in the API and minutes in the dashboard. Scrap Pareto counts accepted scrap parts
by defect. Both are sorted descending, with underlying values available through
the authenticated endpoints.

## Die life

```
age = cumulative strokes − max(physical sharpening baseline, last closed WO counter)
remaining % = max(0, limit − age) / limit × 100
forecast = last seen + remaining strokes / mean observed strokes per calendar day
```

At 90% of the limit or on a current wear alert the pipeline creates an OPEN work
order. Only a person with a maintenance/admin role moves it through APPROVED,
IN_PROGRESS and DONE. Closing resets the age and clears the current alert.

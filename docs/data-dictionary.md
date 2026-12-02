# Data dictionary

## Shared event envelope

| Field | Type / unit | Meaning |
|---|---|---|
| message_id | string | Seed, simulated date and sequence; combined with line/timestamp for deduplication |
| timestamp | UTC ISO 8601 | Event time; input must include an offset |
| line | enum L1–L3 | Must match the MQTT topic |
| kind | stroke / state / quality | Discriminates event fields |
| die_id / part_no | configured string | Matching line, die and product identity for stroke/quality |

## Stroke event

| Field | Unit | Meaning |
|---|---|---|
| stroke_counter | strokes | Cumulative physical strokes per die |
| stroke_count | strokes | Parts/strokes produced in the minute telemetry batch; one cavity |
| strokes_since_sharpening | strokes | Physical die age before any UI service baseline |
| episode | integer | Physical sharpening generation; visible to detector for reset |
| tonnage_kN | kN | Noisy load, drifting upward with wear; range (0, 20000] |
| cycle_time_s | seconds/part | Observed cycle; range (0, 300] |
| vibration_mm_s | mm/s | RMS-like vibration proxy; range [0, 50] |

`state` events carry RUNNING, IDLE or DOWN plus `reason`: DIE_CHANGE,
MATERIAL_SHORTAGE, BREAKDOWN_MECH, BREAKDOWN_ELEC, QUALITY_HOLD, PLANNED_BREAK,
or null for RUNNING. `quality` events carry nonnegative `good_count`,
`scrap_count`, and a defect code CRACK, BURR, SPLIT, DIMENSION or SURFACE when
scrap is positive. Defect is null when no scrap was produced.

## Persistent relations

| Relation | Grain / key | Important fields |
|---|---|---|
| bronze.events | Received delivery / id | topic, payload (unchanged bytes), received_at, lake_written outbox flag |
| Delta lake/bronze/events | bronze_id | payload_b64, topic, received_at; date and line partitions |
| silver.events | Accepted identity / id | bronze_id unique, message_id + line + timestamp unique, kind, normalized JSON payload |
| silver.rejects | Rejected delivery / bronze_id unique | topic line, event/receipt day, first rule_id and detail |
| gold.line_shift | line + shift-start day + shift | planned_s, run_s, ideal_s, good, scrap, APQ, oee, breakdowns, repair_s, mtbf_s, mttr_s |
| gold.pareto | line + shift-start day + kind + reason | value seconds for downtime or parts for scrap |
| gold.dies | die_id | part_no, line, stroke_limit, total_strokes, since_maintenance, remaining_pct, forecast_at, wear_alert, last_seen |
| app.watermarks | job name | Last committed source ID; silver and gold independent; demo_seed_complete marks the one-shot seed |
| app.wear_alerts | die_id + episode unique | First persistent alert timestamp, physical counter, EWMA score |
| app.work_orders | id / unique trigger_key | die_id, reason, status, created_at, updated_at, closed_counter |
| app.audit_log | id | order_id, actor, from_status, to_status, timestamp |

Float ratios are fractions (0.85 means 85%). `remaining_pct` is the exception:
it is already a percentage on [0, 100]. Forecasts and life metrics are as of the
latest processed observation. Work-order audit timestamps are real UTC command
time; auto-creation records the triggering virtual observation time.

Views: `app.v_oee`, `v_pareto`, `v_dies`, `v_events`, `v_rejects`,
`v_work_orders`, `v_audit`, `v_alerts`. They expose the corresponding tables to
allow-listed read paths. SQLite uses temporary views with the same unqualified names.

## Quality rules (first failure wins)

| Rule | Rejects |
|---|---|
| R01 | Unparseable bytes/JSON, missing or extra fields, wrong types, unknown event shape |
| R02 | Impossible stroke measurements/counts, invalid state/reason or defect/count combination |
| R03 | Unknown or mismatched line, part, die or topic identity |
| R04 | Naive, malformed, pre-2020 or more than five minutes future timestamp |
| R05 | Duplicate normalized message id + line + timestamp |

Out-of-order but sane timestamps are valid; gold sorts event time on every dirty
line rebuild. The configured fault branch rate is 2.5% of emitted messages, not
the reject rate: some branches duplicate, some delay, and only applicable stroke
branches create impossible stroke values. Reports include accepted and rejected
counts per UTC input day and topic line, with rejects grouped by rule.

## Ground truth side file

`data/ground-truth.json` records die_id, episode, wear_started_at,
wear_start_counter, failure_counter and failure_at (when observed). Null failure
means right-censored at the simulation end. Live resume uses a separate
`ground-truth-live.json` so it cannot overwrite the backfill evaluation labels.

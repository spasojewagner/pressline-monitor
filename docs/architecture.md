# Architecture

## Boundaries

The simulator is a virtual plant, not a PLC emulator. Each stroke event summarizes
one minute and includes `stroke_count`, cumulative strokes and physical strokes
since sharpening. A paired quality batch accounts for every simulated part before
fault injection. Ideal cycles and material properties live in packaged YAML.

Event timestamps are UTC. Shifts use IANA `Europe/Belgrade`: A 06–14, B 14–22,
C 22–06, with C assigned to its starting date. Interval splitting preserves actual
elapsed seconds across daylight-saving changes. Simulation shift durations are
wall-clock schedules; default November fixtures avoid DST transitions.

## Storage and processing

PostgreSQL 16 owns four schemas: bronze, silver, gold and app. Alembic revision
0001 creates their tables and read views. The local SQLite mode attaches four
separate databases and exposes connection-local temporary views. It is not a
replacement for PostgreSQL deployment validation.

1. The paho consumer subscribes at QoS 1, with a durable client identifier and
   manual ACKs. It ACKs only after a batch commits to `bronze.events`.
2. Original payload bytes and topic are retained, including malformed UTF-8.
   Receipt time is intentionally wall-clock metadata, not seeded plant data.
3. A durable outbox bit (`lake_written`) drives Delta replication. Raw payload
   bytes are losslessly base64 encoded in Delta, partitioned by date and topic
   line. A merge on `bronze_id` repairs a crash between Delta commit and outbox
   acknowledgement. Run one writer only; no cross-system distributed transaction
   is claimed. Receipt day is used when the event date cannot be parsed.
4. Silver processes increasing bronze IDs in 10,000-row transactions. Validation,
   accepted/rejected records and its watermark commit together. Duplicates are
   rejected under R05; late valid timestamps remain accepted. Unique constraints
   reinforce message identity. Every received row is accepted or quarantined.
5. Gold consumes newly accepted silver IDs, collects dirty lines, and rebuilds
   their observed history atomically. This intentionally simple replay strategy
   repairs late state boundaries, including night shifts. DuckDB performs quality
   aggregation in SQL over Arrow; Python attributes state intervals to shifts.
   The SQL source for gold is PostgreSQL silver, with Delta bronze as a replay
   archive. This is not a complete Delta silver/gold implementation.
6. Maintenance replays stroke observations to produce one alert per die episode,
   refresh life snapshots and create active work orders. Human transitions use a
   compare-and-set status update; audit and service reset share the transaction.

The worker runs jobs every 15 seconds. Its health marker is created only after
MQTT subscription acknowledgement; Compose waits for it before publishing.
Job exceptions are logged and retried using durable cursors. This project uses a
single worker. Multiple concurrent pipeline writers are unsupported.

## Maintenance semantics

Physical sharpening is simulator ground truth and starts a new wear episode;
it resets the physical stroke age. A completed UI work order additionally stores
the cumulative counter as a human-service baseline. Effective age is cumulative
strokes minus the newer baseline, so a job rerun does not undo the human reset.
Closed counters do not edit historical production. One active work order per die
prevents alert spam. Forecasts use average observed calendar-day stroke rates;
they are estimates as of `last_seen`, not wall-clock promises.

The detector never reads the ground-truth file. Episode IDs are emitted physical
maintenance boundaries, not wear-onset labels. Historical alert records retain
completed episodes; the current die flag refers to the latest episode.

## Read and command paths

Dashboard and assistant reads use allow-listed `app.v_*` SQL views with bound
parameters. PostgreSQL reads start a read-only transaction. The service database
account also supports application commands; separate least-privilege identities
for readers and commands are a production follow-up. Work-order commands use
typed SQLAlchemy statements and require maintenance/admin JWT roles. All demo
identities are explicit; JWT secrets and account passwords must be changed for
public hosting.

The assistant chooses among three fixed tools: lowest OEE over the latest seven
observed days, dies due in the next three observed days, and latest-day data
quality. There is no user SQL execution tool. Provider output can select only a
registered name with empty arguments. The server renders claims from the result,
and returns tool provenance. Provider free text is not displayed as factual output.

## Scaling the orchestration

An Airflow DAG or Databricks Jobs workflow would map stages to ingest/outbox,
silver validation, dirty-partition gold, wear scoring and reporting tasks. Store
cursors in a control table, retry the same inputs, and serialize the Delta writer.
For higher volume replace full dirty-line replay with bounded partition repair,
materialize sufficient boundary state and use Delta checkpoints/compaction.
Add dead-letter review, lag metrics and freshness service-level objectives.

## Known demo limitations

No cavity multiplicity, operator identity, holiday calendar, spare-parts planning,
fleet-wide model training, SSO, TLS broker authentication or automatic production
deployment is included. QoS 1 handles ordinary redelivery; disk-loss recovery still
requires backups. The bounded in-process inbox applies backpressure but is not a
general distributed queue. Network-ack failure can produce duplicates by design.

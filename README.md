# Pressline Monitor

A reproducible manufacturing data lab for an invented automotive stamping plant.
Follow telemetry from a seeded press simulator through MQTT, immutable bronze,
validated silver and shift-level gold into production and maintenance decisions.

**Demo status:** local full-stack demo; public hosting has not been provisioned.
Open [the local dashboard](http://localhost:3000) after the Compose stack is ready.
Do not describe this as a publicly deployed production system.

![Plant overview](docs/screenshots/overview.png)

212 unique automated cases across Python, Vitest and Playwright. Authenticated
overview Lighthouse performance: **94/100 desktop**. See [verification](docs/verification.md).

## Start locally

Install Docker Desktop with the Linux engine, then run:

```sh
docker compose up --build
```

The first run builds the images and loads **30 days** (November 1–30, 2026,
seed 42), so allow several minutes before the web service becomes healthy.
The simulator then continues one historical day over MQTT at 600× speed with
seed 43 and restored die counters. It exits after its finite replay; the worker,
API, broker, database and web remain available. Restarting the stack preserves data.

* Dashboard: <http://localhost:3000>
* OpenAPI: <http://localhost:8000/docs>
* Health: <http://localhost:8000/health>
* MQTT: `localhost:1883` (loopback only; anonymous local demo broker)

Demo usernames: `viewer`, `maintenance`, `admin`. Password: `pressline-demo`.
Only maintenance and admin can approve, start or close work orders.
Tokens expire after two hours. All demo accounts and data are fictional.

```sh
docker compose logs -f seed worker
docker compose ps
docker compose down
```

`down` preserves volumes. `docker compose down -v` **deletes the demo database,
lake and broker history**; use it only when deliberately resetting the demo.

## Without Docker

Python 3.12, Node 22.12+ and [uv](https://docs.astral.sh/uv/) are required.
The local fallback uses attached SQLite files for the four schemas. PostgreSQL 16
is used by Compose and deployment; SQLite is a development convenience.

```sh
uv sync --extra dev --locked
uv run pressline demo
uv run uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```

In another terminal:

```sh
cd web
npm ci
npm run dev
```

Open <http://localhost:5173>. Vite proxies `/api` to port 8000.
No MQTT broker is needed for direct backfill. To exercise live ingestion, start
the Compose broker and worker or run the worker against your configured database.

```sh
uv run simulate --backfill 30d --seed 42
uv run simulate --days 14 --speed 600x --seed 42 --start 2026-11-01T05:00:00+00:00
uv run pressline pipeline
```

The first command preserves **all** received bytes in bronze; silver deduplicates
replayed messages. `pressline demo` skips a completed seed. For live continuation,
`simulate --days 1 --speed 600x --seed 43 --resume` restores counters and starts
after the last processed stroke, capped at the available historical interval.
The default standalone live replay starts its duration before the current time.
Use an explicit start for reproducible timestamps. Use historical start times for accelerated
replays: R04 rejects timestamps more than five minutes ahead of wall time.
Never run two pipeline workers against the same database/lake.

## What is implemented

* Three press lines, six parts and dies, three shifts, breaks, die changes,
  mechanical/electrical failures, material shortages and quality holds.
* Seeded wear drift, physical sharpening episodes and separate ground truth.
  Minute telemetry batches retain the exact simulated stroke count.
* QoS 1 ingestion with manual acknowledgements after bronze commit, Delta outbox
  replay, named validation rules, deduplication and late-event repair.
* OEE, downtime and scrap Pareto, MTBF/MTTR, die life and service forecasts.
* EWMA wear alerts, stroke-limit work orders, role enforcement and atomic audit logs.
* Responsive React dashboard, die history, work-order controls and quality reports.
* Optional assistant with allow-listed read tools. Mock mode needs no key or network;
  an OpenAI-compatible provider can choose tools, while server rendering grounds numbers.

```mermaid
flowchart LR
  S[Seeded simulator] --> M[Mosquitto / QoS 1]
  S -->|backfill| B[(Postgres bronze)]
  M --> W[Single-writer consumer]
  W --> B
  B -->|replayable outbox| D[(Partitioned Delta bronze)]
  B --> V[Validation / deduplication]
  V --> R[(Silver rejects)]
  V --> E[(Silver events)]
  E --> G[DuckDB + shift interval math]
  G --> K[(Gold KPIs / die life)]
  E --> A[EWMA detector]
  A --> O[(Work orders + audit)]
  K --> API[FastAPI read-only views / JWT]
  O --> API
  R --> API
  API --> UI[React dashboard + grounded assistant]
```

## Checks

```sh
uv run ruff check src tests
uv run ruff format --check src tests
uv run mypy src
uv run pytest
uv run python -m src.maintenance.evaluate
uv run python -m src.maintenance.evaluate --seed 77
cd web
npm run lint
npm test
npm run build
npm run test:e2e
```

Browser tests need a seeded API on port 8000 and Chromium:
`npx playwright install chromium`. Playwright starts/reuses Vite automatically.
See [evaluation](docs/evaluation.md) and [verification](docs/verification.md) for
observed results and limitations. Tests do not call an external AI provider.

## Documentation

* [Architecture and orchestration](docs/architecture.md)
* [OEE conventions](docs/oee.md)
* [Data dictionary](docs/data-dictionary.md)
* [Wear evaluation](docs/evaluation.md)
* [Render + Neon + Vercel deployment](docs/deployment.md)
* [Architecture decisions](docs/adr/)
* [Changelog](CHANGELOG.md)

## What I would do next in a real plant

Use OPC UA gateways with device identities and synchronized clocks; reconcile
stroke counters against PLC signals and cavity counts. Connect work orders to
SAP PM with approved identities, spare-parts requirements and lockout procedures.
Move the lake to object storage with Azure Databricks / Data Factory jobs,
retention policies and lineage. Expose governed semantic models to Power BI.
Add calibrated thresholds per tool/material, real maintenance labels, streaming
late-data bounds, observability, backup recovery drills, SSO and per-plant RBAC.

MIT licensed. No real company names, logos or product data are used in the plant.

# Deploy on Render, Neon and Vercel

No public demo URL is claimed until the resources below are actually provisioned.
The complete pipeline runs locally with Compose; the hosted free option serves
preprocessed data from Neon. Provider terms and quotas can change.

## Free demo versus full continuous system

| Component | Free demo option | Continuous deployment |
|---|---|---|
| PostgreSQL | Neon Free within storage/compute quota | Neon sized to retention and queries |
| API | Render Free web service; sleeps when idle | Paid always-on web service |
| Frontend | Vercel Hobby for eligible personal use | Appropriate commercial plan |
| MQTT + pipeline | Run locally and populate Neon | Broker and paid background worker |
| Delta files | Keep local lake archive | Persistent worker disk or object storage integration |

Render Free has an ephemeral filesystem and no persistent disks. Background
workers are separate from its free web-service offering. A full continuously
running MQTT/Delta pipeline is therefore **not promised as an all-free Render
deployment**. See [Render Free limitations](https://render.com/docs/free),
[persistent disks](https://render.com/docs/disks),
[background workers](https://render.com/docs/background-workers),
[Neon plans](https://neon.com/pricing) and
[Vite on Vercel](https://vercel.com/docs/frameworks/frontend/vite).

## 1. Neon database and seed

Create a PostgreSQL project and copy its direct connection URL with TLS required.
Use the `postgresql+psycopg://` SQLAlchemy scheme, retaining `sslmode=require`.
Use a fresh database for this project. Keep credentials in environment variables.

```sh
# Set DATABASE_URL to the private Neon URL in your shell or deployment secrets.
uv sync --extra dev --locked
uv run alembic upgrade head
uv run pressline demo
```

Seeding writes bronze, silver, gold and app records to Neon and Delta files to
your local `LAKE_DIR`. Check the Neon storage quota before loading. Preserve the
lake archive separately: marking outbox rows copied does not magically put those
files on the hosted API filesystem. The API reads PostgreSQL, not the lake.

## 2. Render API

Connect the repository and create a **Docker web service** at repository root.
Use the supplied Dockerfile, health path `/health`, and command:

```sh
uvicorn src.api.main:app --host 0.0.0.0 --port 10000
```

Set environment variables:

* `DATABASE_URL`: the Neon connection URL.
* `DEMO_MODE=false`: require a custom JWT secret.
* `JWT_SECRET`: random secret with at least 32 characters.
* `VIEWER_PASSWORD`, `MAINTENANCE_PASSWORD`, `ADMIN_PASSWORD`: independent private
  values. Publish only the viewer credential for a read-oriented portfolio demo.
* `CORS_ORIGINS`: exact Vercel production origin, no wildcard.
* `ASSISTANT_PROVIDER=mock`: fully grounded, no external API spend.

Run migrations and seed from your machine before serving. API startup verifies
the secret and ensures views/tables exist, but versioned migrations remain the
schema-change mechanism. Check `/health`, `/docs`, login and the authenticated
`/lines` response. Do not run expensive demo backfill in the web startup command.

Optional provider configuration: set `ASSISTANT_PROVIDER=openai-compatible`,
`ASSISTANT_BASE_URL`, `ASSISTANT_MODEL`, and `ASSISTANT_API_KEY` as private Render
secrets. Gemini can be used through its OpenAI-compatible endpoint. No provider
credentials belong in Vite environment variables or the repository.

## 3. Vercel frontend

Import the repository with root directory `web`, framework Vite, build command
`npm run build`, and output directory `dist`. Set `VITE_API_URL` to the Render
HTTPS origin (without trailing slash). This public build-time variable contains
only the API origin. Rebuild after changing it. The UI uses client state rather
than server paths, so no SPA route rewrite is required.

Verify the actual deployed UI against the deployed API: login as viewer, inspect
all pages, confirm viewer actions are disabled, and inspect assistant tool results.
Then replace the README's local-demo status with the **verified** public URL.
Record cold-start delay and credential policy; do not expose admin demo passwords.

## 4. Optional always-on worker

A paid Render background worker can use the backend Dockerfile with command
`python -m src.pipeline.worker`. Configure the same Neon URL, `MQTT_HOST` and
a persistent disk mounted under `/var/data`; set `LAKE_DIR=/var/data/lake` and
`DATA_DIR=/var/data/app`. This code currently connects to an unauthenticated
plain MQTT broker: add TLS/authentication before crossing an untrusted network.
Use a private broker reachable from the worker. There must be only one pipeline
writer. The simulator is a finite demo replay, not an always-on production device.

To refresh the free demo, perform a controlled local backfill against Neon and
retain the corresponding Delta archive. This repository does not schedule cloud
jobs or create billable resources automatically.

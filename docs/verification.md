# Verification record

Local verification is recorded here, separately from CI status. Do not infer a
successful public deployment from a passing local build.

## Observed results — December 2, 2026

| Check | Result |
|---|---|
| Python tests | 193 passed |
| Vitest component tests | 17 passed |
| Playwright desktop/mobile | 2 passed |
| Ruff / formatting / strict mypy | Passed |
| Frontend lint / TypeScript / production build | Passed |
| npm audit | Zero reported vulnerabilities |
| Lighthouse authenticated overview | 94/100 performance, desktop, 1350 × 940 |
| Wear precision / recall, seeds 42 and 77 | 1.00 / 1.00 for each |
| Docker Compose readiness | Passed; broker, Postgres, worker, API and web healthy |
| Thirty-day seed | 230,576 received; 226,818 accepted; 3,758 rejected; 270 shift rows |

Lighthouse used desktop emulation, 40 ms RTT, 10,240 Kbit/s throughput and a
CPU slowdown multiplier of 1. This is a desktop result, not a mobile score.
Screenshots are [desktop](screenshots/overview.png) and [mobile](screenshots/mobile.png).
Additional MQTT replay advances the latest day and event counts after the seed.

## Backend

* Python 3.12: Ruff lint/format and strict mypy on all `src` modules.
* Pytest: simulator conservation and seed replay, missing fields and strict
  schemas, physical limits, die/part identity, timestamp sanity, shift and DST
  attribution, OEE unit invariance, EWMA persistence and healthy negatives,
  transition matrix and role denials, API auth, Delta crash/replay, late-event
  repair, two-day seeded gold numbers, work-order audit and grounded assistant.
* Two-day golden scenario (seed 42, including injected faults):

| Line | Good | Scrap | OEE |
|---|---:|---:|---:|
| L1 | 4651 | 57 | 0.889006083682096 |
| L2 | 6392 | 86 | 0.8608621316592913 |
| L3 | 8219 | 95 | 0.8393433237019998 |

These are asserted in the integration test. They reflect imperfect telemetry,
including state gaps; they are not the hidden fault-free plant totals.

## Frontend and browser

* TypeScript build, ESLint and 17 Vitest component cases.
* Playwright desktop workflow: login, plant metrics, die history, quality report,
  grounded assistant and disabled viewer work-order actions.
* Playwright mobile workflow: 390 Ã— 844 viewport, no horizontal document overflow.
* npm audit after updating Vitest: zero reported vulnerabilities.
* Lighthouse command: `npm run test:performance`, against a production build;
  authenticated overview, desktop emulation, minimum performance score 90.
  HTML/JSON artifacts are emitted under `artifacts/` and are not checked into Git.

## Operational scope

Compose defines PostgreSQL 16, Mosquitto, finite simulator, single pipeline worker,
API, web and a one-shot migration/30-day seed job. Database, lake, MQTT state and
truth files use persistent named volumes. Services bind published ports to loopback.
The worker subscribes before the simulator starts. The seed completes before
the API and web start. No live public URL is provisioned in this verification.

External provider tool selection is optional and is not exercised against the
network in CI. Production TLS, SSO, authenticated MQTT and a real-plant predictive
maintenance benchmark remain outside this demo.

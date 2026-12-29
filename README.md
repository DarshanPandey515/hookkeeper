# hookkeeper

The first backend slice accepts authenticated provider webhooks, stores their original bytes, and delivers them through a leased Postgres worker with retries. Delivery is at least once: a receiver must deduplicate the stable `X-Event-ID` header. UI and pause/probe behavior follow deployment.

Use Python 3.12+, uv, Node.js and Docker Compose. From the repository root:

```sh
uv sync --frozen
npm ci
uv run python -m backend.configuration.create_local_environment
docker compose up --build --detach --wait --wait-timeout 90
docker compose exec api /app/.venv/bin/python -m django seed_demo
make check
uv run --env-file .env python -m tests.smoke_running_stack --runs 20
```

Environment generation creates a private `.env` and refuses to overwrite an existing file. Keep it outside Git. Compose binds API port 8000 and Postgres port 55432 to localhost. Migrations finish before API and worker start. The database uses a persistent volume; `docker compose down` preserves it.

`GET /health` requires a reachable database and a worker heartbeat no older than 60 seconds. Demo seeding prints provider source IDs. Send signed original bytes to `POST /in/{source_id}`. Public receivers require HTTPS and public addresses; the two seeded internal receivers require a separate capability token supplied only by the worker.

The live burst command sends 100 signed 2 KB events over ten seconds to two 100 ms receivers with the worker running. It checks duplicate persistence, all 200 deliveries, ingest p95 below one second, every first attempt below five seconds and no increase in database deadlocks. It prints one JSON record per run and fails immediately on a broken condition.

Change a built-in receiver for a local retry exercise:

```sh
docker compose exec api /app/.venv/bin/python -m django set_receiver orders --status 503 --delay-ms 0
docker compose exec api /app/.venv/bin/python -m django set_receiver orders --status 200 --delay-ms 100
```

Retries use the approved one-minute, five-minute, thirty-minute, two-hour and six-hour delays with jitter. A sixth failure marks the delivery dead. A worker crash leaves a thirty-second lease; a replacement attempt keeps the event ID and original body. The crash test kills a real worker process and verifies reclaim and duplicate-safe resend.

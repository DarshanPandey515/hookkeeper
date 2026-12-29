
# Hookkeeper

A reliable webhook delivery platform that captures,
stores and delivers events with automatic retries,
independent destination delivery and failure recovery.

## Live Demo

- Application: [Live URL]
- Demo video: [Video URL]

## Preview

![Hookkeeper Dashboard](./docs/images/dashboard.png)

## Features

- Durable webhook ingestion
- Stripe, Razorpay, Shopify and GitHub signature verification
- Event deduplication
- Multi-destination delivery
- Automatic retries with exponential backoff and jitter
- Delivery attempt history
- Worker crash recovery
- Built-in destination simulator

## Architecture

```mermaid
flowchart LR
    A[Webhook Providers] --> B[Ingestion API]
    B --> C[(PostgreSQL)]
    C --> D[Delivery Worker]
    D --> E[Destination A]
    D --> F[Destination B]
    D --> C
```

Hookkeeper persists events before acknowledging them
and processes deliveries independently through a
PostgreSQL-backed asynchronous worker.

Read [ARCHITECTURE.md](./ARCHITECTURE.md) for the
complete system design.

## Tech Stack

- **Backend:** Python, Django, Uvicorn
- **Database:** PostgreSQL
- **Worker:** Async Python, HTTPX
- **Testing:** Pytest
- **Infrastructure:** Docker Compose

## Getting Started

### Prerequisites

- Python 3.12+
- uv
- Node.js and npm
- Docker and Docker Compose

### Installation

```bash
git clone <repository-url>
cd hookkeeper

uv sync --frozen
npm ci

uv run python -m backend.configuration.create_local_environment

docker compose up --build --detach --wait --wait-timeout 90
```

### Seed Demo Data

```bash
docker compose exec api /app/.venv/bin/python -m django seed_demo
```

### Environment Variables

| Variable | Description |
|----------|-------------|
| SECRET_KEY | Application secret |
| DATABASE_URL | PostgreSQL connection URL |
| POSTGRES_PASSWORD | Database password |
| DEMO_SOURCE_SECRET | Demo webhook signing secret |
| INTERNAL_RECEIVER_TOKEN | Internal receiver authentication |
| INTERNAL_RECEIVER_BASE_URL | Internal receiver URL |
| ALLOWED_HOSTS | Allowed application hosts |

Local environment variables are generated during setup.

## Project Structure

```text
hookkeeper/
├── backend/
├── frontend/
├── tests/
├── docs/
├── ai/
├── Dockerfile
├── compose.yml
├── Makefile
├── pyproject.toml
├── PRODUCT.md
├── ARCHITECTURE.md
└── README.md
```

## Testing

```bash
make check
```

Run the automated test suite:

```bash
uv run --env-file .env pytest -v
```

### Reliability Benchmarks

20 consecutive local runs, each sending 100 events
within 10 seconds to two destinations.

| Metric | Result |
|--------|--------|
| Automated tests passed | 144 |
| Events accepted | 2,000 |
| Deliveries completed | 4,000 |
| Accepted events lost | 0 |
| Database deadlocks | 0 |
| Worst per-run ingestion p95 | 66.12 ms |

Reproduce the benchmark:

```bash
uv run --env-file .env python -m tests.smoke_running_stack --runs 20
```

## Delivery Guarantees

- Events are persisted before acknowledgement.
- Destinations have independent delivery lifecycles.
- Delivery is at least once. Receivers should deduplicate
  requests using the stable `X-Event-ID` header.

## Documentation

- [Product Decisions](./PRODUCT.md)
- [System Architecture](./ARCHITECTURE.md)
- [AI Workflow](./ai/PROMPTS.md)
- [AI Sessions](./ai/sessions/)
- [Paxel Report](./ai/paxel-report.pdf)

## Author

Darshan Pandey

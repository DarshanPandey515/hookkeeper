import argparse
import asyncio
import hashlib
import hmac
import json
import math
import os
import time
from dataclasses import asdict, dataclass
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

import django
import httpx
from asgiref.sync import sync_to_async


@dataclass(frozen=True)
class StoredResults:
    events_saved: int
    deliveries_delivered: int
    all_terminal_events: int
    maximum_first_attempt_seconds: float
    first_attempts_recorded: int


def prepare_receivers() -> tuple[UUID, str]:
    from backend.features.connections.models import DestinationApp, WebhookSource

    DestinationApp.objects.filter(builtin_receiver__in=["orders", "analytics"]).update(
        receiver_status=200, receiver_delay_milliseconds=100
    )
    source = WebhookSource.objects.get(pk=uuid5(NAMESPACE_URL, "hookkeeper.demo.source.razorpay"))
    return source.id, source.signing_secret


def stored_results(event_ids: list[UUID]) -> StoredResults:
    from backend.features.delivery.models import Delivery, DeliveryAttempt
    from backend.features.webhook_ingest.models import IncomingEvent

    attempts = DeliveryAttempt.objects.filter(delivery__event_id__in=event_ids, attempt_number=1)
    pairs = attempts.values_list("started_at", "delivery__event__received_at")
    maximum_delay = max(
        ((started - received).total_seconds() for started, received in pairs), default=0
    )
    return StoredResults(
        IncomingEvent.objects.filter(pk__in=event_ids).count(),
        Delivery.objects.filter(event_id__in=event_ids, status="delivered").count(),
        IncomingEvent.objects.filter(pk__in=event_ids, all_terminal_at__isnull=False).count(),
        maximum_delay,
        attempts.count(),
    )


def database_deadlocks() -> int:
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute("SELECT deadlocks FROM pg_stat_database WHERE datname = current_database()")
        return int(cursor.fetchone()[0])


def sample_request(index: int, run_id: str, secret: str) -> tuple[bytes, dict[str, str]]:
    value = {
        "event": "payment.captured",
        "payload": {
            "payment": {
                "entity": {
                    "id": f"pay_{run_id}_{index}",
                    "amount": 10000,
                    "currency": "INR",
                    "email": f"customer{index}@example.test",
                }
            }
        },
    }
    serialized = json.dumps(value).encode()
    body = serialized + b" " * (2048 - len(serialized))
    signature = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return body, {
        "content-type": "application/json",
        "x-razorpay-signature": signature,
        "x-razorpay-event-id": f"{run_id}_{index}",
    }


async def benchmark(base_url: str) -> dict[str, object]:
    source_id, secret = await sync_to_async(prepare_receivers)()
    run_id = uuid4().hex
    deadlocks_before = await sync_to_async(database_deadlocks)()
    durations: list[float] = []
    event_ids: list[UUID] = []
    beginning = time.monotonic()
    async with httpx.AsyncClient(base_url=base_url, timeout=5) as client:
        assert (await client.get("/health")).status_code == 200

        async def submit(index: int) -> None:
            await asyncio.sleep(max(0, beginning + index * 0.1 - time.monotonic()))
            body, headers = sample_request(index, run_id, secret)
            started = time.monotonic()
            response = await client.post(f"/in/{source_id}", content=body, headers=headers)
            durations.append(time.monotonic() - started)
            assert response.status_code == 200, response.text
            event_ids.append(UUID(response.json()["event_id"]))

        await asyncio.gather(*(submit(index) for index in range(100)))
        submitted_in = time.monotonic() - beginning
        body, headers = sample_request(0, run_id, secret)
        duplicate = await client.post(f"/in/{source_id}", content=body, headers=headers)
        assert duplicate.json()["duplicate"] is True
        async with asyncio.timeout(15):
            while True:
                result = await sync_to_async(stored_results)(event_ids)
                if result.deliveries_delivered == 200:
                    break
                await asyncio.sleep(0.1)
    p95 = sorted(durations)[math.ceil(len(durations) * 0.95) - 1]
    assert submitted_in < 10, f"Burst took {submitted_in:.3f} seconds"
    assert result.events_saved == result.all_terminal_events == 100
    assert result.first_attempts_recorded == 200
    assert result.maximum_first_attempt_seconds < 5
    deadlocks_after = await sync_to_async(database_deadlocks)()
    assert deadlocks_after == deadlocks_before
    assert p95 < 1
    return {
        **asdict(result),
        "run_id": run_id,
        "deadlocks": deadlocks_after - deadlocks_before,
        "p95_ingest_seconds": p95,
        "burst_submission_seconds": submitted_in,
        "duplicate_stored_once": True,
        "payload_bytes": 2048,
        "receiver_delay_milliseconds": 100,
    }


async def run_bursts(base_url: str, runs: int) -> None:
    for run in range(1, runs + 1):
        result = await benchmark(base_url)
        print(json.dumps({"run": run, **result}), flush=True)


if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "backend.configuration.settings")
    django.setup()
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--runs", type=int, default=1)
    arguments = parser.parse_args()
    asyncio.run(run_bursts(arguments.base_url, arguments.runs))

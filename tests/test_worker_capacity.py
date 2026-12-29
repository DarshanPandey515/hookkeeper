import asyncio
import time
from uuid import UUID

import pytest
from asgiref.sync import sync_to_async
from django.db import connections

from backend.configuration.completion import complete_delivery
from backend.features.connections import SourceSigningConfiguration
from backend.features.connections.models import DestinationApp
from backend.features.delivery import (
    DeliveryClaim,
    DeliveryResult,
    DeliverySucceeded,
    claim_next_delivery,
    run_delivery_worker,
)
from backend.features.delivery.models import Delivery
from backend.features.webhook_ingest import accept_provider_event
from backend.features.webhook_ingest.models import IncomingEvent

pytestmark = pytest.mark.django_db(transaction=True)


def test_limits_shared_concurrency_and_advances_every_app(
    source: SourceSigningConfiguration,
) -> None:
    apps = DestinationApp.objects.bulk_create(
        [
            DestinationApp(name=f"App {number}", url="https://example.com/events")
            for number in range(11)
        ]
    )
    events = IncomingEvent.objects.bulk_create(
        [IncomingEvent(source_id=source.id, raw_body=b"{}") for _ in range(6)]
    )
    Delivery.objects.bulk_create(
        [Delivery(event=event, app=app) for app in apps for event in events]
    )
    claims = []
    while (claim := claim_next_delivery()) is not None:
        claims.append(claim)
    assert len(claims) == 50
    assert {claim.destination.id for claim in claims} == {app.id for app in apps}
    assert all(sum(claim.destination.id == app.id for claim in claims) <= 5 for app in apps)


async def test_refills_slots_without_waiting_for_the_discovery_poll(
    source: SourceSigningConfiguration, destinations: tuple[UUID, UUID]
) -> None:
    for index in range(20):
        await sync_to_async(accept_provider_event)(
            source, b"{}", {"x-razorpay-event-id": str(index)}
        )
    stop = asyncio.Event()
    starts: list[float] = []
    completed = 0

    async def send(claim: DeliveryClaim) -> DeliveryResult:
        nonlocal completed
        starts.append(time.monotonic())
        await asyncio.sleep(0.01)
        completed += 1
        if completed == 40:
            stop.set()
        return DeliverySucceeded(200, 10)

    async with asyncio.timeout(5):
        await run_delivery_worker(send, complete_delivery, lambda: None, stop)
    assert len(starts) == 40
    assert starts[-1] - starts[0] < 1
    delivered_count = await sync_to_async(Delivery.objects.filter(status="delivered").count)()
    await sync_to_async(connections.close_all)()
    assert delivered_count == 40


async def test_starts_the_confirmed_burst_within_five_seconds(
    source: SourceSigningConfiguration, destinations: tuple[UUID, UUID]
) -> None:
    committed: dict[UUID, float] = {}
    stop = asyncio.Event()
    first_starts: dict[tuple[UUID, UUID], float] = {}
    completed = 0

    async def send(claim: DeliveryClaim) -> DeliveryResult:
        nonlocal completed
        first_starts[(claim.event_id, claim.destination.id)] = time.monotonic()
        await asyncio.sleep(0.1)
        completed += 1
        if completed == 200:
            stop.set()
        return DeliverySucceeded(200, 100)

    def ingest_and_record(index: int) -> None:
        receipt = accept_provider_event(source, b"x" * 2048, {"x-razorpay-event-id": str(index)})
        committed[receipt.event_id] = time.monotonic()

    worker = asyncio.create_task(run_delivery_worker(send, complete_delivery, lambda: None, stop))
    try:
        for index in range(100):
            await sync_to_async(ingest_and_record)(index)
        async with asyncio.timeout(10):
            await worker
    finally:
        stop.set()
        if not worker.done():
            await worker
    assert len(first_starts) == 200
    maximum_delay = max(
        started - committed[event_id] for (event_id, _), started in first_starts.items()
    )
    assert maximum_delay < 5, f"Maximum healthy first-attempt delay was {maximum_delay:.3f} seconds"

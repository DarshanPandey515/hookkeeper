import asyncio
from functools import partial
from uuid import uuid4

from asgiref.sync import sync_to_async

from backend.features.delivery import (
    DeliveryClaim,
    DeliveryResult,
    run_delivery_worker,
    send_to_destination,
)
from backend.features.operations import record_worker_heartbeat
from backend.features.webhook_ingest import get_outgoing_event

from .completion import complete_delivery


async def send_claim(claim: DeliveryClaim) -> DeliveryResult:
    event = await sync_to_async(get_outgoing_event)(claim.event_id)
    return await send_to_destination(claim, event.body, event.content_type)


async def run_worker(stop: asyncio.Event) -> None:
    heartbeat = partial(record_worker_heartbeat, uuid4())
    await run_delivery_worker(send_claim, complete_delivery, heartbeat, stop)

import asyncio
import logging
from collections.abc import Awaitable, Callable
from functools import partial

from asgiref.sync import sync_to_async
from django.db import connections

from .claiming import claim_available_deliveries
from .types import DeliveryClaim, DeliveryResult

logger = logging.getLogger(__name__)
SendClaim = Callable[[DeliveryClaim], Awaitable[DeliveryResult]]
PersistResult = Callable[[DeliveryClaim, DeliveryResult], bool]
Heartbeat = Callable[[], None]


async def process_claim(claim: DeliveryClaim, send: SendClaim, persist: PersistResult) -> None:
    try:
        result = await send(claim)
        await sync_to_async(persist)(claim, result)
    except Exception as error:
        logger.error(
            "delivery_interrupted",
            extra={"delivery_id": str(claim.delivery_id), "error_type": type(error).__name__},
        )


def release_slot(
    task: asyncio.Task[None], *, tasks: set[asyncio.Task[None]], wake: asyncio.Event
) -> None:
    tasks.discard(task)
    wake.set()


async def refill_slots(
    tasks: set[asyncio.Task[None]], send: SendClaim, persist: PersistResult, wake: asyncio.Event
) -> None:
    claims = await sync_to_async(claim_available_deliveries)(50 - len(tasks))
    for claim in claims:
        task = asyncio.create_task(process_claim(claim, send, persist))
        tasks.add(task)
        task.add_done_callback(partial(release_slot, tasks=tasks, wake=wake))


async def run_delivery_worker(
    send: SendClaim, persist: PersistResult, heartbeat: Heartbeat, stop: asyncio.Event
) -> None:
    tasks: set[asyncio.Task[None]] = set()
    wake = asyncio.Event()
    last_heartbeat = float("-inf")
    try:
        while not stop.is_set():
            wake.clear()
            now = asyncio.get_running_loop().time()
            if now - last_heartbeat >= 10:
                await sync_to_async(heartbeat)()
                last_heartbeat = now
            await refill_slots(tasks, send, persist, wake)
            if not wake.is_set():
                try:
                    await asyncio.wait_for(wake.wait(), timeout=1)
                except TimeoutError:
                    pass
    finally:
        await asyncio.gather(*tasks, return_exceptions=True)
        await sync_to_async(connections.close_all)()

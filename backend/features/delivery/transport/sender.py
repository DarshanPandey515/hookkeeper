import asyncio
import time
from collections.abc import Awaitable, Callable

import httpx
from django.utils import timezone

from backend.features.connections import Destination

from ..state.retry_policy import parse_retry_after
from ..types import DeliveryClaim, DeliveryFailed, DeliveryResult, DeliverySucceeded
from .destination_address import ResolvedDestination, UnsafeDestination, resolve_destination


async def read_response_body(response: httpx.Response) -> tuple[bytes, bool]:
    body = bytearray()
    async for chunk in response.aiter_raw():
        remaining = 4096 - len(body)
        body.extend(chunk[:remaining])
        if len(chunk) > remaining:
            return bytes(body), True
    return bytes(body), False


async def perform_request(
    client: httpx.AsyncClient,
    target: ResolvedDestination,
    claim: DeliveryClaim,
    body: bytes,
    content_type: str,
    started: float,
) -> DeliveryResult:
    headers = {**target.headers, "content-type": content_type, "x-event-id": str(claim.event_id)}
    async with client.stream(
        "POST",
        target.url,
        content=body,
        headers=headers,
        extensions={"sni_hostname": target.hostname},
        follow_redirects=False,
    ) as response:
        response_body, truncated = await read_response_body(response)
        elapsed = round((time.monotonic() - started) * 1000)
        if 200 <= response.status_code < 300:
            return DeliverySucceeded(response.status_code, elapsed, response_body, truncated)
        retry_after = (
            parse_retry_after(response.headers.get("retry-after"), timezone.now())
            if response.status_code in {429, 503}
            else None
        )
        return DeliveryFailed(
            "http_error", elapsed, response.status_code, response_body, truncated, retry_after
        )


async def send_to_destination(
    claim: DeliveryClaim,
    body: bytes,
    content_type: str,
    client: httpx.AsyncClient | None = None,
    resolver: Callable[[Destination], Awaitable[ResolvedDestination]] = resolve_destination,
) -> DeliveryResult:
    started = time.monotonic()
    try:
        async with asyncio.timeout(10):
            target = await resolver(claim.destination)
            if client is not None:
                return await perform_request(client, target, claim, body, content_type, started)
            async with httpx.AsyncClient(
                timeout=10, follow_redirects=False, trust_env=False
            ) as owned_client:
                return await perform_request(
                    owned_client, target, claim, body, content_type, started
                )
    except UnsafeDestination:
        return DeliveryFailed("unsafe_destination", round((time.monotonic() - started) * 1000))
    except (TimeoutError, httpx.TimeoutException):
        return DeliveryFailed("request_timeout", round((time.monotonic() - started) * 1000))
    except (OSError, httpx.HTTPError):
        return DeliveryFailed("connection_failed", round((time.monotonic() - started) * 1000))

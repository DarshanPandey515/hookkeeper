import asyncio
from uuid import uuid4

import httpx
import pytest

from backend.features.connections import Destination
from backend.features.delivery import (
    DeliveryClaim,
    DeliveryFailed,
    DeliverySucceeded,
    send_to_destination,
)
from backend.features.delivery.transport.destination_address import ResolvedDestination


def claim_for_test() -> DeliveryClaim:
    destination = Destination(uuid4(), "https://example.com/events", False, None)
    return DeliveryClaim(uuid4(), uuid4(), destination, uuid4(), 1)


async def resolved_test_destination(destination: Destination) -> ResolvedDestination:
    return ResolvedDestination(destination.url, "example.com", {})


@pytest.mark.parametrize("status", [200, 204, 299, 300, 400, 429, 500, 503])
async def test_classifies_responses_and_never_follows_redirects(status: int) -> None:
    requests: list[httpx.Request] = []

    async def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            status,
            headers={"location": "http://127.0.0.1/private", "retry-after": "120"},
            stream=httpx.ByteStream(b"receiver response"),
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(respond), follow_redirects=True
    ) as client:
        result = await send_to_destination(
            claim_for_test(),
            b"original bytes",
            "application/json",
            client,
            resolved_test_destination,
        )
    assert len(requests) == 1
    assert isinstance(result, DeliverySucceeded) == (200 <= status < 300)
    assert result.status_code == status
    if status in {429, 503}:
        assert isinstance(result, DeliveryFailed)
        assert result.retry_after_seconds == 120


async def test_preserves_raw_bytes_and_stable_event_identity() -> None:
    requests: list[httpx.Request] = []

    async def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, stream=httpx.ByteStream(b"accepted"))

    claim = claim_for_test()
    body = b"\xff\xfe original malformed bytes"
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        for _ in range(2):
            result = await send_to_destination(
                claim, body, "application/octet-stream", client, resolved_test_destination
            )
            assert isinstance(result, DeliverySucceeded)
    assert all(request.content == body for request in requests)
    assert {request.headers["x-event-id"] for request in requests} == {str(claim.event_id)}


async def test_caps_streamed_response_storage() -> None:
    async def respond(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, stream=httpx.ByteStream(b"x" * 5000))

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        result = await send_to_destination(
            claim_for_test(), b"{}", "application/json", client, resolved_test_destination
        )
    assert result.response_body == b"x" * 4096
    assert result.response_truncated


async def test_times_out_a_request_after_ten_seconds() -> None:
    async def respond(request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(20)
        return httpx.Response(200, stream=httpx.ByteStream(b"late"))

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        result = await send_to_destination(
            claim_for_test(), b"{}", "application/json", client, resolved_test_destination
        )
    assert isinstance(result, DeliveryFailed)
    assert result.failure_code == "request_timeout"
    assert result.latency_milliseconds >= 9900

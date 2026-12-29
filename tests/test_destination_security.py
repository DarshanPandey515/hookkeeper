import asyncio
import socket
from uuid import uuid4

import pytest
from pytest import MonkeyPatch

from backend.features.connections import Destination
from backend.features.delivery.transport.destination_address import (
    UnsafeDestination,
    public_hostname,
    resolve_destination,
)


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "10.0.0.1",
        "169.254.169.254",
        "192.168.1.1",
        "100.64.0.1",
        "::1",
        "::ffff:127.0.0.1",
        "224.0.0.1",
    ],
)
async def test_rejects_private_metadata_and_multicast_addresses(
    address: str, monkeypatch: MonkeyPatch
) -> None:
    async def lookup(
        *args: object, **kwargs: object
    ) -> list[tuple[int, int, int, str, tuple[str, int]]]:
        return [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", (address, 443))]

    monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", lookup)
    with pytest.raises(UnsafeDestination):
        await resolve_destination(Destination(uuid4(), "https://example.com/events", False, None))


async def test_pins_a_public_address_and_preserves_tls_hostname(monkeypatch: MonkeyPatch) -> None:
    async def lookup(
        *args: object, **kwargs: object
    ) -> list[tuple[int, int, int, str, tuple[str, int]]]:
        return [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("8.8.8.8", 443))]

    monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", lookup)
    resolved = await resolve_destination(
        Destination(uuid4(), "https://example.com/events?q=1", False, None)
    )
    assert resolved.url == "https://8.8.8.8/events?q=1"
    assert resolved.hostname == "example.com"
    assert resolved.headers["host"] == "example.com"


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com",
        "https://user:password@example.com",
        "https://example.com:8443",
        "https://example.com:invalid",
        "https://example.com/#private",
    ],
)
def test_rejects_unsafe_url_forms(url: str) -> None:
    with pytest.raises(UnsafeDestination):
        public_hostname(url)

from collections.abc import AsyncIterator, Awaitable, Callable
from typing import cast

import httpx
import pytest

from backend.configuration.asynchronous_gateway import application
from backend.features.connections import SourceSigningConfiguration

pytestmark = pytest.mark.django_db(transaction=True)


async def test_rejects_an_oversized_chunked_body_without_content_length(
    source: SourceSigningConfiguration,
) -> None:
    async def body_chunks() -> AsyncIterator[bytes]:
        yield b"x" * 131_072
        yield b"x" * 131_072
        yield b"x"

    transport = httpx.ASGITransport(app=cast(Callable[..., Awaitable[None]], application))
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post(f"/in/{source.id}", content=body_chunks())
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "payload_too_large"

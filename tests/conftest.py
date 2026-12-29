import hashlib
import hmac
import time
from collections.abc import Callable
from uuid import UUID

import pytest

from backend.features.connections import Provider, SourceSigningConfiguration
from backend.features.connections.models import DestinationApp, WebhookRoute, WebhookSource


@pytest.fixture
def source() -> SourceSigningConfiguration:
    record = WebhookSource.objects.create(
        name="Payments", provider=Provider.RAZORPAY, signing_secret="test-signing-secret"
    )
    return SourceSigningConfiguration(record.id, Provider.RAZORPAY, record.signing_secret)


@pytest.fixture
def destinations(source: SourceSigningConfiguration) -> tuple[UUID, UUID]:
    apps = [
        DestinationApp.objects.create(name=name, url=f"https://{name.lower()}.example.com/events")
        for name in ["Orders", "Analytics"]
    ]
    for app in apps:
        WebhookRoute.objects.create(source_id=source.id, app=app)
    return apps[0].id, apps[1].id


@pytest.fixture
def signed_headers(source: SourceSigningConfiguration) -> Callable[[bytes, str], dict[str, str]]:
    def sign(body: bytes, external_id: str) -> dict[str, str]:
        signature = hmac.new(source.secret.encode(), body, hashlib.sha256).hexdigest()
        return {"x-razorpay-signature": signature, "x-razorpay-event-id": external_id}

    return sign


def stripe_header(body: bytes, secret: str, issued_at: int | None = None) -> str:
    timestamp = int(time.time()) if issued_at is None else issued_at
    digest = hmac.new(secret.encode(), str(timestamp).encode() + b"." + body, hashlib.sha256)
    return f"t={timestamp},v1={digest.hexdigest()}"

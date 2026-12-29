import base64
import hashlib
import hmac
import time
from uuid import uuid4

import pytest
from conftest import stripe_header

from backend.features.connections import Provider, SourceSigningConfiguration
from backend.features.webhook_ingest.signatures import signature_is_valid


@pytest.mark.parametrize("provider", list(Provider))
def test_verifies_each_provider_against_original_bytes(provider: Provider) -> None:
    body = b"{\xff authentic but malformed bytes"
    secret = "test-signature-secret"
    digest = hmac.new(secret.encode(), body, hashlib.sha256)
    headers = {
        Provider.STRIPE: {"stripe-signature": stripe_header(body, secret)},
        Provider.RAZORPAY: {"x-razorpay-signature": digest.hexdigest()},
        Provider.SHOPIFY: {"x-shopify-hmac-sha256": base64.b64encode(digest.digest()).decode()},
        Provider.GITHUB: {"x-hub-signature-256": "sha256=" + digest.hexdigest()},
    }
    source = SourceSigningConfiguration(uuid4(), provider, secret)
    assert signature_is_valid(source, body, headers[provider], time.time())
    assert not signature_is_valid(source, body + b"changed", headers[provider], time.time())


def test_rejects_expired_and_malformed_stripe_signatures() -> None:
    source = SourceSigningConfiguration(uuid4(), Provider.STRIPE, "stripe-test-secret")
    body = b"{}"
    expired = stripe_header(body, source.secret, int(time.time()) - 301)
    assert not signature_is_valid(source, body, {"stripe-signature": expired}, time.time())
    assert not signature_is_valid(
        source, body, {"stripe-signature": "t=invalid,v1=wrong"}, time.time()
    )


def test_rejects_non_ascii_stripe_signatures_without_raising() -> None:
    source = SourceSigningConfiguration(uuid4(), Provider.STRIPE, "stripe-test-secret")
    timestamp = int(time.time())
    assert not signature_is_valid(
        source, b"{}", {"stripe-signature": f"t={timestamp},v1=é"}, timestamp
    )

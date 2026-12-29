import base64
import hashlib
import hmac
from collections.abc import Mapping

from backend.features.connections import Provider, SourceSigningConfiguration


def stripe_signature_is_valid(body: bytes, signature: str, secret: str, timestamp: float) -> bool:
    entries = [part.strip().split("=", 1) for part in signature.split(",")]
    fields: dict[str, list[str]] = {}
    for entry in entries:
        if len(entry) == 2:
            fields.setdefault(entry[0], []).append(entry[1])
    try:
        issued_at = int(fields["t"][0])
    except (KeyError, ValueError, IndexError):
        return False
    if abs(timestamp - issued_at) > 300:
        return False
    signed = str(issued_at).encode() + b"." + body
    expected = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
    return any(
        value.isascii() and hmac.compare_digest(expected, value) for value in fields.get("v1", [])
    )


def signature_is_valid(
    source: SourceSigningConfiguration,
    body: bytes,
    headers: Mapping[str, str],
    timestamp: float,
) -> bool:
    if not source.secret:
        return False
    if source.provider == Provider.STRIPE:
        return stripe_signature_is_valid(
            body, headers.get("stripe-signature", ""), source.secret, timestamp
        )
    digest = hmac.new(source.secret.encode(), body, hashlib.sha256)
    expected_headers = {
        Provider.RAZORPAY: ("x-razorpay-signature", digest.hexdigest()),
        Provider.SHOPIFY: ("x-shopify-hmac-sha256", base64.b64encode(digest.digest()).decode()),
        Provider.GITHUB: ("x-hub-signature-256", "sha256=" + digest.hexdigest()),
    }
    name, expected = expected_headers[source.provider]
    supplied = headers.get(name, "")
    return supplied.isascii() and hmac.compare_digest(expected, supplied)

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TypeGuard

from backend.features.connections import Provider


@dataclass(frozen=True)
class EventClassification:
    external_id: str | None
    event_type: str | None
    flags: tuple[str, ...]


def is_json_object(value: object) -> TypeGuard[dict[str, object]]:
    return isinstance(value, dict) and all(isinstance(key, str) for key in value)


def read_object(body: bytes) -> dict[str, object] | None:
    try:
        value: object = json.loads(body)
    except (ValueError, UnicodeError):
        return None
    return value if is_json_object(value) else None


def classify_event(
    provider: Provider, body: bytes, headers: Mapping[str, str]
) -> EventClassification:
    payload = read_object(body)
    flags: list[str] = []
    if payload is None:
        flags.append("malformed_payload")
    payload = payload or {}
    identity_headers = {
        Provider.RAZORPAY: "x-razorpay-event-id",
        Provider.SHOPIFY: "x-shopify-webhook-id",
        Provider.GITHUB: "x-github-delivery",
    }
    identifier: object = (
        payload.get("id")
        if provider == Provider.STRIPE
        else headers.get(identity_headers[provider])
    )
    external_id = identifier if isinstance(identifier, str) and identifier else None
    if external_id is None:
        flags.append("missing_external_id")
    event_type = event_name(provider, payload, headers)
    supported = {
        Provider.RAZORPAY: "payment.captured",
        Provider.STRIPE: "payment_intent.succeeded",
        Provider.SHOPIFY: "orders/paid",
    }
    if event_type != supported.get(provider) or provider == Provider.GITHUB:
        flags.append("unsupported_event")
    return EventClassification(external_id, event_type, tuple(flags))


def event_name(
    provider: Provider, payload: dict[str, object], headers: Mapping[str, str]
) -> str | None:
    values = {
        Provider.STRIPE: payload.get("type"),
        Provider.RAZORPAY: payload.get("event"),
        Provider.SHOPIFY: headers.get("x-shopify-topic"),
        Provider.GITHUB: headers.get("x-github-event"),
    }
    value = values[provider]
    return value[:200] if isinstance(value, str) else None


def masked_headers(headers: Mapping[str, str]) -> dict[str, str]:
    secret_names = {"authorization", "cookie", "set-cookie"}
    secret_fragments = ("secret", "signature", "token", "api-key", "api_key")
    return {
        name: "[masked]"
        if name in secret_names or any(part in name for part in secret_fragments)
        else value[:4096]
        for name, value in headers.items()
        if len(name) <= 200
    }

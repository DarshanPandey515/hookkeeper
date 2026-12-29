from dataclasses import dataclass
from uuid import UUID

from backend.features.connections import Destination


@dataclass(frozen=True)
class DeliveryClaim:
    delivery_id: UUID
    event_id: UUID
    destination: Destination
    lease_token: UUID
    attempt_number: int


@dataclass(frozen=True)
class DeliverySucceeded:
    status_code: int
    latency_milliseconds: int
    response_body: bytes = b""
    response_truncated: bool = False


@dataclass(frozen=True)
class DeliveryFailed:
    failure_code: str
    latency_milliseconds: int
    status_code: int | None = None
    response_body: bytes = b""
    response_truncated: bool = False
    retry_after_seconds: float | None = None


DeliveryResult = DeliverySucceeded | DeliveryFailed

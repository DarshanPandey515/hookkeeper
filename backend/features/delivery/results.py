from __future__ import annotations

import random
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import TYPE_CHECKING
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from backend.features.connections import lock_destination

from .state import DeliveryStatus
from .state.retry_policy import retry_delay_seconds
from .types import DeliveryClaim, DeliveryFailed, DeliveryResult, DeliverySucceeded

if TYPE_CHECKING:
    from .models import Delivery


def apply_result(
    delivery: Delivery, result: DeliveryResult, current: datetime, jitter_fraction: float
) -> None:
    if isinstance(result, DeliverySucceeded):
        delivery.status = DeliveryStatus.DELIVERED
        delivery.terminal_at = current
    else:
        delivery.retry_failures += 1
        apply_failure(delivery, result, current, jitter_fraction)
    delivery.lease_token = None
    delivery.lease_until = None
    delivery.save(
        update_fields=[
            "status",
            "terminal_at",
            "retry_failures",
            "next_attempt_at",
            "lease_token",
            "lease_until",
        ]
    )


def apply_failure(
    delivery: Delivery, result: DeliveryFailed, current: datetime, jitter_fraction: float
) -> None:
    if delivery.retry_failures >= 6:
        delivery.status = DeliveryStatus.DEAD
        delivery.terminal_at = current
        return
    delivery.status = DeliveryStatus.RETRYING
    delay = retry_delay_seconds(
        delivery.retry_failures, jitter_fraction, result.retry_after_seconds
    )
    delivery.next_attempt_at = current + timedelta(seconds=delay)


@transaction.atomic
def finish_attempt(
    claim: DeliveryClaim,
    result: DeliveryResult,
    lock_event: Callable[[UUID], None],
    now: datetime | None = None,
    jitter_fraction: float | None = None,
) -> bool:
    from .models import Delivery, DeliveryAttempt

    current = now or timezone.now()
    lock_destination(claim.destination.id)
    lock_event(claim.event_id)
    delivery = Delivery.objects.select_for_update().get(pk=claim.delivery_id)
    if (
        delivery.status != DeliveryStatus.SENDING
        or delivery.lease_token != claim.lease_token
        or delivery.lease_until is None
        or delivery.lease_until <= current
    ):
        return False
    DeliveryAttempt.objects.filter(
        delivery=delivery, lease_token=claim.lease_token, outcome="sending"
    ).update(
        outcome="succeeded" if isinstance(result, DeliverySucceeded) else "failed",
        status_code=result.status_code,
        latency_milliseconds=result.latency_milliseconds,
        response_body=result.response_body[:4096],
        response_truncated=result.response_truncated or len(result.response_body) > 4096,
        failure_code=result.failure_code if isinstance(result, DeliveryFailed) else None,
        finished_at=current,
    )
    fraction = random.random() if jitter_fraction is None else jitter_fraction
    apply_result(delivery, result, current, fraction)
    return True


def event_has_unfinished_deliveries(event_id: UUID) -> bool:
    from .models import Delivery

    return (
        Delivery.objects.filter(event_id=event_id)
        .exclude(status__in=[DeliveryStatus.DELIVERED, DeliveryStatus.DEAD])
        .exists()
    )

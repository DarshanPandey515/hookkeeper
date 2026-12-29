from datetime import datetime

from django.db import transaction
from django.utils import timezone

from backend.features.delivery import (
    DeliveryClaim,
    DeliveryResult,
    event_has_unfinished_deliveries,
    finish_attempt,
)
from backend.features.webhook_ingest import lock_incoming_event, record_event_completion


@transaction.atomic
def complete_delivery(
    claim: DeliveryClaim,
    result: DeliveryResult,
    now: datetime | None = None,
    jitter_fraction: float | None = None,
) -> bool:
    current = now or timezone.now()
    accepted = finish_attempt(claim, result, lock_incoming_event, current, jitter_fraction)
    if accepted:
        completed_at = None if event_has_unfinished_deliveries(claim.event_id) else current
        record_event_completion(claim.event_id, completed_at)
    return accepted

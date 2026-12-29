from collections.abc import Sequence
from uuid import UUID

from django.utils import timezone

from backend.features.connections import Destination

from .state import DeliveryStatus


def create_event_deliveries(event_id: UUID, destinations: Sequence[Destination]) -> None:
    from .models import Delivery

    now = timezone.now()
    Delivery.objects.bulk_create(
        [
            Delivery(
                event_id=event_id,
                app_id=destination.id,
                status=DeliveryStatus.HELD if destination.paused else DeliveryStatus.PENDING,
                held_since=now if destination.paused else None,
                next_attempt_at=now,
            )
            for destination in destinations
        ]
    )

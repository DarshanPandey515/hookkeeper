from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from django.db import models, transaction
from django.utils import timezone

from backend.features.connections import Destination, lock_destination

from .state import DeliveryStatus
from .types import DeliveryClaim

if TYPE_CHECKING:
    from .models import Delivery


def eligible_work(now: datetime) -> models.Q:
    return models.Q(
        status__in=[DeliveryStatus.PENDING, DeliveryStatus.RETRYING], next_attempt_at__lte=now
    ) | models.Q(status=DeliveryStatus.SENDING, lease_until__lte=now)


def available_app_ids(now: datetime, previous: UUID | None) -> list[UUID]:
    from .models import Delivery

    app_ids = sorted(
        set(
            Delivery.objects.filter(eligible_work(now), app__paused_at__isnull=True).values_list(
                "app_id", flat=True
            )
        )
    )
    if previous is None:
        return app_ids
    return [app_id for app_id in app_ids if app_id > previous] + [
        app_id for app_id in app_ids if app_id <= previous
    ]


def start_attempts(
    deliveries: list[Delivery], destination: Destination, now: datetime
) -> list[DeliveryClaim]:
    from .models import Delivery, DeliveryAttempt

    expired = [delivery.id for delivery in deliveries if delivery.status == DeliveryStatus.SENDING]
    if expired:
        DeliveryAttempt.objects.filter(delivery_id__in=expired, outcome="sending").update(
            outcome="abandoned", failure_code="lease_expired", finished_at=now
        )
    attempts = []
    claims = []
    for delivery in deliveries:
        token = uuid4()
        delivery.status = DeliveryStatus.SENDING
        delivery.lease_token = token
        delivery.lease_until = now + timedelta(seconds=30)
        delivery.last_attempt_number += 1
        attempts.append(
            DeliveryAttempt(
                delivery=delivery,
                attempt_number=delivery.last_attempt_number,
                lease_token=token,
                started_at=now,
            )
        )
        claims.append(
            DeliveryClaim(
                delivery.id, delivery.event_id, destination, token, delivery.last_attempt_number
            )
        )
    Delivery.objects.bulk_update(
        deliveries, ["status", "lease_token", "lease_until", "last_attempt_number"]
    )
    DeliveryAttempt.objects.bulk_create(attempts)
    return claims


def claim_for_app(destination: Destination, capacity: int, now: datetime) -> list[DeliveryClaim]:
    from .models import Delivery

    if destination.paused or capacity <= 0:
        return []
    deliveries = list(
        Delivery.objects.select_for_update()
        .filter(eligible_work(now), app_id=destination.id)
        .order_by("next_attempt_at", "id")[:capacity]
    )
    return start_attempts(deliveries, destination, now) if deliveries else []


def app_claim_plan(
    app_ids: list[UUID], counts: dict[UUID, int], remaining: int
) -> list[tuple[UUID, int]]:
    plan = []
    for app_id in app_ids:
        capacity = min(remaining, 5 - counts.get(app_id, 0))
        if capacity > 0:
            plan.append((app_id, capacity))
            remaining -= capacity
    return plan


@transaction.atomic
def claim_available_deliveries(limit: int = 50, now: datetime | None = None) -> list[DeliveryClaim]:
    from .models import ClaimCoordinator, Delivery

    current = now or timezone.now()
    coordinator, _ = ClaimCoordinator.objects.select_for_update().get_or_create(pk=1)
    counts = dict(
        Delivery.objects.filter(status=DeliveryStatus.SENDING, lease_until__gt=current)
        .values_list("app_id")
        .annotate(active_count=models.Count("id"))
    )
    remaining = min(limit, 50 - sum(counts.values()))
    plan = app_claim_plan(
        available_app_ids(current, coordinator.last_claimed_app), counts, remaining
    )
    destinations = {
        app_id: lock_destination(app_id) for app_id in sorted(app_id for app_id, _ in plan)
    }
    claims = []
    for app_id, capacity in plan:
        new_claims = claim_for_app(destinations[app_id], capacity, current)
        if new_claims:
            claims.extend(new_claims)
            coordinator.last_claimed_app = app_id
    if claims:
        coordinator.save(update_fields=["last_claimed_app"])
    return claims


def claim_next_delivery(now: datetime | None = None) -> DeliveryClaim | None:
    claims = claim_available_deliveries(1, now)
    return claims[0] if claims else None

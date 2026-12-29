from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import UUID

import pytest
from django.db import close_old_connections
from django.utils import timezone
from pytest import MonkeyPatch

from backend.configuration.completion import complete_delivery
from backend.features.connections import Destination, SourceSigningConfiguration, lock_destination
from backend.features.delivery import (
    DeliveryFailed,
    DeliverySucceeded,
    claim_available_deliveries,
    claim_next_delivery,
)
from backend.features.delivery.models import ClaimCoordinator, Delivery, DeliveryAttempt
from backend.features.webhook_ingest import accept_provider_event
from backend.features.webhook_ingest.models import IncomingEvent

pytestmark = pytest.mark.django_db(transaction=True)


def queue_event(source: SourceSigningConfiguration, identity: str = "evt_1") -> None:
    accept_provider_event(source, b"{}", {"x-razorpay-event-id": identity})


def test_two_workers_cannot_claim_the_same_delivery(
    source: SourceSigningConfiguration, destinations: tuple[UUID, UUID]
) -> None:
    queue_event(source)

    def claim() -> UUID | None:
        try:
            result = claim_next_delivery()
            return result.delivery_id if result is not None else None
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        claimed = list(pool.map(lambda _: claim(), range(2)))
    assert None not in claimed
    assert len(set(claimed)) == 2
    assert DeliveryAttempt.objects.count() == 2


def test_reclaims_expired_work_and_rejects_every_stale_side_effect(
    source: SourceSigningConfiguration, destinations: tuple[UUID, UUID]
) -> None:
    queue_event(source)
    now = timezone.now()
    first = claim_next_delivery(now)
    assert first is not None
    Delivery.objects.exclude(pk=first.delivery_id).delete()
    replacement = claim_next_delivery(now + timedelta(seconds=31))
    assert replacement is not None
    assert replacement.delivery_id == first.delivery_id
    assert replacement.lease_token != first.lease_token
    assert replacement.attempt_number == 2
    assert not complete_delivery(first, DeliverySucceeded(200, 1), now + timedelta(seconds=31))
    row = Delivery.objects.get(pk=first.delivery_id)
    assert row.status == "sending"
    assert row.lease_token == replacement.lease_token
    assert row.retry_failures == 0
    assert IncomingEvent.objects.get(pk=first.event_id).all_terminal_at is None
    assert DeliveryAttempt.objects.get(attempt_number=1).outcome == "abandoned"
    assert DeliveryAttempt.objects.get(attempt_number=2).outcome == "sending"


def test_applies_retry_budget_without_erasing_attempt_history(
    source: SourceSigningConfiguration, destinations: tuple[UUID, UUID]
) -> None:
    queue_event(source)
    Delivery.objects.filter(app_id=destinations[1]).delete()
    now = timezone.now()
    for failure in range(1, 7):
        claim = claim_next_delivery(now)
        assert claim is not None
        assert complete_delivery(claim, DeliveryFailed("http_error", 12, 503), now, 0.5)
        delivery = Delivery.objects.get(pk=claim.delivery_id)
        assert delivery.retry_failures == failure
        if failure < 6:
            assert delivery.status == "retrying"
            now = delivery.next_attempt_at
        else:
            assert delivery.status == "dead"
    assert list(
        DeliveryAttempt.objects.order_by("attempt_number").values_list("attempt_number", flat=True)
    ) == list(range(1, 7))
    assert IncomingEvent.objects.get().all_terminal_at == now


def test_keeps_a_healthy_destination_independent(
    source: SourceSigningConfiguration, destinations: tuple[UUID, UUID]
) -> None:
    queue_event(source)
    failed = claim_next_delivery()
    healthy = claim_next_delivery()
    assert failed is not None and healthy is not None
    assert complete_delivery(failed, DeliveryFailed("http_error", 3, 503))
    assert complete_delivery(healthy, DeliverySucceeded(204, 4, b"accepted"))
    assert Delivery.objects.get(pk=failed.delivery_id).status == "retrying"
    assert Delivery.objects.get(pk=healthy.delivery_id).status == "delivered"
    assert IncomingEvent.objects.get().all_terminal_at is None


def test_recovers_a_lone_twenty_minute_outage_at_the_next_scheduled_retry(
    source: SourceSigningConfiguration, destinations: tuple[UUID, UUID]
) -> None:
    queue_event(source)
    Delivery.objects.filter(app_id=destinations[1]).delete()
    beginning = timezone.now()
    for minute in [0, 1, 6]:
        now = beginning + timedelta(minutes=minute)
        claim = claim_next_delivery(now)
        assert claim is not None
        assert complete_delivery(claim, DeliveryFailed("http_error", 0, 503), now, 0.5)
    assert claim_next_delivery(beginning + timedelta(minutes=20)) is None
    recovered = claim_next_delivery(beginning + timedelta(minutes=36))
    assert recovered is not None
    assert complete_delivery(
        recovered, DeliverySucceeded(200, 0), beginning + timedelta(minutes=36)
    )
    assert Delivery.objects.get().status == "delivered"


def test_batch_claims_lock_apps_in_uuid_order_but_dispatch_fairly(
    source: SourceSigningConfiguration,
    destinations: tuple[UUID, UUID],
    monkeypatch: MonkeyPatch,
) -> None:
    queue_event(source)
    ordered = sorted(destinations)
    ClaimCoordinator.objects.create(pk=1, last_claimed_app=ordered[0])
    locks: list[UUID] = []

    def record_lock(app_id: UUID) -> Destination:
        locks.append(app_id)
        return lock_destination(app_id)

    monkeypatch.setattr("backend.features.delivery.claiming.lock_destination", record_lock)
    claims = claim_available_deliveries()
    assert locks == ordered
    assert [claim.destination.id for claim in claims] == [ordered[1], ordered[0]]

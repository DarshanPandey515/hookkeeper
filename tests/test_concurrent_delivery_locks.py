import time
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import UUID

import pytest
from django.db import close_old_connections, connection
from django.test.utils import CaptureQueriesContext
from pytest import MonkeyPatch

from backend.configuration.completion import complete_delivery
from backend.features.connections import Destination, SourceSigningConfiguration, lock_destination
from backend.features.delivery import DeliverySucceeded, claim_available_deliveries
from backend.features.delivery.models import Delivery
from backend.features.webhook_ingest import accept_provider_event
from backend.features.webhook_ingest.models import IncomingEvent

pytestmark = pytest.mark.django_db(transaction=True)


def assert_app_lock_waiters(expected: int) -> None:
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT count(*) FROM pg_stat_activity "
                "WHERE datname = current_database() AND wait_event_type = 'Lock' "
                "AND query LIKE '%connections_destinationapp%'"
            )
            blocked = cursor.fetchone()[0]
        if blocked >= expected:
            return
        time.sleep(0.01)
    pytest.fail(f"Expected {expected} sessions waiting for app locks")


def test_ingest_claim_and_completion_finish_after_contending_for_app_locks(
    source: SourceSigningConfiguration,
    destinations: tuple[UUID, UUID],
    monkeypatch: MonkeyPatch,
) -> None:
    accept_provider_event(source, b"{}", {"x-razorpay-event-id": "already-sending"})
    existing = claim_available_deliveries()
    accept_provider_event(source, b"{}", {"x-razorpay-event-id": "waiting-for-claim"})
    acquired = Event()
    release = Event()
    waiting = Event()
    ingest_wait: list[float] = []

    def hold_claim_lock(app_id: UUID) -> Destination:
        destination = lock_destination(app_id)
        if not acquired.is_set():
            acquired.set()
            assert release.wait(5)
        return destination

    def measure_ingest_lock(app_id: UUID) -> Destination:
        started = time.monotonic()
        waiting.set()
        destination = lock_destination(app_id)
        ingest_wait.append(time.monotonic() - started)
        return destination

    monkeypatch.setattr("backend.features.delivery.claiming.lock_destination", hold_claim_lock)
    monkeypatch.setattr(
        "backend.features.webhook_ingest.services.lock_destination", measure_ingest_lock
    )

    def claim() -> int:
        try:
            return len(claim_available_deliveries())
        finally:
            close_old_connections()

    def ingest() -> None:
        try:
            accept_provider_event(source, b"{}", {"x-razorpay-event-id": "concurrent-ingest"})
        finally:
            close_old_connections()

    def complete() -> bool:
        try:
            return complete_delivery(existing[0], DeliverySucceeded(200, 100))
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=3) as pool:
        claimed = pool.submit(claim)
        assert acquired.wait(5)
        ingested = pool.submit(ingest)
        completed = pool.submit(complete)
        try:
            assert waiting.wait(5)
            assert_app_lock_waiters(2)
            time.sleep(0.2)
        finally:
            release.set()
        assert claimed.result(timeout=5) == 2
        ingested.result(timeout=5)
        assert completed.result(timeout=5)
    assert max(ingest_wait) >= 0.2
    assert max(ingest_wait) < 5
    assert IncomingEvent.objects.count() == 3
    assert Delivery.objects.count() == 6
    assert Delivery.objects.filter(status="delivered").count() == 1
    print(f"measured_ingest_app_lock_wait_seconds={max(ingest_wait):.6f}")


def test_completion_locks_app_before_event_delivery_and_attempt(
    source: SourceSigningConfiguration, destinations: tuple[UUID, UUID]
) -> None:
    accept_provider_event(source, b"{}", {"x-razorpay-event-id": "completion-lock-order"})
    claim = claim_available_deliveries()[0]
    with CaptureQueriesContext(connection) as queries:
        assert complete_delivery(claim, DeliverySucceeded(200, 100))
    locking_queries = [
        query["sql"]
        for query in queries.captured_queries
        if "FOR UPDATE" in query["sql"] or query["sql"].startswith("UPDATE")
    ]
    assert '"connections_destinationapp"' in locking_queries[0]
    assert '"webhook_ingest_incomingevent"' in locking_queries[1]
    assert '"delivery_delivery"' in locking_queries[2]
    assert '"delivery_deliveryattempt"' in locking_queries[3]
    assert all("claimcoordinator" not in query.lower() for query in locking_queries)

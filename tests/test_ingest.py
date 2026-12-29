from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID, uuid4

import pytest
from django.db import DatabaseError, close_old_connections, transaction
from django.test import Client
from pytest import MonkeyPatch

from backend.features.connections import SourceSigningConfiguration
from backend.features.delivery.models import ClaimCoordinator, Delivery
from backend.features.webhook_ingest.models import IncomingEvent

pytestmark = pytest.mark.django_db(transaction=True)
BODY = b'{"event":"payment.captured","payload":{"payment":{"entity":{"id":"pay_1"}}}}'


def test_commits_event_and_destinations_before_acknowledging(
    source: SourceSigningConfiguration,
    destinations: tuple[UUID, UUID],
    signed_headers: Callable[[bytes, str], dict[str, str]],
) -> None:
    response = Client().post(
        f"/in/{source.id}",
        BODY,
        content_type="application/json",
        headers=signed_headers(BODY, "evt_1"),
    )
    assert response.status_code == 200
    assert not transaction.get_connection().in_atomic_block
    event = IncomingEvent.objects.get(pk=response.json()["event_id"])
    assert event.raw_body is not None
    assert bytes(event.raw_body) == BODY
    assert set(Delivery.objects.values_list("app_id", flat=True)) == set(destinations)
    assert Delivery.objects.filter(status="pending").count() == 2
    assert event.masked_headers["x-razorpay-signature"] == "[masked]"


def test_rolls_back_before_returning_unavailable(
    source: SourceSigningConfiguration,
    destinations: tuple[UUID, UUID],
    signed_headers: Callable[[bytes, str], dict[str, str]],
    monkeypatch: MonkeyPatch,
) -> None:
    def cannot_create_deliveries(*args: object, **kwargs: object) -> None:
        raise DatabaseError("test persistence failure")

    monkeypatch.setattr(
        "backend.features.webhook_ingest.services.create_event_deliveries", cannot_create_deliveries
    )
    response = Client().post(
        f"/in/{source.id}",
        BODY,
        content_type="application/json",
        headers=signed_headers(BODY, "evt_1"),
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "storage_unavailable"
    assert not IncomingEvent.objects.exists()
    assert not Delivery.objects.exists()


def test_rejects_invalid_signatures(source: SourceSigningConfiguration) -> None:
    response = Client().post(
        f"/in/{source.id}",
        BODY,
        content_type="application/json",
        headers={"x-razorpay-signature": "wrong"},
    )
    assert response.status_code == 401
    assert not IncomingEvent.objects.exists()


@pytest.mark.parametrize("length,expected_status", [(262_144, 200), (262_145, 413)])
def test_enforces_exact_payload_byte_boundary(
    length: int,
    expected_status: int,
    source: SourceSigningConfiguration,
    signed_headers: Callable[[bytes, str], dict[str, str]],
) -> None:
    body = b"x" * length
    response = Client().post(
        f"/in/{source.id}",
        body,
        content_type="application/octet-stream",
        headers=signed_headers(body, "evt_size"),
    )
    assert response.status_code == expected_status
    assert IncomingEvent.objects.count() == int(expected_status == 200)


@pytest.mark.parametrize("body", [b"{not-json", b"\xff\xfe\x80", b'{"event":"unrecognized"}'])
def test_accepts_and_flags_authentic_unreadable_payloads(
    body: bytes,
    source: SourceSigningConfiguration,
    signed_headers: Callable[[bytes, str], dict[str, str]],
) -> None:
    response = Client().post(
        f"/in/{source.id}",
        body,
        content_type="application/octet-stream",
        headers=signed_headers(body, "evt_raw"),
    )
    assert response.status_code == 200
    event = IncomingEvent.objects.get()
    assert event.raw_body is not None
    assert bytes(event.raw_body) == body
    assert event.flags


def test_deduplicates_concurrent_provider_requests(
    source: SourceSigningConfiguration,
    destinations: tuple[UUID, UUID],
    signed_headers: Callable[[bytes, str], dict[str, str]],
) -> None:
    def submit() -> int:
        try:
            response = Client().post(
                f"/in/{source.id}",
                BODY,
                content_type="application/json",
                headers=signed_headers(BODY, "same_event"),
            )
            return response.status_code
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(lambda _: submit(), range(2))) == [200, 200]
    assert IncomingEvent.objects.count() == 1
    assert Delivery.objects.count() == 2


def test_preserves_events_without_external_identifiers(
    source: SourceSigningConfiguration,
    signed_headers: Callable[[bytes, str], dict[str, str]],
) -> None:
    for _ in range(2):
        headers = signed_headers(BODY, "unused")
        del headers["x-razorpay-event-id"]
        response = Client().post(
            f"/in/{source.id}", BODY, content_type="application/json", headers=headers
        )
        assert response.status_code == 200
        assert "missing_external_id" in response.json()["flags"]
    assert IncomingEvent.objects.count() == 2


def test_ingest_never_waits_for_the_claim_coordinator(
    source: SourceSigningConfiguration,
    destinations: tuple[UUID, UUID],
    signed_headers: Callable[[bytes, str], dict[str, str]],
) -> None:
    ClaimCoordinator.objects.create(pk=1)

    def submit() -> int:
        try:
            return (
                Client()
                .post(
                    f"/in/{source.id}",
                    BODY,
                    content_type="application/json",
                    headers=signed_headers(BODY, "independent"),
                )
                .status_code
            )
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=1) as pool:
        with transaction.atomic():
            ClaimCoordinator.objects.select_for_update().get(pk=1)
            assert pool.submit(submit).result(timeout=2) == 200


def test_stores_events_without_routes(
    source: SourceSigningConfiguration,
    signed_headers: Callable[[bytes, str], dict[str, str]],
) -> None:
    response = Client().post(
        f"/in/{source.id}",
        BODY,
        content_type="application/json",
        headers=signed_headers(BODY, "unrouted"),
    )
    assert response.status_code == 200
    assert IncomingEvent.objects.count() == 1
    assert not Delivery.objects.exists()
    assert "no_route" in response.json()["flags"]


def test_unknown_sources_return_not_found() -> None:
    assert Client().post(f"/in/{uuid4()}", BODY, content_type="application/json").status_code == 404

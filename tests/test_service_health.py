from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from django.db import OperationalError
from django.test import Client
from pytest import MonkeyPatch

from backend.features.operations.models import WorkerHeartbeat

pytestmark = pytest.mark.django_db(transaction=True)


def test_health_requires_a_fresh_worker_heartbeat(monkeypatch: MonkeyPatch) -> None:
    current = datetime(2026, 12, 28, tzinfo=UTC)
    monkeypatch.setattr("backend.features.operations.views.timezone.now", lambda: current)
    assert Client().get("/health").status_code == 503
    heartbeat = WorkerHeartbeat.objects.create(
        worker_id=uuid4(), last_seen_at=current - timedelta(seconds=60)
    )
    assert Client().get("/health").status_code == 200
    heartbeat.last_seen_at = current - timedelta(seconds=60, microseconds=1)
    heartbeat.save(update_fields=["last_seen_at"])
    assert Client().get("/health").status_code == 503


def test_health_reports_database_unavailability(monkeypatch: MonkeyPatch) -> None:
    def unavailable() -> bool:
        raise OperationalError("test database is unreachable")

    monkeypatch.setattr("backend.features.operations.views.health_snapshot", unavailable)
    response = Client().get("/health")
    assert response.status_code == 503
    assert response.json()["database_reachable"] is False


def test_internal_receivers_reject_missing_capability_tokens() -> None:
    response = Client().post("/internal/receivers/orders", b"{}", content_type="application/json")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "receiver_authentication_required"

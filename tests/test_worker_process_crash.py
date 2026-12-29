import asyncio
import os
import subprocess
import sys
import threading
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import pytest
from crash_receiver import CrashTestReceiver, CrashTestServer, ReceiverState
from django.db import connection
from django.test import override_settings

from backend.configuration.completion import complete_delivery
from backend.features.connections import SourceSigningConfiguration
from backend.features.connections.models import DestinationApp, WebhookRoute
from backend.features.delivery import DeliverySucceeded, claim_next_delivery, send_to_destination
from backend.features.delivery.models import Delivery, DeliveryAttempt
from backend.features.webhook_ingest import accept_provider_event

pytestmark = pytest.mark.django_db(transaction=True)


def test_killed_worker_is_reclaimed_and_resends_the_same_event(
    source: SourceSigningConfiguration, tmp_path: Path
) -> None:
    state = ReceiverState()
    server = CrashTestServer(("127.0.0.1", 0), CrashTestReceiver)
    server.state = state
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    app = DestinationApp.objects.create(
        name="Orders", url="http://builtin.invalid", builtin_receiver="orders"
    )
    WebhookRoute.objects.create(source_id=source.id, app=app)
    receipt = accept_provider_event(
        source, b"original webhook bytes", {"x-razorpay-event-id": "crash-event"}
    )
    endpoint = f"http://127.0.0.1:{server.server_port}"
    environment = dict(os.environ)
    database = urlsplit(environment["DATABASE_URL"])
    environment["DATABASE_URL"] = urlunsplit(
        database._replace(path="/" + str(connection.settings_dict["NAME"]))
    )
    environment["INTERNAL_RECEIVER_BASE_URL"] = endpoint
    environment["INTERNAL_RECEIVER_TOKEN"] = "crash-test-token"
    log_path = tmp_path / "worker.log"
    try:
        with log_path.open("w") as log:
            process = subprocess.Popen(
                [sys.executable, "-m", "django", "run_delivery_worker"],
                env=environment,
                stdout=log,
                stderr=log,
            )
            try:
                assert state.received.wait(timeout=10), log_path.read_text()
                first = Delivery.objects.get(event_id=receipt.event_id)
                assert first.lease_until is not None
                process.kill()
                assert process.wait(timeout=5) != 0
                state.release.set()
                reclaim_time = first.lease_until + timedelta(milliseconds=1)
                replacement = claim_next_delivery(reclaim_time)
                assert replacement is not None
                assert replacement.attempt_number == 2
                with override_settings(
                    INTERNAL_RECEIVER_BASE_URL=endpoint, INTERNAL_RECEIVER_TOKEN="crash-test-token"
                ):
                    result = asyncio.run(
                        send_to_destination(
                            replacement, b"original webhook bytes", "application/octet-stream"
                        )
                    )
                assert isinstance(result, DeliverySucceeded)
                assert complete_delivery(replacement, result, reclaim_time + timedelta(seconds=1))
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=5)
        assert Delivery.objects.get(event_id=receipt.event_id).status == "delivered"
        assert list(
            DeliveryAttempt.objects.order_by("attempt_number").values_list("outcome", flat=True)
        ) == ["abandoned", "succeeded"]
        assert state.bodies == [b"original webhook bytes", b"original webhook bytes"]
        assert set(state.event_ids) == {str(receipt.event_id)}
    finally:
        state.release.set()
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)

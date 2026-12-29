from uuid import UUID

from django.utils import timezone


def record_worker_heartbeat(worker_id: UUID) -> None:
    from .models import WorkerHeartbeat

    WorkerHeartbeat.objects.update_or_create(
        worker_id=worker_id, defaults={"last_seen_at": timezone.now()}
    )

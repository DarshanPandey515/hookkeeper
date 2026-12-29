from datetime import timedelta

from asgiref.sync import sync_to_async
from django.db import DatabaseError, connection
from django.http import HttpRequest, JsonResponse
from django.utils import timezone


def health_snapshot() -> bool:
    from .models import WorkerHeartbeat

    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return WorkerHeartbeat.objects.filter(
        last_seen_at__gte=timezone.now() - timedelta(seconds=60)
    ).exists()


async def service_health(request: HttpRequest) -> JsonResponse:
    try:
        fresh = await sync_to_async(health_snapshot)()
    except DatabaseError:
        return JsonResponse(
            {"status": "unhealthy", "database_reachable": False, "worker_fresh": False}, status=503
        )
    if not fresh:
        return JsonResponse(
            {"status": "unhealthy", "database_reachable": True, "worker_fresh": False}, status=503
        )
    return JsonResponse({"status": "healthy"})

from django.urls import path

from backend.features.connections import builtin_receiver
from backend.features.operations import service_health
from backend.features.webhook_ingest import ingest_webhook

urlpatterns = [
    path("in/<uuid:source_id>", ingest_webhook),
    path("health", service_health),
    path("internal/receivers/<str:name>", builtin_receiver),
]

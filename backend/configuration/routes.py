from django.urls import path

from backend.features.webhook_ingest import ingest_webhook

urlpatterns = [path("in/<uuid:source_id>", ingest_webhook)]

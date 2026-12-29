from uuid import uuid4

from django.db import models
from django.utils import timezone


class IncomingEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    source = models.ForeignKey("connections.WebhookSource", on_delete=models.PROTECT)
    external_id = models.TextField(null=True)
    raw_body = models.BinaryField(null=True)
    content_type = models.CharField(max_length=200, default="application/json")
    masked_headers = models.JSONField(default=dict)
    event_type = models.CharField(max_length=200, null=True)
    flags = models.JSONField(default=list)
    received_at = models.DateTimeField(default=timezone.now)
    all_terminal_at = models.DateTimeField(null=True)
    bodies_expired_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["source", "external_id"],
                condition=models.Q(external_id__isnull=False),
                name="one_event_per_source_external_id",
            )
        ]
        indexes = [models.Index(fields=["-received_at", "-id"], name="event_received_cursor")]

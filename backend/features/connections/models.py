from uuid import uuid4

from django.db import models

from .types import Provider


class WebhookSource(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    name = models.CharField(max_length=100)
    provider = models.CharField(
        max_length=20, choices=[(item.value, item.value) for item in Provider]
    )
    signing_secret = models.CharField(max_length=4096)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(provider__in=[item.value for item in Provider]),
                name="source_provider_is_supported",
            )
        ]


class DestinationApp(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    name = models.CharField(max_length=100)
    url = models.URLField(max_length=2048)
    builtin_receiver = models.CharField(max_length=20, null=True, blank=True)
    receiver_status = models.PositiveSmallIntegerField(default=200)
    receiver_delay_milliseconds = models.PositiveIntegerField(default=0)
    paused_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(builtin_receiver__isnull=True)
                | models.Q(builtin_receiver__in=["orders", "analytics"]),
                name="builtin_receiver_identity_is_supported",
            ),
            models.UniqueConstraint(
                fields=["builtin_receiver"],
                condition=models.Q(builtin_receiver__isnull=False),
                name="one_app_per_builtin_receiver",
            ),
            models.CheckConstraint(
                condition=models.Q(receiver_delay_milliseconds__lte=30000),
                name="receiver_delay_is_bounded",
            ),
            models.CheckConstraint(
                condition=models.Q(receiver_status__in=[200, 500, 503]),
                name="receiver_status_is_supported",
            ),
        ]


class WebhookRoute(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    source = models.ForeignKey(WebhookSource, on_delete=models.PROTECT, related_name="routes")
    app = models.ForeignKey(DestinationApp, on_delete=models.PROTECT, related_name="routes")
    enabled = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["source", "app"], name="one_route_per_source_app")
        ]

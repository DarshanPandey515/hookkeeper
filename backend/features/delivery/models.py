from uuid import uuid4

from django.db import models
from django.utils import timezone

from .state import DeliveryStatus


class Delivery(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    event = models.ForeignKey(
        "webhook_ingest.IncomingEvent", on_delete=models.PROTECT, related_name="deliveries"
    )
    app = models.ForeignKey(
        "connections.DestinationApp", on_delete=models.PROTECT, related_name="deliveries"
    )
    status = models.CharField(
        max_length=20,
        default=DeliveryStatus.PENDING,
        choices=[(item.value, item.value) for item in DeliveryStatus],
    )
    retry_failures = models.PositiveSmallIntegerField(default=0)
    last_attempt_number = models.PositiveIntegerField(default=0)
    next_attempt_at = models.DateTimeField(default=timezone.now)
    held_since = models.DateTimeField(null=True)
    lease_until = models.DateTimeField(null=True)
    lease_token = models.UUIDField(null=True)
    terminal_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["event", "app"], name="one_delivery_per_event_app"),
            models.CheckConstraint(
                condition=models.Q(status__in=[item.value for item in DeliveryStatus]),
                name="delivery_status_is_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(retry_failures__lte=6), name="delivery_has_at_most_six_failures"
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(status="sending", lease_token__isnull=False, lease_until__isnull=False)
                    | (
                        ~models.Q(status="sending")
                        & models.Q(lease_token__isnull=True, lease_until__isnull=True)
                    )
                ),
                name="delivery_lease_matches_state",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(status__in=["delivered", "dead"], terminal_at__isnull=False)
                    | (
                        ~models.Q(status__in=["delivered", "dead"])
                        & models.Q(terminal_at__isnull=True)
                    )
                ),
                name="delivery_terminal_time_matches_state",
            ),
        ]
        indexes = [
            models.Index(fields=["status", "next_attempt_at"], name="delivery_due_work"),
            models.Index(fields=["app", "status"], name="delivery_app_status"),
        ]


class DeliveryAttempt(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    delivery = models.ForeignKey(Delivery, on_delete=models.CASCADE, related_name="attempts")
    attempt_number = models.PositiveIntegerField()
    lease_token = models.UUIDField()
    outcome = models.CharField(max_length=20, default="sending")
    status_code = models.PositiveSmallIntegerField(null=True)
    latency_milliseconds = models.PositiveIntegerField(null=True)
    response_body = models.BinaryField(null=True)
    response_truncated = models.BooleanField(default=False)
    failure_code = models.CharField(max_length=100, null=True)
    started_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["delivery", "attempt_number"], name="one_attempt_number_per_delivery"
            ),
            models.CheckConstraint(
                condition=models.Q(outcome__in=["sending", "succeeded", "failed", "abandoned"]),
                name="attempt_outcome_is_valid",
            ),
        ]


class ClaimCoordinator(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1)
    last_claimed_app = models.UUIDField(null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(id=1), name="one_claim_coordinator")
        ]

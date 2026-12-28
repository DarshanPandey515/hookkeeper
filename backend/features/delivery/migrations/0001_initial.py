import uuid

import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models

import backend.features.delivery.state.delivery_status


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("connections", "0001_initial"),
        ("webhook_ingest", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="ClaimCoordinator",
            fields=[
                (
                    "id",
                    models.PositiveSmallIntegerField(default=1, primary_key=True, serialize=False),
                ),
                ("last_claimed_app", models.UUIDField(null=True)),
            ],
            options={
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("id", 1)), name="one_claim_coordinator"
                    )
                ],
            },
        ),
        migrations.CreateModel(
            name="Delivery",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("pending", "pending"),
                            ("sending", "sending"),
                            ("delivered", "delivered"),
                            ("retrying", "retrying"),
                            ("held", "held"),
                            ("dead", "dead"),
                        ],
                        default=backend.features.delivery.state.delivery_status.DeliveryStatus[
                            "PENDING"
                        ],
                        max_length=20,
                    ),
                ),
                ("retry_failures", models.PositiveSmallIntegerField(default=0)),
                ("last_attempt_number", models.PositiveIntegerField(default=0)),
                ("next_attempt_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("held_since", models.DateTimeField(null=True)),
                ("lease_until", models.DateTimeField(null=True)),
                ("lease_token", models.UUIDField(null=True)),
                ("terminal_at", models.DateTimeField(null=True)),
                (
                    "app",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="deliveries",
                        to="connections.destinationapp",
                    ),
                ),
                (
                    "event",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="deliveries",
                        to="webhook_ingest.incomingevent",
                    ),
                ),
            ],
        ),
        migrations.CreateModel(
            name="DeliveryAttempt",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("attempt_number", models.PositiveIntegerField()),
                ("lease_token", models.UUIDField()),
                ("outcome", models.CharField(default="sending", max_length=20)),
                ("status_code", models.PositiveSmallIntegerField(null=True)),
                ("latency_milliseconds", models.PositiveIntegerField(null=True)),
                ("response_body", models.BinaryField(null=True)),
                ("response_truncated", models.BooleanField(default=False)),
                ("failure_code", models.CharField(max_length=100, null=True)),
                ("started_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("finished_at", models.DateTimeField(null=True)),
                (
                    "delivery",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="attempts",
                        to="delivery.delivery",
                    ),
                ),
            ],
        ),
        migrations.AddIndex(
            model_name="delivery",
            index=models.Index(fields=["status", "next_attempt_at"], name="delivery_due_work"),
        ),
        migrations.AddIndex(
            model_name="delivery",
            index=models.Index(fields=["app", "status"], name="delivery_app_status"),
        ),
        migrations.AddConstraint(
            model_name="delivery",
            constraint=models.UniqueConstraint(
                fields=("event", "app"), name="one_delivery_per_event_app"
            ),
        ),
        migrations.AddConstraint(
            model_name="delivery",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("status__in", ["pending", "sending", "delivered", "retrying", "held", "dead"])
                ),
                name="delivery_status_is_valid",
            ),
        ),
        migrations.AddConstraint(
            model_name="delivery",
            constraint=models.CheckConstraint(
                condition=models.Q(("retry_failures__lte", 6)),
                name="delivery_has_at_most_six_failures",
            ),
        ),
        migrations.AddConstraint(
            model_name="delivery",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(
                        ("lease_token__isnull", False),
                        ("lease_until__isnull", False),
                        ("status", "sending"),
                    ),
                    models.Q(
                        models.Q(("status", "sending"), _negated=True),
                        ("lease_token__isnull", True),
                        ("lease_until__isnull", True),
                    ),
                    _connector="OR",
                ),
                name="delivery_lease_matches_state",
            ),
        ),
        migrations.AddConstraint(
            model_name="delivery",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(("status__in", ["delivered", "dead"]), ("terminal_at__isnull", False)),
                    models.Q(
                        models.Q(("status__in", ["delivered", "dead"]), _negated=True),
                        ("terminal_at__isnull", True),
                    ),
                    _connector="OR",
                ),
                name="delivery_terminal_time_matches_state",
            ),
        ),
        migrations.AddConstraint(
            model_name="deliveryattempt",
            constraint=models.UniqueConstraint(
                fields=("delivery", "attempt_number"), name="one_attempt_number_per_delivery"
            ),
        ),
        migrations.AddConstraint(
            model_name="deliveryattempt",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("outcome__in", ["sending", "succeeded", "failed", "abandoned"])
                ),
                name="attempt_outcome_is_valid",
            ),
        ),
    ]

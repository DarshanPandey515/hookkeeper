import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="DestinationApp",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("name", models.CharField(max_length=100)),
                ("url", models.URLField(max_length=2048)),
                ("builtin_receiver", models.CharField(blank=True, max_length=20, null=True)),
                ("receiver_status", models.PositiveSmallIntegerField(default=200)),
                ("paused_at", models.DateTimeField(blank=True, null=True)),
            ],
            options={
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(
                            ("builtin_receiver__isnull", True),
                            ("builtin_receiver__in", ["orders", "analytics"]),
                            _connector="OR",
                        ),
                        name="builtin_receiver_identity_is_supported",
                    )
                ],
            },
        ),
        migrations.CreateModel(
            name="WebhookSource",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("name", models.CharField(max_length=100)),
                (
                    "provider",
                    models.CharField(
                        choices=[
                            ("stripe", "stripe"),
                            ("razorpay", "razorpay"),
                            ("shopify", "shopify"),
                            ("github", "github"),
                        ],
                        max_length=20,
                    ),
                ),
                ("signing_secret", models.CharField(max_length=4096)),
            ],
            options={
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(
                            ("provider__in", ["stripe", "razorpay", "shopify", "github"])
                        ),
                        name="source_provider_is_supported",
                    )
                ],
            },
        ),
        migrations.CreateModel(
            name="WebhookRoute",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("enabled", models.BooleanField(default=True)),
                (
                    "app",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="routes",
                        to="connections.destinationapp",
                    ),
                ),
                (
                    "source",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="routes",
                        to="connections.webhooksource",
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        fields=("source", "app"), name="one_route_per_source_app"
                    )
                ],
            },
        ),
    ]

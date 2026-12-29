import uuid

import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("connections", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="IncomingEvent",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("external_id", models.TextField(null=True)),
                ("raw_body", models.BinaryField(null=True)),
                ("content_type", models.CharField(default="application/json", max_length=200)),
                ("masked_headers", models.JSONField(default=dict)),
                ("event_type", models.CharField(max_length=200, null=True)),
                ("flags", models.JSONField(default=list)),
                ("received_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("all_terminal_at", models.DateTimeField(null=True)),
                ("bodies_expired_at", models.DateTimeField(null=True)),
                (
                    "source",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT, to="connections.webhooksource"
                    ),
                ),
            ],
            options={
                "indexes": [
                    models.Index(fields=["-received_at", "-id"], name="event_received_cursor")
                ],
                "constraints": [
                    models.UniqueConstraint(
                        condition=models.Q(("external_id__isnull", False)),
                        fields=("source", "external_id"),
                        name="one_event_per_source_external_id",
                    )
                ],
            },
        ),
    ]

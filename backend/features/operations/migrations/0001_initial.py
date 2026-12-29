from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="WorkerHeartbeat",
            fields=[
                ("worker_id", models.UUIDField(primary_key=True, serialize=False)),
                ("last_seen_at", models.DateTimeField()),
            ],
        ),
    ]

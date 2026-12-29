from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("connections", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="destinationapp",
            name="receiver_delay_milliseconds",
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.AddConstraint(
            model_name="destinationapp",
            constraint=models.UniqueConstraint(
                condition=models.Q(("builtin_receiver__isnull", False)),
                fields=("builtin_receiver",),
                name="one_app_per_builtin_receiver",
            ),
        ),
        migrations.AddConstraint(
            model_name="destinationapp",
            constraint=models.CheckConstraint(
                condition=models.Q(("receiver_delay_milliseconds__lte", 30000)),
                name="receiver_delay_is_bounded",
            ),
        ),
        migrations.AddConstraint(
            model_name="destinationapp",
            constraint=models.CheckConstraint(
                condition=models.Q(("receiver_status__in", [200, 500, 503])),
                name="receiver_status_is_supported",
            ),
        ),
    ]

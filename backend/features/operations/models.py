from django.db import models


class WorkerHeartbeat(models.Model):
    worker_id = models.UUIDField(primary_key=True)
    last_seen_at = models.DateTimeField()

import json
import os
from uuid import NAMESPACE_URL, uuid5

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from ...models import DestinationApp, WebhookRoute, WebhookSource
from ...types import Provider


class Command(BaseCommand):
    @transaction.atomic
    def handle(self, *args: object, **options: object) -> None:
        secret = os.environ.get("DEMO_SOURCE_SECRET")
        if not secret:
            raise CommandError(
                "DEMO_SOURCE_SECRET is missing; configure it before seeding sources."
            )
        apps = []
        for name in ["Orders", "Analytics"]:
            app, _ = DestinationApp.objects.get_or_create(
                pk=uuid5(NAMESPACE_URL, f"hookkeeper.demo.app.{name.lower()}"),
                defaults={
                    "name": name,
                    "url": "http://builtin.invalid",
                    "builtin_receiver": name.lower(),
                },
            )
            apps.append(app)
        sources: dict[str, str] = {}
        for provider in Provider:
            source, _ = WebhookSource.objects.get_or_create(
                pk=uuid5(NAMESPACE_URL, f"hookkeeper.demo.source.{provider.value}"),
                defaults={
                    "name": f"Demo {provider.value}",
                    "provider": provider.value,
                    "signing_secret": secret,
                },
            )
            sources[provider.value] = str(source.id)
            for app in apps:
                WebhookRoute.objects.get_or_create(source=source, app=app)
        self.stdout.write(
            json.dumps({"sources": sources, "apps": {app.name: str(app.id) for app in apps}})
        )
